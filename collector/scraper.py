#!/usr/bin/env python3
"""Discovery-first scraper for venue/date data on public BFilmy movie pages."""
from __future__ import annotations
import argparse, csv, json, re, sys, unicodedata
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import urlparse
from bs4 import BeautifulSoup
from dateutil.parser import parse as parse_date
from playwright.sync_api import sync_playwright

ALIASES = {
 "venue": {"venue","cinema","cinemaname","theatre","theater","venuename","location","exhibitor"},
 "date": {"date","showdate","businessdate","reportdate","day","screeningdate"},
 "shows": {"shows","showcount","totalshows","sessions","sessionscount"},
 "admits": {"sold","admits","admissions","tickets","ticketssold","soldtickets","totalsold"},
 "gross": {"gross","totalgross","collection","revenue","amount"},
 "occupancy": {"occ","occupancy","occupancypercent","occupancypercentage","percentage"}
}
def keynorm(x): return re.sub(r"[^a-z0-9]", "", str(x).lower())
def norm(x):
    x=unicodedata.normalize("NFKD",str(x or "")).encode("ascii","ignore").decode().lower()
    return re.sub(r"[^a-z0-9]","",x)
def get(obj, field):
    aliases=ALIASES[field]
    for k,v in obj.items():
        if keynorm(k) in aliases and not isinstance(v,(dict,list)): return v
    return None
def number(v):
    if v is None or isinstance(v,bool): return None
    if isinstance(v,(int,float)): return float(v)
    s=str(v).strip().replace(",","")
    m=re.search(r"-?\d+(?:\.\d+)?",s)
    if not m: return None
    n=float(m.group())
    if re.search(r"\b(k|thousand)\b",s,re.I): n*=1000
    if re.search(r"\b(m|million)\b",s,re.I): n*=1000000
    return n
def day_value(v):
    if v is None: return None
    if isinstance(v,(int,float)) and v>10000000:
        try: return datetime.fromtimestamp(v/1000 if v>10000000000 else v).date().isoformat()
        except Exception: return None
    try: return parse_date(str(v),fuzzy=True,dayfirst=True).date().isoformat()
    except Exception: return None
def walk(x):
    if isinstance(x,dict):
        yield x
        for v in x.values(): yield from walk(v)
    elif isinstance(x,list):
        for v in x: yield from walk(v)
def match_venue(raw, venues):
    r=norm(raw)
    exact=[v for v in venues if norm(v)==r]
    if len(exact)==1: return exact[0],"EXACT"
    partial=[v for v in venues if norm(v) in r or r in norm(v)]
    if len(partial)==1 and min(len(norm(partial[0])),len(r))>=8: return partial[0],"CONTAINS"
    return None,("AMBIGUOUS" if partial else "UNMATCHED")
def collect_json(payloads,venues):
    rows=[]
    for pi,p in enumerate(payloads):
        for obj in walk(p["data"]):
            vr=get(obj,"venue"); d=day_value(get(obj,"date"))
            if vr is None or not d: continue
            venue,how=match_venue(vr,venues)
            if not venue: continue
            vals={k:number(get(obj,k)) for k in ("shows","admits","gross","occupancy")}
            if all(v is None for v in vals.values()): continue
            rows.append(dict(venue=venue,date=d,**vals,match=how,source_payload=pi))
    return rows
def collect_tables(html,venues):
    out=[]; soup=BeautifulSoup(html,"html.parser")
    for table in soup.find_all("table"):
        trs=table.find_all("tr")
        if len(trs)<2: continue
        headers=[keynorm(c.get_text(" ",strip=True)) for c in trs[0].find_all(["th","td"])]
        for tr in trs[1:]:
            cells=[c.get_text(" ",strip=True) for c in tr.find_all(["td","th"])]
            if len(cells)!=len(headers): continue
            obj=dict(zip(headers,cells)); vr=get(obj,"venue"); d=day_value(get(obj,"date"))
            if not vr or not d: continue
            venue,how=match_venue(vr,venues)
            if venue:
                vals={k:number(get(obj,k)) for k in ("shows","admits","gross","occupancy")}
                if any(v is not None for v in vals.values()):
                    out.append(dict(venue=venue,date=d,**vals,match="HTML_"+how,source_payload="html"))
    return out
