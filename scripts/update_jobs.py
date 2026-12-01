import json, re, os, hashlib, html
from pathlib import Path
from datetime import datetime, timezone
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
CFG = json.loads((ROOT / "config/sources.json").read_text(encoding="utf-8"))

# Strict relevance rules: broad words such as "learning", "research",
# "accountability" or "data" alone must never qualify a vacancy.
STRONG_TITLE = re.compile(
    r"\\b(meal|mel|m\\s*&\\s*e|monitoring\\s*(?:,|&|and)?\\s*evaluation|"
    r"evaluation\\s*(?:,|&|and)?\\s*learning|"
    r"monitoring.{0,35}evaluation|evaluation.{0,35}monitoring)\\b", re.I)
ROLE_TITLE = re.compile(
    r"\\b(meal|m\\s*&\\s*e|mel|monitoring and evaluation|"
    r"monitoring & evaluation|evaluation|accountability|learning|"
    r"programme quality|program quality|information management)\\b", re.I)
BODY_PHRASES = [
    re.compile(r"\\bmonitoring\\s*(?:,|&|and)?\\s*evaluation\\b", re.I),
    re.compile(r"\\bmonitoring,? evaluation,? accountability and learning\\b", re.I),
    re.compile(r"\\bMEAL\\b", re.I),
    re.compile(r"\\bM\\s*&\\s*E\\b", re.I),
    re.compile(r"\\bMEL\\b", re.I),
]
FUNCTION_TERMS = re.compile(
    r"\\b(indicator framework|logframe|logical framework|theory of change|"
    r"baseline|endline|midline|evaluation design|data quality assessment|"
    r"accountability mechanism|community feedback|complaints response|"
    r"monitoring plan|evaluation plan|programme monitoring)\\b", re.I)

def node_text(node, names):
    for name in names:
        el = node.find(name)
        if el is not None:
            if el.text: return el.text.strip()
            if el.attrib.get("href"): return el.attrib["href"]
    return ""

def clean(value):
    value = html.unescape(re.sub(r"<[^>]+>", " ", value or ""))
    return re.sub(r"\\s+", " ", value).strip()

def relevant(title, description):
    # A specific MEAL/M&E role title is sufficient.
    if STRONG_TITLE.search(title):
        return True
    # Generic job titles only qualify when the description explicitly
    # identifies MEAL/M&E work AND contains a concrete MEAL function.
    if ROLE_TITLE.search(title):
        return any(p.search(description) for p in BODY_PHRASES) and bool(FUNCTION_TERMS.search(description))
    # A description mention alone is not enough: require two distinct
    # explicit MEAL/M&E phrases plus a concrete function.
    phrase_hits = sum(bool(p.search(description)) for p in BODY_PHRASES)
    return phrase_hits >= 2 and bool(FUNCTION_TERMS.search(description))

def classify(title, description):
    hay = (title + " " + description).lower()
    if re.search(r"\\b(accountability|community feedback|complaints response)\\b", hay):
        return "Accountability"
    if re.search(r"\\b(learning officer|learning advisor|learning specialist|adaptive learning)\\b", hay):
        return "Learning"
    if re.search(r"\\b(research and evaluation|evaluation research|data quality|information management)\\b", hay):
        return "Research & Data"
    if re.search(r"\\b(programme quality|program quality)\\b", hay):
        return "Programme Quality"
    return "Monitoring & Evaluation"

def extract_field(description, label):
    match = re.search(r"(?:^|\\s)" + re.escape(label) + r"\\s*:\\s*([^|.]+)", description, re.I)
    return match.group(1).strip() if match else ""

def collect(feed):
    req = Request(feed["url"], headers={"User-Agent": "GlobalMEALJobs/1.1"})
    root = ET.fromstring(urlopen(req, timeout=25).read())
    items = root.findall(".//item") or root.findall(".//{*}entry")
    output = []
    for item in items:
        title = clean(node_text(item, ["title", "{*}title"]))
        link = node_text(item, ["link", "{*}link"])
        if not link:
            el = item.find("{*}link")
            if el is not None: link = el.attrib.get("href", "")
        desc = clean(node_text(item, ["description", "{*}summary", "{*}content"]))
        if not link or not relevant(title, desc): continue
        country = extract_field(desc, "Country") or extract_field(desc, "Countries")
        if "bangladesh" in (title + " " + desc).lower(): country = "Bangladesh"
        org = extract_field(desc, "Organization") or extract_field(desc, "Employer")
        closing = extract_field(desc, "Closing date")
        ident = hashlib.sha256(link.encode()).hexdigest()[:18]
        output.append({
            "id": ident, "title": title, "url": link, "organization": org,
            "country": country, "closing_date": closing, "summary": desc[:420],
            "category": classify(title, desc), "work_type": "", "source": feed["name"]
        })
    return output

def main():
    jobs, status = [], []
    for feed in CFG.get("feeds", []):
        try:
            found = collect(feed)
            jobs.extend(found)
            status.append({"name": feed["name"], "status": "ok", "matches": len(found)})
        except Exception as exc:
            status.append({"name": feed["name"], "status": "unavailable", "error": str(exc)[:160]})

    # ReliefWeb API is optional and requires an approved appname.
    appname = os.getenv("RELIEFWEB_APPNAME", "").strip()
    if appname:
        try:
            body = {"limit": 100, "profile": "list",
                    "query": {"value": '"MEAL" OR "monitoring and evaluation" OR "M&E"'}}
            req = Request(
                "https://api.reliefweb.int/v2/jobs?appname=" + appname,
                data=json.dumps(body).encode(),
                headers={"Content-Type": "application/json", "User-Agent": "GlobalMEALJobs/1.1"})
            data = json.loads(urlopen(req, timeout=30).read())
            for row in data.get("data", []):
                fields = row.get("fields", {})
                title = clean(fields.get("title", ""))
                description = clean(str(fields.get("body", "")))
                url = fields.get("url", "")
                if not url or not relevant(title, description): continue
                countries = fields.get("country") or []
                country = ", ".join(c.get("name", "") for c in countries)
                jobs.append({
                    "id": str(row.get("id")), "title": title, "url": url,
                    "organization": (fields.get("source") or {}).get("name", ""),
                    "country": country,
                    "closing_date": (fields.get("date") or {}).get("closing", ""),
                    "summary": description[:420],
                    "category": classify(title, description),
                    "work_type": "", "source": "ReliefWeb"
                })
            status.append({"name": "ReliefWeb API", "status": "ok"})
        except Exception as exc:
            status.append({"name": "ReliefWeb API", "status": "unavailable", "error": str(exc)[:160]})

    unique = {job["id"]: job for job in jobs if job.get("url")}
    final = list(unique.values())
    final.sort(key=lambda job: ("bangladesh" not in (job.get("country") or "").lower(),
                                job.get("title", "").lower()))
    payload = {"updated_at": datetime.now(timezone.utc).isoformat(),
               "sources": status, "jobs": final}
    (ROOT / "data/jobs.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Published", len(final), "strictly relevant MEAL jobs")

if __name__ == "__main__":
    main()
