#!/usr/bin/env python3
"""
MCA company lookup PoC using data.gov.in (Open Government Data platform).

Two modes:
  1. API mode  : queries api.data.gov.in/resource/<RESOURCE_ID>
  2. CSV mode  : searches a CSV you downloaded from data.gov.in (use --csv)

Commands:
  probe                 Check the resource: title, total records, field names
  cin <CIN>             Look up one company by CIN (exact match)
  name <NAME>           Look up by company name (API: exact match; CSV: substring)
  dump [--limit N]      Save N records to output/records.csv and .json

Config (env vars or a .env file next to this script):
  DATA_GOV_IN_API_KEY   Your key from https://data.gov.in (My Account > API key).
                        If unset, the public sample key is used (max 10 records/call).
  DATA_GOV_IN_RESOURCE  Resource ID of the Company Master Data dataset.

Standard library only. Python 3.8+.
"""

import argparse
import csv
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE_URL = "https://api.data.gov.in/resource/"

# Public sample key that data.gov.in shows on every resource page. Capped at 10 records.
SAMPLE_KEY = "579b464db66ec23bdd000001cdd3946e44ce4aad7209ff7b23ac571b"

# Unverified: taken from third-party docs. Confirm on the data.gov.in resource page
# (the "API" tab shows the resource ID) and set DATA_GOV_IN_RESOURCE if it differs.
DEFAULT_RESOURCE = "4dbe5667-7b6b-41d7-82af-211562424d9a"

# Field names vary between data.gov.in datasets, so we detect them from the
# resource's own field list using these hints (checked in order).
FIELD_HINTS = {
    "cin": ["corporate_identification_number", "cin", "corporate_identity_number"],
    "name": ["company_name", "name_of_company", "companyname"],
}


# ---------------------------------------------------------------- config

def load_dotenv(path: Path) -> None:
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def get_config():
    load_dotenv(HERE / ".env")
    key = os.environ.get("DATA_GOV_IN_API_KEY", "").strip()
    if not key:
        print("[warn] DATA_GOV_IN_API_KEY not set, using public sample key (10 records max).",
              file=sys.stderr)
        key = SAMPLE_KEY
    resource = os.environ.get("DATA_GOV_IN_RESOURCE", "").strip() or DEFAULT_RESOURCE
    return key, resource


# ---------------------------------------------------------------- API mode

def api_get(key, resource, limit=10, offset=0, filters=None, retries=3):
    params = {"api-key": key, "format": "json", "limit": limit, "offset": offset}
    for field, value in (filters or {}).items():
        params[f"filters[{field}]"] = value
    url = BASE_URL + resource + "?" + urllib.parse.urlencode(params)

    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "ogd-poc/1.0"})
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            if isinstance(data, dict) and data.get("status") == "error":
                sys.exit(f"[error] API returned: {data.get('message') or data}")
            return data
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", "replace")[:300]
            if e.code in (429, 500, 502, 503, 504) and attempt < retries:
                time.sleep(2 * attempt)
                continue
            sys.exit(f"[error] HTTP {e.code}: {body}")
        except (urllib.error.URLError, TimeoutError) as e:
            if attempt < retries:
                time.sleep(2 * attempt)
                continue
            sys.exit(f"[error] Network: {e}")


def _norm(s):
    return "".join(ch for ch in s.lower() if ch.isalnum())


def detect_field(fields, kind):
    # Compare ignoring case and punctuation: "CompanyName" == "company_name".
    ids = [f.get("id", "") for f in fields]
    hints = [_norm(h) for h in FIELD_HINTS[kind]]
    for hint in hints:
        for fid in ids:
            if _norm(fid) == hint:
                return fid
    for fid in ids:  # loose fallback
        if any(h in _norm(fid) for h in hints):
            return fid
    return None


def api_fields(key, resource):
    data = api_get(key, resource, limit=1)
    return data, data.get("field", [])


# ---------------------------------------------------------------- CSV mode

def csv_rows(path):
    with open(path, newline="", encoding="utf-8-sig", errors="replace") as f:
        yield from csv.DictReader(f)


def csv_find_col(headers, kind):
    norm = {h: _norm(h) for h in headers}
    hints = [_norm(x) for x in FIELD_HINTS[kind]]
    for hint in hints:
        for h, n in norm.items():
            if n == hint:
                return h
    for h, n in norm.items():
        if any(hint in n for hint in hints):
            return h
    return None


