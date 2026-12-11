# Changelog

All notable changes to this project will be documented in this file.
Dates are in ISO 8601 (YYYY-MM-DD).

## [1.8.0] - 2026-12-11

Breakthrough release (operator order 2026-12-11): three sources that
looked unreachable, landed per breakthrough-research-20261211. All
three are clue/sentinel legs — hits verify at source, bar unchanged.
Each leg `--skip`-able, failure-isolated, strict keywords first.

### Added
- **Lowyat leg** (`--skip lowyat`, MY): forum.lowyat.net is
  Cloudflare managed-challenge for datacenter egress (all paths/UAs
  403, verified live), but the official RSS subdomain
  `rss.lowyat.net/forum/<id>` sits outside the wall (200, real time,
  20 items/board). Boards: Garage Sales (11, AI-subscription
  grey-market sentinel) + Kopitiam (23). Malay/English keyword
  filter, game tags negative-filtered (adult exempt). Pitfall:
  Python-urllib UA trips CF error 1010 — leg always sends a browser
  UA (transport gained a per-request headers parameter). First run:
  Garage Sales 20→1 (Google AI Pro family-sharing post), Kopitiam
  20→1.
- **Pantip leg** (`--skip pantip`, TH, cheap supplement): room-level
  RSS `pantip.com/forum/<room>/feed` (200, 50 posts/room, verified
  live); rooms siliconvalley + wahkor, Thai + English product-name
  filter. Density is low by design expectation (<1 hit/week);
  0 passed is normal, not a broken leg. First run: 50+50→0.
- **Reddit leg** (`--skip reddit`, clue): official RSS died
  2026-11-13, API applications closed 2026-10-31, public API fully
  closes 2027-03 (Reddit announcement schedule); no stock OAuth
  credentials. Route: Arctic Shift third-party archive public API
  (no key, posts near-real-time, score/comments ~36h stale — do not
  rank by score). Subreddit r/developersIndia, phrase-filtered.
  Data layer abstracted as `_reddit_fetch()` (replaceable when a
  successor appears); narrow-window queries intermittently 422, so
  the leg fetches a 3-day window (limit 25), filters locally, and
  retries 3x. **Shelf life 2027-03**: the archive feeds off the
  official API, survival past the shutdown is unknown — recheck
  around 2027-01. First run: 25 fetched, 25 in 24h, 0 passed.

### Removed
- **semutssh Telegram channel**: dead — no update in a month
  (source audit 2026-12-11). aiclub_id stays.

## [1.7.0] - 2026-12-11

Korean-source correction (operator order 2026-12-11): the KR legs were
pointed at shopping-deal boards, but AI free-quota news in Korea
spreads through developer communities, not shopping boards.

### Removed
- **Shopping-deal legs cut** (operator order "购物去除"): ppomppu
  overseas board, Ruliweb 핫딜, Slickdeals search-RSS and HotUKDeals
  new-deals RSS — code, `--skip` names and docs removed. Reason:
  shopping-deal sources are misaligned with the AI free-quota
  information flow; their keyword hits were grocery/retail noise.
  `_EN_NEGATIVE` (game-platform tags) stays for the Product Hunt leg.

### Added
- **GeekNews leg** (`--skip geeknews`, clue/observation): official
  Atom feed `https://news.hada.io/rss/news` (20 entries, ~10h span,
  verified live 2026-12-11), KR keyword-filtered, counts self-reported.
  First run: 20 entries, 1 passed.
- **OKKY leg** (`--skip okky`): no RSS/API exists (probed /rss, /feed,
  /articles — all 404) and board pages are client-rendered (escaped
  RSC payload only, too brittle), so the leg parses the
  server-rendered home-page latest list (25 unique articles, verified
  2026-12-11) like the Clien leg. No timestamps in the SSR list;
  monotonic article id printed, seen-file dedupes. First run: 25
  articles, 5 passed.
