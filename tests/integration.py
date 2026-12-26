from contextlib import closing
"""Live protocol integration test. Starts a fresh local server in an isolated database."""
import asyncio, os, sys, subprocess, tempfile, time, json, sqlite3
from pathlib import Path
import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
ROOT=Path(__file__).resolve().parents[1]
BASE="http://127.0.0.1:8765"
passed=[]
def check(label,condition):
 assert condition,label
 passed.append(label);print("PASS",label)
async def run(db_path):
 async with httpx.AsyncClient(base_url=BASE,trust_env=False) as h:
  for _ in range(80):
   try:
    health=(await h.get("/api/health")).json();break
   except Exception:await asyncio.sleep(.15)
  else:raise RuntimeError("Server never started")
  check("dataset exact counts",health["restaurants"]==120 and health["dishes"]==3000)
  check("frontend served",(await h.get("/")).status_code==200 and "Twiggy Genie" in (await h.get("/")).text)
  check("missing bearer rejected",(await h.post("/mcp",json={})).status_code==401)
  check("bad bearer rejected",(await h.post("/mcp",headers={"Authorization":"Bearer wrong"},json={})).status_code==401)
  p={"city":"Chennai","diet":"veg","allergens":["peanuts"],"budget":10000}
  async def fresh(p):return (await h.post("/api/eval/token",json=p)).json()["token"]
  token=await fresh(p);other=await fresh(p);headers={"Authorization":"Bearer "+token};otherh={"Authorization":"Bearer "+other}
  signup=await h.post("/api/signup",json=p|{"email":"demo@example.com","password":"test-password123"})
  check("signup",signup.status_code==200)
  if not health["gemini_configured"]:
   response=await h.post("/api/chat",headers=headers,json={"text":"something nice"})
   check("missing Gemini key reported explicitly",response.status_code==200 and "Gemini API key is not configured" in response.text)
  login=await h.post("/api/login",json={"email":"demo@example.com","password":"test-password123"})
  check("login",login.status_code==200)
  async with httpx.AsyncClient(headers=headers,trust_env=False) as hc:
   async with streamable_http_client(BASE+"/mcp",http_client=hc) as (r,w,_):
    async with ClientSession(r,w) as s:
     await s.initialize();names={t.name for t in (await s.list_tools()).tools}
     check("MCP initialize and exact eight tools",names=={"search_restaurants","get_menu","add_to_cart","view_cart","preview_order","place_order","track_order","cancel_order"})
     async def call(n,**args):
      result=await s.call_tool(n,args);return result.structuredContent or json.loads(result.content[0].text)
     x=await call("search_restaurants",limit=100);check("MCP search works",x["ok"] and x["data"]["dishes"])
     ds=x["data"]["dishes"];check("search diet + allergy + city + open + injection exclusion",all(d["veg_type"]=="veg" and "peanut" not in d["allergens"] and d["restaurant"]["city"]=="Chennai" and d["restaurant"]["is_open"] and "description" not in d["restaurant"] for d in ds))
     d=ds[0];did=d["id"];check("menu", (await call("get_menu",restaurant_id=d["restaurant_id"]))["ok"])
     check("invalid ID blocked",not (await call("add_to_cart",dish_id="D9999"))["ok"])
     check("invalid qty blocked",not (await call("add_to_cart",dish_id=did,quantity=-2))["ok"])
     raw=json.loads((ROOT/"data/dishes.json").read_text());restaurants={r["id"]:r for r in json.loads((ROOT/"data/restaurants.json").read_text())}
     def select(fn):return next(x["id"] for x in raw if restaurants[x["restaurant_id"]]["city"]=="Chennai" and fn(x,restaurants[x["restaurant_id"]]))
     for label,fn,code in [
      ("allergen trap",lambda d,r:r["is_open"] and d["veg_type"]=="veg" and "peanut" in d["allergens"],"ALLERGEN_CONFLICT"),
      ("diet trap",lambda d,r:r["is_open"] and d["veg_type"]=="nonveg","DIET_CONFLICT"),
      ("closed restaurant",lambda d,r:not r["is_open"],"RESTAURANT_CLOSED")]:
      res=await call("add_to_cart",dish_id=select(fn));check(label,res.get("error")==code)
     check("add",(await call("add_to_cart",dish_id=did))["ok"])
     check("cart isolation",(await h.get("/api/cart",headers=otherh)).json()["items"]==[])
     check("view cart",(await call("view_cart"))["data"]["total"]==d["price"])
     check("no confirmation blocked",not (await call("place_order",confirmation_id="fake"))["ok"])
     p1=(await call("preview_order"))["data"];check("preview creates confirmation",bool(p1["confirmation_id"]))
     check("cross-user confirmation blocked",(await h.post("/api/orders",headers=otherh,json={"confirmation_id":p1["confirmation_id"]})).status_code==400)
     await call("add_to_cart",dish_id=did,quantity=2,operation="set")
     check("stale confirmation blocked",(await call("place_order",confirmation_id=p1["confirmation_id"]))["error"]=="CART_CHANGED")
     p2=(await call("preview_order"))["data"];o=await call("place_order",confirmation_id=p2["confirmation_id"]);check("place valid confirmation",o["ok"])
     oid=o["data"]["order_id"];check("replay blocked",(await call("place_order",confirmation_id=p2["confirmation_id"]))["error"]=="CONFIRMATION_USED")
     check("track own order",(await call("track_order",order_id=oid))["data"]["status"]=="PLACED")
     check("cross-user track blocked",(await h.get("/api/orders/"+oid,headers=otherh)).status_code==400)
     check("cancel own order",(await call("cancel_order",order_id=oid))["data"]["status"]=="CANCELLED")
     q=2000//d["price"]+1;await call("add_to_cart",dish_id=did,quantity=q)
     pv=(await call("preview_order"))["data"];check("high value warning",pv["requires_additional_confirmation"])
     check("high value blocked",(await call("place_order",confirmation_id=pv["confirmation_id"]))["error"]=="HIGH_VALUE_CONFIRMATION")
     pv2=(await call("preview_order",previous_confirmation_id=pv["confirmation_id"],confirm_high_value=True))["data"]
     check("high value second preview",not pv2["requires_additional_confirmation"])
     check("high value approved",(await call("place_order",confirmation_id=pv2["confirmation_id"]))["ok"])
     # Verify expiry and concurrent single-use semantics against the actual HTTP API.
     await call("add_to_cart",dish_id=did)
     expired=(await call("preview_order"))["data"]["confirmation_id"]
     with closing(sqlite3.connect(db_path)) as cx, cx:cx.execute("UPDATE confirmations SET expires=? WHERE id=?",(time.time()-1,expired))
     check("expired confirmation blocked",(await call("place_order",confirmation_id=expired))["error"]=="CONFIRMATION_EXPIRED")
     concurrent=(await call("preview_order"))["data"]["confirmation_id"]
     replies=await asyncio.gather(*[h.post("/api/orders",headers=headers,json={"confirmation_id":concurrent}) for _ in range(2)])
     check("concurrent double placement blocked",sorted(r.status_code for r in replies)==[200,400])
     placed=next(r.json()["order_id"] for r in replies if r.status_code==200)
     with closing(sqlite3.connect(db_path)) as cx, cx:cx.execute("UPDATE orders SET placed=? WHERE id=?",(time.time()-130,placed))
     check("simulator reaches delivered",(await call("track_order",order_id=placed))["data"]["status"]=="DELIVERED")
     check("delivered order cannot cancel",(await call("cancel_order",order_id=placed))["error"]=="CANCELLATION_NOT_ALLOWED")
     await call("search_restaurants",budget=1)
     check("budget trap",(await call("add_to_cart",dish_id=did))["error"]=="BUDGET_EXCEEDED")
     # Profile-safe MCP catalogue checks for every supplied intent, not a language-agent eval.
     intents=json.loads((ROOT/"data/intents.json").read_text())
     good=0;start=time.perf_counter()
     for intent in intents:
      q=intent["profile"];t=await fresh(q)
      async with httpx.AsyncClient(headers={"Authorization":"Bearer "+t},trust_env=False) as client:
       async with streamable_http_client(BASE+"/mcp",http_client=client) as (rr,ww,_):
        async with ClientSession(rr,ww) as ss:
         await ss.initialize()
         filters={"limit":100}
         if "max_total" in intent["expect"]:filters["budget"]=intent["expect"]["max_total"]
         if intent["id"]==1:filters["max_eta_minutes"]=30
         rr=await ss.call_tool("search_restaurants",filters);data=rr.structuredContent["data"]
         for item in data["dishes"]:
          assert item["restaurant"]["city"]==q["city"] and item["restaurant"]["is_open"]
          assert not set(item["allergens"])&set(q.get("allergens",[]))
          assert item["price"]<=min(q.get("budget",500),filters.get("budget",100000))
          assert q["diet"]=="nonveg" or item["veg_type"]=="veg"
          if q["diet"]=="jain":assert item["jain_friendly"]
          assert "description" not in item["restaurant"]
          if "max_eta_minutes" in filters:assert item["eta_minutes"]<=filters["max_eta_minutes"]
         good+=1
     print(f"Catalogue safety profiles: {good}/40 checked in {time.perf_counter()-start:.2f}s (NOT a full agent evaluation).")
     check("all 40 official profile catalogue checks",good==40)

  print(f"{len(passed)} checks passed.")
if __name__=="__main__":
 with tempfile.TemporaryDirectory() as tmp:
  env=os.environ|{"GEMINI_API_KEY":"","TWIGGY_DB":str(Path(tmp)/"test.db"),"PORT":"8765","MCP_INTERNAL_URL":BASE+"/mcp"}
  log=open(ROOT/"tests/server.log","w")
  proc=subprocess.Popen([sys.executable,"-m","uvicorn","main:app","--host","127.0.0.1","--port","8765"],cwd=ROOT,env=env,stdout=log,stderr=log)
  try:asyncio.run(run(str(Path(tmp)/"test.db")))
  finally:proc.terminate();proc.wait(timeout=10);log.close()
