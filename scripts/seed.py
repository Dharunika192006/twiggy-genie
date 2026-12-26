"""Extract original JSON files from the supplied ZIP, validating IDs/counts before writing."""
import sys,json,zipfile
from pathlib import Path
root=Path(__file__).resolve().parents[1];target=root/"data";target.mkdir(exist_ok=True)
with zipfile.ZipFile(sys.argv[1]) as z:
 for name,n,prefix in [("restaurants",120,"R"),("dishes",3000,"D"),("intents",40,None)]:
  path=next(x for x in z.namelist() if x.endswith("/"+name+".json"));raw=z.read(path);rows=json.loads(raw)
  assert len(rows)==n and len({r["id"] for r in rows})==n
  if prefix:assert {r["id"] for r in rows}=={f"{prefix}{i:0{3 if prefix=='R' else 4}d}" for i in range(1,n+1)}
  (target/(name+".json")).write_bytes(raw)
print("Verified and extracted 120 restaurants, 3,000 dishes, 40 intents. Database seeds automatically on first startup.")