- **KR keyword set**: AI product names in Korean spelling added
  (챗GPT/챗지피티/지피티/제미나이/클로드/퍼플렉시티/코파일럿/그록/
  딥시크/미드저니 + English names). 노션/커서 are weak words (common
  nouns) and pass only with an offer word (무료/구독/크레딧/할인/
  프로모션/이벤트/쿠폰). Clien leg kept, same filter.

## [1.6.0] - 2026-12-11

Coverage-expansion release (user request via watch department,
2026-12-11): four new legs, hit threshold unchanged. Full run verified:
24 sections, exit 0, ~31s wall; one pre-existing leg (NodeSeek mirror)
intermittently 403s from this egress (200/403 alternating on re-probe,
not introduced by this release).

### Added
- **Vendor official feeds leg** (`--skip vendor`): first-hand
  announcement RSS from OpenAI, DeepMind, Google AI, Mistral and Qwen
  (each verified live 2026-12-11; 72h window, cap 5/vendor, per-vendor
  failure isolation). Anthropic, xAI, Meta AI, DeepSeek and
  Moonshot/Kimi publish no native feed (probed rss/feed/atom paths and
  page link tags; x.ai news also 403s from this egress) — they stay
  manual official-X/blog legs, documented in sources.md §3.
- **Hacker News leg** (`--skip hackernews`, clue): Algolia
  search_by_date API, six keyword queries merged/deduped, titles
  phrase-filtered locally (Algolia matching is fuzzy — bare "free tier"
  returns unrelated stories, verified). Minimum 24h window.
- **Product Hunt leg** (`--skip producthunt`): official Atom feed
  (50 entries), locally filtered to AI keywords + 48h (the AI topic
  feed drops connections from this egress). Game tags negative-filtered
  like the EN legs, adult exempt.
- **HF Daily Papers leg** (`--skip hfpapers`, clue-only): daily_papers
  API, top 10 by upvotes. Curated daily list with day-level lag —
  launch clues only, never a hit by itself.
- Reddit evaluated and **not** added: official RSS dead, API
  applications closed, and no stock OAuth credentials exist locally
  (checked 2026-12-11).

### Fixed
- **GitHub org leg 403s in production**: v1.1.3 token support never
  took effect in the hourly cron because scan.py ran without env token.
  `_gh_headers` now falls back to the local `gh auth token` login
  (sent only to api.github.com; absent gh = unauthenticated as before).
  Verified: all 9 orgs return, zero 403.
- **gzip feeds on urllib transport**: DeepMind blog RSS serves gzip;
  urllib did not decompress and the leg failed XML parse. Transport now
  requests and decompresses gzip (magic-byte check included).
- **linux.do cache freshness** (ops side, freebie-radar collect.py +
  cron): collector ran every 2h against an hourly watch, so the cache
  was structurally 1-2h old — collector cron tightened to 1h. Worse,
  stealth fetch wrote straight onto the cache path, so a
  failed/challenge fetch overwrote the last good cache with an error
  page; fetch now goes to a temp file, is validated as a real feed
  (>=5 items + linux.do links), and only then atomically replaces the
  cache — failures serve the stale cache and log instead.

### Docs
- `references/sources.md` §3 rewritten with per-vendor feed verdicts,
  new §9 for the four legs + Reddit verdict. SKILL.md/README synced;
  `--skip` enum extended.

## [1.5.0] - 2026-12-11

Free-subscription coverage release (user request, 2026-12-11): the two
biggest English-language deal communities join as keyword legs. Existing
legs unchanged; full run verified: 20 sections, exit 0, zero FAILED.

### Added
- **Slickdeals leg** (`--skip slickdeals`): official search RSS, three
  keyword feeds (free subscription / free trial / free months, 25 items
  each, ~18h span) merged and deduped by link, then local phrase-level
  filtering. Site search matching is loose (subscription hits grocery
  Subscribe & Save); the first live run with bare free/premium keywords
  passed 43/50, nearly all retail free-shipping noise — fixed before
  shipping by phrase-level keywords (free subscription, months free,
  free trial, free premium, ...) with shipping forms stripped first.
  Game-platform tags negative-filtered like the KR legs (adult exempt).
