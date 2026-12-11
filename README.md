# firsthand-watch — First-Hand Source Watch

![scan-smoke](https://github.com/erick-hj010/firsthand-watch/actions/workflows/scan-smoke.yml/badge.svg) ![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)

An AI-agent skill that monitors primary sources for breaking AI news and claimable free-tier offers, verifies every hit at the original source, and produces a ready-to-post X (Twitter) draft for each genuine find. Speed matters: everything here is measured in minutes, not hours — no second-hand digests, no daily roundups.

## Why it exists

By the time an item appears in a Chinese-language digest or daily roundup, it has already spread. This skill bypasses the noise by going straight to the source: Hugging Face newest uploads, GitHub new repositories and releases, vendor official announcements, linux.do welfare board, NodeLoc, and — since v1.3.0 — international sources (LowEndBox, V2EX promotions node, NodeSeek, Indonesian Telegram channels), joined in v1.3.1 by LowEndTalk offers and Japanese clue-only feeds (Hatena Bookmark IT, Qiita, Zenn), in v1.4.0 by the Korean Clien 알뜰구매 board parsed directly (it has no official RSS and no RSSHub/RSS-Bridge route), in v1.6.0 by vendor official announcement feeds (OpenAI/DeepMind/Google AI/Mistral/Qwen RSS), a Hacker News clue leg, Product Hunt's AI-filtered feed, and HF Daily Papers, in v1.7.0 by the Korean dev-community legs GeekNews (official Atom feed, clue) and OKKY (home-page latest list) — the same release removed the shopping-deal legs (ppomppu, Ruliweb, Slickdeals, HotUKDeals) as misaligned with the AI free-quota flow — and in v1.8.0 by three breakthrough legs for sources that looked unreachable: Lowyat (Malaysia, official RSS subdomain outside the forum's Cloudflare wall), Pantip (Thailand, room-level RSS), and Reddit r/developersIndia via the Arctic Shift third-party archive API (official RSS/API closed; shelf life to 2027-03). Every candidate is verified against the primary source, freshness-tested, deduplicated against a seen-file, and delivered with a short post draft that can be copied and published immediately.

## Features

- **Primary-source scan**: Hugging Face newest uploads, GitHub new repositories and releases, vendor official announcements, linux.do welfare board, and NodeLoc — no second-hand digests or daily roundups.
- **International legs (v1.3.0)**: LowEndBox deal feed, V2EX promotions-node feed, NodeSeek via its RSS mirror, Korean dev-community legs (Clien board HTML parse, GeekNews Atom clue feed, OKKY home-page latest list — all Korean-keyword-filtered incl. AI product names in Korean spelling), and Indonesian Telegram public channels via the login-free `t.me/s/` preview. Each leg is independently skippable (`--skip lowendbox,v2ex,nodeseek,clien,geeknews,okky,telegram`) and fails alone without stopping the round.
- **More international legs (v1.3.1)**: LowEndTalk offers RSS — Cloudflare blocks the scanner's local egress, so the leg reads a local cache refreshed every 30 min by an ops collector fetching from a Singapore egress (cache pattern mirrors the linux.do leg; direct fetch is only a fallback). Japanese clue-only feeds: Hatena Bookmark IT hotentry (RSS 1.0), Qiita popular items (Atom), Zenn (RSS) — topic-clue sources only; heat never counts as a hit, candidates still go through triage verification. Skippable via `--skip lowendtalk,hatena,qiita,zenn`.
- **Vendor + launch-surface legs (v1.6.0)**: official announcement RSS from OpenAI, DeepMind, Google AI, Mistral and Qwen (72h window; Anthropic/xAI/Meta/DeepSeek/Kimi publish no native feed and stay manual legs), Hacker News via the Algolia API with local phrase filtering (clue leg), Product Hunt's Atom feed filtered to AI + 48h, and HF Daily Papers by upvotes (clue-only). Skippable via `--skip vendor,hackernews,producthunt,hfpapers`.
- **Keyword scoring (HF)**: models and spaces candidates are scored by built-in positive/negative keyword weights to surface high-signal items first; `--no-score` restores time-order output. Score is a preliminary sort signal only — triage rules remain authoritative.
- **Seen-file deduplication**: `--seen <path>` loads a seen-file and marks already-reported links with `[seen]`, counting skipped items. File not found is treated as empty.
- **GitHub key-org watch**: built-in org list (openai, anthropics, google-deepmind, xai-org, meta-llama, mistralai, deepseek-ai, QwenLM, MoonshotAI) fetches the latest 3 repos per org; individual failures do not block the rest.
- **Transport flexibility**: core relies only on Python standard library; when `curl_cffi` is installed, it auto-enables Chrome TLS fingerprint impersonation for improved reachability.
- **Resilient by design**: single-source failures are reported and do not stop the round; the script exits 0 even when networks fail.

## Quick Start

```bash
# Install the skill
npx skills add erick-hj010/firsthand-watch

# Run a 2-hour lookback scan
python3 scripts/scan.py --hours 2
```

