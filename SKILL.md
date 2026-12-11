---
name: firsthand-watch
description: Watch first-hand sources (Hugging Face newest uploads, GitHub new repos/releases, OpenRouter new models, vendor official announcements, linux.do welfare board, NodeLoc, plus international legs: LowEndBox, LowEndTalk offers via a Singapore-egress cache, V2EX promotions node, NodeSeek RSS mirror, Korean dev-community legs (Clien board, GeekNews clue feed, OKKY latest list), Indonesian Telegram public channels, Japanese clue-only feeds (Hatena Bookmark IT, Qiita, Zenn), v1.6.0 vendor official feeds (OpenAI/DeepMind/Google AI/Mistral/Qwen RSS), Hacker News clue leg, Product Hunt AI-filtered feed, HF Daily Papers clue leg, and v1.8.0 breakthrough legs: Lowyat (MY) official RSS, Pantip (TH) room RSS, Reddit r/developersIndia via the Arctic Shift archive API) for breaking AI news and claimable free offers, verify each hit at the primary source, filter by freshness / claimability / not-already-spread, dedupe against a seen-file, and deliver each hit with a short ready-to-post X (Twitter) draft. Use when asked to monitor first-hand AI news, hunt unspread free API/VPS offers, prepare breaking-news post drafts, or run a recurring first-source watch.
---

## Summary

A skill for AI agents that monitors primary sources — Hugging Face newest uploads, GitHub new repositories and releases, OpenRouter new models, vendor official announcements, linux.do welfare board, NodeLoc, and international sources (LowEndBox, LowEndTalk offers, V2EX promotions node, NodeSeek, Clien, GeekNews, OKKY, Indonesian Telegram channels, Japanese clue-only feeds, vendor official feeds, Hacker News, Product Hunt, HF Daily Papers, Lowyat, Pantip, Reddit via Arctic Shift) — to surface breaking AI news and claimable free-tier offers faster than second-hand digests. Every candidate is verified at the original source, filtered against built-in triage rules (freshness, relevance, claimability, deduplication), and delivered with a short ready-to-post draft. It scans only first-hand sources, never logs in or posts on the user's behalf, and stays silent when there is nothing genuinely new to report.

# Firsthand Watch（一手源盯守搜索法）

目标只有一个：**比中文圈其他人先一步**发现一手 AI 消息与免费窗口，核实后备好可直接发布的帖子毛坯。速度以分钟计，不看二手聚合、日报、周报——能被搜索和日报收录的，都已经传开了。

## 工作流（一轮）

1. **扫源**：按 `references/sources.md` 的清单与确切入口逐个扫一遍（HF 最新上传、GitHub 新仓/新 Release、厂商官方公告、OpenRouter 新模型、linux.do 福利区、NodeLoc、国际源十四腿＋v1.6.0 四腿〈厂商官方 feed、HN 线索、Product Hunt、HF Papers 线索〉＋v1.8.0 突破三腿〈Lowyat 官方 RSS、Pantip 房间 RSS、Reddit 经 Arctic Shift 归档〉，其中日本三源为线索源、只作话题线索）。入口与命令以该文件为准，不要凭记忆拼 URL。
2. **初筛**：只留同时满足 `references/triage.md` 全部条件的条目（真新、对口、一手可核、非自家资产、领取门槛分档合格）。
3. **回源核实**：每条必须回到原帖/官网核对发布时间、额度、门槛与有效期；二手转述不作数。传闻标「未证实/传闻」。
4. **去重**：对照 seen 文件（见 triage.md），已报事件不重复报；只有实质新进展才可再报并标明。
5. **交付**：每条按固定格式交付：⚡一句话标题 / 发生了什么（只写核实过的事实）/ 为什么值得抢 / 一手源链接 / 一份可直接复制发布的帖子草稿（短、断行、关键数字突出、链接放最后）。无真命中就静默，不发空报。每轮最多 3 条，按抢先价值排序，最值得先发的标「先发这条」。

## 硬规矩

- **只报一手**：来源必须是发布者本人（厂商官方、模型作者、福利原帖）。聚合站、日报、搬运帖只作线索，必须回源核实后才算数。
- **先对照自家资产**：报之前先核对操作者自己在用的服务/基建清单——自家在用的东西既不报、也不写成帖子（曾把自家在用的代理基建误报成一手消息，这是立规的教训）。
- **领取门槛：抓取不过滤，二次筛选定推送**（详见 triage.md，2026-12-11 用户令）：抓取与记录阶段绑卡与否不作过滤，候选照常核实记 seen；报/推环节二次筛选——免绑卡能领的优先，绑卡但比较肥的推 TG 并标注「绑卡」，绑卡又不肥的只记录不推。操作者本人领取仍以不绑卡为主，绑卡类是流量料、不默认替操作者申。必须靠某个登录不了的社区账号（如 linux.do）才能领的直接跳过。厂商级突发按新闻报，不受此限。
- **数字要标出处等级**：厂商/作者自报的性能与额度是「自报」，不是第三方验证，交付时必须点明。
- **中转站不进推送**：API 中转站类候选（开业/倍率/送额度）记录与核实照常，但不进入 TG 推送（详见 triage.md「推送拦截」，2026-12-10 用户令）。
- **覆盖缺口要明说**：某个源本轮读不到（如被墙、接口空返回），先换备用路线补上；补不上就在交付里说明缺口范围与时长，不许假装扫全了。

## 边界

- 只报信＋备毛坯，不代发帖、不登录或操作操作者的社交账号。
- 不花钱、不注册、不绑卡（盯守本身不做领取动作；领取是另一件经授权的事）。
- 涉及敏感样本的公开帖只走「发帖版规格」，不带露点内容。

## 文件

- `references/sources.md` — 源头清单、确切入口、抓取命令与已知坑
- `references/triage.md` — 准入条件、领取门槛分档、去重规则
- `scripts/scan.py` — 一轮扫描的辅助脚本（HF 最新模型/Space、GitHub 新仓、OpenRouter、福利 RSS、NodeLoc、国际源十四腿＋厂商/HN/Product Hunt/HF Papers 四腿拉取；LowEndTalk 腿读运维侧 SG 出口采集缓存，见 sources.md 第 8、9 节）