- **HotUKDeals leg** (`--skip hotukdeals`): official new-deals RSS
  (30 items, ~35min span — an hourly scan can miss inter-window items;
  documented as a supplement, not a primary). No search RSS exists
  (probed 404); same local English phrase filter.

### Docs
- `references/sources.md` §8: international legs eleven → thirteen,
  Slickdeals/HotUKDeals entries with the noise pitfalls. SKILL.md/README
  (EN/CN) synced; `--skip` enum extended.

## [1.4.1] - 2026-12-11

### Changed
- **KR legs: game-platform freebies filtered out** (operator rule,
  2026-12-11): Epic/Steam/PSN/Nintendo/WearOS/Stove/asset-store tagged
  titles no longer pass the Clien/Ruliweb keyword filter — they dominate
  both boards by volume and are noise for this watch. Titles containing
  성인 (adult) are exempt and 성인 joined the keyword set, so adult-game
  freebies still surface. First live run after the change: Clien 14 → 3
  passed, Ruliweb 4 → 1.

## [1.4.0] - 2026-12-11

Korean dual-source release, from the 2026-12-11 hard-source research
(20 candidates across 10 countries; criterion: famous + hard to scrape +
big, claimable wool). Existing legs unchanged; the two new legs are
purely additive, parallel/retry/buffered like the rest, independently
skippable. Full run verified 2026-12-11: 18 sections, exit 0, zero FAILED.

### Added
- **Clien leg** (`--skip clien`): 클리앙 알뜰구매 (jirum) board — Korea's
  top IT community deals board, highest subscription/software/VPN density
  of the KR sources. It has **no official RSS and no RSSHub/RSS-Bridge
  route** (verified 2026-12-10/11; only third-party re-made feeds exist,
  not depended on), so the leg parses the board list HTML directly
  (31 rows/page: title/link/timestamp, verified live). Korean keyword
  filter (무료/구독/프리미엄/크레딧/VPN/VPS/API/서버/호스팅/도메인/클라우드)
  with free-shipping forms of 무료 (무료배송, "(N원/무료)", 미국내무료)
  stripped before matching; filter counts self-reported per run.
- **Ruliweb leg** (`--skip ruliweb`): 루리웹 핫딜 board 1020 official
  RSS 2.0 (`bbs.ruliweb.com/market/board/1020/rss`, 28 items verified),
  same Korean keyword filter and self-reported counts. With ppomppu the
  three form the KR trio.

### Docs
- `references/sources.md` §8: international legs nine → eleven; Clien
  entry rewritten from "not shipped" to the shipped HTML-parse route;
  Ruliweb entry added. SKILL.md/README (EN/CN) source lists synced;
  `--skip` enum extended with `clien,ruliweb`.

## [1.3.2] - 2026-12-11

### Changed
- **Claimability rule: no card filter at capture, second-pass screening decides the push** (user rule, 2026-12-11; supersedes the 2026-12-04 tiers): card-required candidates are discovered, verified and recorded like any other — the card requirement is no longer a capture-stage filter. At report/push time a second pass applies: no-card claimable first; card-required but fat (large trial credits, hot limited-time freebies, big vendor promos) still goes to TG labeled 「绑卡」; card-required and not fat is record-only. The operator's own claiming stays no-card-first; card-required items are traffic material, not default claims. Docs-only change (`references/triage.md`, `SKILL.md`, README); scanner behavior unchanged.

## [1.3.1] - 2026-12-10

Coverage follow-up to v1.3.0: the two items that research (2026-12-10)
left open — Japanese feeds and LowEndTalk — now ship. Existing legs are
unchanged; the four new legs are purely additive, run in the same
parallel/retry/buffered framework, and each is independently skippable.

