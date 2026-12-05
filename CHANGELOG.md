# Changelog

All notable changes to this project will be documented in this file.
Dates are in ISO 8601 (YYYY-MM-DD).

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
