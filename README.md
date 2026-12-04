# firsthand-watch（一手源盯守搜索法）

一个给 AI agent 用的技能：盯一手源头抢 AI 快讯与免费窗口，核实后备好可直接发的 X 帖子毛坯。

## 它干什么

- **扫源**：Hugging Face 最新上传、GitHub 新仓/新 Release、厂商官方公告、linux.do 福利区、NodeLoc——只看一手，不看聚合与日报。
- **筛选**：真新（约 90 分钟内，或中文圈未传开的「次新」）、一手可核、非自家资产、领取门槛分档（能领的优先 / 绑卡的标注作流量料 / 靠登录不了的社区账号才能领的跳过）。
- **去重**：seen 文件记已报事件，只报实质新进展。
- **交付**：标题＋事实＋抢先理由＋一手链接＋一份按操作者本人文风写的帖子毛坯；无命中静默，不发空报。

## 安装

```bash
npx skills add <owner>/firsthand-watch
```

或把本仓克隆到你的 agent 技能目录（如 `~/workspace/custom-skills/firsthand-watch/`）。

## 结构

```
SKILL.md                  # 技能正本：工作流、硬规矩、边界
references/sources.md     # 源头清单、确切入口、抓取命令与坑
references/triage.md      # 准入条件、领取门槛分档、去重规则
references/draft-style.md # 毛坯文风（断行短帖版式）与模板分类
scripts/scan.py           # 一轮扫描辅助脚本（仅用 Python 标准库）
```

## 来历

这套方法来自一个每小时运行的一手快讯盯守任务的实战沉淀：包括福利 RSS 的正确地址、被墙时的备用抓取路线、自家资产误报的教训、以及对照号主本人已发帖定版的毛坯文风。
