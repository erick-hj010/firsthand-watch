#!/usr/bin/env python3
"""One-pass first-hand source scan for the firsthand-watch skill (v2).

Scans primary sources for fresh AI candidates:
  - Hugging Face newest models / spaces (API, keyword-scored)
  - GitHub repositories created in the last N hours (Search API + key orgs)
  - OpenRouter newest models (public catalog API, keyword-scored)
  - linux.do welfare board RSS (Cloudflare-guarded; falls back to stealth route)
  - NodeLoc Discourse JSON (latest topic list)
  - International legs (v1.3.0): LowEndBox feed, V2EX promotions node feed,
    NodeSeek RSS mirror, Telegram public-channel previews (ID).
  - v1.3.1: Japanese clue-only legs (Hatena Bookmark IT hotentry, Qiita
    popular items, Zenn feed) and LowEndTalk offers via a Singapore-egress
    collector cache (local egress is Cloudflare-blocked; see lowendtalk()).
  - v1.4.0: Korean source — Clien 알뜰구매 board (HTML parse, no
    official RSS exists), keyword-filtered.
  - v1.6.0: vendor official feeds (OpenAI/DeepMind/Google AI/Mistral/
    Qwen RSS), Hacker News (Algolia, phrase-filtered, clue), Product
    Hunt Atom feed (AI + 48h filtered), HF Daily Papers (clue-only).
  - v1.7.0: KR correction — shopping-deal legs removed by operator
    order (ppomppu, Ruliweb, Slickdeals, HotUKDeals: shopping boards
    are misaligned with the AI free-quota flow); GeekNews official
    Atom feed (clue) + OKKY home-page latest list added; KR keyword
    set gained AI product names in Korean spelling.
  - v1.8.0: breakthrough legs — Lowyat (MY) official RSS subdomain
    (forum itself is Cloudflare-challenged), Pantip (TH) room RSS
    (cheap supplement), Reddit r/developersIndia via the Arctic
    Shift third-party archive API (official RSS/API closed; data
    layer is replaceable, shelf life to 2027-03). Dead Telegram
    channel semutssh removed.

Transport: prefers curl_cffi (Chrome impersonation); falls back to stdlib urllib.
Candidates are leads, not hits — verify at primary source and apply triage.md.

Usage: python3 scan.py [--hours 2] [--seen <path>] [--no-score] [--skip hf,github,...]
"""
import argparse
import contextlib
import io
import json
import re
import os
import threading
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
        # v1.6.0: production cron runs scan.py without env token, so the
        # org leg kept eating shared-IP 403s despite v1.1.3. Fall back to
        # the local gh CLI login (token only ever sent to api.github.com);
        # no gh / not logged in -> unauthenticated as before.
        global _GH_TOKEN_CACHE
        try:
            token = _GH_TOKEN_CACHE
        except NameError:
            token = None
            try:
                import subprocess
                r = subprocess.run(["gh", "auth", "token"], capture_output=True,
                                   text=True, timeout=10)
                if r.returncode == 0 and r.stdout.strip():
                    token = r.stdout.strip()
            except Exception:
                token = None
            _GH_TOKEN_CACHE = token
    if not token:
        return None
    return {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"}


# --- Transport layer: curl_cffi preferred, urllib fallback ---
try:
    from curl_cffi import requests as cffi_requests
    _TRANSPORT = "curl_cffi (chrome impersonation)"

    def _get(url, timeout=30, headers=None):
        merged = dict(_gh_headers(url) or {})
        merged.update(headers or {})
        r = cffi_requests.get(url, impersonate="chrome", timeout=timeout,
                              headers=merged or None)
        r.raise_for_status()
        return r.content
except Exception:
    _TRANSPORT = "urllib (stdlib)"
    UA = {"User-Agent": "firsthand-watch-scan/2.0"}

    def _get(url, timeout=30, headers=None):
        hdrs = dict(UA)
        hdrs["Accept-Encoding"] = "gzip"
        hdrs.update(_gh_headers(url) or {})
        hdrs.update(headers or {})
        headers = hdrs
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=timeout) as r:
            body = r.read()
            # v1.6.0: some feeds (DeepMind blog RSS) serve gzip even
            # without negotiation; urllib does not decompress for us.
            if r.headers.get("Content-Encoding") == "gzip" or body[:2] == b"\x1f\x8b":
                import gzip as _gzip
                body = _gzip.decompress(body)
            return body

print(f"[transport] {_TRANSPORT}")


def _get_retry(url, timeout=30, headers=None):
    # One retry on transient failure (same policy github_search already had);
    # failure semantics unchanged — callers still see the exception after the
    # second attempt and print their FAILED line.
    last = None
    for _attempt in range(2):
        try:
            return _get(url, timeout=timeout, headers=headers)
        except Exception as e:
            last = e
    raise last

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
        raw = _get_retry(url)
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
    # v1.2.0: per_page 30 -> 100 (wider candidate surface over the ~44k repos
    # created per 2h window). No sort param on purpose: GitHub repo search
    # silently IGNORES sort=created (verified 2026-12-07: asc and desc return
    # identical result sets), so results stay best-match — do not re-add it.
    url = f"https://api.github.com/search/repositories?q={q}&per_page=100"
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
    print(f"\n== GitHub repos created since {since} (best match, top 100) ==")
    for r in data.get("items", []):
        print(f"- {r['created_at']}  {r['full_name']}  stars={r['stargazers_count']}  {r.get('description') or ''}")


def github_orgs(orgs):
    print("\n== GitHub key-org latest repos ==")
    for org in orgs:
        url = f"https://api.github.com/orgs/{org}/repos?sort=created&direction=desc&per_page=3"
        try:
            raw = _get_retry(url)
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


