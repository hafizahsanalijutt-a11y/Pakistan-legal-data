#!/usr/bin/env python3
"""Fetch selected provincial laws (PDF) from official Pakistani government sites.
Saves PDFs and the pages they came from under out/prov/, plus log.txt."""
import html, os, re, subprocess, sys, time, urllib.parse

OUT = "out/prov"
CA = os.environ.get("CA", "ca.pem")
UA = "Mozilla/5.0 (X11; Linux x86_64) legal-research-downloader"
os.makedirs(OUT, exist_ok=True)
LOG = open(os.path.join(OUT, "log.txt"), "a")

def log(*a):
    s = " ".join(str(x) for x in a); print(s, flush=True); LOG.write(s + "\n"); LOG.flush()

def fetch(url, path, timeout=90):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    r = subprocess.run(["curl", "-sS", "-L", "-c", "cj.txt", "-b", "cj.txt", "--cacert", CA,
                        "-m", str(timeout), "-A", UA, "-o", path, "-w", "%{http_code} %{size_download} %{content_type}", url],
                       capture_output=True, text=True)
    time.sleep(1.5)
    log("GET", r.stdout.strip(), r.stderr.strip()[:120], url, "->", path)
    return r.stdout.startswith("200") and os.path.exists(path) and os.path.getsize(path) > 0

def text(path):
    return html.unescape(open(path, encoding="utf-8", errors="ignore").read())

def links(t):
    out = []
    for h, x in re.findall(r"""<a[^>]+href=["']([^"']+)["'][^>]*>(.*?)</a>""", t, re.S | re.I):
        out.append((h, " ".join(re.sub(r"<[^>]+>", "", x).split())))
    return out

def pdfs_in(t, base):
    found = []
    for m in re.findall(r"""(?:href|src|data)=["']([^"']+?\.pdf[^"']*)["']""", t, re.I) + \
             re.findall(r"""embd=([^"'&]+\.pdf)""", t, re.I):
        u = urllib.parse.urljoin(base, m.strip())
        if u not in found: found.append(u)
    return found

def slug(s):
    return re.sub(r"[^A-Za-z0-9 -]", "", s)[:90].strip()

# --- Sindh (SJA updated laws, Sindh Judicial Academy, Govt of Sindh)
def sindh():
    d = f"{OUT}/Sindh"
    for u in ["https://sindhlaws.gov.pk/SindhIndex.aspx", "https://www.pas.gov.pk/"]:
        fetch(u, f"{d}/pages/{slug(u)}.html", 120)
    if fetch("https://sja.gos.pk/updated-laws/", f"{d}/pages/sja.html"):
        for h, x in links(text(f"{d}/pages/sja.html")):
            if h.lower().endswith(".pdf") and re.search(r"domestic|consumer|rent|child marriage|marriage", x + h, re.I):
                fetch(urllib.parse.urljoin("https://sja.gos.pk/", h), f"{d}/sja - {slug(x)}.pdf", 180)

# --- KP (kpcode.kp.gov.pk)
def kp():
    d = f"{OUT}/KP"; rows = []
    for off in range(0, 700, 15):
        p = f"{d}/pages/list-{off}.html"
        if not fetch(f"https://kpcode.kp.gov.pk/homepage/list_all_law/0/15/{off}", p): continue
        got = [(h, x) for h, x in links(text(p)) if "/lawDetails/" in h]
        if not got: break
        rows += got
    with open(f"{d}/kp-list.txt", "w") as f:
        for h, x in rows: f.write(f"{h}\t{x}\n")
    seen = set()
    for h, x in rows:
        if h in seen or not re.search(r"rent|domestic|consumer|violence against women|protection of women", x, re.I): continue
        seen.add(h)
        lid = h.rstrip("/").split("/")[-1]
        p = f"{d}/pages/law-{lid}.html"
        if fetch(h, p):
            for i, u in enumerate(pdfs_in(text(p), h)[:8]):
                fetch(u, f"{d}/{lid} {i} {slug(x)} -- {slug(u.split('/')[-1])}.pdf", 180)

# --- Balochistan (balochistancode.gob.pk + pabalochistan.gov.pk)
def balochistan():
    d = f"{OUT}/Balochistan"
    for u, name in [("https://pabalochistan.gov.pk/storage/3989/2018-10-23-14_37_37act072014.pdf", "PA DV Act VII 2014"),
                    ("https://pabalochistan.gov.pk/storage/4056/2021-04-01_08_32_09_c24d8.pdf", "PA Consumers Protection Act IX 2003"),
                    ("https://pabalochistan.gov.pk/storage/4039/2018-10-24-10_07_142007v.pdf", "PA Consumer Protection Amendment Act V 2007")]:
        fetch(u, f"{d}/{name}.pdf", 180)
    base = "https://balochistancode.gob.pk/"
    for docid, docc, name in [(862, 816, "BC DV Act 2014"), (1414, 1351, "BC Consumers Protection Act 2003"),
                              (1160, 1109, "BC Urban Rent Restriction Ordinance 1959 a"), (1479, 1416, "BC Urban Rent Restriction Ordinance 1959 b"),
                              (709, 665, "BC Urban Rent Restriction Amendment Ordinance 1978"), (444, 411, "BC Consumer Protection Amendment Act 2007")]:
        u = f"{base}Document.aspx?wise=opendoc&docid={docid}&docc={docc}"
        p = f"{d}/pages/{docid}.html"
        if fetch(u, p):
            for i, pu in enumerate(pdfs_in(text(p), u)[:4]):
                fetch(pu, f"{d}/{name} {i}.pdf", 180)

# --- Punjab (punjablaws.gov.pk, Punjab Assembly)
def punjab():
    d = f"{OUT}/Punjab"
    for u in ["https://punjablaws.gov.pk/", "https://www.pap.gov.pk/"]:
        fetch(u, f"{d}/pages/{slug(u)}.html", 120)

for fn in (balochistan, sindh, kp, punjab):
    try: fn()
    except Exception as e: log("ERROR", fn.__name__, e)
