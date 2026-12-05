#!/usr/bin/env python3
"""One-pass first-hand source scan for the firsthand-watch skill.

Prints recent candidates from:
  - Hugging Face newest models / spaces (API, sorted by createdAt)
  - GitHub repositories created in the last N hours (Search API)
  - linux.do welfare board RSS (may hit Cloudflare; on failure it says so —
    fall back to the stealth fetch route in references/sources.md)

Candidates are leads, not hits: verify each at the primary source and apply
references/triage.md before reporting anything.

Usage: python3 scan.py [--hours 2]
Only stdlib is used so it runs anywhere.
"""
import argparse
import json
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone

UA = {"User-Agent": "firsthand-watch-scan/1.0"}


def get(url, timeout=30):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def hf(kind, limit=30):
    url = f"https://huggingface.co/api/{kind}?sort=createdAt&direction=-1&limit={limit}"
    items = json.loads(get(url))
    print(f"\n== HF newest {kind} ==")
    for it in items:
        print(f"- {it.get('createdAt', '?')}  {it.get('id')}  "
              f"downloads={it.get('downloads', '-')} likes={it.get('likes', '-')}")


def github(hours):
    since = (datetime.now(timezone.utc) - timedelta(hours=hours)).strftime("%Y-%m-%dT%H:%M:%SZ")
    q = urllib.parse.quote(f"created:>{since}")
    # GitHub Search API does NOT support sort=created, so we omit the sort
    # parameter entirely. Without sort, the API uses best-match ranking, which
    # combined with the tight created:> time window reliably surfaces new repos.
    url = f"https://api.github.com/search/repositories?q={q}&per_page=30"
    try:
        data = json.loads(get(url))
    except Exception as e:  # egress sometimes returns empty bodies; say so, don't fake "no hits"
        print(f"\n== GitHub search FAILED ({e}); retry later or check org release pages ==")
        return
    print(f"\n== GitHub repos created since {since} (best match) ==")
    for r in data.get("items", []):
        print(f"- {r['created_at']}  {r['full_name']}  stars={r['stargazers_count']}  {r.get('description') or ''}")


def welfare_rss():
    url = "https://linux.do/c/welfare/36.rss"
    print(f"\n== linux.do welfare RSS ({url}) ==")
    try:
        raw = get(url)
    except Exception as e:
        print(f"FETCH FAILED ({e}). Use the stealth route in references/sources.md; "
              "do not treat this as 'no new posts'.")
        return
    # Guard against Cloudflare HTML responses before handing bytes to the XML parser.
    if not raw.startswith(b"<") or (b"<rss" not in raw and b"<feed" not in raw):
        print("Response does not look like XML — likely a Cloudflare challenge page. "
              "Fall back to the stealth fetch route in references/sources.md.")
        return
    try:
        root = ET.fromstring(raw)
    except Exception as e:
        print(f"XML PARSE FAILED ({e}). Content may be a Cloudflare challenge page; "
              "use the stealth fetch route in references/sources.md.")
        return
    for item in root.iter("item"):
        title = item.findtext("title", "")
        link = item.findtext("link", "")
        date = item.findtext("pubDate", "")
        print(f"- {date}  {title}  {link}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--hours", type=int, default=2, help="GitHub lookback window in hours")
    args = ap.parse_args()
    for fn, arg in ((hf, "models"), (hf, "spaces")):
        try:
            fn(arg)
        except Exception as e:
            print(f"\n== HF {arg} FAILED ({e}) ==")
    github(args.hours)
    welfare_rss()


if __name__ == "__main__":
    main()
