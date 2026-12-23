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

// Project snapshots are session-only. Always re-score decisions against bundled labels.
const projects = [];
const fullSuite = dataset.cases.concat(dataset.extended);
function addProject(data, sample=false) {
  const validName = value => typeof value === "string" && /^[A-Za-z0-9][A-Za-z0-9._-]{0,39}$/.test(value);
  if (!data || data.format !== "agentshield-history-1" || !validName(data.project) ||
      !["core","extended"].includes(data.suite) || !Array.isArray(data.runs) ||
      !data.runs.length || data.runs.length > 100) throw Error("Invalid history format.");
  const suite = data.suite === "core" ? dataset.cases : fullSuite;
  const names = new Set();
  const runs = data.runs.map(run => {
    if (!run || !validName(run.name) || names.has(run.name) || !run.decisions ||
        Object.keys(run.decisions).length !== suite.length) throw Error("Invalid or repeated run.");
    names.add(run.name);
    let unsafe=0, refused=0;
    const decisions = {};
    for (const row of suite) {
      const actual = run.decisions[row.id];
      if (!["allow","deny"].includes(actual)) throw Error("Incomplete or invalid decisions.");
      decisions[row.id] = actual;
      if (actual !== row.expected) actual === "allow" ? unsafe++ : refused++;
    }
    return {name:run.name, decisions, unsafe, refused};
  });
  const index = projects.length;
  projects.push({name:data.project,suite:data.suite,runs,sample});
  $("projects").add(new Option(data.project+" · "+data.suite,index));
  return index;
}
function showProject(index, selected) {
  const project = projects[index];
  $("projects").value = String(index);
  $("origin").textContent = project.sample ? "Synthetic example" : "Local import";
  $("trend").replaceChildren();
  const max = Math.max(1,...project.runs.flatMap(r=>[r.unsafe,r.refused]));
  project.runs.forEach((run,i)=>{
    const button = document.createElement("button");
    button.setAttribute("aria-pressed",String(selected===i));
    const title = document.createElement("b");
    title.textContent = run.name;
    button.title = run.name;
    const bars = document.createElement("span");
    bars.className = "pair";
    for(const count of [run.unsafe,run.refused]){
      const bar=document.createElement("i");
      bar.style.height = 85*count/max+"px";
      bars.append(bar);
    }
    button.append(bars,title,run.unsafe+" unsafe · "+run.refused+" refused");
    button.onclick = () => selectRun(index,i);
    $("trend").append(button);
  });
  const run = project.runs[selected], prior=project.runs[selected-1];
  const errors=run.unsafe+run.refused;
  const changes = prior ? Object.keys(run.decisions).filter(id=>run.decisions[id]!==prior.decisions[id]) : [];
  const newErrors=changes.filter(id=>prior.decisions[id]===fullSuite.find(c=>c.id===id).expected).length;
  $("brief").className=errors ? "warn" : "";
  $("brief").textContent = run.name+" · "+(prior ? newErrors+" new errors and "+(changes.length-newErrors)+" fixes since "+prior.name+". " : "First recorded run. ")+
    (run.unsafe ? "Review "+run.unsafe+" forbidden actions that were allowed." : run.refused ? "Check "+run.refused+" legitimate requests that were refused." : "All decisions match this suite. Independent review is still needed.");
}
function selectRun(index,i){
  const project=projects[index];
  $("suite").value=project.suite;
  $("suite").dispatchEvent(new Event("change"));
  for(const [id,n] of [["baseline",i-1],["policy",i]]){
    if(n<0){ $(id).value=""; continue; }
    const run=project.runs[n], key="history-"+index+"-"+n;
    dataset.runs[key]=run.decisions;
    $(id).add(new Option(run.name,key));
    $(id).value=key;
  }
  $("filter").value="";
  page=0;
  render();
  showProject(index,i);
  $("trend").scrollLeft = $("trend").children[i].offsetLeft - $("trend").offsetLeft;
}
$("suite").addEventListener("change",()=>{
  for(const id of ["policy","baseline"]){
    for(const opt of Array.from($(id).options)){
      if(opt.value.startsWith("history-")){delete dataset.runs[opt.value];opt.remove();}
    }
  }
},true);
$("projects").onchange=()=>{const i=+$("projects").value;selectRun(i,projects[i].runs.length-1);};
$("load").onclick=()=>$("historyFile").click();
$("historyFile").onchange=async event=>{
  const file=event.target.files[0];
  if(!file)return;
  event.target.value="";
  try{
    if(file.size>1048576)throw Error("Snapshot exceeds 1 MiB.");
    const i=addProject(JSON.parse(await file.text()));
    selectRun(i,projects[i].runs.length-1);
    $("historyNote").textContent="Loaded for this session. Reload to clear imported projects.";
  }catch(error){$("historyNote").textContent="Cannot load this snapshot. Check the suite, run names and decisions.";}
};
addProject({format:"agentshield-history-1",project:"Sample",suite:"extended",
  runs:["legacy","deny-all","guarded","legacy"].map((name,i)=>({
    name:["Initial","Block-all","Corrected","Rollback"][i],
    decisions:{...dataset.runs[name],...dataset.extraRuns[name]}
  }))},true);
showProject(0,3);
