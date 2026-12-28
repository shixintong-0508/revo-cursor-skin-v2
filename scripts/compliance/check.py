#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""违禁词 / 敏感词离线检测器（小红书 + 抖音文案）
用法：
  python check.py 文案.md
  python check.py 文案.md --strict          # 连同「慎用」也报
  python check.py 文案.md --json            # 机器可读
  python check.py 文案.md --allow 某专有名词,后台   # 人工确认的误报白名单
退出码：命中「禁用」或「敏感」为 1，干净为 0。
词库：同目录 lexicon.tsv（term / level / scope / category / reason / substitute）。
"""
import argparse
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
LEXICON = HERE / "lexicon.tsv"
LEVEL_ORDER = {"禁用": 3, "敏感": 2, "慎用": 1}
SEP = r"[\s\u200b\u200c\u200d\u2060\ufeff·•・.\-_*~|/]*"


def load_lexicon():
    rows = []
    with open(LEXICON, encoding="utf-8") as f:
        header = f.readline().rstrip("\n").split("\t")
        for line in f:
            if not line.strip():
                continue
            parts = line.rstrip("\n").split("\t")
            parts += [""] * (len(header) - len(parts))
            row = dict(zip(header, parts))
            if row["level"] not in LEVEL_ORDER:
                continue
            term = row["term"].strip()
            if not term:
                continue
            if len(term) == 1:
                pattern = re.escape(term)
            else:
                pattern = SEP.join(re.escape(ch) for ch in term)
            row["regex"] = re.compile(pattern, re.IGNORECASE)
            row["length"] = len(term)
            rows.append(row)
    # 长词优先，避免「最高」又被「高」类单字重复命中
    rows.sort(key=lambda r: (-r["length"], -LEVEL_ORDER[r["level"]]))
    return rows


def scan(text, lexicon, allow=(), strict=False):
    hits = []
    for row in lexicon:
        if row["level"] == "慎用" and not strict:
            continue
        if row["term"] in allow:
            continue
        for m in row["regex"].finditer(text):
            start, end = m.span()
            if end == start:
                continue
            hits.append({
                "start": start, "end": end, "match": m.group(0),
                "term": row["term"], "length": row["length"], "level": row["level"], "scope": row["scope"],
                "category": row["category"], "reason": row["reason"],
                "substitute": row["substitute"],
            })
    # 同一段文字被长词与短词同时命中时，保留更长/更重的那个
    hits_killed = set()
    for i, a in enumerate(hits):
        for j, b in enumerate(hits):
            if i == j:
                continue
            if b["start"] <= a["start"] and a["end"] <= b["end"]:
                if b["length"] > a["length"] or (b["length"] == a["length"] and LEVEL_ORDER[b["level"]] > LEVEL_ORDER[a["level"]]):
                    hits_killed.add(i)
                    break
    kept = [h for i, h in enumerate(hits) if i not in hits_killed]
    kept.sort(key=lambda h: (h["start"], -h["length"]))
    for h in kept:
        h["line"] = text.count("\n", 0, h["start"]) + 1
        s = max(0, h["start"] - 12)
        e = min(len(text), h["end"] + 12)
        h["snippet"] = text[s:e].replace("\n", " ").strip()
    return kept


def main():
    ap = argparse.ArgumentParser(description="小红书 / 抖音违禁词·敏感词离线检测")
    ap.add_argument("files", nargs="+", help="待检测文本文件（UTF-8）")
    ap.add_argument("--strict", action="store_true", help="把「慎用」词也计入报告")
    ap.add_argument("--json", action="store_true", help="输出 JSON")
    ap.add_argument("--allow", default="", help="误报白名单，逗号分隔")
    args = ap.parse_args()
    allow = {x.strip() for x in args.allow.split(",") if x.strip()}
    lexicon = load_lexicon()
    report = {}
    bad = 0
    for fp in args.files:
        p = Path(fp)
        text = p.read_text(encoding="utf-8")
        hits = scan(text, lexicon, allow=allow, strict=args.strict)
        report[str(p)] = hits
        if any(h["level"] in ("禁用", "敏感") for h in hits):
            bad += 1
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        for fp, hits in report.items():
            print(f"=== {fp}：命中 {len(hits)} 处 ===")
            if not hits:
                print("  干净：未命中禁用 / 敏感词。")
            for h in hits:
                print(f"  [{h['level']}·{h['category']}] {h['term']}  (第{h['line']}行)  上下文：…{h['snippet']}…")
                print(f"      原因：{h['reason']}  → 平替：{h['substitute']}")
        print(f"\n合计：{len(report)} 个文件，{bad} 个文件仍有禁用/敏感词。")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())