### Example output

Real excerpt from an actual run (2026-12-05, trimmed):

```
== HF newest models ==
- 2026-12-05T16:47:45.000Z  qrwdd/tetris-cnn  downloads=0 likes=0
- 2026-12-05T16:47:30.000Z  dogknowsAI/4c7f78200d49ab51  downloads=0 likes=0
- 2026-12-05T16:45:40.000Z  hello-aditya/cartesia-gujarati  downloads=0 likes=0

== GitHub repos created since 2026-12-05T14:48:05Z (best match) ==
- 2026-12-05T15:29:30Z  unixzii/virland  stars=12  A PoC for running Linux desktop apps on macOS as native windows.
- 2026-12-05T14:50:24Z  GoodBoyboy666/OpenVoWiFi  stars=7  An OMAPI-based WiFi Calling client

== linux.do welfare RSS (https://linux.do/c/welfare/36.rss) ==
- (on Cloudflare block, the scanner says so and the skill falls back to the stealth route — see references/sources.md)
```

Candidates are leads, not hits: every item is verified at the primary source and triaged before anything is reported.

## Install

```bash
npx skills add erick-hj010/firsthand-watch
```

Or clone this repo directly into your agent skills directory:

```bash
git clone https://github.com/erick-hj010/firsthand-watch.git ~/.skills/firsthand-watch
```

Core uses only Python standard library; `curl_cffi` auto-enables TLS fingerprint spoofing transport when installed.

## Structure

```
SKILL.md                        # Skill specification: workflow, hard rules, boundaries
references/sources.md           # Primary-source list, exact endpoints, fetch commands, known pitfalls
references/triage.md            # Admission criteria, claimability tiers, deduplication rules
scripts/scan.py                 # One-pass scan helper (core stdlib; curl_cffi transport when installed)
CHANGELOG.md                    # Version history (Keep a Changelog format)
examples/                       # Example files (seen-file format, etc.)
.github/workflows/              # CI workflows (scan-smoke smoke test)
```

## How it works (one round)

1. **Scan** all sources listed in `references/sources.md` — in order, without skipping any.
2. **Triage** every candidate against every condition in `references/triage.md`.
3. **Verify** each surviving hit back at the original post or official site.
4. **Deduplicate** against the seen-file (see `references/triage.md`).
5. **Deliver** up to 3 items ranked by breaking value, each with a ready-to-post draft. Deliver silently if nothing qualifies.

## License

MIT — see [LICENSE](./LICENSE) for details.

---

# firsthand-watch（一手源盯守搜索法）

给 AI agent 用的技能：盯一手源头抢 AI 快讯与免费窗口，核实后备好可直接发布的 X 帖子毛坯。速度以分钟计，不看二手聚合、日报、周报。

## 干什么

- **扫源**：Hugging Face 最新上传（含关键词打分）、GitHub 全网新仓 + 重点组织新仓、厂商官方公告、linux.do 福利区、NodeLoc 最新帖、国际源十一腿＋v1.6.0 四腿（厂商官方 feed、HN〈线索〉、Product Hunt、HF Papers〈线索〉）——只看一手，不看聚合与日报。
- **筛选**：真新（约 90 分钟内，或中文圈未传开的「次新」）、一手可核、非自家资产、领取门槛抓取不过滤、二次筛选定推送（免绑卡优先 / 绑卡但肥的标注「绑卡」推 TG / 绑卡不肥只记录 / 靠登录不了的社区账号才能领的跳过）。
- **去重**：seen 文件记已报事件，命中链接标 `[seen]` 并汇总计数。
- **交付**：标题＋事实＋抢先理由＋一手链接＋一份可直接发布的帖子草稿；无命中静默，不发空报。

## 安装

```bash
npx skills add erick-hj010/firsthand-watch
```

或把本仓克隆到你的 agent 技能目录：

```bash
git clone https://github.com/erick-hj010/firsthand-watch.git ~/.skills/firsthand-watch
```

核心仅用 Python 标准库；装有 curl_cffi 时自动启用 TLS 指纹伪装传输。

## 结构

```
SKILL.md                        # 技能正本：工作流、硬规矩、边界
references/sources.md           # 源头清单、确切入口、抓取命令与坑
references/triage.md            # 准入条件、领取门槛分档、去重规则
scripts/scan.py                 # 一轮扫描辅助脚本（核心 stdlib；curl_cffi 可选增强）
CHANGELOG.md                    # 版本历史（Keep a Changelog 格式）
examples/                       # 示例文件（seen 文件格式等）
.github/workflows/              # CI 工作流（scan-smoke 冒烟测试）
```

## 来历

这套方法来自一个每小时运行的一手快讯盯守任务的实战沉淀：包括福利 RSS 的正确地址、被墙时的备用抓取路线、自家资产误报的教训。

## License

MIT — 详见 [LICENSE](./LICENSE)。