def dates(a,b):
    start=date.fromisoformat(a); end=date.fromisoformat(b)
    if end<start or (end-start).days>370: raise ValueError("Invalid range: end must follow start and range cannot exceed 371 days")
    while start<=end:
        yield start.isoformat(); start+=timedelta(days=1)
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--config",default="config/test_config.json")
    ap.add_argument("--movie"); ap.add_argument("--url"); ap.add_argument("--venues")
    ap.add_argument("--from-date"); ap.add_argument("--to-date"); ap.add_argument("--output-dir",default="output")
    a=ap.parse_args()
    cfg=json.loads(Path(a.config).read_text()) if Path(a.config).exists() else {}
    movie=a.movie or cfg.get("movie"); url=a.url or cfg.get("url")
    venues=[x.strip() for x in (a.venues.replace(chr(10),"|").replace("\\n","|").split("|") if a.venues else cfg.get("venues",[])) if x.strip()]
    start=a.from_date or cfg.get("from_date"); end=a.to_date or cfg.get("to_date")
    if not all([movie,url,venues,start,end]): ap.error("movie, url, venues, from-date and to-date are required")
    parsed=urlparse(url)
    if parsed.scheme!="https" or parsed.hostname not in ("bfilmy.pages.dev",): ap.error("URL must be an HTTPS bfilmy.pages.dev page")
    calendar=list(dates(start,end))
    if len(venues)>15: ap.error("Maximum 15 venues per run")
    out=Path(a.output_dir)/norm(movie)/datetime.utcnow().strftime("%Y%m%dT%H%M%SZ")
    out.mkdir(parents=True,exist_ok=True)
    payloads=[]; response_meta=[]; errors=[]; html=""; body_text=""
    with sync_playwright() as p:
        browser=p.chromium.launch(headless=True)
        page=browser.new_page(viewport={"width":1440,"height":1100})
        def on_response(resp):
            try:
                ct=resp.headers.get("content-type","")
                if "json" in ct.lower() or resp.url.endswith(".json"):
                    raw=resp.text()
                    if len(raw)<=20000000:
                        data=json.loads(raw)
                        payloads.append({"url":resp.url,"status":resp.status,"data":data})
                        response_meta.append({"url":resp.url,"status":resp.status,"content_type":ct})
            except Exception: pass
        page.on("response",on_response)
        try:
            page.goto(url,wait_until="domcontentloaded",timeout=90000)
            page.wait_for_timeout(10000)
            for _ in range(5):
                page.mouse.wheel(0,850); page.wait_for_timeout(700)
            page.wait_for_timeout(2000)
            html=page.content(); body_text=page.locator("body").inner_text(timeout=15000)
        except Exception as e:
            errors.append(f"{type(e).__name__}: {e}")
            try: html=page.content(); body_text=page.locator("body").inner_text(timeout=5000)
            except Exception: pass
        browser.close()
    records=collect_json(payloads,venues)+collect_tables(html,venues)
    # Retain one record per venue/date. Prefer JSON records over rendered-table duplicates.
    by={}
    for r in records:
        k=(r["venue"],r["date"])
        if k not in by or str(r["match"]).startswith("EXACT"): by[k]=r
    report=[]
    for venue in venues:
        for d in calendar:
            r=by.get((venue,d))
            if r:
                vals=[r.get(k) for k in ("shows","admits","gross","occupancy")]
                status="CONFIRMED_ZERO" if any(v==0 for v in vals if v is not None) else "DATA_FOUND"
                report.append(dict(movie=movie,venue=venue,date=d,gross=r.get("gross"),admits=r.get("admits"),shows=r.get("shows"),occupancy=r.get("occupancy"),status=status,match=r.get("match")))
            else:
                report.append(dict(movie=movie,venue=venue,date=d,gross="",admits="",shows="",occupancy="",status="NO_DATA",match=""))
    with (out/"venue_daily_report.csv").open("w",newline="",encoding="utf-8-sig") as f:
        w=csv.DictWriter(f,fieldnames=list(report[0])); w.writeheader(); w.writerows(report)
    (out/"captured_responses.json").write_text(json.dumps({"responses":response_meta,"payloads":payloads},ensure_ascii=False,indent=2),encoding="utf-8")
    (out/"page_text.txt").write_text(body_text,encoding="utf-8")
    summary=dict(movie=movie,url=url,venues=venues,from_date=start,to_date=end,json_responses=len(payloads),matched_records=len(by),report_rows=len(report),data_found=sum(x["status"]=="DATA_FOUND" for x in report),confirmed_zero=sum(x["status"]=="CONFIRMED_ZERO" for x in report),no_data=sum(x["status"]=="NO_DATA" for x in report),errors=errors,warning="NO_DATA means no matching record was identified; it does not prove zero shows.")
    (out/"run_summary.json").write_text(json.dumps(summary,indent=2),encoding="utf-8")
    lines=[f"{movie} - venue-wise daily report",f"Source: {url}",f"Date range: {start} to {end}",""]
    for v in venues:
        lines.append("## "+v)
        for r in report:
            if r["venue"]==v:
                if r["status"]=="NO_DATA": lines.append(f'{r["date"]} | NO DATA (not proof of zero shows)')
                else: lines.append(f'{r["date"]} | Gross: {r["gross"]} | Admits: {r["admits"]} | Shows: {r["shows"]} | Occupancy: {r["occupancy"]}% | {r["status"]}')
        lines.append("")
    (out/"venue_daily_report.txt").write_text("\n".join(lines),encoding="utf-8")
    print(json.dumps(summary,indent=2)); print("REPORT_DIR="+str(out))
    if not by: print("No rows matched. Review captured_responses.json and page_text.txt; no zero values have been fabricated.")
    return 0
if __name__=="__main__": sys.exit(main())
