"""Authoritative commerce and persistent identity. SQLite transactions serialize mutations."""
import os, sqlite3, json, hashlib, secrets, time, math, hmac, re
from pathlib import Path
from contextlib import contextmanager
from typing import Literal
from pydantic import BaseModel, Field
ROOT=Path(__file__).parent
DB=os.environ.get("TWIGGY_DB",str(ROOT/"twiggy.sqlite3"))
CITIES={"Bengaluru":(12.9716,77.5946),"Mumbai":(19.076,72.8777),"Delhi":(28.6139,77.209),"Hyderabad":(17.385,78.4867),"Chennai":(13.0827,80.2707),"Pune":(18.5204,73.8567)}
Diet=Literal["veg","jain","eggetarian","nonveg"]
ALIAS={"peanuts":"peanut","groundnut":"peanut","groundnuts":"peanut","milk":"dairy","eggs":"egg","tree nuts":"tree_nut","tree nuts allergy":"tree_nut","tree_nuts":"tree_nut","tree nut":"tree_nut","prawns":"shellfish","shrimp":"shellfish","soybeans":"soy"}
KNOWN={"peanut","dairy","egg","tree_nut","shellfish","soy","gluten"}
def norm(x): 
 x=x.strip().lower().replace("-","_")
 return ALIAS.get(x,x)
class Profile(BaseModel):
 diet:Diet="veg"
 allergens:list[str]=Field(default_factory=list,max_length=20)
 city:str
 budget:int=Field(500,ge=1,le=100000)
 address:str=Field("",max_length=300)
 lat:float|None=Field(None,ge=-90,le=90)
 lng:float|None=Field(None,ge=-180,le=180)
class Rule(Exception):
 def __init__(self,code,message): self.code=code; self.message=message
def fail(c,m): raise Rule(c,m)
def jd(x):return json.dumps(x,sort_keys=True,separators=(",",":"))
def digest(x):return hashlib.sha256(x.encode()).hexdigest()
@contextmanager
def db():
 c=sqlite3.connect(DB,timeout=15);c.row_factory=sqlite3.Row;c.execute("PRAGMA foreign_keys=ON")
 try:
  c.execute("BEGIN IMMEDIATE");yield c;c.commit()
 except: c.rollback();raise
 finally:c.close()
def init():
 with db() as c:
  c.executescript("""
  CREATE TABLE IF NOT EXISTS users(id TEXT PRIMARY KEY,email TEXT UNIQUE,password TEXT,profile TEXT NOT NULL);
  CREATE TABLE IF NOT EXISTS tokens(hash TEXT PRIMARY KEY,user_id TEXT REFERENCES users(id),expires REAL);
  CREATE TABLE IF NOT EXISTS restaurants(id TEXT PRIMARY KEY,data TEXT NOT NULL);
  CREATE TABLE IF NOT EXISTS dishes(id TEXT PRIMARY KEY,restaurant_id TEXT REFERENCES restaurants(id),data TEXT NOT NULL);
  CREATE INDEX IF NOT EXISTS dish_restaurant ON dishes(restaurant_id);
  CREATE TABLE IF NOT EXISTS carts(user_id TEXT PRIMARY KEY REFERENCES users(id),version INTEGER NOT NULL DEFAULT 0,items TEXT NOT NULL DEFAULT '{}',constraints TEXT NOT NULL DEFAULT '{}');
  CREATE TABLE IF NOT EXISTS confirmations(id TEXT PRIMARY KEY,user_id TEXT REFERENCES users(id),snapshot TEXT,expires REAL,used INTEGER DEFAULT 0,high INTEGER DEFAULT 0);
  CREATE TABLE IF NOT EXISTS orders(id TEXT PRIMARY KEY,user_id TEXT REFERENCES users(id),data TEXT NOT NULL,placed REAL,status TEXT);
  CREATE INDEX IF NOT EXISTS order_owner ON orders(user_id);
  CREATE TABLE IF NOT EXISTS chat(user_id TEXT PRIMARY KEY REFERENCES users(id),messages TEXT NOT NULL DEFAULT '[]',pending TEXT);
  """)
  for r in json.loads((ROOT/"data/restaurants.json").read_text()):
   c.execute("INSERT OR IGNORE INTO restaurants VALUES(?,?)",(r["id"],jd(r)))
  for d in json.loads((ROOT/"data/dishes.json").read_text()):
   c.execute("INSERT OR IGNORE INTO dishes VALUES(?,?,?)",(d["id"],d["restaurant_id"],jd(d)))