def openrouter(hours=2, show=30, no_score=False, seen_links=None):
    # v1.2.0 new leg: OpenRouter model catalog (no auth). Catches API-first /
    # stealth releases that never appear on HF; open-weight listings trail HF
    # (cross-checked 2026-12-07: Qwen4-35B-A3B HF 12-03 vs OR 12-04).
    url = "https://openrouter.ai/api/v1/models"
    try:
        raw = _get_retry(url)
    except Exception as e:
        print(f"\n== OpenRouter FAILED ({e}) ==")
        return []
    try:
        items = json.loads(raw).get("data", [])
    except Exception as e:
        print(f"\n== OpenRouter FAILED (JSON parse: {e}) ==")
        return []
    print(f"\n== OpenRouter newest models ==")
    cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
    seen_count = 0
    rows = []
    for it in items:
        cid = it.get("id", "?")
        ts = it.get("created")
        try:
            created_dt = datetime.fromtimestamp(ts, tz=timezone.utc) if ts else None
        except Exception:
            created_dt = None
        if created_dt is not None and created_dt < cutoff:
            continue
        created = created_dt.strftime("%Y-%m-%dT%H:%M:%SZ") if created_dt else "?"
        link = f"https://openrouter.ai/{cid}"
        is_seen = bool(seen_links and link in seen_links)
        if is_seen:
            seen_count += 1
        rows.append((_score(cid), created, cid, link, is_seen))
    if no_score:
        rows.sort(key=lambda r: r[1], reverse=True)
        for s, created, cid, link, is_seen in rows[:show]:
            tag = " [seen]" if is_seen else ""
            print(f"- {created}  {cid}{tag}")
    else:
        rows.sort(key=lambda r: r[0], reverse=True)
        for s, created, cid, link, is_seen in rows[:show]:
            tag = " [seen]" if is_seen else ""
            print(f"- score={s:+d}  {created}  {cid}{tag}")
    print(f"  [openrouter-window] {len(rows)} models in last {hours}h, "
          f"showing top {min(show, len(rows))}" + (" by time" if no_score else " by score"))
    if seen_count:
        print(f"  [seen-filter] skipped {seen_count} already-seen model(s)")
    return rows


def nodeloc():
    # Production route (same as freebie-radar collect.py): the RSS feed works
    # from our egress; the Discourse latest.json endpoint returns 404 here
    # (verified 2026-12-06), so do not switch back to it.
    url = "https://www.nodeloc.com/latest.rss"
    print(f"\n== NodeLoc latest ({url}) ==")
    try:
        raw = _get_retry(url)
    except Exception as e:
        print(f"NodeLoc FETCH FAILED ({e}). Fall back to manual site check or forum search.")
        return
    try:
        root = ET.fromstring(raw)
    except Exception as e:
        print(f"NodeLoc RSS PARSE FAILED ({e}).")
        return
    items = list(root.iter("item"))  # v1.2.0: print the whole feed (was [:10],
    # which hid every topic ranked 11+; feed measured at 29 items, 2026-12-07)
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


def _rss_items(url):
    # Shared RSS 2.0 fetch+parse for the simple international legs.
    # Returns [(title, link, pubDate)]; raises on fetch/parse failure.
    raw = _get_retry(url)
    root = ET.fromstring(raw)
    return [(i.findtext("title", ""), i.findtext("link", ""), i.findtext("pubDate", ""))
            for i in root.iter("item")]


def lowendbox():
    # v1.3.0 new leg: LowEndBox (LEB) editorial feed — VPS deal posts and
    # provider news. /feed 301-redirects to /feed/; transport follows.
    url = "https://lowendbox.com/feed"
    print(f"\n== LowEndBox feed ({url}) ==")
    try:
        items = _rss_items(url)
    except Exception as e:
        print(f"LowEndBox FETCH/PARSE FAILED ({e})")
        return
    if not items:
        print("No items returned — feed shape may have changed.")
        return
    for title, link, date in items:
        print(f"- {date}  {title}  {link}")


def nodeseek_rss():
    # v1.3.0 new leg: NodeSeek via its RSS mirror (rss.nodeseek.com);
    # the main site is Cloudflare-guarded from this egress, the mirror is not.
    url = "https://rss.nodeseek.com/"
    print(f"\n== NodeSeek RSS mirror ({url}) ==")
    try:
        items = _rss_items(url)
    except Exception as e:
        print(f"NodeSeek FETCH/PARSE FAILED ({e})")
        return
    if not items:
        print("No items returned — feed shape may have changed.")
        return
    for title, link, date in items:
        print(f"- {date}  {title}  {link}")


def v2ex():
    # v1.3.0 new leg: V2EX promotions node Atom feed (node feed preferred
    # over the whole-site feed — highest promo density; verified 2026-12-10,
    # 50 entries). Node label is printed on every line.
    url = "https://www.v2ex.com/feed/promotions.xml"
    print(f"\n== V2EX node feed [推广/promotions] ({url}) ==")
    try:
        raw = _get_retry(url)
        root = ET.fromstring(raw)
    except Exception as e:
        print(f"V2EX FETCH/PARSE FAILED ({e})")
        return
    ns = {"a": "http://www.w3.org/2005/Atom"}
    entries = root.findall("a:entry", ns)
    if not entries:
        print("No entries returned — feed shape may have changed.")
        return
    for e in entries:
        title = e.findtext("a:title", "", ns)
        date = e.findtext("a:published", "", ns) or e.findtext("a:updated", "", ns)
        link = ""
        for l in e.findall("a:link", ns):
            if l.get("rel") in (None, "alternate"):
                link = l.get("href", "")
                break
        print(f"- {date}  [推广] {title}  {link}")


_KR_KEYWORDS = ["무료", "구독", "프리미엄", "크레딧", "vpn", "vps", "api",
                "서버", "호스팅", "도메인", "클라우드", "성인",
                # v1.7.0: AI product names in Korean spelling — free-quota
                # news in KR spreads through dev communities (GeekNews/
                # OKKY/Clien), titled by product name, not by 무료.
                "챗gpt", "챗지피티", "지피티", "제미나이", "클로드",
                "퍼플렉시티", "코파일럿", "그록", "딥시크", "미드저니",
                "chatgpt", "gemini", "claude", "perplexity", "copilot",
                "grok", "deepseek", "midjourney", "cursor ai"]
# Weak product names: 노션 (Notion, but also a common noun) and 커서
# (Cursor, but also plain "cursor") pass only with a free/offer word.
_KR_WEAK = ["노션", "커서"]
_KR_OFFER = ["무료", "구독", "크레딧", "할인", "프로모션", "이벤트", "쿠폰"]
# Game-platform freebies (Epic/Steam/PSN/watch faces) dominate the KR
# boards by volume and are noise for this watch (operator rule
# 2026-12-11: games not wanted, adult games excepted). A title hitting a
# negative tag is dropped unless it also says 성인 (adult).
_KR_NEGATIVE = ["에픽", "epic", "스팀", "steam", "psn", "플레이스테이션",
                "닌텐도", "wearos", "스토브", "에셋스토어", "다이렉트게임즈"]


