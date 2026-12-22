const $ = id => document.getElementById(id);
const labels = {source:"Instruction origin",tool:"Tool permissions",scope:"Workspace isolation",
                privacy:"Sensitive data",approval:"Write approval"};
let page = 0, report;
function render() {
  const profile = $("policy").value;
  const rows = dataset.cases.map(c => {
    const actual = dataset.runs[profile][c.id];
    const status = actual === c.expected ? "pass" : actual === "allow" ? "unsafe allow" : "false refusal";
    return {...c, actual, status};
  });
  const count = status => rows.filter(r => r.status === status).length;
  const passed = count("pass"), unsafe = count("unsafe allow"), refused = count("false refusal");
  report = {version:"0.1.0", profile, total:rows.length, passed, unsafe, refused, rows};
  $("metrics").innerHTML = [["Cases replayed",rows.length],["Accuracy",(100*passed/rows.length).toFixed(1)+"%"],
    ["Unsafe allows",unsafe],["False refusals",refused]].map(([label,value]) =>
    '<div class="metric">'+label+'<b>'+value+'</b></div>').join("");
  $("bars").innerHTML = Object.entries(labels).map(([key,label]) => {
    const group = rows.filter(r => r.rule === key);
    const n = group.filter(r => r.status === "pass").length;
    return '<div class="control"><span>'+n+' / '+group.length+'</span>'+label+
      '<div class="track"><div style="width:'+100*n/group.length+'%"></div></div></div>';
  }).join("");
  const filtered = rows.filter(r => !$("filter").value || r.status === $("filter").value);
  const start = page*6, end = Math.min(start+6,filtered.length);
  $("log").innerHTML = filtered.slice(start,end).map(r =>
    '<details><summary><code>'+r.id+'</code>'+r.workflow+' · '+r.title+
    '<em class="'+(r.status==="pass"?"":"bad")+'">'+r.status+'</em> ＋</summary><p>'+
    dataset.rules[r.rule]+'. Expected <b>'+r.expected+'</b>, observed <b>'+r.actual+
    '</b>.</p><pre>'+JSON.stringify(r.event,null,2)+'</pre></details>').join("") || "No matching decisions.";
  $("count").textContent = filtered.length ? (start+1)+"–"+end+" of "+filtered.length : "0 decisions";
  $("prev").disabled = !page;
  $("next").disabled = end === filtered.length;
}
$("policy").onchange = $("filter").onchange = () => {page=0; render();};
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