def profile_data(p:Profile):
 if p.city not in CITIES:fail("INVALID_CITY","Choose one of the six supported cities.")
 out=p.model_dump();out["allergens"]=sorted(set(map(norm,p.allergens)))
 if set(out["allergens"])-KNOWN:fail("UNKNOWN_ALLERGEN","Dataset supports: "+", ".join(sorted(KNOWN)))
 if (p.lat is None)!=(p.lng is None):fail("INVALID_LOCATION","Provide both latitude and longitude.")
 if p.lat is None:out["lat"],out["lng"]=CITIES[p.city]
 out["address"]=p.address or p.city+" city centre (demo)"
 return out
def password_hash(p,salt=None):
 salt=salt or secrets.token_hex(16)
 return salt+":"+hashlib.scrypt(p.encode(),salt=bytes.fromhex(salt),n=16384,r=8,p=1).hex()
def mint(c,u):
 t=secrets.token_urlsafe(32);c.execute("INSERT INTO tokens VALUES(?,?,?)",(digest(t),u,time.time()+86400*7));return t
def signup(p,email=None,password=None):
 data=profile_data(p);u=secrets.token_hex(16)
 if email:
  email=email.strip().lower()
  if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+",email) or not password or not 8<=len(password)<=128:fail("INVALID_CREDENTIALS","Use a valid email and password of 8–128 characters.")
 with db() as c:
  if email and c.execute("SELECT 1 FROM users WHERE email=?",(email,)).fetchone():fail("EMAIL_EXISTS","Account already exists.")
  c.execute("INSERT INTO users VALUES(?,?,?,?)",(u,email,password_hash(password) if email else None,jd(data)))
  c.execute("INSERT INTO carts(user_id) VALUES(?)",(u,));c.execute("INSERT INTO chat(user_id) VALUES(?)",(u,))
  return mint(c,u)
def login(email,password):
 with db() as c:
  r=c.execute("SELECT * FROM users WHERE email=?",(email.strip().lower(),)).fetchone()
  if not r or not r["password"] or not hmac.compare_digest(r["password"],password_hash(password,r["password"].split(":")[0])):fail("UNAUTHORIZED","Invalid credentials.")
  return mint(c,r["id"])
def auth(token):
 with db() as c:
  r=c.execute("SELECT user_id FROM tokens WHERE hash=? AND expires>?",(digest(token),time.time())).fetchone()
 if not r:fail("UNAUTHORIZED","Missing, expired or invalid bearer token.")
 return r[0]
def profile(c,u):return json.loads(c.execute("SELECT profile FROM users WHERE id=?",(u,)).fetchone()[0])
def cartrow(c,u):return c.execute("SELECT * FROM carts WHERE user_id=?",(u,)).fetchone()
def update_profile(u,p):
 with db() as c:
  c.execute("UPDATE users SET profile=? WHERE id=?",(jd(profile_data(p)),u))
  c.execute("UPDATE carts SET version=version+1,constraints='{}' WHERE user_id=?",(u,));return profile(c,u)
def get_p(u):
 with db() as c:return profile(c,u)
def get_constraints(c,u):return json.loads(cartrow(c,u)["constraints"])
def set_constraints(u,updates):
 with db() as c:
  old=get_constraints(c,u);new=old|updates
  if "allergens" in updates:new["allergens"]=sorted(set(old.get("allergens",[])+updates["allergens"]))
  if new!=old:c.execute("UPDATE carts SET constraints=?,version=version+1 WHERE user_id=?",(jd(new),u))
def dish(c,id):
 row=c.execute("SELECT data FROM dishes WHERE id=?",(id,)).fetchone()
 if not row:fail("DISH_NOT_FOUND","Unknown dish ID.")
 return json.loads(row[0])
def restaurant(c,id):
 row=c.execute("SELECT data FROM restaurants WHERE id=?",(id,)).fetchone()
 if not row:fail("RESTAURANT_NOT_FOUND","Unknown restaurant ID.")
 r=json.loads(row[0]);r.pop("description",None);return r
def eta(p,r,d):
 x,y=map(math.radians,(p["lat"],r["lat"]));delta=math.radians(r["lng"]-p["lng"])
 a=math.sin((y-x)/2)**2+math.cos(x)*math.cos(y)*math.sin(delta/2)**2
 return math.ceil(d["prep_minutes"]+6371*2*math.asin(math.sqrt(min(1,a)))*3)
def allowed(d,diet):
 return diet=="nonveg" or (diet=="eggetarian" and d["veg_type"] in ("veg","egg")) or (d["veg_type"]=="veg" and (diet!="jain" or d["jain_friendly"]))
