"""Optional local browser smoke (requires playwright and Chromium)."""
import os,sys,tempfile,subprocess,time
from pathlib import Path
import httpx
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp:
 env=os.environ|{"TWIGGY_DB":str(Path(tmp)/"ui.db"),"PORT":"8766"}
 p=subprocess.Popen([sys.executable,"-m","uvicorn","main:app","--port","8766"],cwd=ROOT,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
 try:
  with httpx.Client(trust_env=False) as h:
   for i in range(50):
    try:h.get("http://127.0.0.1:8766/api/health").raise_for_status();break
    except Exception:time.sleep(.2)
  with sync_playwright() as pw:
   browser=pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH","/usr/bin/chromium"),args=["--no-sandbox"],headless=True)
   page=browser.new_page(viewport={"width":1440,"height":900});errors=[]
   page.on("pageerror",lambda e:errors.append(str(e)))
   page.goto("http://127.0.0.1:8766");page.get_by_role("button",name="New here? Create an account").click()
   page.get_by_label("Email").fill("ui@example.com");page.get_by_label("Password").fill("demo-password123")
   page.get_by_label("Address").fill("Chennai demo")
   page.get_by_role("button",name="Create account",exact=True).click()
   page.get_by_role("heading",name="Meet your Genie").wait_for()
   page.get_by_role("button",name="◈ Browse").click()
   page.get_by_role("button",name="+ Add").first.click()
   page.get_by_role("button",name="Preview order").click()
   page.get_by_role("heading",name="Review your order").wait_for()
   page.get_by_role("button",name="Yes, place order").click()
   page.get_by_role("heading",name="Your orders").wait_for()
   page.get_by_text("PLACED",exact=True).first.wait_for()
   assert not errors,errors
   print("PASS Chromium UI: signup, dashboard, browse, add, preview, confirm, order status; no page errors")
   browser.close()
 finally:p.terminate();p.wait(timeout=10)
