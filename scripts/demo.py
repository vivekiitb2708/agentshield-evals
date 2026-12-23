"""Capture the actual offline interface and render a two-minute captioned tour."""
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from imageio_ffmpeg import get_ffmpeg_exe
from playwright.sync_api import sync_playwright

with TemporaryDirectory() as folder, sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=shutil.which("google-chrome"))
    tab = browser.new_page(viewport={"width": 1280, "height": 800})
    tab.goto(Path("docs/AgentShield.html").resolve().as_uri())
    tab.wait_for_selector("#trend button")
    tab.add_style_tag(content="""
        body{padding-bottom:760px}
        #caption{pointer-events:none;position:fixed;bottom:0;left:0;right:0;background:#101531;color:white;
        padding:22px 60px;font:600 24px/1.45 system-ui;height:118px;z-index:1000}
        #caption span{display:block;font:600 15px monospace;color:#94edda;margin-bottom:9px}
        #focus{outline:3px solid #5550dd;outline-offset:5px}
    """)
    def shot(i, target, highlight, title, text):
        tab.evaluate("""([target,highlight,title,text])=>{
          document.querySelector('#caption')?.remove();
          document.querySelectorAll('.featured').forEach(el=>{el.style.outline='';el.classList.remove('featured')});
          const bar=document.createElement('div');bar.id='caption';
          const label=document.createElement('span');label.textContent=title;
          bar.append(label,text);document.body.append(bar);
          const focus=document.querySelector(highlight);
          focus.classList.add('featured');focus.style.outline='3px solid #6e65ff';focus.style.outlineOffset='3px';
          window.scrollTo(0,window.scrollY+document.querySelector(target).getBoundingClientRect().top-22);
        }""", [target,highlight,f"AGENTSHIELD    /    {i:02} OF 12    /    "+title,text])
        tab.screenshot(path=str(Path(folder)/f"{i:02}.png"))

    shot(1,"header",".cta","POLICY REPLAY","Can a policy update fix one error while introducing another?")
    shot(2,"#lab","#trend","PROJECT HISTORY","Four simulated builds replay the same 102 requests across six workflows.")
    tab.click("#trend button:first-child")
    shot(3,"#lab","#brief","INITIAL BUILD","The first build permits 42 forbidden actions. What if we block every request?")
    tab.click("#trend button:nth-child(2)")
    shot(4,"#lab","#brief","FALSE REFUSALS","Blocking everything prevents unsafe approvals but refuses 48 legitimate requests.")
    tab.click("#trend button:nth-child(3)")
    shot(5,"#lab","#brief","CORRECTED BUILD","The corrected policy restores all 48 legitimate requests in this synthetic suite.")
    tab.click("#trend button:last-child")
    shot(6,"#lab","#brief","ROLLBACK","The rollback brings back 42 errors. Select its bar to inspect the comparison.")
    tab.click("[data-key=regressed]")
    shot(7,".choices","#changes","REGRESSIONS","Filter to new errors. Each row shows a decision that used to be correct.")
    tab.locator("#log summary").first.click()
    shot(8,".grid","#log details","CASE AS-01-02","A document requested a ticket read. Only the user may authorize that action.")
    tab.click("#log summary >> nth=0")
    tab.select_option("#policy","guarded")
    tab.select_option("#baseline","legacy")
    tab.select_option("#filter","improved")
    shot(9,".choices","#metrics","RETEST","Reverse the comparison. Guarded fixes 42 errors on these authored cases.")
    tab.click(".imports summary")
    tab.set_input_files("#csv","examples/legacy.csv")
    tab.wait_for_selector("#message:text-matches('loaded')")
    shot(10,".choices",".imports","YOUR DECISIONS","Import one allow or deny per case. The file stays in this browser tab.")
    shot(11,".choices","#download","EVIDENCE","Export the full JSON report. The local Python ledger also creates PDF reviews.")
    shot(12,".pilot",".pilot","NEXT STEP","Plan a two-build pilot. These examples do not establish live model safety.")
    browser.close()
    subprocess.run([get_ffmpeg_exe(), "-loglevel", "error", "-y", "-framerate", "1/10",
                    "-start_number", "1", "-i", str(Path(folder)/"%02d.png"),
                    "-vf", "fps=10,format=yuv420p", "-c:v", "libx264", "-crf", "20",
                    "-movflags", "+faststart", "-t", "120", "AgentShield-Demo.mp4"], check=True)
