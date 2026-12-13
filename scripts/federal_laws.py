#!/usr/bin/env python3
"""Download federal laws (PDF) from Pakistan Code (pakistancode.gov.pk).

Walks the alphabetical index A-Z, opens each law's page, finds its PDF link
and saves it under out/federal-laws/<LETTER>/. Writes out/federal-laws/index.csv.
Requests are paced so the site is not overloaded.
"""
import csv, html, os, re, sys, time, urllib.parse, urllib.request, string

BASE = "https://www.pakistancode.gov.pk/english/"
OUT = os.environ.get("OUT_DIR", "out/federal-laws")
DELAY = float(os.environ.get("DELAY", "1.5"))
LETTERS = os.environ.get("LETTERS", string.ascii_uppercase)
UA = "Mozilla/5.0 (X11; Linux x86_64) legal-research-downloader"

def get(url, binary=False, tries=4):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=60) as r:
                data = r.read()
            time.sleep(DELAY)
            return data if binary else data.decode("utf-8", "replace")
        except Exception as e:
            print(f"  retry {i+1} {url}: {e}", flush=True)
            time.sleep(5 * (i + 1))
    return None

LINK_RE = re.compile(r"""<a[^>]+href=["']([^"']+-sg-j+)["'][^>]*>(.*?)</a>""", re.S | re.I)
PDF_RE = re.compile(r"""href=["']((?:https?://(?:www\.)?pakistancode\.gov\.pk)?/?(?:\.\./)?pdffiles/[^"']+\.pdf)["']""", re.I)

def safe(name):
    name = re.sub(r"[^\w\s().,&'-]", "", name).strip()
    return re.sub(r"\s+", " ", name)[:150]

def main():
    os.makedirs(OUT, exist_ok=True)
    idx_path = os.path.join(OUT, "index.csv")
    seen = set()
    rows = []
    for L in LETTERS:
        laws = {}
        for action in ("inactive", "active"):
            page = 1
            while page < 60:
                url = f"{BASE}LGu0xAD?alp={L}&page={page}&action={action}"
                body = get(url)
                if not body:
                    break
                found = 0
                for href, title in LINK_RE.findall(body):
                    t = html.unescape(re.sub(r"<[^>]+>", "", title)).strip()
                    if not t:
                        continue
                    full = urllib.parse.urljoin(BASE, html.unescape(href))
                    if full not in laws:
                        laws[full] = t
                        found += 1
                if found == 0:
                    break
                page += 1
        print(f"{L}: {len(laws)} laws", flush=True)
        os.makedirs(os.path.join(OUT, L), exist_ok=True)
        for page_url, title in sorted(laws.items(), key=lambda x: x[1]):
            if page_url in seen:
                continue
            seen.add(page_url)
            body = get(page_url) or ""
            m = PDF_RE.search(body)
            pdf_url, fname, status = (urllib.parse.urljoin("https://pakistancode.gov.pk/", m.group(1)) if m else ""), "", "no_pdf_link"
            if pdf_url:
                fname = os.path.join(L, safe(title) + ".pdf")
                dest = os.path.join(OUT, fname)
                if os.path.exists(dest) and os.path.getsize(dest) > 0:
                    status = "ok"
                else:
                    data = get(pdf_url, binary=True)
                    if data and data[:4] == b"%PDF":
                        with open(dest, "wb") as f:
                            f.write(data)
                        status = "ok"
                    else:
                        status = "download_failed"
            yr = re.findall(r"(1[89]\d\d|20\d\d)", title)
            rows.append({"letter": L, "title": title, "year": yr[0] if yr else "",
                         "repealed": "yes" if re.search(r"repeal", title, re.I) else "",
                         "file": fname, "status": status,
                         "law_page": page_url, "pdf_url": pdf_url})
        with open(idx_path, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()) if rows else ["title"])
            w.writeheader(); w.writerows(rows)
    ok = sum(1 for r in rows if r["status"] == "ok")
    print(f"DONE: {len(rows)} laws listed, {ok} PDFs saved", flush=True)

if __name__ == "__main__":
    main()
