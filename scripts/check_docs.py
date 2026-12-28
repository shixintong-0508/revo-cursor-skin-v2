#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""revo-cursor-skin-v2 文档完整性自检（只用标准库，改完 SKILL.md / references 后跑一次）。

检查项：
  1. SKILL.md frontmatter：name 与目录同名、description 非空且 ≤1024 字符、无 XML 标签。
  2. 全部 .md 的相对链接（含 ../SKILL.md、锚点、子目录）都能落到真实文件。
  3. 文档规模：SKILL.md ≤500 行（Anthropic 建议）、≤24KB；超长单行预警（≥600 字符的墙段）。
  4. 文本文件控制字符（\\x00-\\x08 \\x0b-\\x1f \\x7f 等，历史事故：\\f/\\t 吞字母）。
  5. 重复编号：同一文件里重复的 `### J-n` / `### H-n` 标题、重复同名二级标题、重复中文序号（一、二、…）。
  6. 发布卫生：全库不得出现历史项目名 / 外部平台名等痕迹词（写入前拼接，避免本脚本自身命中）。
退出码：0 全部通过（可有 WARN）；1 有 FAIL。
"""
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")

SKILL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILL_MD = os.path.join(SKILL, "SKILL.md")
MD_EXT = (".md",)
TEXT_EXT = (".md", ".py", ".cs", ".cjs", ".html", ".json", ".txt", ".yaml", ".yml")
SKIP_DIRS = {"__pycache__", ".git"}

fails, warns, infos = [], [], []


def read(p):
    with open(p, "r", encoding="utf-8") as f:
        return f.read()


def fail(msg):
    fails.append(msg)


def warn(msg):
    warns.append(msg)


def info(msg):
    infos.append(msg)


def rel(p):
    return os.path.relpath(p, SKILL).replace("\\", "/")


# ---------- 1. frontmatter ----------
skill_text = read(SKILL_MD)
m = re.match(r"^---\n(.*?)\n---\n", skill_text, re.S)
if not m:
    fail("SKILL.md 缺少 YAML frontmatter")
else:
    fm = m.group(1)
    name = re.search(r"^name:\s*(.+)$", fm, re.M)
    desc = re.search(r"^description:\s*(.+)$", fm, re.M)
    folder = os.path.basename(SKILL)
    if not name or name.group(1).strip() != folder:
        fail(f"frontmatter name 应为 {folder!r}，实际 {name.group(1).strip() if name else None!r}")
    if not desc or not desc.group(1).strip():
        fail("frontmatter description 为空")
    else:
        d = desc.group(1).strip()
        if len(d) > 1024:
            fail(f"description 超长：{len(d)} > 1024 字符")
        if "<" in d or ">" in d:
            fail("description 含 XML 标签字符 < >")
        info(f"frontmatter OK：name={folder}, description={len(d)} 字符")

# ---------- 2. markdown links ----------
md_files = []
for root, dirs, files in os.walk(SKILL):
    dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
    for fn in files:
        if fn.lower().endswith(MD_EXT):
            md_files.append(os.path.join(root, fn))

link_re = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")
total_links = 0
for p in md_files:
    s = read(p)
    base = os.path.dirname(p)
    for mm in link_re.finditer(s):
        t = mm.group(1).strip()
        if not t or t.startswith(("http://", "https://", "mailto:", "#", "mem://")):
            continue
        t = t.split("#")[0]
        total_links += 1
        target = os.path.normpath(os.path.join(base, t))
        if not os.path.exists(target):
            fail(f"断链：{rel(p)} -> {mm.group(1)}")
info(f"markdown 相对链接 {total_links} 条，覆盖 {len(md_files)} 个 md 文件")

# SKILL.md 里引用的 references/ 与 scripts/ 路径必须存在
for mm in re.finditer(r"`((?:references|scripts|assets)/[^`\s]+)`", skill_text):
    t = mm.group(1).rstrip("/")
    if "*" in t or "<" in t:
        continue
    if not os.path.exists(os.path.join(SKILL, t)):
        fail(f"SKILL.md 反引号路径不存在：{t}")

# ---------- 3. 规模 ----------
sk_lines = skill_text.split("\n")
sk_bytes = os.path.getsize(SKILL_MD)
info(f"SKILL.md：{len(sk_lines)} 行 / {sk_bytes} 字节")
if len(sk_lines) > 500:
    fail(f"SKILL.md 超过 500 行（{len(sk_lines)} 行）：把细节移入 references/")
if sk_bytes > 24 * 1024:
    warn(f"SKILL.md 偏大（{sk_bytes} 字节 > 24KB）：考虑继续下放细节")
for i, l in enumerate(sk_lines, 1):
    if len(l) >= 600:
        warn(f"SKILL.md 第 {i} 行超过 600 字符（{len(l)}），建议拆成列表/表格")
for p in md_files:
    if p == SKILL_MD:
        continue
    sz = os.path.getsize(p)
    ln = read(p).count("\n") + 1
    info(f"{rel(p)}：{ln} 行 / {sz} 字节")
    if sz > 60 * 1024:
        warn(f"{rel(p)} 超过 60KB：考虑拆分为独立专题")

# ---------- 4. 控制字符 ----------
bad_ctrl = []
for root, dirs, files in os.walk(SKILL):
    dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
    for fn in files:
        if not fn.lower().endswith(TEXT_EXT):
            continue
        p = os.path.join(root, fn)
        raw = open(p, "r", encoding="utf-8", errors="replace").read()
        for i, ch in enumerate(raw):
            o = ord(ch)
            if (o < 32 and ch not in ("\n", "\t")) or o == 127:
                line = raw.count("\n", 0, i) + 1
                bad_ctrl.append((rel(p), line, hex(o)))
if bad_ctrl:
    for x in bad_ctrl[:20]:
        fail(f"控制字符：{x[0]} 第 {x[1]} 行 {x[2]}")
else:
    info("文本文件无异常控制字符")

# ---------- 5. 重复编号 / 重复标题 ----------
for p in md_files:
    lines = read(p).split("\n")
    seen_j, seen_h, seen2 = {}, {}, {}
    for i, l in enumerate(lines, 1):
        mj = re.match(r"^#{2,4}\s+(?:旧\s*)?(J-\d+[ab]?)[\s.｜:]", l)
        if mj:
            k = mj.group(1)
            if k in seen_j:
                fail(f"{rel(p)} 重复编号 {k}：第 {seen_j[k]} 行与第 {i} 行")
            seen_j[k] = i
        mh = re.match(r"^#{2,4}\s+(H-\d+)", l)
        if mh:
            k = mh.group(1)
            if k in seen_h:
                fail(f"{rel(p)} 重复编号 {k}：第 {seen_h[k]} 行与第 {i} 行")
            seen_h[k] = i
        m2 = re.match(r"^##\s+(.+)$", l)
        if m2:
            k = m2.group(1).strip()
            if k in seen2:
                fail(f"{rel(p)} 重复二级标题「{k}」：第 {seen2[k]} 行与第 {i} 行")
            seen2[k] = i

# ---------- 6. 发布卫生 ----------
PUBLISH_TOKENS = ["yt" + "-cursor-skin", "YT" + "-Cursor-Skin", "Dou" + "bao", "dou" + "bao",
                  "new" + "-chat", "banned" + "-word", "human" + "-signal", "case-cursor" + "-skin"]
for root, dirs, files in os.walk(SKILL):
    dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
    for fn in files:
        if not fn.lower().endswith(TEXT_EXT):
            continue
        p = os.path.join(root, fn)
        raw = open(p, "r", encoding="utf-8", errors="replace").read()
        for tok in PUBLISH_TOKENS:
            if tok in raw:
                fail(f"发布卫生：{rel(p)} 含历史/平台痕迹词 {tok!r}")

# ---------- 7. 中文序号重复 ----------
for p in md_files:
    seen_cn = {}
    for i, l in enumerate(read(p).split("\n"), 1):
        mm = re.match(r"^#{2,3}\s+([一二三四五六七八九十]{1,3})、", l)
        if mm:
            k = mm.group(1)
            if k in seen_cn:
                fail(f"{rel(p)} 重复中文序号「{k}、」：第 {seen_cn[k]} 行与第 {i} 行")
            seen_cn[k] = i

# ---------- 输出 ----------
for x in infos:
    print("INFO  " + x)
for x in warns:
    print("WARN  " + x)
for x in fails:
    print("FAIL  " + x)
print(f"\ncheck_docs: {'PASS' if not fails else 'FAIL'} ({len(fails)} fail, {len(warns)} warn)")
sys.exit(0 if not fails else 1)