def _kr_filter(items):
    # 무료 also means free shipping (무료배송, "(21,402원/무료)", 미국내무료);
    # strip those shipping forms before matching so only real freebies pass.
    out = []
    for t, l, d in items:
        cleaned = (t.lower().replace("무료배송", "").replace("/무료)", ")")
                   .replace("내무료", ""))
        if "성인" not in cleaned and any(k in cleaned for k in _KR_NEGATIVE):
            continue
        if any(k in cleaned for k in _KR_KEYWORDS):
            out.append((t, l, d))
        elif (any(k in cleaned for k in _KR_WEAK)
              and any(k in cleaned for k in _KR_OFFER)):
            out.append((t, l, d))
    return out


def clien():
    # v1.4.0 new leg: Clien (클리앙) 알뜰구매/jirum board — Korea's top IT
    # community deals board, highest subscription/software/VPN density of
    # the KR sources (research 2026-12-11). No official RSS exists and
    # neither RSSHub nor RSS-Bridge has a route; the board page itself
    # answers plain 200, so parse the list HTML directly (31 rows/page,
    # verified 2026-12-11). Keyword-filtered, with free-
    # shipping forms of 무료 stripped before matching (see _kr_filter).
    url = "https://www.clien.net/service/board/jirum"
    print(f"\n== Clien 알뜰구매 (KR, keyword-filtered) ({url}) ==")
    import html as _html
    try:
        raw = _get_retry(url).decode("utf-8", errors="ignore")
    except Exception as e:
        print(f"Clien FETCH FAILED ({e})")
        return
    items = []
    for block in re.split(r'<div class="list_item', raw)[1:]:
        m = re.search(r'class="list_subject"[^>]*>\s*<a href="([^"]+)"[^>]*>(.*?)</a>',
                      block, re.S)
        if not m:
            continue
        t = re.search(r'class="timestamp"[^>]*>([^<]+)<', block)
        title = re.sub(r"\s+", " ",
                       re.sub(r"<[^>]+>", " ", _html.unescape(m.group(2)))).strip()
        link = "https://www.clien.net" + _html.unescape(m.group(1)).split("?")[0]
        items.append((title, link, t.group(1).strip() if t else "?"))
    if not items:
        print("No rows parsed — board page shape may have changed.")
        return
    matched = _kr_filter(items)
    for title, link, date in matched:
        print(f"- {date}  [알뜰구매] {title}  {link}")
    print(f"  [clien-jirum] {len(items)} rows on board page, "
          f"{len(matched)} passed keyword filter")


def geeknews():
    # v1.7.0 new leg: GeekNews (긱뉴스, news.hada.io) — Korea's HN-style
    # dev/tech news board; AI free-quota/product news in KR surfaces here
    # and on OKKY, not on shopping boards (operator correction
    # 2026-12-11). Official Atom feed, 20 entries spanning ~10h
    # (verified 2026-12-11). Clue/observation leg: titles keyword-
    # filtered with the KR set, hits verified at source as usual.
    url = "https://news.hada.io/rss/news"
    print(f"\n== GeekNews 긱뉴스 (KR, keyword-filtered, clue) ({url}) ==")
    try:
        root = ET.fromstring(_get_retry(url))
    except Exception as e:
        print(f"GeekNews FETCH/PARSE FAILED ({e})")
        return
    ns = {"a": "http://www.w3.org/2005/Atom"}
    items = []
    for e in root.findall("a:entry", ns):
        title = e.findtext("a:title", "", ns)
        date = e.findtext("a:published", "", ns) or e.findtext("a:updated", "", ns)
        link = ""
        for l in e.findall("a:link", ns):
            if l.get("rel") in (None, "alternate"):
                link = l.get("href", "")
                break
        items.append((title, link, date))
    if not items:
        print("No entries returned — feed shape may have changed.")
        return
    matched = _kr_filter(items)
    for title, link, date in matched:
        print(f"- {date}  [긱뉴스] {title}  {link}")
    print(f"  [geeknews] {len(items)} entries in feed, "
          f"{len(matched)} passed keyword filter")


def okky():
    # v1.7.0 new leg: OKKY (okky.kr) — Korea's largest developer
    # community. No RSS/API (probed /rss, /feed, /articles 404,
    # 2026-12-11); board pages are client-rendered (only an escaped RSC
    # payload in HTML — too brittle to parse), but the home page is
    # server-rendered with the latest articles across boards (25 unique
    # /articles/<id> links with titles, verified 2026-12-11), so parse
    # that like Clien. No timestamps in the SSR list — article id is
    # monotonic, printed for freshness judgement; seen-file dedupes.
    url = "https://okky.kr/"
    print(f"\n== OKKY (KR dev community, keyword-filtered) ({url}) ==")
    import html as _html
    try:
        raw = _get_retry(url).decode("utf-8", errors="ignore")
    except Exception as e:
        print(f"OKKY FETCH FAILED ({e})")
        return
    seen_ids, items = set(), []
    for m in re.finditer(r'href="(/articles/(\d+))"[^>]*>(.*?)</a>', raw, re.S):
        aid = m.group(2)
        if aid in seen_ids:
            continue
        title = re.sub(r"\s+", " ",
                       re.sub(r"<[^>]+>", " ", _html.unescape(m.group(3)))).strip()
        title = re.sub(r"\s*\(\s*\d+\s*\)\s*$", "", title)
        if len(title) < 5:
            continue
        seen_ids.add(aid)
        items.append((title, "https://okky.kr" + m.group(1), f"id={aid}"))
    if not items:
        print("No rows parsed — home page shape may have changed.")
        return
    matched = _kr_filter(items)
    for title, link, date in matched:
        print(f"- {date}  [okky] {title}  {link}")
    print(f"  [okky] {len(items)} latest articles on home page, "
          f"{len(matched)} passed keyword filter")


