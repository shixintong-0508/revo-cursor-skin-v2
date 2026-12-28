# production.md（旧入口：已拆分，仅保留旧编号对照）

> **本文件不再承载规则。** 2026-12-28 起《制作与验收》已拆成专题文档，由 [`SKILL.md`](../SKILL.md) 的「阅读路径」直接指向；旧文里的章节号 / J 编号按下表换算。请勿在本文件追加内容。

| 要做的事 | 去哪里读 |
| --- | --- |
| 建工程 / 出图 / build / 常规验收 / Win11 装机实测经验 | [workflow.md](workflow.md) |
| 人物放大、残缺修复、17 枚 `fix` 映射、路线 P / R、胸像窗 | [enlarge.md](enlarge.md) |
| 路线 P 脚本 `compose_bust_layered.py` 操作、斜轴门禁、`face_table`、起步参数、徽章窗、build 前四查 | [layered-compose.md](layered-compose.md) |
| 热点校准、`qa_audit.py`、Pin / nearest / 柔边门禁、五图标与细节板、交付前清单 | [hotspot-and-qa.md](hotspot-and-qa.md) |
| 动态动画与画风覆盖钩子（override）、`reviewedDiagonals` | [overrides.md](overrides.md) |
| 六件套物料、竞品参考、合规、成品级验收、同步重推 | [deliverables.md](deliverables.md) |
| PowerShell / Chrome / 脚本避坑、耗时审计、长任务节奏 | [troubleshooting.md](troubleshooting.md) |
| 历史批次复盘与可复用参数（旧 J-1 ~ J-12 全文） | [cases.md](cases.md) |
| 违禁词 / 敏感词词表与平替 | [compliance/rules.md](compliance/rules.md)、[compliance/substitution-table.md](compliance/substitution-table.md) 等（原目录未变） |

## 旧章节 / 旧编号 → 新位置

| 旧位置（原 production.md） | 新位置 |
| --- | --- |
| 选择交付方式 · 旧工程的编号 · 依据图片建工程 · Windows 本地自动制作 · 逐张出图 · 验收与修复 · 小红书宣传图 · Windows 11 装机实测经验 | [workflow.md](workflow.md) 同名章节 |
| 每版发布物料（六件套）制作法 | [deliverables.md](deliverables.md) 一 |
| 竞品参考封面与正文 | [deliverables.md](deliverables.md) 二；原文「无头 Chrome 渲染的坑」移入 [troubleshooting.md](troubleshooting.md) 三 |
| 人物放大… A 失败路线 / B 17 枚映射 / C 胸像窗 / D-Compose / D 单格重绘 | [enlarge.md](enlarge.md) 同名 A–D |
| E. 热点重置与重校闭环 · F. `qa_audit.py` 深度自检 | [hotspot-and-qa.md](hotspot-and-qa.md) 一 / 二 |
| G. 六件套同步、成品级验收与重推 | [deliverables.md](deliverables.md) 三 |
| H-1 定制覆盖钩子 · H-2 `reviewedDiagonals` | [overrides.md](overrides.md) 1–5 |
| H-3 PowerShell 纪律 · H-4 长任务沟通节奏 | [troubleshooting.md](troubleshooting.md) 一 / 七 |
| J-1 时间审计 · J-5 代码防错 · J-6.1 耗时复盘 · J-7 #5 · J-9a #5 · J-10 #4 · J-12 #3 | 规则进 [troubleshooting.md](troubleshooting.md)；原始记录见 [cases.md](cases.md) |
| J-2 合成脚本用法 · J-3 `fix`/job 要点 · J-5 路线前置裁决 · J-6.2 / J-6.3 切符号与 SOP · J-7 / J-8 / J-9 / J-10 / J-11 / J-12 的规则 | [layered-compose.md](layered-compose.md) |
| J-4 六件套重出 / 合规速查 · J-6b 外部敏感词边界 · J-8 #5/#6 · J-9a #4 钢笔对位 · J-10 #5 · J-11 #4 | [deliverables.md](deliverables.md) 四 / 五 |
| J-8 #4 · J-9b #3 · J-11 #3 动态 override | [overrides.md](overrides.md) 4 |
| J-7 / J-8 / J-9 / J-10 / J-11 / J-12 原始复盘全文（旧编号保留） | [cases.md](cases.md)：原重复的 J-6 拆为 **J-6a**（某批耗时复盘）/ **J-6b**（外部敏感词边界）；原重复的 J-9 拆为 **J-9a** / **J-9b**（两批三画风复盘） |

> **维护约定**：新增复盘写进 `cases.md` 末尾；新的通用规则改到对应专题文档；`SKILL.md` 只保留入口导航、核心流程、硬门禁与安全边界，不再往里堆长段落。改完文档跑 `python "<技能目录>/scripts/check_docs.py"` 自检链接、控制字符与规模。