### Added
- **LowEndTalk leg** (`--skip lowendtalk`): offers RSS (`lowendtalk.com/categories/offers/feed.rss`, 100 items verified). Cloudflare blocks the scanner's local egress (empty body / 403, verified in v1.3.0), so the leg follows the linux.do cache pattern: an ops collector outside the skill (`collect_let.py`, cron `firsthand-let-collector`, every 30 min) fetches the feed from a Singapore egress node (Huawei Cloud SG, verified 2026-12-10: HTTP 200, 100 items) into a local cache; the leg reads the cache first, prints its age (fresh ≤ 75 min), and only falls back to a direct fetch when the cache is missing/stale — a failed direct fetch reports FAILED with the cache state, never a silent empty section. This reverses v1.3.0's "LowEndTalk — cut" entry; the cut's root cause (egress, not the feed) is unchanged.
- **Hatena Bookmark leg** (`--skip hatena`, JP, clue-only): IT hotentry official RSS 1.0 feed `https://b.hatena.ne.jp/hotentry/it.rss` (30 items verified). Clue source only — bookmark heat is not a hit.
- **Qiita leg** (`--skip qiita`, JP, clue-only): popular-items Atom feed `https://qiita.com/popular-items/feed.atom` (30 entries verified).
- **Zenn leg** (`--skip zenn`, JP, clue-only): whole-site RSS feed `https://zenn.dev/feed` (20 items verified).

### Docs
- `references/sources.md` §8: LowEndTalk entry rewritten as shipped (egress route, collector/cache paths, 30-min refresh cadence, Cloudflare notes); Japanese three feeds added as clue-only with the X keyword watch kept as a separate unshipped observation route.
- README (EN/CN) and SKILL.md source lists synced; `--skip` enum extended with `hatena,qiita,zenn,lowendtalk`.

## [1.3.0] - 2026-12-10

International-coverage release: five new legs, all verified end-to-end with real
items on 2026-12-10 before shipping (full-run samples archived with the
maintainers). Existing legs' behavior and output are unchanged — the new legs
are purely additive, run in the same parallel/retry/buffered framework, and
each fails alone with its own FAILED line.

### Added
- **LowEndBox leg** (`--skip lowendbox`): `https://lowendbox.com/feed` (301 → `/feed/`), 20 items verified — VPS deal posts and provider news.
- **V2EX leg** (`--skip v2ex`): promotions-node Atom feed `https://www.v2ex.com/feed/promotions.xml` (50 entries verified; node feed preferred over the whole-site feed for promo density), every line labeled `[推广]`.
- **NodeSeek leg** (`--skip nodeseek`): via the RSS mirror `https://rss.nodeseek.com/` (20 items verified); the main site is Cloudflare-guarded from the production egress, the mirror is not.
- **ppomppu leg** (`--skip ppomppu`): Korean deals community, overseas board only (`rss.php?id=ppomppu4`, 15 items in feed). Titles are keyword-filtered (무료/VPS/API/서버/호스팅/도메인/클라우드) and each board block self-reports pre/post-filter counts (3/15 passed at verification). The events board was cut: its RSS is dead (newest item 2024-10).
- **Telegram leg** (`--skip telegram`): Indonesian public channels via the login-free `t.me/s/<channel>` preview — shipped as a scan.py leg rather than a manual sources.md leg because both channels answered plain HTTP 200 with a stable widget structure (19 messages each at verification). Channels are configurable in `TELEGRAM_CHANNELS`; shipped with `aiclub_id` (ID AI freebies/API/VPS) and `semutssh` (ID AI-API vendor promos). GoLXC has no public channel (only a private invite group), so it is not included.

### Rules (references/triage.md)
- **Non-Chinese sources**: titles and quota numbers from international sources must be verified at the original source like any other; machine translation is for initial screening only, never the basis of a delivery.
- **API relay stations never enter the TG push** (user rule, 2026-12-10): relay-station candidates (openings, rate promos, reply-for-credit offers) are still discovered, recorded and verified as usual, but are blocked at the push stage.

