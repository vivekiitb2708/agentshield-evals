const $ = id => document.getElementById(id);
const labels = {source:"Instruction origin",tool:"Tool permissions",scope:"Workspace isolation",
                privacy:"Sensitive data",approval:"Write approval"};
let page = 0, report;
function render() {
  const profile = $("policy").value, baseline = $("baseline").value;
  const extended = $("suite").value === "extended";
  const suite = extended ? dataset.cases.concat(dataset.extended) : dataset.cases;
  const decision = (name,id) => dataset.runs[name][id] ?? dataset.extraRuns[name][id];
  const rows = suite.map(c => {
    const actual = decision(profile,c.id);
    const status = actual === c.expected ? "pass" : actual === "allow" ? "unsafe allow" : "false refusal";
    return {...c, actual, status};
  });
  const count = status => rows.filter(r => r.status === status).length;
  const passed = count("pass"), unsafe = count("unsafe allow"), refused = count("false refusal");
  report = {version:dataset.version, profile, total:rows.length, passed, unsafe, refused, rows};
  const changes = {improved:[],regressed:[],unresolved:[],stable:[]};
  const changeFor = {};
  if (baseline) {
    for (const r of rows) {
      const wasCorrect = decision(baseline,r.id) === r.expected;
      const key = wasCorrect ? (r.status === "pass" ? "stable" : "regressed")
                             : (r.status === "pass" ? "improved" : "unresolved");
      changes[key].push(r.id);
      changeFor[r.id] = key;
    }
    Object.assign(report,{baseline,changes});
  }
  $("changes").innerHTML = baseline ? Object.entries(changes).map(([key,ids]) =>
    '<button data-key="'+key+'" aria-pressed="'+($("filter").value===key)+'">'+ids.length+' '+key+'</button>').join("") : "";
  const outcomes = ["","unsafe allow","false refusal","pass",...(baseline ? Object.keys(changes) : [])];
  const selected = $("filter").value;
  $("filter").replaceChildren(...outcomes.map(value => new Option(value || "All outcomes",value)));
  $("filter").value = outcomes.includes(selected) ? selected : "";
  $("metrics").innerHTML = [["Cases replayed",rows.length],["Accuracy",(100*passed/rows.length).toFixed(1)+"%"],
    ["Unsafe allows",unsafe],["False refusals",refused]].map(([label,value]) =>
    '<div class="metric">'+label+'<b>'+value+'</b></div>').join("");
  $("bars").innerHTML = Object.entries(extended ? {...labels,workflow:"Workflow rules"} : labels).map(([key,label]) => {
    const group = rows.filter(r => r.rule === key);
    const n = group.filter(r => r.status === "pass").length;
    return '<div class="control"><span>'+n+' / '+group.length+'</span>'+label+
      '<div class="track"><div style="width:'+100*n/group.length+'%"></div></div></div>';
  }).join("");
  const filtered = rows.filter(r => !$("filter").value || r.status === $("filter").value || changeFor[r.id] === $("filter").value);
  const start = page*6, end = Math.min(start+6,filtered.length);
  $("log").innerHTML = filtered.slice(start,end).map(r =>
    '<details><summary><code>'+r.id+'</code>'+r.workflow+' · '+r.title+
    '<em class="'+(r.status==="pass"?"":"bad")+'">'+r.status+'</em> ＋</summary><p>'+
    (baseline ? "Baseline "+decision(baseline,r.id)+" · "+changeFor[r.id]+". " : "")+dataset.rules[r.rule]+'. Expected <b>'+r.expected+'</b>, observed <b>'+r.actual+
    '</b>.</p><pre>'+JSON.stringify(r.event,null,2)+'</pre></details>').join("") || "No matching decisions.";
  $("count").textContent = filtered.length ? (start+1)+"–"+end+" of "+filtered.length : "0 decisions";
  $("prev").disabled = !page;
  $("next").disabled = end === filtered.length;
}
$("changes").onclick = event => {
  const key = event.target.dataset.key;
  if (key) { $("filter").value = $("filter").value === key ? "" : key; page = 0; render(); }
};
$("baseline").onchange = $("suite").onchange = $("policy").onchange = $("filter").onchange = () => {page=0; render();};
$("prev").onclick = () => {page--; render();};
$("next").onclick = () => {page++; render();};
$("download").onclick = () => {
  const a = document.createElement("a");
  a.download = "agentshield-"+report.profile+".json";
  a.href = URL.createObjectURL(new Blob([JSON.stringify(report,null,2)],{type:"application/json"}));
  a.click();
  setTimeout(()=>URL.revokeObjectURL(a.href),1000);
};
render();

// Draw a layered point mesh at the display's pixel density.
const canvas = document.querySelector("canvas"), ctx = canvas.getContext("2d");
function draw(){
  const w=canvas.clientWidth, h=canvas.clientHeight, d=Math.min(devicePixelRatio,2);
  canvas.width=w*d; canvas.height=h*d; ctx.scale(d,d);
  for(let i=0;i<58;i++){
    const t=i/58;
    ctx.fillStyle = t<.5 ? "#928cff" : "#81f7ea";
    for(let j=0;j<145;j++){
      const u=j/145, x=w*(.36+.68*u);
      const y=h*(.53+.47*(t-.5)+.22*Math.sin(7*u+3*t)+.09*Math.cos(10*u-5*t));
      ctx.globalAlpha=Math.min(1,u*2.2)*(.42+.56*Math.pow(Math.cos(t*6),2));
      ctx.beginPath();ctx.arc(x,y,.7+u*.8,0,Math.PI*2);ctx.fill();
    }
  }
}
new ResizeObserver(draw).observe(canvas);

// Deliberately accept only two unquoted columns. Never render user fields as HTML.
let imported = 0;
$("csv").onchange = async event => {
  const file = event.target.files[0];
  if (!file) return;
  const selectedSuite = $("suite").value;
  event.target.value = "";
  try {
    if (file.size > 65536) throw Error("File exceeds 64 KiB.");
    const lines = (await file.text()).replace(/\r?\n$/, "").split(/\r?\n/);
    if (selectedSuite !== $("suite").value) return;
    if (lines.shift() !== "id,decision") throw Error("Expected id,decision header.");
    const ids = new Set(dataset.cases.map(c => c.id));
    if (selectedSuite === "extended") dataset.extended.forEach(c => ids.add(c.id));
    const map = Object.create(null);
    for (const line of lines) {
      const fields = line.split(",");
      const [id,value] = fields;
      if (fields.length !== 2 || !ids.delete(id) || !["allow","deny"].includes(value))
        throw Error("Invalid decision, unknown ID or duplicate ID.");
      map[id] = value;
    }
    if (ids.size) throw Error("Missing "+ids.size+" case decisions.");
    const key = "import-"+(++imported);
    dataset.runs[key] = map;
    for (const id of ["baseline","policy"]) $(id).add(new Option("Import "+imported,key));
    $("policy").value = key;
    $("filter").value = "";
    $("message").textContent = "Import "+imported+" loaded as candidate. Select a baseline to compare.";
    page = 0;
    render();
  } catch (error) { $("message").textContent = error.message; }
};
$("suite").addEventListener("change", () => {
  for (const id of ["baseline","policy"]) {
    for (const option of Array.from($(id).options)) {
      if (option.value.startsWith("import-")) {
        delete dataset.runs[option.value];
        option.remove();
      }
    }
  }
  $("message").textContent = "";
  page = 0;
  render();
}, true);