def csv_search(path, kind, query, limit):
    rows = csv_rows(path)
    first = next(rows, None)
    if first is None:
        sys.exit("[error] CSV is empty")
    col = csv_find_col(list(first.keys()), kind)
    if not col:
        sys.exit(f"[error] No {kind} column found. Headers: {list(first.keys())}")
    q = query.strip().upper()
    hits = []
    for row in [first, *rows]:
        val = (row.get(col) or "").strip().upper()
        if (kind == "cin" and val == q) or (kind == "name" and q in val):
            hits.append(row)
            if len(hits) >= limit:
                break
    return hits


# ---------------------------------------------------------------- output

def show(records):
    if not records:
        print("No records found.")
        return
    for i, rec in enumerate(records, 1):
        print(f"\n--- record {i} ---")
        width = max(len(k) for k in rec)
        for k, v in rec.items():
            print(f"  {k.ljust(width)} : {v}")
    print(f"\n{len(records)} record(s).")


def save(records, stem="records"):
    out = HERE / "output"
    out.mkdir(exist_ok=True)
    (out / f"{stem}.json").write_text(json.dumps(records, indent=2, ensure_ascii=False))
    if records:
        cols = list(dict.fromkeys(k for r in records for k in r))
        with open(out / f"{stem}.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=cols)
            w.writeheader()
            w.writerows(records)
    print(f"Saved {len(records)} record(s) to {out}/{stem}.csv and .json")


# ---------------------------------------------------------------- commands

def cmd_probe(args):
    key, resource = get_config()
    data, fields = api_fields(key, resource)
    print(f"Resource : {resource}")
    print(f"Title    : {data.get('title')}")
    print(f"Updated  : {data.get('updated_date') or data.get('updated')}")
    print(f"Total    : {data.get('total')} records")
    print("Fields   :")
    for f in fields:
        print(f"  - {f.get('id'):40s} {f.get('name', '')} ({f.get('type', '')})")
    print(f"\nDetected CIN field  : {detect_field(fields, 'cin')}")
    print(f"Detected name field : {detect_field(fields, 'name')}")
    show(data.get("records", [])[:1])


def cmd_lookup(args, kind):
    if args.csv:
        show(csv_search(args.csv, kind, args.value, args.limit))
        return
    key, resource = get_config()
    _, fields = api_fields(key, resource)
    field = detect_field(fields, kind)
    if not field:
        sys.exit(f"[error] Could not detect the {kind} field. Run 'probe' to see field names.")
    value = args.value.strip().upper()
    t0 = time.time()
    data = api_get(key, resource, limit=args.limit, filters={field: value})
    print(f"[info] filters[{field}]={value}  ({time.time() - t0:.2f}s, total={data.get('total')})")
    records = data.get("records", [])
    show(records)
    if args.save:
        save(records, stem=f"{kind}_{value[:30].replace(' ', '_')}")


def cmd_dump(args):
    key, resource = get_config()
    page = 10 if key == SAMPLE_KEY else min(args.limit, 1000)
    records, offset = [], 0
    while len(records) < args.limit:
        data = api_get(key, resource, limit=min(page, args.limit - len(records)), offset=offset)
        batch = data.get("records", [])
        if not batch:
            break
        records.extend(batch)
        offset += len(batch)
        print(f"[info] fetched {len(records)} / {args.limit}", file=sys.stderr)
        if key == SAMPLE_KEY:
            break  # sample key ignores offset paging beyond 10
    save(records)


def main():
    p = argparse.ArgumentParser(description="MCA company master data PoC via data.gov.in")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("probe", help="show resource metadata and fields")

    for kind in ("cin", "name"):
        sp = sub.add_parser(kind, help=f"look up by {kind}")
        sp.add_argument("value")
        sp.add_argument("--limit", type=int, default=10)
        sp.add_argument("--csv", help="search a local CSV instead of the API")
        sp.add_argument("--save", action="store_true", help="write results to output/")

    sp = sub.add_parser("dump", help="download N records")
    sp.add_argument("--limit", type=int, default=100)

    args = p.parse_args()
    if args.cmd == "probe":
        cmd_probe(args)
    elif args.cmd in ("cin", "name"):
        cmd_lookup(args, args.cmd)
    elif args.cmd == "dump":
        cmd_dump(args)


if __name__ == "__main__":
    main()
