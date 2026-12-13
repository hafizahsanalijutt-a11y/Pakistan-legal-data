#!/usr/bin/env python3
"""Peshawar High Court reported judgments from peshawarhighcourt.gov.pk/PHCCMS.

Searches the public "Reported Judgment" form one year at a time (newest first),
keeps every result page, and downloads each judgment PDF the results link to.
"""
import csv, html, os, re, time, urllib.parse, urllib.request, http.cookiejar
from datetime import datetime

PAGE = "https://peshawarhighcourt.gov.pk/PHCCMS/reportedJudgments.php"
OUT = os.environ.get("OUT_DIR", "out/peshawar-high-court")
DELAY = float(os.environ.get("DELAY", "1.5"))
Y1 = int(os.environ.get("YEAR_FROM") or 2010)
Y2 = int(os.environ.get("YEAR_TO") or datetime.utcnow().year)
MAX_MIN = float(os.environ.get("MAX_MINUTES", "320"))
UA = "Mozilla/5.0 (X11; Linux x86_64) legal-research-downloader"
START = time.time()
cj = http.cookiejar.CookieJar()
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))

def fetch(url, data=None, tries=4):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, data=data, headers={"User-Agent": UA, "Referer": PAGE})
            with opener.open(req, timeout=120) as r:
                body = r.read()
            time.sleep(DELAY)
            return body
        except Exception as e:
            print(f"  retry {i+1} {url}: {e}", flush=True)
            time.sleep(5 * (i + 1))
    return None

def clean(t):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", t))).strip()

def safe(name):
    name = re.sub(r"[^\w\s().,&-]", "_", name).strip()
    return re.sub(r"\s+", " ", name)[:120] or "judgment"

def main():
    os.makedirs(OUT + "/_pages", exist_ok=True)
    fetch(PAGE)  # session cookie
    rows_out, seen = [], set()
    ok = 0
    for year in range(Y2, Y1 - 1, -1):
        if (time.time() - START) / 60 > MAX_MIN:
            print("time limit reached", flush=True); break
        form = urllib.parse.urlencode({"year": year, "judge": 0, "category": 0,
                                       "txtsearchbyremarks": "", "submit": "search"}).encode()
        page = (fetch(PAGE + "?action=search", form) or b"").decode("utf-8", "replace")
        open(f"{OUT}/_pages/{year}.html", "w", encoding="utf-8").write(page)
        n = 0
        for r in re.findall(r"<tr[^>]*>(.*?)</tr>", page, re.S | re.I):
            links = [a or b or c for a, b, c in re.findall(r'href\s*=\s*(?:"([^"]+)"|\'([^\']+)\'|([^\s>]+))', r, re.I)]
            links = [urllib.parse.quote(urllib.parse.urljoin(PAGE, html.unescape(l)), safe=":/%&-._~()=?+,'") for l in links]
            links = [l for l in links if re.search(r"\.pdf($|\?)|upload|judg|download|attach", l, re.I)
                     and "reportedJudgments.php" not in l]
            if not links:
                continue
            cells = [clean(c) for c in re.findall(r"<td[^>]*>(.*?)</td>", r, re.S | re.I)]
            for link in links[:1]:
                if link in seen:
                    continue
                seen.add(link)
                n += 1
                if (time.time() - START) / 60 > MAX_MIN:
                    rows_out.append([year, *cells[:8], "", "skipped_time", link]); continue
                name = safe(((cells[5] + " ") if len(cells) > 5 else "") + (cells[1] if len(cells) > 1 else " ".join(cells))[:100])
                os.makedirs(f"{OUT}/{year}", exist_ok=True)
                fn = f"{OUT}/{year}/{name}.pdf"
                k = 2
                while os.path.exists(fn):
                    fn = f"{OUT}/{year}/{name} ({k}).pdf"; k += 1
                data = fetch(link)
                if data and data[:4] == b"%PDF":
                    open(fn, "wb").write(data); ok += 1; st = "ok"
                else:
                    fn, st = "", "not_pdf" if data else "download_failed"
                rows_out.append([year, *(cells + [""] * 8)[:8], os.path.relpath(fn, OUT) if fn else "", st, link])
        print(f"{year}: {n} judgments listed, total saved {ok}", flush=True)
    with open(f"{OUT}/index.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["year", "s_no", "case", "head_notes", "other_citation", "phc_citation", "decision_date", "sc_status", "category", "file", "status", "pdf_url"])
        w.writerows(rows_out)
    print(f"DONE: {len(rows_out)} listed, {ok} PDFs saved", flush=True)

if __name__ == "__main__":
    main()
