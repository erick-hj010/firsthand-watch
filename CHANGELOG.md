# Changelog

All notable changes to this project will be documented in this file.
Dates are in ISO 8601 (YYYY-MM-DD).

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