# Game-platform freebies are noise for this watch (operator rule
# 2026-12-11: games not wanted, adult games excepted). Used by the
# Product Hunt leg. (The EN shopping legs that shared this list —
# Slickdeals/HotUKDeals — were removed in v1.7.0 by operator order:
# shopping-deal sources are misaligned with the AI free-quota flow.)
_EN_NEGATIVE = ["steam", "epic games", "xbox", "playstation", "nintendo",
                "game pass", "ps5", "ps4"]


# Telegram public channels (Indonesian VPS / freebie-API scene), verified
# 2026-12-10 via the t.me/s/<channel> web preview (no login). Edit this
# list to add/remove channels; a dead channel prints FAILED for itself only.
TELEGRAM_CHANNELS = ["aiclub_id"]  # semutssh removed v1.8.0: dead channel, no update in a month (audit 2026-12-11)


def telegram():
    # v1.3.0 new leg: Telegram public-channel previews. Chosen as a scan.py
    # leg (not a manual sources.md leg) because t.me/s/ answered plain HTTP
    # 200 with a stable widget structure in verification (2026-12-10).
    # GoLXC itself has NO public channel — only a private invite group
    # (t.me/+...) — so it cannot be pulled this way and is not listed.
    print(f"\n== Telegram public channels (ID) ==")
    import html as _html
    for ch in TELEGRAM_CHANNELS:
        url = f"https://t.me/s/{ch}"
        try:
            raw = _get_retry(url).decode("utf-8", errors="ignore")
        except Exception as e:
            print(f"- [@{ch}] FETCH FAILED ({e})")
            continue
        posts = []
        for m in re.finditer(r'data-post="' + re.escape(ch) + r'/(\d+)"', raw):
            seg = raw[m.start():m.start() + 6000]
            tm = re.search(r'tgme_widget_message_text[^>]*>(.*?)</div>', seg, re.S)
            dm = re.search(r'datetime="([^"]+)"', seg)
            if not tm:
                continue
            text = _html.unescape(re.sub(r"<[^>]+>", " ", tm.group(1)))
            text = re.sub(r"\s+", " ", text).strip()
            title = text[:120]
            date = dm.group(1) if dm else "?"
            posts.append((date, title, f"https://t.me/{ch}/{m.group(1)}"))
        if not posts:
            print(f"- [@{ch}] no messages parsed — preview page shape may have changed")
            continue
        for date, title, link in posts:
            print(f"- {date}  [@{ch}] {title}  {link}")
        print(f"  [telegram-{ch}] {len(posts)} messages in preview page")


def hatena():
    # v1.3.1 new leg (JP, CLUE-ONLY): Hatena Bookmark IT hotentry — official
    # RSS 1.0 (RDF) feed, verified 2026-12-10 (200, 30 items). Clue source
    # only: bookmark heat is not a hit; anything interesting still goes
    # through triage verification at the original source.
    url = "https://b.hatena.ne.jp/hotentry/it.rss"
    print(f"\n== Hatena Bookmark IT hotentry (JP, clue-only) ({url}) ==")
    try:
        raw = _get_retry(url)
        root = ET.fromstring(raw)
    except Exception as e:
        print(f"Hatena FETCH/PARSE FAILED ({e})")
        return
    r1 = "{http://purl.org/rss/1.0/}"
    dc = "{http://purl.org/dc/elements/1.1/}"
    items = root.findall(r1 + "item")
    if not items:
        print("No items returned — feed shape may have changed.")
        return
    for it in items:
        title = it.findtext(r1 + "title", "")
        link = it.findtext(r1 + "link", "")
        date = it.findtext(dc + "date", "")
        print(f"- {date}  {title}  {link}")


def qiita():
    # v1.3.1 new leg (JP, CLUE-ONLY): Qiita popular-items Atom feed,
    # verified 2026-12-10 (200, 30 entries). Clue source only (see hatena()).
    url = "https://qiita.com/popular-items/feed.atom"
    print(f"\n== Qiita popular items (JP, clue-only) ({url}) ==")
    try:
        raw = _get_retry(url)
        root = ET.fromstring(raw)
    except Exception as e:
        print(f"Qiita FETCH/PARSE FAILED ({e})")
        return
    ns = {"a": "http://www.w3.org/2005/Atom"}
    entries = root.findall("a:entry", ns)
    if not entries:
        print("No entries returned — feed shape may have changed.")
        return
    for e in entries:
        title = e.findtext("a:title", "", ns)
        date = e.findtext("a:published", "", ns) or e.findtext("a:updated", "", ns)
        link = ""
        for l in e.findall("a:link", ns):
            if l.get("rel") in (None, "alternate"):
                link = l.get("href", "")
                break
        print(f"- {date}  {title}  {link}")


def zenn():
    # v1.3.1 new leg (JP, CLUE-ONLY): Zenn whole-site RSS 2.0 feed,
    # verified 2026-12-10 (200, 20 items). Clue source only (see hatena()).
    url = "https://zenn.dev/feed"
    print(f"\n== Zenn feed (JP, clue-only) ({url}) ==")
    try:
        items = _rss_items(url)
    except Exception as e:
        print(f"Zenn FETCH/PARSE FAILED ({e})")
        return
    if not items:
        print("No items returned — feed shape may have changed.")
        return
    for title, link, date in items:
        print(f"- {date}  {title}  {link}")


