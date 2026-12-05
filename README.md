# firsthand-watch — First-Hand Source Watch

An AI-agent skill that monitors primary sources for breaking AI news and claimable free-tier offers, verifies every hit at the original source, and produces a ready-to-post X (Twitter) draft for each genuine find. Speed matters: everything here is measured in minutes, not hours — no second-hand digests, no daily roundups.

## Why it exists

By the time an item appears in a Chinese-language digest or daily roundup, it has already spread. This skill bypasses the noise by going straight to the source: Hugging Face newest uploads, GitHub new repositories and releases, vendor official announcements, linux.do welfare board, and NodeLoc. Every candidate is verified against the primary source, freshness-tested, deduplicated against a seen-file, and delivered with a short post draft that can be copied and published immediately.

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

Only Python standard library is required; no extra `pip install` needed.

## Structure

```
SKILL.md                  # Skill specification: workflow, hard rules, boundaries
references/sources.md     # Primary-source list, exact endpoints, fetch commands, known pitfalls
references/triage.md      # Admission criteria, claimability tiers, deduplication rules
scripts/scan.py           # One-pass scan helper (stdlib only)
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

- **扫源**：Hugging Face 最新上传、GitHub 新仓/新 Release、厂商官方公告、linux.do 福利区、NodeLoc——只看一手，不看聚合与日报。
- **筛选**：真新（约 90 分钟内，或中文圈未传开的「次新」）、一手可核、非自家资产、领取门槛分档（能领的优先 / 绑卡的标注作流量料 / 靠登录不了的社区账号才能领的跳过）。
- **去重**：seen 文件记已报事件，只报实质新进展。
- **交付**：标题＋事实＋抢先理由＋一手链接＋一份可直接发布的帖子草稿；无命中静默，不发空报。

## 安装

```bash
npx skills add erick-hj010/firsthand-watch
```

或把本仓克隆到你的 agent 技能目录：

```bash
git clone https://github.com/erick-hj010/firsthand-watch.git ~/.skills/firsthand-watch
```

仅用 Python 标准库，无需额外安装依赖。

## 结构

```
SKILL.md                  # 技能正本：工作流、硬规矩、边界
references/sources.md     # 源头清单、确切入口、抓取命令与坑
references/triage.md      # 准入条件、领取门槛分档、去重规则
scripts/scan.py           # 一轮扫描辅助脚本（仅用 Python 标准库）
```

## 来历

这套方法来自一个每小时运行的一手快讯盯守任务的实战沉淀：包括福利 RSS 的正确地址、被墙时的备用抓取路线、自家资产误报的教训。

## License

MIT — 详见 [LICENSE](./LICENSE)。
