# 📥 安装教程 · revo-cursor-skin-v2

> 🖱️ **鼠标光标个性化定制程序**是一个 Agent Skill。只要你的 Agent 支持 `SKILL.md`（Agent Skills 标准），按下面任一方式把仓库装进技能目录即可。

---

## ✅ 安装前你需要

| 项目 | 要求 |
| --- | --- |
| 🤖 Agent | 支持 `SKILL.md` / Agent Skills（Claude Code、Codex、Cursor 等） |
| 🌐 网络 | 能访问 GitHub 即可 |
| 🔑 额外依赖 | **安装技能本身不需要 Python / Node / API Key** |
| 🛠️ 制作环境（真要做光标时才需要） | Windows 10 / 11；系统自带 .NET Framework `csc.exe`；Chrome 或 Edge；路线 P / 质检可选 Python 3 + `Pillow`、`numpy`、`scipy` |

---

## 🚀 四种安装方式（任选一种）

### 方式 A · 一行命令（npx skills）⚡

如果本机有 Node.js（自带 `npx`），在任意目录运行：

```bash
npx skills add shixintong-0508/revo-cursor-skin-v2
```

按提示选择要安装到的 Agent 与安装范围即可；想直接装到用户级（全局）可加 `-g`：

```bash
npx skills add shixintong-0508/revo-cursor-skin-v2 -g
```

> 该 CLI 已可识别本仓库中的 1 个技能：`revo-cursor-skin-v2`。

---

### 方式 B · 让 Agent 自己安装 🤖

复制下面这句话，发给支持装技能的 Agent：

> 请从 https://github.com/shixintong-0508/revo-cursor-skin-v2 安装技能 revo-cursor-skin-v2，目录名保持 revo-cursor-skin-v2 不变。

---

### 方式 C · git clone 手动安装 🧰

先确认你用的 Agent 的技能目录：

| Agent | 用户级技能目录 | 项目级技能目录 |
| --- | --- | --- |
| Claude Code | `~/.claude/skills/` | `.claude/skills/` |
| Codex | `~/.codex/skills/` | — |
| Cursor | `~/.cursor/skills/` | `.cursor/skills/` |
| 其他支持 `SKILL.md` 的 Agent | 它自己的 skills 目录 | — |

**Windows（PowerShell）示例**

```powershell
# Claude Code
git clone https://github.com/shixintong-0508/revo-cursor-skin-v2.git "$env:USERPROFILE\.claude\skills\revo-cursor-skin-v2"

# Codex
git clone https://github.com/shixintong-0508/revo-cursor-skin-v2.git "$env:USERPROFILE\.codex\skills\revo-cursor-skin-v2"

# Cursor
git clone https://github.com/shixintong-0508/revo-cursor-skin-v2.git "$env:USERPROFILE\.cursor\skills\revo-cursor-skin-v2"
```

**macOS / Linux 示例**

```bash
git clone https://github.com/shixintong-0508/revo-cursor-skin-v2.git ~/.claude/skills/revo-cursor-skin-v2
```

> ⚠️ **目录名必须是 `revo-cursor-skin-v2`**，与 `SKILL.md` 里的 `name` 一致；不要放成 `skills/revo-cursor-skin-v2/repo/` 这种多套一层的目录。
> 💡 不需要 git 历史可以用浅克隆：在命令里加 `--depth 1`。

---

### 方式 D · 下载 ZIP 安装（不用 git）📦

1. 打开仓库：https://github.com/shixintong-0508/revo-cursor-skin-v2
2. 点绿色的 **Code → Download ZIP**
3. 解压；把含 `SKILL.md` 的那一层文件夹重命名为 **`revo-cursor-skin-v2`**
4. 复制到对应 Agent 的技能目录（见方式 C 的表）
5. 重启 / 重新加载 Agent

最终目录结构应该像这样：

```text
<agent-skills-dir>/
└── revo-cursor-skin-v2/
    ├── SKILL.md
    ├── README.md
    ├── INSTALL.md
    ├── references/
    ├── scripts/
    └── assets/
```

---

## 🔍 验证是否安装成功

| 检查 | 做法 |
| --- | --- |
| 📁 目录结构 | 存在 `<skills>/revo-cursor-skin-v2/SKILL.md` |
| 🤖 Agent 能发现 | 重启后问 Agent「列出你可用技能」，或直接说「用 revo-cursor-skin-v2 做一个普通箭头样稿」 |
| 💻 Codex 调用 | 输入 `$revo-cursor-skin-v2` |
| ⚡ 快速测试 | 附一张参考图，说：「用 revo-cursor-skin-v2 把这张图做一个普通箭头样稿」 |

---

## 🗣️ 装好后怎么用

| 场景 | 你可以这样说 |
| --- | --- |
| 🎨 做一整套 | 「用这几张图做一套 12 日系赛璐璐光标」 |
| 🔍 指定画风 + 放大人物 | 「按这张设定图做 05 十字绣布贴风，人物放大到 1.5 倍」 |
| 🎯 校准热点 / 重打包 | 「把这套光标的第 04 枚热点校准一下，重新打包」 |
| 📝 写发布文案 | 「给这套光标写小红书笔记正文并做违禁词检测」 |

> 💡 第一次做整套时，建议附上 2–4 张能看清角色特征、服装、配色的参考图。

---

## 🔄 更新与卸载

| 操作 | 方法 |
| --- | --- |
| ⬆️ 更新（git 安装） | 进入技能目录运行 `git pull` |
| ⬆️ 更新（npx 安装） | 重新运行 `npx skills add shixintong-0508/revo-cursor-skin-v2`，或运行 `npx skills update` 按提示选择 |
| 🗑️ 卸载（git / ZIP 安装） | 删除技能目录里的 `revo-cursor-skin-v2` 文件夹，重启 Agent |
| 🗑️ 卸载（npx 安装） | 运行 `npx skills remove` 按提示选择 `revo-cursor-skin-v2` |

---

## ❓ 常见问题

| 问题 | 解决 |
| --- | --- |
| Agent 找不到这个技能 | 确认路径是 `<skills>/revo-cursor-skin-v2/SKILL.md`（不要多套一层目录）；重启 / 重新加载 Agent |
| 文件夹名可以换吗 | 不建议；目录名需要与 `SKILL.md` 里的 `name: revo-cursor-skin-v2` 一致 |
| 提示缺少依赖 / 无法构建 | 安装技能本身不需要任何依赖；完整构建看 [README.md](README.md) 的「环境要求」：Windows 10 / 11 + `csc.exe` + Chrome / Edge；路线 P 与质检脚本另需 Python 3 + `Pillow`、`numpy`、`scipy` |
| 需要 API Key 吗 | 不需要；生图使用宿主 Agent 自带的图像生成 / 编辑能力 |
| 会修改我的系统吗 | 技能只在授权目录读写；成品里的一键安装 / 还原程序由你手动双击运行，且只改当前用户的指针设置 |

---

## 💬 还有问题？

到仓库提 Issue：https://github.com/shixintong-0508/revo-cursor-skin-v2/issues