def lowendtalk():
    # v1.3.1 new leg: LowEndTalk offers RSS — the EU/US VPS-deals community's
    # primary source, but Cloudflare blocks THIS egress (empty body / 403,
    # verified 2026-12-10). Production route mirrors the linux.do cache
    # pattern: an ops collector (~/workspace/firsthand-watch-upgrade/
    # collect_let.py, cron `firsthand-let-collector` every 30 min) fetches
    # the feed from the Singapore node (188.239.19.172, verified working
    # 2026-12-10: 200, 100 items) into a local cache. This leg reads the
    # cache first and prints its age; a missing/stale cache falls back to a
    # direct fetch, and a failed direct fetch reports FAILED — never a
    # silent empty section.
    url = "https://lowendtalk.com/categories/offers/feed.rss"
    print(f"\n== LowEndTalk offers (via SG-egress collector cache) ({url}) ==")
    cache = os.path.expanduser("~/workspace/firsthand-watch-upgrade/lowendtalk-offers.rss")
    fresh_max_min = 75  # collector runs every 30 min; allow 2 cycles + slack
    raw = None
    if os.path.exists(cache):
        age_min = (time.time() - os.path.getmtime(cache)) / 60
        if age_min <= fresh_max_min:
            raw = open(cache, "rb").read()
            print(f"[source] SG-egress collector cache, {age_min:.0f} min old")
    if raw is None:
        try:
            raw = _get_retry(url)
            print("[source] direct fetch (cache missing or stale)")
        except Exception as e:
            state = "no cache file"
            if os.path.exists(cache):
                state = f"cache is {(time.time() - os.path.getmtime(cache)) / 60:.0f} min old (stale)"
            print(f"LowEndTalk FETCH FAILED ({e}); {state}. Check the "
                  f"firsthand-let-collector cron / SG egress; do not treat "
                  f"this as 'no new offers'.")
            return
    try:
        root = ET.fromstring(raw)
        items = [(i.findtext("title", ""), i.findtext("link", ""), i.findtext("pubDate", ""))
                 for i in root.iter("item")]
    except Exception as e:
        print(f"LowEndTalk RSS PARSE FAILED ({e})")
        return
    if not items:
        print("No items returned — feed shape may have changed.")
        return
    for title, link, date in items:
        print(f"- {date}  {title}  {link}")


# --- v1.6.0 legs: vendor official feeds, Hacker News, Product Hunt,
# --- HF Daily Papers. All verified live 2026-12-11, no login required.

# Vendor official announcement feeds (first-hand). Verified 2026-12-11:
# OpenAI / DeepMind / Google AI / Mistral / Qwen publish real RSS.
# Anthropic, xAI, Meta AI, DeepSeek, Moonshot/Kimi have NO native feed
# (probed rss/feed/atom paths + page link tags, all 404/absent; x.ai
# news page itself 403s from this egress) — they stay manual/X legs,
# documented in references/sources.md, not scraped here.
_VENDOR_FEEDS = [
    ("OpenAI", "https://openai.com/news/rss.xml"),
    ("DeepMind", "https://deepmind.google/blog/rss.xml"),
    ("Google AI", "https://blog.google/technology/ai/rss/"),
    ("Mistral", "https://mistral.ai/rss.xml"),
    ("Qwen", "https://qwen.ai/research/rss?language=zh-CN"),
]


def _parse_pubdate(s):
    from email.utils import parsedate_to_datetime
    try:
        dt = parsedate_to_datetime(s)
        if dt is not None and dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except Exception:
        return None


def vendor():
    # Official vendor announcements, last 72h only (vendor cadence is
    # daily-ish; wider window = stale noise every hourly round), cap 5
    # per vendor. One vendor failing never blocks the rest.
    print(f"\n== Vendor official feeds (72h) ==")
    cutoff = datetime.now(timezone.utc) - timedelta(hours=72)
    for name, url in _VENDOR_FEEDS:
        try:
            items = _rss_items(url)
        except Exception as e:
            print(f"- [{name}] FETCH/PARSE FAILED ({e})")
            continue
        fresh = []
        for t, l, d in items:
            dt = _parse_pubdate(d)
            if dt is not None and dt >= cutoff:
                fresh.append((d, t, l))
        for d, t, l in fresh[:5]:
            print(f"- {d}  [{name}] {t}  {l}")
        print(f"  [vendor-{name}] {len(items)} items in feed, "
              f"{len(fresh)} in last 72h")


_HN_QUERIES = ["free credits", "free tier", "free API", "open weights",
               "open-weight model", "free trial AI"]
# Algolia matching is fuzzy (query "free tier" returns unrelated stories,
# verified 2026-12-11), so titles must contain a strict phrase locally.
_HN_PHRASES = ["free credit", "free tier", "free api", "open weight",
               "open-weight", "free trial", "free plan", "new model",
               "open source model", "open-source model"]


def hackernews(hours=2):
    # v1.6.0: Hacker News via Algolia search_by_date (no auth). Clue leg:
    # HN is a launch surface (Show HN / vendor posts) but also second-hand
    # discussion — hits still verify at the linked primary source.
    window_h = max(hours, 24)
    since = int(time.time()) - window_h * 3600
    print(f"\n== Hacker News (Algolia, last {window_h}h, clue) ==")
    seen_ids, rows = set(), []
    for q in _HN_QUERIES:
        params = urllib.parse.urlencode(
            {"tags": "story", "hitsPerPage": 20,
             "numericFilters": f"created_at_i>{since}", "query": q})
        url = "https://hn.algolia.com/api/v1/search_by_date?" + params
        try:
            data = json.loads(_get_retry(url))
        except Exception as e:
            print(f"- [q={q}] FETCH FAILED ({e})")
            continue
        for h in data.get("hits", []):
            oid = h.get("objectID")
            title = h.get("title") or ""
            if oid in seen_ids:
                continue
            seen_ids.add(oid)
            if any(p in title.lower() for p in _HN_PHRASES):
                rows.append((h.get("created_at", "?"), title,
                             h.get("url") or f"https://news.ycombinator.com/item?id={oid}",
                             h.get("points", 0)))
    rows.sort(reverse=True)
    for d, t, l, pts in rows[:20]:
        print(f"- {d}  [hn {pts}pts] {t}  {l}")
    print(f"  [hackernews] {len(seen_ids)} stories across "
          f"{len(_HN_QUERIES)} queries, {len(rows)} passed phrase filter")


_PH_AI_WORDS = ["ai", "llm", "gpt", "claude", "agent", "model", "chatbot",
                "image generation", "video generation", "voice ai",
                "machine learning", "neural", "diffusion", "prompt"]