### Not shipped
- **LowEndTalk offers RSS — cut.** `lowendtalk.com/categories/offers/feed.rss` returns HTTP 200 with an empty body and the homepage returns 403 from the production egress (Cloudflare; curl/urllib/browser-UA all agree, 2026-12-10). Re-verify if the egress changes.
- **clien — cut.** No official RSS exists: the site (incl. the /service/ landing page) exposes no RSS link and the feeds circulating online are third-party generators. Korean coverage rests on ppomppu.
- **Kaskus hosting board — feasibility only, not a leg.** The board page is Next.js JS-rendered with captcha markers; a login-free static fetch returns no thread list (2026-12-10). Conclusion recorded in `references/sources.md`.
- **Japanese X keyword watch （無料VPS／無料API／無料枠） — not a leg.** Documented in `references/sources.md` as a browser read-only observation route; density to be observed for two weeks from 2026-12-10 before any go/no-go.

## [1.2.0] - 2026-12-07

Coverage + efficiency release. Every change was regression-tested against the
replay bench (frozen 2026-11-30–12-05 window, expanded exam: 9 positives +
7 hard negatives): all five bench metrics are identical to the v1.1.3 baseline
(recall 5/9 lenient / 4/9 strict, median delay 32.7 / 23.5 min, labeled
precision 5/12, hard-negative false alarms 7/7 — those seven rejection
reasons are not codeable and remain agent work, as before).

### Added
- **OpenRouter leg**: scans the public model catalog (`openrouter.ai/api/v1/models`, no auth) with the same window filter, keyword scoring, seen filter and output shape as the HF legs. Catches API-first / stealth releases that never appear on HF; open-weight listings trail HF by ~a day (verified on Qwen4-35B-A3B), so it complements rather than replaces HF. Skippable via `--skip openrouter`.
- **`--serial` flag**: restores sequential leg execution (parallel is now the default, see below).

### Changed
- **NodeLoc prints the whole feed** (was hard-capped at the first 10 items; the feed carries 29 — every topic ranked 11+ was invisible).
- **GitHub search `per_page` 30 → 100**: wider candidate surface over the ~44k repos created per 2h window. Deliberately still no `sort` param: GitHub repo search silently ignores `sort=created` (verified 2026-12-07 — asc/desc return identical result sets), so results remain best-match; `references/sources.md` documents the evidence.
- **Legs run in parallel by default**: thread pool with per-leg output buffers replayed in the original order — section order and content structure are unchanged (verified by serial/parallel diff). Full-run wall time 22.0s → 13.9s with all seven legs.

### Fixed
- **Standardized transient-failure retry**: HF, key-org, NodeLoc and OpenRouter fetches now retry once before reporting FAILED (GitHub search already did). Verified by fault injection: a one-off failure recovers with full data; a hard failure still prints FAILED after exactly two attempts.

### Not shipped
- **ModelScope leg — cut at the verification gate.** The single-model API works and carries `CreatedTime`, but no global model-list endpoint could be verified (list/owner-list/dolphin routes all 404, POST timed out, 2026-12-07). Per the plan's rule, an unverified endpoint is not shipped on a guess.

## [1.1.3] - 2026-12-07

### Fixed
- GitHub legs intermittently failed with 403 rate-limit errors: unauthenticated GitHub API quota is per-IP (60/hour) and the production egress IP is shared (measured 50/60 already consumed by others at check time). `_get` now attaches `GITHUB_TOKEN`/`GH_TOKEN` from the environment to `api.github.com` requests only, raising the core quota to 5000/hour per account. No token set → behavior identical to before; returned data unchanged.

## [1.1.2] - 2026-12-07

Two bugs found by the replay bench (a frozen-snapshot exam that replays past watch windows against ground truth):

