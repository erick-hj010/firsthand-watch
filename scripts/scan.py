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
import re
import os
import time
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone

def _gh_headers(url):
    # Optional GitHub auth: unauthenticated API quota is per-IP (60/hr) and
    # our egress IP is shared, which caused intermittent org-leg 403s.
    # With GITHUB_TOKEN/GH_TOKEN set, quota becomes per-account (5000/hr).
    # Header is only attached to api.github.com requests; data is unchanged.
    if "api.github.com" not in url:
        return None
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if not token:
        return None
    return {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"}


# --- Transport layer: curl_cffi preferred, urllib fallback ---
try:
    from curl_cffi import requests as cffi_requests
    _TRANSPORT = "curl_cffi (chrome impersonation)"

    def _get(url, timeout=30):
        r = cffi_requests.get(url, impersonate="chrome", timeout=timeout,
                              headers=_gh_headers(url))
        r.raise_for_status()
        return r.content
except Exception:
    _TRANSPORT = "urllib (stdlib)"
    UA = {"User-Agent": "firsthand-watch-scan/2.0"}

    def _get(url, timeout=30):
        headers = dict(UA)
        headers.update(_gh_headers(url) or {})
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read()

print(f"[transport] {_TRANSPORT}")

# --- Keyword scoring for HF candidates ---
# Score is a preliminary sort signal only; triage.md rules remain authoritative.
_POSITIVE = {
    "uncensored", "heretic", "abliterated", "unfiltered", "no-refusal",
    "roleplay", "rp", "image", "video", "flux", "qwen", "deepseek",
    "obliterated", "unaligned", "decensored",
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

def hf(kind, hours=2, show=30, fetch_limit=1000, no_score=False, seen_links=None):
    # v1.1.2 fix: the old limit=30 only covered ~10 minutes of HF uploads
    # (measured 134-189/hour in the replay bench), so anything older was
    # structurally invisible. Fetch a deep page (API allows limit=1000),
    # keep everything inside the lookback window, score all of it, and
    # print only the top `show` so output size stays bounded.
    url = f"https://huggingface.co/api/{kind}?sort=createdAt&direction=-1&limit={fetch_limit}"
    try:
        raw = _get(url)
    except Exception as e:
        print(f"\n== HF {kind} FAILED ({e}) ==")
        return []
    items = json.loads(raw)
    print(f"\n== HF newest {kind} ==")
    cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
    base = "https://huggingface.co/spaces/" if kind == "spaces" else "https://huggingface.co/"
    seen_count = 0
    rows = []
    for it in items:
        cid = it.get("id", "?")
        created = it.get("createdAt", "?")
        try:
            created_dt = datetime.fromisoformat(created.replace("Z", "+00:00"))
        except Exception:
            created_dt = None
        if created_dt is not None and created_dt < cutoff:
            continue
        downloads = it.get("downloads", "-")
        likes = it.get("likes", "-")
        link = f"{base}{cid}"
        is_seen = bool(seen_links and link in seen_links)
        if is_seen:
            seen_count += 1
        rows.append((_score(cid), created, cid, downloads, likes, link, is_seen))
    truncated = False
    if len(items) >= fetch_limit and rows and rows[-1][1] != "?":
        try:
            oldest = datetime.fromisoformat(items[-1].get("createdAt", "").replace("Z", "+00:00"))
            truncated = oldest >= cutoff
        except Exception:
            truncated = False
    if no_score:
        rows.sort(key=lambda r: r[1], reverse=True)
        for s, created, cid, downloads, likes, link, is_seen in rows[:show]:
            tag = " [seen]" if is_seen else ""
            print(f"- {created}  {cid}  downloads={downloads} likes={likes}{tag}")
    else:
        rows.sort(key=lambda r: r[0], reverse=True)
        for s, created, cid, downloads, likes, link, is_seen in rows[:show]:
            tag = " [seen]" if is_seen else ""
            print(f"- score={s:+d}  {created}  {cid}  downloads={downloads} likes={likes}{tag}")
    print(f"  [hf-window] {len(rows)} {kind} in last {hours}h, showing top {min(show, len(rows))}"
          + (" by time" if no_score else " by score"))
    if truncated:
        print(f"  [hf-window] WARNING: fetch cap {fetch_limit} reached inside the window; "
              f"older items in this window were not fetched")
    if seen_count:
        print(f"  [seen-filter] skipped {seen_count} already-seen {kind}(s)")
    return rows


def github_search(hours):
    since = (datetime.now(timezone.utc) - timedelta(hours=hours)).strftime("%Y-%m-%dT%H:%M:%SZ")
    q = urllib.parse.quote(f"created:>{since}")
    url = f"https://api.github.com/search/repositories?q={q}&per_page=30"
    raw = None
    last_err = None
    for _attempt in range(2):  # one retry: this endpoint drops connections intermittently
        try:
            raw = _get(url)
            break
        except Exception as e:
            last_err = e
    if raw is None:
        print(f"\n== GitHub search FAILED ({last_err}); retry later or check org release pages ==")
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
    # Production route (same as freebie-radar collect.py): the RSS feed works
    # from our egress; the Discourse latest.json endpoint returns 404 here
    # (verified 2026-12-06), so do not switch back to it.
    url = "https://www.nodeloc.com/latest.rss"
    print(f"\n== NodeLoc latest ({url}) ==")
    try:
        raw = _get(url)
    except Exception as e:
        print(f"NodeLoc FETCH FAILED ({e}). Fall back to manual site check or forum search.")
        return
    try:
        root = ET.fromstring(raw)
    except Exception as e:
        print(f"NodeLoc RSS PARSE FAILED ({e}).")
        return
    items = list(root.iter("item"))[:10]
    if not items:
        print("No items returned — feed shape may have changed.")
        return
    for item in items:
        title = item.findtext("title", "")
        link = item.findtext("link", "")
        date = item.findtext("pubDate", "")
        print(f"- {date}  {title}  {link}")
    # To read a specific post's body, fetch https://www.nodeloc.com/t/<id>.json
    # and inspect post_stream.posts[0].cooked (HTML).


def welfare_rss():
    url = "https://linux.do/c/welfare/36.rss"
    print(f"\n== linux.do welfare RSS ({url}) ==")
    # Production route: direct fetch is blocked from our egress. freebie-radar's
    # collect.py keeps a stealth-fetched cache of this feed; read it first.
    cache = os.path.expanduser("~/workspace/freebie-radar/linuxdo-welfare.rss")
    raw = None
    if os.path.exists(cache):
        age_min = (time.time() - os.path.getmtime(cache)) / 60
        data = open(cache, "rb").read()
        start = data.find(b"<rss")
        if start >= 0:
            raw = data[start:]
            print(f"[source] freebie-radar cache, {age_min:.0f} min old")
    if raw is None:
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
        items = [(i.findtext("title", ""), i.findtext("link", ""), i.findtext("pubDate", ""))
                 for i in root.iter("item")]
    except Exception:
        # Browser-serialized RSS (via stealth fetch) is not well-formed XML;
        # fall back to regex extraction of item blocks (same approach as
        # freebie-radar collect.py's parse_feed).
        import html as _html
        text = raw.decode("utf-8", errors="ignore") if isinstance(raw, bytes) else raw
        items = []
        for block in re.findall(r"<item>(.*?)</item>", text, re.S | re.I):
            def grab(tag):
                m = re.search(rf"<{tag}>(.*?)</{tag}>", block, re.S | re.I)
                if not m:
                    return ""
                v = re.sub(r"<!\[CDATA\[(.*?)\]\]>", r"\1", m.group(1), flags=re.S)
                return _html.unescape(v).strip()
            m = re.search(r"<link>(https?://[^\s<]+)", block, re.I)
            link = m.group(1).strip() if m else grab("link")
            if grab("title") and link:
                items.append((grab("title"), link, grab("pubDate")))
        if not items:
            print("XML PARSE FAILED and regex fallback found no items. Content may be "
                  "a Cloudflare challenge page; use the stealth fetch route in "
                  "references/sources.md.")
            return
        print("[parse] regex fallback (stealth-serialized feed is not well-formed XML)")
    for title, link, date in items:
        print(f"- {date}  {title}  {link}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--hours", type=int, default=2, help="Lookback window in hours (HF + GitHub)")
    ap.add_argument("--seen", default=None, help="Path to seen-file (event|link|time per line)")
    ap.add_argument("--no-score", action="store_true", help="Disable HF keyword scoring; restore time-order output")
    ap.add_argument("--skip", default="", help="Comma-separated sources to skip: hf,github,orgs,nodeloc,rss")
    args = ap.parse_args()

    skip = {s.strip() for s in args.skip.split(",") if s.strip()}
    seen_links = _load_seen(args.seen) if args.seen else set()

    if "hf" not in skip:
        for kind in ("models", "spaces"):
            try:
                hf(kind, hours=args.hours, seen_links=seen_links, no_score=args.no_score)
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
