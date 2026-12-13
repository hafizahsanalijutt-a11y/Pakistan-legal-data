#!/usr/bin/env python3
"""Islamabad High Court judgments from mis.ihc.gov.pk (the court's own site).

Uses the same public calls the site's "Judgements" page makes: the judge list,
then each judge's reported and important judgments. Downloads each judgment file.
"""
import csv, html, json, os, re, time, urllib.parse, urllib.request, http.cookiejar

BASE = "https://mis.ihc.gov.pk/"
OUT = os.environ.get("OUT_DIR", "out/islamabad-high-court")
DELAY = float(os.environ.get("DELAY", "1.5"))
MAX_MIN = float(os.environ.get("MAX_MINUTES", "320"))
UA = "Mozilla/5.0 (X11; Linux x86_64) legal-research-downloader"
START = time.time()
cj = http.cookiejar.CookieJar()
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))

def fetch(url, data=None, ctype=None, tries=4):
    for i in range(tries):
        try:
            h = {"User-Agent": UA, "Referer": BASE + "frmJgmnt.aspx?jgs=1"}
            if ctype: h["Content-Type"] = ctype
            req = urllib.request.Request(url, data=data, headers=h)
            with opener.open(req, timeout=120) as r:
                body, ct = r.read(), r.headers.get("Content-Type", "")
            time.sleep(DELAY)
            return body, ct
        except Exception as e:
            print(f"  retry {i+1} {url[:120]}: {e}", flush=True)
            time.sleep(5 * (i + 1))
    return None, ""

def call(method, params):
    body, _ = fetch(BASE + "ihc.asmx/" + method, json.dumps(params).encode(), "application/json; charset=utf-8")
    if not body:
        return None
    if len(body) < 400:
        print("  ", method, "->", body[:300], flush=True)
    try:
        d = json.loads(body)["d"]
        return json.loads(d) if isinstance(d, str) and d not in ('"empty"', "empty") else (d if not isinstance(d, str) else [])
    except Exception as e:
        print("  bad json", method, e, body[:200], flush=True)
        return None

def safe(name):
    name = re.sub(r"[^\w\s().,&-]", "_", name).strip()
    return re.sub(r"\s+", " ", name)[:120] or "judgment"

def main():
    os.makedirs(OUT + "/_debug", exist_ok=True)
    fetch(BASE + "index.aspx")
    judges = []
    j = call("Juges_GA", {"_params": {"PISRETIRED": 0, "CUR_REC": None}}) or []
    json.dump(j, open(f"{OUT}/_debug/judges.json", "w"), indent=1)
    judges += j
    latest = call("GetLatestJgmntsNew", {}) or []
    json.dump(latest[:20] if isinstance(latest, list) else latest, open(f"{OUT}/_debug/latest.json", "w"), indent=1)
    ids = {}
    for j in judges:
        jid = str(j.get("JUDGE_ID") or j.get("JUDGECODE") or "")
        if jid: ids[jid] = j.get("JUG_REALNAME", "")
    print(f"{len(ids)} judges", flush=True)
    recs = {}
    for x in (latest if isinstance(latest, list) else []):
        recs[str(x.get("O_ID") or x.get("ATTACHMENTS"))] = x
    for jid, name in ids.items():
        for land, afr in (("1", "1"), ("0", "0")):
            r = call("srchDecisionClms", {"PCASENO": "0", "PJUG": jid, "PADV": "0", "PYEAR": "0", "pPrty": "",
                                          "PDDATE": "01/01/1900", "PLANDMARK": land, "PAFR": afr}) or []
            for x in r:
                key = str(x.get("O_ID") or x.get("ATTACHMENTS"))
                if key not in recs:
                    recs[key] = x
        print(f"judge {jid} {name}: total {len(recs)}", flush=True)
    json.dump(list(recs.values())[:50], open(f"{OUT}/_debug/sample_records.json", "w"), indent=1, default=str)
    rows, ok, tried_page = [], 0, False
    def keydate(x):
        m = re.search(r"(\d{1,2})[/-](\d{1,2}|\w{3})[/-](\d{2,4})", str(x.get("DDATE", "")))
        return str(x.get("DDATE", ""))
    for x in sorted(recs.values(), key=lambda x: str(x.get("O_ID", "")), reverse=True):
        att = str(x.get("ATTACHMENTS") or "")
        cite = x.get("O_CITATION") or x.get("O_CITATION_IMP") or ""
        meta = [x.get("CASENO", ""), x.get("BENCHNAME", ""), x.get("AUTHOR_JUDGES", ""), x.get("PARTIES", ""), cite,
                x.get("DDATE", ""), x.get("ISLANDMARK", ""), x.get("O_AFR", "")]
        if (time.time() - START) / 60 > MAX_MIN or not att:
            rows.append(meta + ["", "skipped_time" if att else "no_file", att]); continue
        cands = [urllib.parse.urljoin(BASE, att.replace("\\", "/").replace("~/", ""))]
        data = None
        for u in cands:
            u = urllib.parse.quote(u, safe=":/%&-._~()=?+,")
            body, ct = fetch(u)
            if body and body[:4] == b"%PDF":
                data, used = body, u; break
        if data is None:
            q = urllib.parse.urlencode({"cseNo": f"{x.get('CASENO','')} | {cite}", "cseTle": x.get("PARTIES", ""),
                                        "jgs": x.get("BENCHNAME", ""), "jgmnt": att})
            body, ct = fetch(BASE + "frmRdJgmnt.aspx?" + q)
            if body and body[:4] == b"%PDF":
                data, used = body, BASE + "frmRdJgmnt.aspx?" + q
            elif body:
                if not tried_page:
                    open(f"{OUT}/_debug/frmRdJgmnt.html", "wb").write(body); tried_page = True
                for l in re.findall(rb'(?:src|href|data)\s*=\s*["\']([^"\']+\.pdf[^"\']*)["\']', body, re.I):
                    u = urllib.parse.urljoin(BASE, html.unescape(l.decode("utf-8", "replace")))
                    b2, _ = fetch(urllib.parse.quote(u, safe=":/%&-._~()=?+,"))
                    if b2 and b2[:4] == b"%PDF":
                        data, used = b2, u; break
        if data:
            yr = (re.findall(r"(19|20)\d\d", str(x.get("DDATE", ""))) and re.search(r"(?:19|20)\d\d", str(x.get("DDATE", ""))).group(0)) or "unknown-year"
            os.makedirs(f"{OUT}/{yr}", exist_ok=True)
            fn = f"{OUT}/{yr}/{safe(str(cite) + ' ' + str(x.get('CASENO','')) + ' ' + str(x.get('PARTIES',''))[:60])}.pdf"
            k = 2
            while os.path.exists(fn):
                fn = fn[:-4] + f" ({k}).pdf"; k += 1
            open(fn, "wb").write(data); ok += 1
            rows.append(meta + [os.path.relpath(fn, OUT), "ok", used])
        else:
            rows.append(meta + ["", "download_failed", att])
        if len(rows) % 100 == 0:
            print(f"{len(rows)} processed, {ok} saved", flush=True)
    with open(f"{OUT}/index.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["case_no", "bench", "author_judge", "parties", "citation", "decision_date", "landmark", "afr", "file", "status", "source"])
        w.writerows(rows)
    print(f"DONE: {len(rows)} listed, {ok} PDFs saved", flush=True)

if __name__ == "__main__":
    main()