def producthunt():
    # v1.6.0: Product Hunt official Atom feed (50 entries, unsorted,
    # verified 2026-12-11). Topic feed /topics/artificial-intelligence/feed
    # drops the connection from this egress, so filter the main feed
    # locally: published within 48h + AI keyword in title/content.
    # Game titles negative-filtered like other legs (adult exempt).
    url = "https://www.producthunt.com/feed"
    print(f"\n== Product Hunt (AI-filtered, 48h) ({url}) ==")
    try:
        raw = _get_retry(url)
        root = ET.fromstring(raw)
    except Exception as e:
        print(f"ProductHunt FETCH/PARSE FAILED ({e})")
        return
    ns = {"a": "http://www.w3.org/2005/Atom"}
    entries = root.findall("a:entry", ns)
    if not entries:
        print("No entries returned — feed shape may have changed.")
        return
    cutoff = datetime.now(timezone.utc) - timedelta(hours=48)
    matched = []
    for e in entries:
        title = e.findtext("a:title", "", ns)
        content = re.sub(r"<[^>]+>", " ", e.findtext("a:content", "", ns) or "")
        date = e.findtext("a:published", "", ns)
        link = ""
        for l in e.findall("a:link", ns):
            if l.get("rel") in (None, "alternate"):
                link = l.get("href", "")
                break
        try:
            dt = datetime.fromisoformat(date.replace("Z", "+00:00"))
        except Exception:
            dt = None
        if dt is not None and dt < cutoff:
            continue
        text = (title + " " + content).lower()
        if "adult" not in text and any(k in text for k in _EN_NEGATIVE):
            continue
        if any(re.search(r"\b" + re.escape(w) + r"\b", text)
               for w in _PH_AI_WORDS):
            matched.append((date, title, link))
    matched.sort(reverse=True)
    for d, t, l in matched[:20]:
        print(f"- {d}  [producthunt] {t}  {l}")
    print(f"  [producthunt] {len(entries)} entries in feed, "
          f"{len(matched)} AI + 48h passed")


def hfpapers():
    # v1.6.0: HF Daily Papers API (no auth, verified 2026-12-11).
    # CLUE-ONLY like the JP legs: curated daily list, publication lag is
    # days — surfaces model/paper launches worth verifying, not breaking
    # news by itself. Sorted by community upvotes, cap 10.
    url = "https://huggingface.co/api/daily_papers?limit=30"
    print(f"\n== HF Daily Papers (clue-only) ({url}) ==")
    try:
        items = json.loads(_get_retry(url))
    except Exception as e:
        print(f"HFPapers FETCH FAILED ({e})")
        return
    if not items:
        print("No items returned — API shape may have changed.")
        return
    rows = []
    for it in items:
        paper = it.get("paper", {}) or {}
        rows.append((paper.get("upvotes", 0), it.get("publishedAt", "?"),
                     paper.get("title", "?"),
                     f"https://huggingface.co/papers/{paper.get('id', '')}"))
    rows.sort(reverse=True)
    for up, d, t, l in rows[:10]:
        print(f"- {d}  [hf-papers {up}up] {t}  {l}")
    print(f"  [hfpapers] {len(items)} papers in daily list, showing top 10 by upvotes")


# --- v1.8.0 breakthrough legs: Lowyat (MY), Pantip (TH), Reddit (IN).
# Research: breakthrough-research-20261211 (live-verified 2026-12-11).
# All three are clue/sentinel legs — hits verify at source, bar unchanged.
_BROWSER_UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
               "AppleWebKit/537.36 (KHTML, like Gecko) "
               "Chrome/131.0.0.0 Safari/537.36"}
_AI_PRODUCTS = ["chatgpt", "gemini", "claude", "perplexity", "copilot",
                "grok", "deepseek", "midjourney", "google ai", "ai pro",
                "openai", "anthropic", "cursor ai"]


def _game_noise(text):
    return "adult" not in text and any(k in text for k in _EN_NEGATIVE)


# Lowyat boards: Garage Sales (11) = MY AI-subscription grey-market
# sentinel (Google AI Pro family-slot posts live there); Kopitiam (23)
# = general board, keyword filter does the work. Forum IDs verified
# live 2026-12-11 by probing rss.lowyat.net/forum/<id> titles.
_LOWYAT_BOARDS = [(11, "Garage Sales"), (23, "Kopitiam")]
_MY_OFFER = ["percuma", "kredit", "langganan", "free", "promo",
             "subscription", "premium", "vpn", "vps"]


def lowyat():
    # v1.8.0: Lowyat.NET (MY). forum.lowyat.net is Cloudflare managed-
    # challenge for datacenter egress (all paths/UAs 403, verified
    # 2026-12-11) but the official RSS subdomain rss.lowyat.net sits
    # outside the wall and answers 200 in real time. Pitfall: a
    # Python-urllib UA trips CF error 1010 signature blocking, so this
    # leg always sends a browser UA. No home-broadband exit needed.
    print(f"\n== Lowyat (MY, official RSS, keyword-filtered) ==")
    for fid, name in _LOWYAT_BOARDS:
        url = f"https://rss.lowyat.net/forum/{fid}"
        try:
            root = ET.fromstring(_get_retry(url, headers=_BROWSER_UA))
            items = [(i.findtext("title", ""), i.findtext("link", ""),
                      i.findtext("pubDate", "")) for i in root.iter("item")]
        except Exception as e:
            print(f"- [{name}] FETCH/PARSE FAILED ({e})")
            continue
        matched = []
        for t, l, d in items:
            text = t.lower()
            if _game_noise(text):
                continue
            if (any(k in text for k in _AI_PRODUCTS)
                    or ("ai" in text.split()
                        and any(k in text for k in _MY_OFFER))):
                matched.append((d, t, l))
        for d, t, l in matched:
            print(f"- {d}  [lowyat-{name}] {t}  {l}")
        print(f"  [lowyat-{name}] {len(items)} items in feed, "
              f"{len(matched)} passed keyword filter")


# Pantip rooms: siliconvalley (IT/software) + wahkor (science/tech).
# Density is low (150-post sample: zero AI titles, 2026-12-11) — cheap
# supplement radar only, do not expect weekly hits.
_PANTIP_ROOMS = ["siliconvalley", "wahkor"]
_TH_OFFER = ["ฟรี", "แจก", "โปรโมชั่น", "สมัครสมาชิก", "เครดิต"]
_TH_PRODUCTS = ["แชทจีพีที", "เจมิไน", "คล็อด", "เพอร์เพล็กซิตี"]


