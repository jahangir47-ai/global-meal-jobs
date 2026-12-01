import json,re,os,hashlib
from pathlib import Path
from datetime import datetime,timezone
from urllib.request import Request,urlopen
import xml.etree.ElementTree as ET
ROOT=Path(__file__).resolve().parents[1]
CFG=json.loads((ROOT/"config/sources.json").read_text(encoding="utf-8"))
KEYS=[x.lower() for x in CFG["keywords"]]
def val(node,tag):
 e=node.find(tag)
 return (e.text or "").strip() if e is not None else ""
def collect(feed):
 req=Request(feed["url"],headers={"User-Agent":"GlobalMEALJobs/1.0 contact: portal-maintainer"})
 root=ET.fromstring(urlopen(req,timeout=25).read())
 items=root.findall(".//item") or root.findall(".//{*}entry")
 out=[]
 for x in items:
  title=val(x,"title") or val(x,"{*}title")
  link=val(x,"link")
  if not link:
   z=x.find("{*}link")
   if z is not None: link=z.attrib.get("href","")
  desc=val(x,"description") or val(x,"{*}summary") or val(x,"{*}content")
  desc=re.sub(r"<[^>]+>"," ",desc);desc=re.sub(r"\\s+"," ",desc).strip()
  hay=(title+" "+desc).lower()
  if not link or not any(k in hay for k in KEYS): continue
  country="Bangladesh" if "bangladesh" in hay else ""
  org=""
  m=re.search(r"(?:Organization|Employer)\\s*:\\s*([^|.]+)",desc,re.I)
  if m: org=m.group(1).strip()
  closing=""
  m=re.search(r"Closing date\\s*:\\s*([^|.]+)",desc,re.I)
  if m: closing=m.group(1).strip()
  category="Monitoring & Evaluation"
  if any(k in hay for k in ["accountability","feedback mechanism","complaint"]): category="Accountability"
  elif any(k in hay for k in ["learning","adaptive management"]): category="Learning"
  elif any(k in hay for k in ["research","data analyst","information management"]): category="Research & Data"
  elif any(k in hay for k in ["programme quality","program quality"]): category="Programme Quality"
  ident=hashlib.sha256(link.encode()).hexdigest()[:18]
  out.append({"id":ident,"title":title,"url":link,"organization":org,"country":country,"closing_date":closing,"summary":desc[:420],"category":category,"work_type":"","source":feed["name"]})
 return out
def main():
 jobs=[];status=[]
 for f in CFG["feeds"]:
  try:
   got=collect(f);jobs.extend(got);status.append({"name":f["name"],"status":"ok","matches":len(got)})
  except Exception as e: status.append({"name":f["name"],"status":"unavailable","error":str(e)[:160]})
 # ReliefWeb API integration is optional; the appname must be approved by ReliefWeb.
 app=os.getenv("RELIEFWEB_APPNAME","").strip()
 if app:
  try:
   body={"limit":100,"profile":"list","query":{"value":"MEAL OR monitoring evaluation accountability learning"}}
   req=Request("https://api.reliefweb.int/v2/jobs?appname="+app,data=json.dumps(body).encode(),headers={"Content-Type":"application/json"})
   data=json.loads(urlopen(req,timeout=30).read())
   for row in data.get("data",[]):
    f=row.get("fields",{});title=f.get("title","");url=f.get("url","");hay=(title+" "+str(f.get("body",""))).lower()
    if not any(k in hay for k in KEYS): continue
    country=", ".join(c.get("name","") for c in (f.get("country") or []))
    jobs.append({"id":str(row.get("id")),"title":title,"url":url,"organization":(f.get("source") or {}).get("name",""),"country":country,"closing_date":(f.get("date") or {}).get("closing",""),"summary":re.sub(r"<[^>]+>"," ",str(f.get("body","")))[:420],"category":"Monitoring & Evaluation","work_type":"","source":"ReliefWeb"})
   status.append({"name":"ReliefWeb API","status":"ok"})
  except Exception as e: status.append({"name":"ReliefWeb API","status":"unavailable","error":str(e)[:160]})
 unique={j["id"]:j for j in jobs if j.get("url")}
 final=list(unique.values());final.sort(key=lambda j:("bangladesh" not in (j.get("country") or "").lower(),j.get("title","").lower()))
 (ROOT/"data/jobs.json").write_text(json.dumps({"updated_at":datetime.now(timezone.utc).isoformat(),"sources":status,"jobs":final},ensure_ascii=False,indent=2),encoding="utf-8")
 print("Published",len(final),"relevant jobs")
if __name__=="__main__": main()