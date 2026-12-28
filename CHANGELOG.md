# 更新日志

## v2.0.0 — 2026-12-28

- 技能更名为 `revo-cursor-skin-v2`，内部品牌标识统一为 `Revo`（安装器、方案名前缀、临时目录前缀）。
- `SKILL.md` 精简为入口导航：阅读路径、开工确认、画风表、箭头设计、核心工作流 checklist、硬门禁 G1–G12、安全与权限边界（8 条）、交付说明、参考文件地图、维护约定；体积约减半。
- `references/` 按任务拆分为专题文档：`workflow` / `enlarge` / `layered-compose` / `hotspot-and-qa` / `overrides` / `deliverables` / `troubleshooting` / `cases`，并保留 `production.md` 作为旧编号对照表。
- 新增路线 P 操作手册 `layered-compose.md`：图集提示词硬约束、切抠与清影、斜轴三核门禁、`face_table`、槽位起步参数、徽章窗参数、build 前四查。
- 新增 `scripts/check_docs.py`：frontmatter、相对链接、文档规模、控制字符、重复编号（含中文序号）与发布卫生自检。
- 修复旧文档的控制字符损坏、重复编号与若干悬空引用；补全试用页主题、药瓶平替等遗漏规则。
- 文案合规模块随仓库发布：词库 346 条、14 组自测；文档与案例全部匿名化。
- `README.md` 新增「为什么选它（和同类方案的差异）」与英文 Why 段：按 16 画风、原创箭头设计、17 角色全规格、固定画布分层合成、可验证 QA、六件套交付与内置合规整理差异点，并注明适用边界。
- `README.md` 结构改版：加入 30 秒速览、16 种画风速览、两条人物路线、17 枚光标规格、六件套交付物、质量与验收速览等表格，全篇补充 emoji 分区与要点标记。
- 中文显示名改为「鼠标光标个性化定制程序」：同步更新 `README.md`、`SKILL.md`、`agents/openai.yaml`、`assets/studio.html`、`assets/CursorSetup.cs` 与 `assets/使用说明.txt`。
- 新增 `INSTALL.md` 安装教程（npx skills / Agent 自动安装 / git clone / ZIP + 验证 / 更新 / 卸载 / 常见问题），并在 `README.md` 首屏加「🚀 快速安装」入口。

## 更早

- v1：完成 16 画风、17 枚光标、六件套物料与人物固定画布分层合成的首版能力（内部迭代，不对外发布）。