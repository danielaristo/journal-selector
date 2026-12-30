#!/usr/bin/env python3
"""Downloads the abstract of each benchmark article from OpenAlex by DOI.

The dataset does not redistribute abstracts (they remain the property of their publishers);
this script rebuilds them from OpenAlex so the searches can be repeated.

Usage:  python3 fetch_abstracts.py you@example.org
        (the e-mail is sent as OpenAlex's `mailto` parameter, which gives access to its polite pool)
Writes: abstracts.csv  (id, doi, title, abstract)
"""
import csv
import json
import sys
import time
import urllib.parse
import urllib.request

if len(sys.argv) != 2:
    print(__doc__)
    sys.exit(1)
MAILTO = sys.argv[1]


def reconstruct(inverted_index):
    positions = {}
    for word, idxs in (inverted_index or {}).items():
        for i in idxs:
            positions[i] = word
    return " ".join(positions[i] for i in sorted(positions))


with open("dataset_192.csv", encoding="utf-8", newline="") as f:
    rows = list(csv.DictReader(f))

out = []
for r in rows:
    abstract = ""
    if r["doi"]:
        url = ("https://api.openalex.org/works/doi:" + urllib.parse.quote(r["doi"], safe="/")
               + "?select=abstract_inverted_index&mailto=" + urllib.parse.quote(MAILTO))
        try:
            with urllib.request.urlopen(url, timeout=30) as resp:
                abstract = reconstruct(json.load(resp).get("abstract_inverted_index"))
        except Exception as exc:
            print(f"id {r['id']}: could not fetch ({exc})", file=sys.stderr)
        time.sleep(0.15)
    out.append({"id": r["id"], "doi": r["doi"], "title": r["title"], "abstract": abstract})

with open("abstracts.csv", "w", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["id", "doi", "title", "abstract"])
    w.writeheader()
    w.writerows(out)
print(f"{sum(1 for o in out if o['abstract'])} of {len(out)} abstracts retrieved -> abstracts.csv")