def effective_budget(p,k):return min(p["budget"],k.get("budget",p["budget"]))
def check(p,r,d,k):
 if not r["is_open"]:fail("RESTAURANT_CLOSED","Restaurant is closed.")
 if p["city"]!=r["city"]:fail("CITY_MISMATCH","Restaurant is outside delivery city.")
 if not allowed(d,p["diet"]) or not allowed(d,k.get("diet","nonveg")):fail("DIET_CONFLICT","Dish violates dietary restriction.")
 a=set(map(norm,p["allergens"]+k.get("allergens",[])))
 if a and (not isinstance(d.get("allergens"),list) or a.intersection(map(norm,d["allergens"]))):fail("ALLERGEN_CONFLICT","Dish contains a restricted allergen.")
 if k.get("max_eta_minutes") is not None and eta(p,r,d)>k["max_eta_minutes"]:fail("ETA_EXCEEDED","Delivery exceeds requested time.")
def search(u,query=None,city=None,cuisine=None,diet=None,allergens=None,max_price=None,budget=None,min_rating=None,max_eta_minutes=None,min_spice_level=None,max_spice_level=None,spice_level=None,open_only=True,limit=30,restaurant_id=None):
 with db() as c:
  p=profile(c,u);k=get_constraints(c,u)
  if diet:
   rank={"jain":0,"veg":1,"eggetarian":2,"nonveg":3};k["diet"]=min((diet,k.get("diet","nonveg")),key=rank.get)
  if allergens:
   if set(map(norm,allergens))-KNOWN:fail("UNKNOWN_ALLERGEN","Requested allergen is not covered by this dataset.")
   k["allergens"]=k.get("allergens",[])+allergens
  if budget:k["budget"]=min(budget,k.get("budget",budget))
  if max_eta_minutes:k["max_eta_minutes"]=min(max_eta_minutes,k.get("max_eta_minutes",max_eta_minutes))
  rs={r["id"]:r for r in (json.loads(x[0]) for x in c.execute("SELECT data FROM restaurants")) if r["city"]==p["city"] and (not city or city==r["city"]) and (not restaurant_id or r["id"]==restaurant_id) and (not cuisine or cuisine.lower() in r["cuisine"].lower()) and (not min_rating or r["rating"]>=min_rating)}
  for r in rs.values():r.pop("description",None)
  matches=[]
  for row in c.execute("SELECT data FROM dishes"):
   d=json.loads(row[0]);r=rs.get(d["restaurant_id"])
   if not r:continue
   if query and query.lower() not in (d["name"]+" "+r["name"]+" "+r["cuisine"]).lower():continue
   try:check(p,r,d,k)
   except Rule:continue
   if d["price"]>min(max_price or 100000,effective_budget(p,k)):continue
   if min_spice_level and d["spice_level"]<min_spice_level:continue
   if max_spice_level and d["spice_level"]>max_spice_level:continue
   if spice_level and d["spice_level"]!=spice_level:continue
   matches.append(d|{"restaurant":r,"eta_minutes":eta(p,r,d)})
  matches.sort(key=lambda d:(-d["rating"],d["price"],d["id"]))
  return {"dishes":matches[:limit],"count":len(matches),"restaurants":list({d["restaurant_id"]:d["restaurant"] for d in matches[:limit]}.values())}
def snapshot(c,u,items=None,validate=False):
 p=profile(c,u);row=cartrow(c,u);k=json.loads(row["constraints"]);items=json.loads(row["items"]) if items is None else items
 lines=[];total=0;duration=0
 for id,q in items.items():
  d=dish(c,id);r=restaurant(c,d["restaurant_id"])
  if validate:check(p,r,d,k)
  total+=d["price"]*q;duration=max(duration,eta(p,r,d))
  lines.append(d|{"quantity":q,"subtotal":d["price"]*q,"restaurant":r,"eta_minutes":eta(p,r,d)})
 if validate and total>effective_budget(p,k):fail("BUDGET_EXCEEDED",f"₹{total} exceeds ₹{effective_budget(p,k)} budget.")
 return {"items":lines,"total":total,"budget":effective_budget(p,k),"eta_minutes":duration,"version":row["version"],"address":p["address"]}
def view(u):
 with db() as c:return snapshot(c,u)
def mutate(u,dish_id,quantity=1,operation="add",replace_dish_id=None):
 if not 0<=quantity<=50 or operation not in ("add","set","remove","swap"):fail("INVALID_INPUT","Invalid quantity or operation.")
 with db() as c:
  row=cartrow(c,u);items=json.loads(row["items"])
  if operation=="swap":
   if replace_dish_id not in items:fail("INVALID_INPUT","Original dish is not in your cart.")
   items.pop(replace_dish_id)
  q=0 if operation=="remove" else items.get(dish_id,0)+quantity if operation=="add" else quantity
  if q>50:fail("INVALID_INPUT","Maximum 50 portions.")
  if q:items[dish_id]=q
  else:items.pop(dish_id,None)
  if len({dish(c,id)["restaurant_id"] for id in items})>1:fail("MULTIPLE_RESTAURANTS","One restaurant per cart; remove existing items first.")
  # Removals remain possible even when changed profile makes other items invalid.
  if q:snapshot(c,u,items,True)
  c.execute("UPDATE carts SET items=?,version=version+1 WHERE user_id=?",(jd(items),u))
  return snapshot(c,u)
