#!/usr/bin/env python3
"""One-pass first-hand source scan for the firsthand-watch skill (v2).

Scans primary sources for fresh AI candidates:
  - Hugging Face newest models / spaces (API, keyword-scored)
  - GitHub repositories created in the last N hours (Search API + key orgs)
  - linux.do welfare board RSS (Cloudflare-guarded; falls back to stealth route)
  - NodeLoc Discourse JSON (latest topic list)

Transport: prefers curl_cffi (Chrome impersonation); falls back to stdlib urllib.
Candidates are leads, not hits — verify at primary source and apply triage.md.

Usage: python3 scan.py [--hours 2] [--seen <path>] [--no-score] [--skip hf,github,...]
"""
import argparse
import json
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone

# --- Transport layer: curl_cffi preferred, urllib fallback ---
try:
    from curl_cffi import requests as cffi_requests
    _TRANSPORT = "curl_cffi (chrome impersonation)"

    def _get(url, timeout=30):
        r = cffi_requests.get(url, impersonate="chrome", timeout=timeout)
        r.raise_for_status()
        return r.content
except Exception:
    _TRANSPORT = "urllib (stdlib)"
    UA = {"User-Agent": "firsthand-watch-scan/2.0"}

    def _get(url, timeout=30):
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read()

print(f"[transport] {_TRANSPORT}")

# --- Keyword scoring for HF candidates ---
# Score is a preliminary sort signal only; triage.md rules remain authoritative.
_POSITIVE = {
    "uncensored", "heretic", "abliterated", "unfiltered", "no-refusal",
    "roleplay", "rp", "image", "video", "flux", "", "deepseek",
    "glm", "llama", "mistral", "grok",
}
_NEGATIVE = {
    "quantized", "gguf", "mlx", "awq", "gptq", "mirror", "backup",
    "test", "checkpoint",
}


def _score(name: str) -> int:
    n = name.lower()
    score = 0
    tokens = set(n.replace("-", " ").replace("_", " ").split())
    for w in _POSITIVE:
        if w in n or w in tokens:
            score += 2
    for w in _NEGATIVE:
        if w in n or w in tokens:
            score -= 2
    return score


# --- Seen filter helpers ---
def _load_seen(path):
    seen_links = set()
    try:
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                parts = line.split(" | ")
                if len(parts) >= 2:
                    seen_links.add(parts[1].strip())
    except FileNotFoundError:
        pass
    return seen_links


# --- Sources ---

def hf(kind, limit=30, no_score=False, seen_links=None):
    url = f"https://huggingface.co/api/{kind}?sort=createdAt&direction=-1&limit={limit}"
    try:
        raw = _get(url)
    except Exception as e:
        print(f"\n== HF {kind} FAILED ({e}) ==")
        return []
    items = json.loads(raw)
    print(f"\n== HF newest {kind} ==")
    seen_count = 0
    rows = []
    for it in items:
        cid = it.get("id", "?")
        created = it.get("createdAt", "?")
        downloads = it.get("downloads", "-")
        likes = it.get("likes", "-")
        link = f"https://huggingface.co/{cid}"
        is_seen = bool(seen_links and link in seen_links)
        if is_seen:
            seen_count += 1
        rows.append((_score(cid), created, cid, downloads, likes, link, is_seen))
    if no_score:
        rows.sort(key=lambda r: r[1], reverse=True)
        for s, created, cid, downloads, likes, link, is_seen in rows:
            tag = " [seen]" if is_seen else ""
            print(f"- {created}  {cid}  downloads={downloads} likes={likes}{tag}")
    else:
        rows.sort(key=lambda r: r[0], reverse=True)
        for s, created, cid, downloads, likes, link, is_seen in rows:
            tag = " [seen]" if is_seen else ""
            print(f"- score={s:+d}  {created}  {cid}  downloads={downloads} likes={likes}{tag}")
    if seen_count:
        print(f"  [seen-filter] skipped {seen_count} already-seen {kind}(s)")
    return rows


def github_search(hours):
    since = (datetime.now(timezone.utc) - timedelta(hours=hours)).strftime("%Y-%m-%dT%H:%M:%SZ")
    q = urllib.parse.quote(f"created:>{since}")
    url = f"https://api.github.com/search/repositories?q={q}&per_page=30"
    try:
        raw = _get(url)
    except Exception as e:
        print(f"\n== GitHub search FAILED ({e}); retry later or check org release pages ==")
        return
    try:
        data = json.loads(raw)
    except Exception as e:
        print(f"\n== GitHub search JSON PARSE FAILED ({e}); retry later or check org release pages ==")
        return
    print(f"\n== GitHub repos created since {since} (best match) ==")
    for r in data.get("items", []):
        print(f"- {r['created_at']}  {r['full_name']}  stars={r['stargazers_count']}  {r.get('description') or ''}")