def pantip():
    # v1.8.0: Pantip (TH) room-level RSS — pantip.com/forum/<room>/feed
    # answers 200 with 50 posts (verified 2026-12-11); there is no
    # site-level feed. Thai + English product-name filter, strict.
    print(f"\n== Pantip (TH, room RSS, cheap supplement) ==")
    for room in _PANTIP_ROOMS:
        url = f"https://pantip.com/forum/{room}/feed"
        try:
            root = ET.fromstring(_get_retry(url, headers=_BROWSER_UA))
            items = [(i.findtext("title", ""), i.findtext("link", ""),
                      i.findtext("pubDate", "")) for i in root.iter("item")]
        except Exception as e:
            print(f"- [{room}] FETCH/PARSE FAILED ({e})")
            continue
        matched = []
        for t, l, d in items:
            text = t.lower()
            if _game_noise(text):
                continue
            if (any(k in text for k in _AI_PRODUCTS + _TH_PRODUCTS)
                    or (any(k in text for k in _TH_OFFER)
                        and ("ai" in text.split() or "เอไอ" in text))):
                matched.append((d, t, l))
        for d, t, l in matched:
            print(f"- {d}  [pantip-{room}] {t}  {l}")
        print(f"  [pantip-{room}] {len(items)} items in feed, "
              f"{len(matched)} passed keyword filter")


# Reddit data layer (replaceable): official RSS died 2026-11-13 and
# API applications closed 2026-10-31 (Reddit announcement schedule);
# public API fully closes 2027-03. Arctic Shift is a third-party
# archive fed by that API — near-real-time posts (verified <1 min lag
# 2026-12-11) but score/comment counts lag ~36h and survival past
# 2027-03 is unknown. Swap _reddit_fetch() if/when a successor appears;
# the leg above it does not care where rows come from.
_REDDIT_SUBS = ["developersIndia"]
_REDDIT_PHRASES = ["free credit", "free tier", "free api", "free plan",
                   "free trial", "open weight", "open-weight",
                   "new model", "free subscription", "free access"]


def _reddit_fetch(sub, hours):
    # Returns [(created_utc, title, link, score)]. Raises on failure —
    # caller isolates per sub. Arctic Shift search times out (HTTP 422
    # "Timeout") intermittently on narrow windows; a 3-day after-window
    # with limit=25 answered reliably in probing (2026-12-11), so fetch
    # wide and filter to the window locally. Up to 3 attempts.
    after = int(time.time()) - 3 * 86400
    params = urllib.parse.urlencode(
        {"subreddit": sub, "sort": "desc", "limit": 25, "after": after})
    url = "https://arctic-shift.photon-reddit.com/api/posts/search?" + params
    last = None
    for attempt in range(3):
        try:
            data = json.loads(_get(url, timeout=45, headers=_BROWSER_UA))
            if data.get("data") is None:
                raise RuntimeError(data.get("error") or "empty data")
            cutoff = time.time() - max(hours, 24) * 3600
            rows = []
            for post in data["data"]:
                ts = post.get("created_utc") or 0
                if ts < cutoff:
                    continue
                link = post.get("permalink") or ""
                if link.startswith("/"):
                    link = "https://www.reddit.com" + link
                rows.append((ts, post.get("title", ""), link,
                             post.get("score", 0)))
            return rows, len(data["data"])
        except Exception as e:
            last = e
            if attempt < 2:
                time.sleep(3)
    raise last


def reddit(hours=2):
    # v1.8.0: Reddit via Arctic Shift archive (see _reddit_fetch note
    # for shelf life). Clue leg: archive rows are leads; verify at the
    # linked post. Score shown is ~36h stale — do not rank by it.
    print(f"\n== Reddit via Arctic Shift archive (clue, shelf-life 2027-03) ==")
    for sub in _REDDIT_SUBS:
        try:
            rows, fetched = _reddit_fetch(sub, hours)
        except Exception as e:
            print(f"- [r/{sub}] FETCH FAILED ({e}) — archive layer down, "
                  f"not 'no posts'")
            continue
        matched = []
        for ts, t, l, score in rows:
            text = t.lower()
            if _game_noise(text):
                continue
            if (any(p in text for p in _REDDIT_PHRASES)
                    or (any(k in text for k in _AI_PRODUCTS)
                        and any(k in text for k in
                                ["free", "launch", "release", "offer",
                                 "credits", "tier"]))):
                matched.append((ts, t, l, score))
        for ts, t, l, score in matched:
            d = datetime.fromtimestamp(ts, timezone.utc).isoformat()
            print(f"- {d}  [r/{sub} {score}pts~36h-stale] {t}  {l}")
        print(f"  [reddit-{sub}] {fetched} posts fetched (3d window), "
              f"{len(rows)} in last {max(hours, 24)}h, "
              f"{len(matched)} passed keyword filter")


