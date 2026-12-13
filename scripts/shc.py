#!/usr/bin/env python3
"""Sindh High Court judgments from caselaw.shc.gov.pk.

1. Reads the judge list (public/rpt-afr) and each judge's judgment table.
2. Writes an index CSV of every judgment found (metadata only, deduplicated).
3. Downloads the PDFs whose order date falls in YEAR_FROM..YEAR_TO, newest first.
MODE=AFR keeps only judgments marked Approved For Reporting; MODE=all keeps everything.
"""
import csv, html, os, re, sys, time, urllib.request
from datetime import datetime

BASE = "https://caselaw.shc.gov.pk/caselaw/"
OUT = os.environ.get("OUT_DIR", "out/sindh-high-court")
DELAY = float(os.environ.get("DELAY", "1.5"))
MODE = os.environ.get("MODE", "AFR")
Y1 = int(os.environ.get("YEAR_FROM") or 2025)
Y2 = int(os.environ.get("YEAR_TO") or datetime.utcnow().year)
MAX_MIN = float(os.environ.get("MAX_MINUTES", "320"))
BEFORE = os.environ.get("DATE_BEFORE") or "9999-99-99"  # resume: only order dates before this
UA = "Mozilla/5.0 (X11; Linux x86_64) legal-research-downloader"
START = time.time()

def get(url, binary=False, tries=4):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=120) as r:
                data = r.read()
            time.sleep(DELAY)
            return data if binary else data.decode("latin-1")
        except Exception as e:
            print(f"  retry {i+1} {url}: {e}", flush=True)
            time.sleep(5 * (i + 1))
    return None

def clean(t):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", t))).strip()

def safe(name):
    name = re.sub(r"[^\w\s().,&-]", "_", name).strip()
    return re.sub(r"\s+", " ", name)[:120]

def main():
    os.makedirs(OUT, exist_ok=True)
    lst = get(BASE + "public/rpt-afr") or ""
    judges = []
    for m in re.finditer(r"<tr>(.*?)</tr>", lst, re.S):
        tds = re.findall(r"<td[^>]*>(.*?)</td>", m.group(1), re.S)
        links = re.findall(r'href="(public/reported-judgements-detail-all/(\d+)/[^"]*)"', m.group(1))
        if len(tds) >= 2 and links:
            judges.append((links[0][1], clean(tds[1])))
    print(f"{len(judges)} judges", flush=True)
    seen = {}
    for jid, jname in judges:
        url = BASE + (f"public/reported-judgements-detail-all/{jid}/AFR/AFR" if MODE == "AFR"
                      else f"public/reported-judgements-detail-all/{jid}/-1")
        page = get(url) or ""
        body = page[page.find("<tbody>"):]
        n = 0
        for r in re.findall(r"<tr>(.*?)</tr>", body, re.S):
            r = re.sub(r"<!--.*?-->", "", r, flags=re.S)
            tds = [clean(t) for t in re.findall(r"<td[^>]*>(.*?)</td>", r, re.S)]
            dl = re.search(r'download-file\.php\?doc=([^&"]+)&(?:amp;)?citation=([^"]*)', r)
            if len(tds) < 10 or not dl:
                continue
            doc = dl.group(1)
            try:
                d = datetime.strptime(tds[6].title(), "%d-%b-%y")
            except ValueError:
                d = None
            if doc not in seen:
                seen[doc] = {"doc_id": doc, "citation": tds[1], "case_no": tds[2], "case_type": tds[3],
                             "case_year": tds[4], "parties": tds[5],
                             "order_date": d.strftime("%Y-%m-%d") if d else tds[6],
                             "afr": tds[7], "head_notes": tds[8], "bench": tds[9],
                             "apex_court": tds[10] if len(tds) > 10 else "",
                             "apex_status": tds[11] if len(tds) > 11 else "",
                             "file": "", "status": "listed",
                             "pdf_url": BASE + "download-file.php?doc=" + doc + "&citation=" + dl.group(2)}
                n += 1
        print(f"judge {jid} {jname}: {n} new", flush=True)
    rows = sorted(seen.values(), key=lambda x: x["order_date"], reverse=True)
    print(f"{len(rows)} judgments listed ({MODE})", flush=True)
    stopped = False
    for row in rows:
        y = row["order_date"][:4]
        if not y.isdigit() or not (Y1 <= int(y) <= Y2) or row["order_date"] >= BEFORE:
            continue
        if (time.time() - START) / 60 > MAX_MIN:
            stopped = True
            break
        cit = row["citation"] if row["citation"] not in ("", "Nil") else row["case_no"]
        fname = os.path.join(y, safe(f"{row['order_date']} {cit} {row['parties'][:60]}") + ".pdf")
        dest = os.path.join(OUT, fname)
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        data = get(row["pdf_url"], binary=True)
        if data and data[:4] == b"%PDF":
            with open(dest, "wb") as f:
                f.write(data)
            row["file"], row["status"] = fname, "ok"
        else:
            row["status"] = "download_failed"
    with open(os.path.join(OUT, "index.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)
    ok = sum(1 for r in rows if r["status"] == "ok")
    print(f"DONE: {len(rows)} listed, {ok} PDFs saved for {Y1}-{Y2}" + (" (stopped at time limit)" if stopped else ""), flush=True)

if __name__ == "__main__":
    main()