def github_orgs(orgs):
    print("\n== GitHub key-org latest repos ==")
    for org in orgs:
        url = f"https://api.github.com/orgs/{org}/repos?sort=created&direction=desc&per_page=3"
        try:
            raw = _get(url)
        except Exception as e:
            print(f"- {org}: FETCH FAILED ({e})")
            continue
        try:
            repos = json.loads(raw)
        except Exception as e:
            print(f"- {org}: JSON PARSE FAILED ({e})")
            continue
        if not repos:
            print(f"- {org}: (empty)")
            continue
        print(f"-- {org} --")
        for r in repos[:3]:
            print(f"  - {r.get('created_at', '?')}  {r.get('full_name')}  "
                  f"stars={r.get('stargazers_count', 0)}  {r.get('description') or ''}")


def nodeloc():
    url = "https://www.nodeloc.com/latest.json"
    print(f"\n== NodeLoc latest ({url}) ==")
    try:
        raw = _get(url)
    except Exception as e:
        print(f"NodeLoc FETCH FAILED ({e}). Fall back to manual site check or forum search.")
        return
    try:
        data = json.loads(raw)
    except Exception as e:
        print(f"NodeLoc JSON PARSE FAILED ({e}).")
        return
    topics = (((data.get("topic_list") or {}).get("topics")) or [])
    if not topics:
        print("No topics returned — site may have changed API.")
        return
    t = topics[0]
    slug = t.get("slug", "")
    tid = t.get("id", "")
    # Chosen link format: /t/<id> (stable numeric id supported by Discourse natively).
    link = f"https://www.nodeloc.com/t/{tid}"
    title = t.get("title", "")
    created = t.get("created_at", "")
    print(f"- {title}")
    print(f"  created: {created}")
    print(f"  link:    {link}")
    # Note: latest.json gives the latest N topic summaries. To read a specific post's
    # body, fetch https://www.nodeloc.com/t/<id>.json and inspect
    # post_stream.posts[0].cooked (HTML).


def welfare_rss():
    url = "https://linux.do/c/welfare/36.rss"
    print(f"\n== linux.do welfare RSS ({url}) ==")
    try:
        raw = _get(url)
    except Exception as e:
        print(f"FETCH FAILED ({e}). Use the stealth route in references/sources.md; "
              "do not treat this as 'no new posts'.")
        return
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
    ap.add_argument("--seen", default=None, help="Path to seen-file (event|link|time per line)")
    ap.add_argument("--no-score", action="store_true", help="Disable HF keyword scoring; restore time-order output")
    ap.add_argument("--skip", default="", help="Comma-separated sources to skip: hf,github,orgs,nodeloc,rss")
    args = ap.parse_args()

    skip = {s.strip() for s in args.skip.split(",") if s.strip()}
    seen_links = _load_seen(args.seen) if args.seen else set()

    if "hf" not in skip:
        for kind in ("models", "spaces"):
            try:
                hf(kind, seen_links=seen_links, no_score=args.no_score)
            except Exception as e:
                print(f"\n== HF {kind} FAILED ({e}) ==")
    else:
        print("[skip] hf")

    if "github" not in skip:
        try:
            github_search(args.hours)
        except Exception as e:
            print(f"\n== GitHub search FAILED ({e}) ==")
    else:
        print("[skip] github")

    if "orgs" not in skip:
        ORGS = [
            "openai", "anthropics", "google-deepmind", "xai-org", "meta-llama",
            "mistralai", "deepseek-ai", "QwenLM", "MoonshotAI",
        ]
        try:
            github_orgs(ORGS)
        except Exception as e:
            print(f"\n== GitHub orgs FAILED ({e}) ==")
    else:
        print("[skip] orgs")

    if "nodeloc" not in skip:
        try:
            nodeloc()
        except Exception as e:
            print(f"\n== NodeLoc FAILED ({e}) ==")
    else:
        print("[skip] nodeloc")

    if "rss" not in skip:
        try:
            welfare_rss()
        except Exception as e:
            print(f"\n== linux.do RSS FAILED ({e}) ==")
    else:
        print("[skip] rss")


if __name__ == "__main__":
    main()