class _ThreadStdout:
    """stdout proxy for parallel legs: writes from a worker thread go to that
    thread's buffer; writes from the main thread pass through. Legs keep
    printing exactly as before; main replays buffers in the original order,
    so parallel output is byte-identical in structure to serial output."""

    def __init__(self, real):
        self._real = real
        self._buffers = {}

    def register(self, buf):
        self._buffers[threading.get_ident()] = buf

    def write(self, s):
        buf = self._buffers.get(threading.get_ident())
        if buf is not None:
            return buf.write(s)
        return self._real.write(s)

    def flush(self):
        self._real.flush()

    def __getattr__(self, name):
        return getattr(self._real, name)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--hours", type=int, default=2, help="Lookback window in hours (HF + GitHub)")
    ap.add_argument("--seen", default=None, help="Path to seen-file (event|link|time per line)")
    ap.add_argument("--no-score", action="store_true", help="Disable HF keyword scoring; restore time-order output")
    ap.add_argument("--skip", default="", help="Comma-separated sources to skip: hf,github,orgs,openrouter,nodeloc,rss,lowendbox,v2ex,nodeseek,clien,geeknews,okky,telegram,hatena,qiita,zenn,lowendtalk,vendor,hackernews,producthunt,hfpapers,lowyat,pantip,reddit")
    ap.add_argument("--serial", action="store_true", help="Run legs sequentially (default: parallel, output order unchanged)")
    args = ap.parse_args()

    skip = {s.strip() for s in args.skip.split(",") if s.strip()}
    seen_links = _load_seen(args.seen) if args.seen else set()
    ORGS = [
        "openai", "anthropics", "google-deepmind", "xai-org", "meta-llama",
        "mistralai", "deepseek-ai", "QwenLM", "MoonshotAI",
    ]

    def leg_hf():
        if "hf" in skip:
            print("[skip] hf")
            return
        for kind in ("models", "spaces"):
            try:
                hf(kind, hours=args.hours, seen_links=seen_links, no_score=args.no_score)
            except Exception as e:
                print(f"\n== HF {kind} FAILED ({e}) ==")

    def leg_github():
        if "github" in skip:
            print("[skip] github")
            return
        try:
            github_search(args.hours)
        except Exception as e:
            print(f"\n== GitHub search FAILED ({e}) ==")

    def leg_orgs():
        if "orgs" in skip:
            print("[skip] orgs")
            return
        try:
            github_orgs(ORGS)
        except Exception as e:
            print(f"\n== GitHub orgs FAILED ({e}) ==")

    def leg_openrouter():
        if "openrouter" in skip:
            print("[skip] openrouter")
            return
        try:
            openrouter(hours=args.hours, seen_links=seen_links, no_score=args.no_score)
        except Exception as e:
            print(f"\n== OpenRouter FAILED ({e}) ==")

    def leg_nodeloc():
        if "nodeloc" in skip:
            print("[skip] nodeloc")
            return
        try:
            nodeloc()
        except Exception as e:
            print(f"\n== NodeLoc FAILED ({e}) ==")

    def leg_rss():
        if "rss" in skip:
            print("[skip] rss")
            return
        try:
            welfare_rss()
        except Exception as e:
            print(f"\n== linux.do RSS FAILED ({e}) ==")

    def leg_lowendbox():
        if "lowendbox" in skip:
            print("[skip] lowendbox")
            return
        try:
            lowendbox()
        except Exception as e:
            print(f"\n== LowEndBox FAILED ({e}) ==")

    def leg_v2ex():
        if "v2ex" in skip:
            print("[skip] v2ex")
            return
        try:
            v2ex()
        except Exception as e:
            print(f"\n== V2EX FAILED ({e}) ==")

    def leg_nodeseek():
        if "nodeseek" in skip:
            print("[skip] nodeseek")
            return
        try:
            nodeseek_rss()
        except Exception as e:
            print(f"\n== NodeSeek FAILED ({e}) ==")

    def leg_clien():
        if "clien" in skip:
            print("[skip] clien")
            return
        try:
            clien()
        except Exception as e:
            print(f"\n== Clien FAILED ({e}) ==")

    def leg_geeknews():
        if "geeknews" in skip:
            print("[skip] geeknews")
            return
        try:
            geeknews()
        except Exception as e:
            print(f"\n== GeekNews FAILED ({e}) ==")

    def leg_okky():
        if "okky" in skip:
            print("[skip] okky")
            return
        try:
            okky()
        except Exception as e:
            print(f"\n== OKKY FAILED ({e}) ==")

    def leg_telegram():
        if "telegram" in skip:
            print("[skip] telegram")
            return
        try:
            telegram()
        except Exception as e:
            print(f"\n== Telegram FAILED ({e}) ==")

    def leg_hatena():
        if "hatena" in skip:
            print("[skip] hatena")
            return
        try:
            hatena()
        except Exception as e:
            print(f"\n== Hatena FAILED ({e}) ==")

    def leg_qiita():
        if "qiita" in skip:
            print("[skip] qiita")
            return
        try:
            qiita()
        except Exception as e:
            print(f"\n== Qiita FAILED ({e}) ==")

    def leg_zenn():
        if "zenn" in skip:
            print("[skip] zenn")
            return
        try:
            zenn()
        except Exception as e:
            print(f"\n== Zenn FAILED ({e}) ==")

    def leg_lowendtalk():
        if "lowendtalk" in skip:
            print("[skip] lowendtalk")
            return
        try:
            lowendtalk()
        except Exception as e:
            print(f"\n== LowEndTalk FAILED ({e}) ==")

    def leg_vendor():
        if "vendor" in skip:
            print("[skip] vendor")
            return
        try:
            vendor()
        except Exception as e:
            print(f"\n== Vendor feeds FAILED ({e}) ==")

    def leg_hackernews():
        if "hackernews" in skip:
            print("[skip] hackernews")
            return
        try:
            hackernews(args.hours)
        except Exception as e:
            print(f"\n== Hacker News FAILED ({e}) ==")

    def leg_producthunt():
        if "producthunt" in skip:
            print("[skip] producthunt")
            return
        try:
            producthunt()
        except Exception as e:
            print(f"\n== Product Hunt FAILED ({e}) ==")

    def leg_hfpapers():
        if "hfpapers" in skip:
            print("[skip] hfpapers")
            return
        try:
            hfpapers()
        except Exception as e:
            print(f"\n== HF Daily Papers FAILED ({e}) ==")


    def leg_lowyat():
        if "lowyat" in skip:
            print("[skip] lowyat")
            return
        try:
            lowyat()
        except Exception as e:
            print(f"\n== Lowyat FAILED ({e}) ==")

    def leg_pantip():
        if "pantip" in skip:
            print("[skip] pantip")
            return
        try:
            pantip()
        except Exception as e:
            print(f"\n== Pantip FAILED ({e}) ==")

    def leg_reddit():
        if "reddit" in skip:
            print("[skip] reddit")
            return
        try:
            reddit(args.hours)
        except Exception as e:
            print(f"\n== Reddit FAILED ({e}) ==")

    legs = [leg_hf, leg_github, leg_orgs, leg_openrouter, leg_nodeloc, leg_rss,
            leg_lowendbox, leg_v2ex, leg_nodeseek, leg_clien,
            leg_geeknews, leg_okky, leg_telegram,
            leg_hatena, leg_qiita, leg_zenn, leg_lowendtalk,
            leg_vendor, leg_hackernews, leg_producthunt, leg_hfpapers,
            leg_lowyat, leg_pantip, leg_reddit]
    if args.serial:
        for leg in legs:
            leg()
        return

    proxy = _ThreadStdout(sys.stdout)
    buffers = [io.StringIO() for _ in legs]

    def runner(i, leg):
        proxy.register(buffers[i])
        with contextlib.redirect_stdout(proxy):
            leg()

    old_stdout = sys.stdout
    sys.stdout = proxy
    try:
        threads = [threading.Thread(target=runner, args=(i, leg)) for i, leg in enumerate(legs)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
    finally:
        sys.stdout = old_stdout
    for buf in buffers:
        sys.stdout.write(buf.getvalue())


if __name__ == "__main__":
    main()