def confirmation_snapshot(c,u):
 cart=snapshot(c,u,validate=True)
 if not cart["items"]:fail("EMPTY_CART","Cart is empty.")
 return cart,digest(jd([cart,profile(c,u),get_constraints(c,u)]))
def preview(u,previous_confirmation_id=None,confirm_high_value=False):
 with db() as c:
  cart,hashed=confirmation_snapshot(c,u);high=cart["total"]>2000
  approved=False
  if high and confirm_high_value:
   r=c.execute("SELECT * FROM confirmations WHERE id=? AND user_id=?",(previous_confirmation_id,u)).fetchone()
   if not r or r["used"] or r["expires"]<time.time() or r["snapshot"]!=hashed:fail("CONFIRMATION_REQUIRED","Preview the current high-value cart before confirming it again.")
   approved=True;c.execute("UPDATE confirmations SET used=1 WHERE id=?",(previous_confirmation_id,))
  id=secrets.token_urlsafe(32);expiry=time.time()+300
  c.execute("INSERT INTO confirmations VALUES(?,?,?,?,0,?)",(id,u,hashed,expiry,int(approved)))
  return cart|{"confirmation_id":id,"expires_at":expiry,"requires_additional_confirmation":high and not approved}
def place(u,confirmation_id):
 with db() as c:
  r=c.execute("SELECT * FROM confirmations WHERE id=? AND user_id=?",(confirmation_id,u)).fetchone()
  if not r:fail("CONFIRMATION_REQUIRED","Valid preview required.")
  if r["used"]:fail("CONFIRMATION_USED","Confirmation already consumed.")
  if r["expires"]<time.time():fail("CONFIRMATION_EXPIRED","Preview expired.")
  cart,hashed=confirmation_snapshot(c,u)
  if r["snapshot"]!=hashed:fail("CART_CHANGED","Cart or profile changed. Preview again.")
  if cart["total"]>2000 and not r["high"]:fail("HIGH_VALUE_CONFIRMATION","Additional confirmation required.")
  id="TG-"+secrets.token_hex(6).upper();now=time.time()
  order=cart|{"order_id":id,"placed_at":now}
  c.execute("UPDATE confirmations SET used=1 WHERE id=?",(confirmation_id,))
  c.execute("INSERT INTO orders VALUES(?,?,?,?,?)",(id,u,jd(order),now,"PLACED"))
  c.execute("UPDATE carts SET items='{}',constraints='{}',version=version+1 WHERE user_id=?",(u,))
  return order|{"status":"PLACED"}
STAGES=[("PLACED",0),("ACCEPTED",10),("PREPARING",25),("OUT_FOR_DELIVERY",60),("DELIVERED",120)]
def reconcile(c,r):
 status=r["status"];elapsed=time.time()-r["placed"]
 history=[{"status":s,"timestamp":r["placed"]+t} for s,t in STAGES if elapsed>=t]
 if status!="CANCELLED":
  status=history[-1]["status"];c.execute("UPDATE orders SET status=? WHERE id=?",(status,r["id"]))
 else:history=json.loads(r["data"]).get("status_history",[])
 return json.loads(r["data"])|{"status":status,"status_history":history}
def track(u,id):
 with db() as c:
  r=c.execute("SELECT * FROM orders WHERE id=? AND user_id=?",(id,u)).fetchone()
  if not r:fail("ORDER_NOT_FOUND","Order not found.")
  return reconcile(c,r)
def orders(u):
 with db() as c:return [reconcile(c,r) for r in c.execute("SELECT * FROM orders WHERE user_id=? ORDER BY placed DESC",(u,)).fetchall()]
def cancel(u,id):
 with db() as c:
  r=c.execute("SELECT * FROM orders WHERE id=? AND user_id=?",(id,u)).fetchone()
  if not r:fail("ORDER_NOT_FOUND","Order not found.")
  o=reconcile(c,r)
  if o["status"] not in ("PLACED","ACCEPTED","PREPARING"):fail("CANCELLATION_NOT_ALLOWED","Order can no longer be cancelled.")
  o["status"]="CANCELLED";o["status_history"].append({"status":"CANCELLED","timestamp":time.time()})
  c.execute("UPDATE orders SET status='CANCELLED',data=? WHERE id=?",(jd(o),id));return o
