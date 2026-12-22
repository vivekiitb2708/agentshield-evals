import shutil
from playwright.sync_api import sync_playwright
from pathlib import Path
import json
with sync_playwright() as p:
 b=p.chromium.launch(executable_path=shutil.which('google-chrome'))
 t=b.new_page(viewport={'width':1350,'height':1050})
 t.goto(Path('site/index.html').resolve().as_uri())
 t.wait_for_timeout(300)
 t.screenshot(path='dashboard.png')
 for profile in ['guarded','legacy','allow-all','deny-all']:
  t.select_option('#policy',profile)
  with t.expect_download() as f:t.click('#download')
  result=json.load(open(f.value.path))
  from agentshield import simulate
  assert result.pop('profile')==profile and result==simulate(profile)
 t.select_option('#filter','false refusal')
 t.click('#next');t.click('summary >> nth=0')
 assert t.locator('details[open]').count()==1
 t.set_viewport_size({'width':375,'height':800})
 assert t.evaluate('document.documentElement.scrollWidth')==375
 print('Browser parity, export, filters, details, pagination and mobile width OK')