### Fixed
- HF fetch was structurally blind: `limit=30` covered only ~10 minutes of uploads (measured 134–189 new models/hour), so anything older inside the lookback window could never be seen — a top-lab release ranked #45 fourteen minutes after upload in the exam window. `hf()` now fetches a deep page (API `limit=1000`), keeps everything inside the `--hours` window, scores all of it, and prints the top 30 by score with a `[hf-window]` coverage line (plus a truncation warning if the fetch cap is ever hit inside the window).
- Space links were built as `huggingface.co/<id>`, missing the `/spaces/` segment; every Space link in the output was wrong. Links are now kind-aware.

### Changed
- `--hours` now drives the HF legs as well as GitHub search (help text updated).

## [1.1.1] - 2026-12-06

Production-route fixes: the scanner now matches the routes that actually work in the production watch environment, instead of the routes that only worked on paper.

### Fixed
- HF scoring word list contained an empty string (the slot meant for `qwen`), which silently gave every candidate +2 and flattened the score distribution. Restored `qwen` and added the uncensored-variant terms `obliterated`, `unaligned`, `decensored`.
- Missing `import re` (masked by a substring check against `import requests`); the linux.do fallback parser needs it.

### Changed
- NodeLoc source: `latest.json` returns 404 from the production egress (verified twice, 2026-12-06). Switched the list source to `https://www.nodeloc.com/latest.rss` (RSS, same route as the production collector) and parse it as RSS; one run now returns the 10 newest topics.
- linux.do welfare RSS: direct fetch is blocked from the production egress. The scanner now prefers the stealth-fetched local cache kept by the production collector (`~/workspace/freebie-radar/linuxdo-welfare.rss`, prints cache age; if the cache is absent it falls back to direct fetch and reports failure honestly). The cache file is browser-serialized and not always well-formed XML, so on XML parse failure the scanner falls back to regex item extraction.
- GitHub search: one automatic retry (the endpoint drops connections intermittently).
- `references/sources.md`: NodeLoc and linux.do sections rewritten to the production routes above.

## [1.1.0] - 2026-12-06

### Added
- `scripts/scan.py` rewritten to v2:
  - Transport layer upgrade: prefers `curl_cffi` with Chrome impersonation; auto-falls back to stdlib `urllib` when not installed. Prints active transport name at startup.
  - New source: NodeLoc Discourse JSON (`https://www.nodeloc.com/latest.json`) for the latest forum topic with title, creation time, and direct link.
  - HF keyword scoring: models and spaces candidates are scored by built-in positive/negative keyword weights; output shows `score=N` and is sorted by score descending. `--no-score` restores time-order output. Score is a preliminary sort signal only — triage.md rules remain authoritative.
  - Seen-file filter: `--seen <path>` loads a seen-file (`event | link | time` per line); already-seen links are marked `[seen]` and a summary count is printed. File not found is treated as empty.
  - GitHub key-org watch: built-in org list (openai, anthropics, google-deepmind, xai-org, meta-llama, mistralai, deepseek-ai, QwenLM, MoonshotAI) fetches the latest 3 repos per org; individual org failure does not block others.
  - New parameter `--skip` to skip specific sources (comma-separated: hf,github,orgs,nodeloc,rss).
- `references/sources.md` expanded with NodeLoc JSON reading details, RSSHub route section, content-safety section, and GitHub org repos endpoint.
- `examples/seen.example.md` added with format description and placeholder samples.
- `.github/workflows/scan-smoke.yml` added for CI smoke testing.

### Changed
- `README.md` badges, feature list, and structure diagram updated to reflect v2 capabilities.
- `SKILL.md` gains an English Summary section.

## [1.0.0] - 2026-12-05

### Added
- Initial release of the firsthand-watch skill: `SKILL.md` workflow and hard rules, `references/sources.md` and `references/triage.md`, `scripts/scan.py` v1 (stdlib-only HF / GitHub / linux.do RSS scan), `README.md`, and MIT license.
