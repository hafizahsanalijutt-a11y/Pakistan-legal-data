#!/usr/bin/env python3
"""Supreme Court of Pakistan judgment texts from the public Hugging Face dataset
Ibtehaj10/supreme-court-of-pak-judgments (MIT licence). Writes one .txt per judgment."""
import csv, json, os, re, urllib.request
import pyarrow.parquet as pq

DS = "Ibtehaj10/supreme-court-of-pak-judgments"
OUT = "out/supreme-court-hf"
os.makedirs(OUT + "/txt", exist_ok=True)
api = f"https://huggingface.co/api/datasets/{DS}/parquet/default/train"
urls = json.load(urllib.request.urlopen(api, timeout=60))
print("parquet files:", urls)
rows, n = [], 0
for i, u in enumerate(urls):
    fn = f"part{i}.parquet"
    urllib.request.urlretrieve(u, fn)
    t = pq.read_table(fn, columns=[c for c in ["text", "case_details", "citation_number"] if c in pq.read_schema(fn).names])
    for r in t.to_pylist():
        n += 1
        cite = str(r.get("citation_number") or "").strip()
        det = str(r.get("case_details") or "").strip()
        name = re.sub(r"[^\w\s().,&-]", "_", (cite or f"judgment-{n}"))[:100].strip() or f"judgment-{n}"
        path = f"{OUT}/txt/{n:05d} {name}.txt"
        with open(path, "w", encoding="utf-8") as f:
            f.write(f"Source: Hugging Face dataset {DS} (MIT licence)\nCitation: {cite}\nCase details: {det}\n\n{r.get('text') or ''}")
        rows.append([n, cite, det[:300], os.path.basename(path)])
with open(f"{OUT}/index.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f); w.writerow(["n", "citation", "case_details", "file"]); w.writerows(rows)
print("DONE", n, "judgments")
