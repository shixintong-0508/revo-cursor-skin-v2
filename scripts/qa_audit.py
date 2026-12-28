#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
revo-cursor-skin-v2 成品深度自检与胸像补图工具（Python 3 + Pillow + numpy）。

为什么需要它：Studio 构建 PASS 只校验文件格式、帧数、尺寸档与「Windows 读回热点 == 文件热点」，
不校验热点下方是不是透明像素，也不会检查放大后人物是否被切缺。本脚本补这两层：

  1) audit：解析 13 个 .cur 与 4 个 .ani（全部 icon 帧），逐尺寸解码内嵌 DIB/PNG，
     检查热点像素 3×3 邻域 alpha 是否实心；核对 17 张透明 PNG；可选核对交付 ZIP；
     并输出 32px / 48px 真实位图最近邻放大（浅底/深底）+ 红框热点位置对照图（需用 Read 目检人物完整性）。
  2) bust：把透明胸像切片做成「圆形徽章柔边胸像窗」（用于 F0 人员选择 / F2 忙碌）或
     「完整像素零裁剪透明补方」（用于 F4 精确选择），避免方框硬切翅膀/发团/长发。

用法：
  python qa_audit.py audit "<run目录|风格目录>" [--zip "<成品zip>"] [--out "<对照图前缀.png>"]
  python qa_audit.py bust "<胸像切片.png>" "<输出.png>" --mode circle [--size 768] [--rfrac 0.465] [--wfrac 1.0] [--top-frac 0.06]
  python qa_audit.py bust "<胸像切片.png>" "<输出.png>" --mode square [--size 768] [--margin 1.14] [--preview "<预览.png>"]
"""
import argparse
import io
import json
import os
import struct
import sys
import zipfile

import numpy as np
from PIL import Image, ImageDraw, ImageFont

LABELS = '正常选择 帮助选择 后台运行 忙碌 精确选择 文本选择 手写输入 不可用 垂直调整 水平调整 对角调整一 对角调整二 移动 候选选择 链接选择 位置选择 人员选择'.split()
KEYS = 'Arrow Help AppStarting Wait Crosshair IBeam Pen No SizeNS SizeWE SizeNWSE SizeNESW SizeAll UpArrow Hand Pin Person'.split()
STATIC_SIZES = [32, 48, 64, 96, 128]
ANI_SIZES = [32, 48, 64, 128]


def load_font(size, bold=False):
    candidates = [
        r'C:\Windows\Fonts\msyhbd.ttc' if bold else r'C:\Windows\Fonts\msyh.ttc',
        r'C:\Windows\Fonts\simhei.ttf',
    ]
    for p in candidates:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except OSError:
                pass
    return ImageFont.load_default()


def decode_cur(cur_bytes):
    """返回 (count, frames)，frames 每项为 dict(w,h,hx,hy,rgba ndarray)。"""
    if len(cur_bytes) < 6:
        raise ValueError('文件过短，不是有效 CUR')
    res, ctype, count = struct.unpack_from('<HHH', cur_bytes, 0)
    if res != 0 or ctype != 2 or count < 1:
        raise ValueError(f'CUR 头错误 reserved={res} type={ctype} count={count}')
    frames = []
    for i in range(count):
        wb, hb, cc, rsv, hx, hy, nbytes, off = struct.unpack_from('<BBBBHHII', cur_bytes, 6 + 16 * i)
        if off + 8 > len(cur_bytes):
            raise ValueError(f'第 {i} 档图像偏移越界')
        blob = cur_bytes[off:off + nbytes]
        if blob[:8] == b'\x89PNG\r\n\x1a\n':
            im = Image.open(io.BytesIO(blob)).convert('RGBA')
            w, h = im.size
            arr = np.array(im)
        else:
            bi_size, bi_w, bi_h2, planes, bpp, comp = struct.unpack_from('<IiiHHI', blob, 0)
            if bi_size < 40 or comp != 0:
                raise ValueError(f'第 {i} 档不支持的 DIB 头 size={bi_size} comp={comp}')
            w = bi_w
            h = bi_h2 // 2 if bi_h2 > 0 else abs(bi_h2)
            palette = 0 if bpp == 32 else ((2 ** bpp) * 4 if bpp <= 8 else 0)
            px0 = bi_size + palette
            stride = ((w * bpp + 31) // 32) * 4
            if bpp != 32:
                raise ValueError(f'第 {i} 档期望 32bpp DIB，实际 {bpp}bpp')
            need = px0 + stride * h
            if len(blob) < need:
                raise ValueError(f'第 {i} 档像素区不完整 len={len(blob)} need={need}')
            raw = np.frombuffer(blob, dtype=np.uint8, count=stride * h, offset=px0).reshape(h, stride)
            bgra = raw[:, :w * 4].reshape(h, w, 4)[::-1]  # 行倒序
            arr = bgra[:, :, [2, 1, 0, 3]].copy()  # BGRA -> RGBA
            # 若该档无 AND 掩码且 alpha 全 0，按旧 XOR 处理（本技能产出恒带 alpha）
        if hx >= w or hy >= h:
            raise ValueError(f'第 {i} 档热点 ({hx},{hy}) 超出 {w}x{h}')
        frames.append({'w': w, 'h': h, 'hx': hx, 'hy': hy, 'arr': arr})
    return count, frames


def iter_ani_curs(ani_bytes):
    if len(ani_bytes) < 12 or ani_bytes[:4] != b'RIFF' or ani_bytes[8:12] != 'ACON'.encode():
        raise ValueError('不是有效 ANI(RIFF/ACON) 文件')
    icons = []

    def walk(buf, start, end):
        pos = start
        while pos + 8 <= end:
            cid = buf[pos:pos + 4]
            (size,) = struct.unpack_from('<I', buf, pos + 4)
            d0 = pos + 8
            d1 = d0 + size
            if d1 > end:
                break
            if cid == b'icon':
                icons.append(buf[d0:d1])
            elif cid == b'LIST' and buf[d0:d0 + 4] == b'fram':
                walk(buf, d0 + 4, d1)
            pos = d1 + (size % 2)

    walk(ani_bytes, 12, len(ani_bytes))
    if not icons:
        raise ValueError('ANI 内未找到 icon 光标帧')
    return icons


def check_frame_alpha(label, size_name, fr):
    arr = fr['arr']
    hx, hy = fr['hx'], fr['hy']
    a = arr[:, :, 3]
    ca = int(a[hy, hx])
    y0, y1 = max(0, hy - 1), min(fr['h'], hy + 2)
    x0, x1 = max(0, hx - 1), min(fr['w'], hx + 2)
    ma3 = int(a[y0:y1, x0:x1].max())
    ok = ma3 >= 128
    return ok, ca, ma3


def find_pack_dirs(root):
    found = set()
    if os.path.isdir(os.path.join(root, '光标')):
        found.add(os.path.abspath(root))
    for cur, dirs, _ in os.walk(root):
        depth = os.path.relpath(cur, root).count(os.sep)
        if depth >= 5:
            dirs[:] = []
            continue
        dirs[:] = [d for d in dirs if d not in ('qa', '透明图片', '封面设计') and not d.startswith('run-')]
        if os.path.basename(cur) == '光标':
            if any(f.lower().endswith('.cur') for f in os.listdir(cur)):
                found.add(os.path.abspath(os.path.dirname(cur)))
            dirs[:] = []
    return sorted(found)


def font_for_label_size(n):
    return load_font(n, True)


def draw_hot_box(draw, x0, y0, scale, fr):
    hx, hy = fr['hx'], fr['hy']
    x_a = x0 + hx * scale - 2
    y_a = y0 + hy * scale - 2
    x_b = x0 + (hx + 1) * scale + 2
    y_b = y0 + (hy + 1) * scale + 2
    draw.rectangle([x_a, y_a, x_b, y_b], outline=(235, 28, 36), width=3)


def render_sheets(cards, out_base, pack_label):
    stem, ext = os.path.splitext(out_base)
    if not ext:
        ext = '.png'
    written = []
    for page_idx in range(0, len(cards), 9):
        chunk = cards[page_idx:page_idx + 9]
        W, H = 1980, 1400
        canvas = Image.new('RGBA', (W, H), (255, 255, 255, 255))
        dr = ImageDraw.Draw(canvas)
        title = (f'{pack_label} 实机位图与热点自检（第 {page_idx // 9 + 1}/{(len(cards) + 8) // 9} 页） | '
                 f'每卡上排=32px×4倍、下排=48px×4倍；每对左浅底右深底；红框=CUR登记的热点像素')
        dr.text((20, 14), title, fill=(25, 35, 58), font=load_font(25, True))
        for k, card in enumerate(chunk):
            col, row = k % 3, k // 3
            cx, cy = 10 + col * 656, 56 + row * 444
            dr.rectangle([cx, cy, cx + 648, cy + 432], fill=(252, 252, 254), outline=(205, 212, 224), width=2)
            dr.text((cx + 14, cy + 8), card['title'], fill=(20, 30, 52), font=load_font(25, True))
            # 左：384 预览缩略图（浅底）
            thumb_bg = Image.new('RGBA', (176, 176), (238, 241, 247, 255))
            thumb_bg.alpha_composite(card['thumb384'])
            canvas.alpha_composite(thumb_bg, (cx + 16, cy + 50))
            # 32px 与 48px：各取第 0 帧（静态/动画首帧）放大 4 倍
            for row_i, (sz, yoff, tag) in enumerate([(32, 44, '32px'), (48, 202, '48px')]):
                fr = card['frames32' if sz == 32 else 'frames48']
                side = sz * 4
                for j, (bgc, bname) in enumerate([((243, 245, 250), '浅'), ((30, 36, 52), '深')]):
                    x0 = cx + 214 + j * 148 if sz == 32 else cx + 214 + j * 200
                    sw = Image.new('RGBA', (side, side), bgc + (255,))
                    im = Image.fromarray(fr['arr'], 'RGBA').resize((side, side), Image.Resampling.NEAREST)
                    sw.alpha_composite(im)
                    canvas.alpha_composite(sw, (x0, cy + yoff))
                    dr.rectangle([x0, cy + yoff, x0 + side, cy + yoff + side], outline=(190, 196, 208), width=1)
                    draw_hot_box(dr, x0, cy + yoff, 4, fr)
                    dr.text((x0, cy + yoff + side + 2), f'{sz}{bname}', fill=(50, 60, 80), font=load_font(19))
            # 左下信息文字
            f32, f48 = card['frames32'], card['frames48']
            info = [
                f"32px 热点=({f32['hx']},{f32['hy']})",
                f"中心α={card['ca32']} 邻域α={card['ma32']}",
                f"48px 热点=({f48['hx']},{f48['hy']})",
                f"中心α={card['ca48']} 邻域α={card['ma48']}",
            ]
            for ii, line in enumerate(info):
                dr.text((cx + 14, cy + 234 + ii * 32), line, fill=(45, 55, 80), font=load_font(20))
            dr.text((cx + 14, cy + 396), '左图：384 缩略参考', fill=(100, 110, 130), font=load_font(18))
        outp = f'{stem}_{page_idx // 9 + 1}{ext}' if len(cards) > 9 else f'{stem}{ext}'
        canvas.convert('RGB').save(outp)
        written.append(outp)
    return written


def audit_one(pack_dir, make_sheet=True, out_base=None):
    problems, warnings = [], []
    labels_seen = []
    cards = []
    cur_dir = os.path.join(pack_dir, '光标')
    tp_dir = os.path.join(pack_dir, '透明图片')

    # 1. 透明图片 17 张检查
    if os.path.isdir(tp_dir):
        tp_files = sorted(f for f in os.listdir(tp_dir) if f.lower().endswith('.png'))
        if len(tp_files) != 17:
            problems.append(f'{pack_dir}: 透明图片应有 17 张，实际 {len(tp_files)}')
        for i, f in enumerate(tp_files[:17]):
            p = os.path.join(tp_dir, f)
            with Image.open(p) as im:
                if im.size != (384, 384) or im.mode != 'RGBA':
                    problems.append(f'透明图片 {f} 尺寸/模式异常 {im.size} {im.mode}')
                    continue
                arr = np.array(im)
                a = arr[:, :, 3]
                if a[0, :].max() > 16 or a[-1, :].max() > 16 or a[:, 0].max() > 16 or a[:, -1].max() > 16:
                    warnings.append(f'透明图片 {f} 外圈 1px 存在 alpha>16 像素')
                if (a < 60).mean() < 0.05:
                    problems.append(f'透明图片 {f} 透明区域不足 5%')
    else:
        problems.append(f'{pack_dir}: 缺少透明图片目录')

    # 2. data.json（若存在）
    data_json = None
    num_m = None
    base_name = os.path.basename(pack_dir)
    if len(base_name) >= 2 and base_name[:2].isdigit():
        num_m = base_name[:2]
    cand_run = os.path.dirname(os.path.dirname(pack_dir))
    if num_m:
        dj = os.path.join(cand_run, 'qa', num_m, 'data.json')
        if os.path.isfile(dj):
            with open(dj, encoding='utf-8') as fh:
                data_json = json.load(fh)

    # 3. 光标文件解析
    cur_files = sorted(f for f in os.listdir(cur_dir) if f.lower().endswith(('.cur', '.ani'))) if os.path.isdir(cur_dir) else []
    if len(cur_files) != 17:
        problems.append(f'{pack_dir}: 光标目录应有 17 个 CUR/ANI，实际 {len(cur_files)}')

    for i, fn in enumerate(cur_files):
        p = os.path.join(cur_dir, fn)
        ext = os.path.splitext(fn)[1].lower()
        expected_label = LABELS[i] if i < 17 else '?'
        label = fn[3:-7] if fn[:2].isdigit() and fn[2:3] == '-' else fn
        label_cn = fn.split('-')[1] if '-' in fn else label
        labels_seen.append(label_cn)
        if label_cn != expected_label:
            problems.append(f'{fn}: 编号顺序与标准 labels 不符（期望第 {i + 1} 位 {expected_label}）')
        if ext == '.cur':
            with open(p, 'rb') as fh:
                raw = fh.read()
            _, frames = decode_cur(raw)
            size_list = [fr['w'] for fr in frames]
            if sorted(size_list) != STATIC_SIZES:
                problems.append(f'{fn}: 静态 CUR 尺寸档异常 {size_list}，期望 {STATIC_SIZES}')
            f32 = next((f for f in frames if f['w'] == 32), frames[0])
            f48 = next((f for f in frames if f['w'] == 48), frames[-1])
            for fr in frames:
                ok, ca, ma3 = check_frame_alpha(fn, fr['w'], fr)
                if not ok:
                    problems.append(f'{fn} ({fr["w"]}px): 热点 ({fr["hx"]},{fr["hy"]}) 下方透明！中心α={ca} 3x3最大α={ma3}')
                elif ca < 32:
                    warnings.append(f'{fn} ({fr["w"]}px): 热点中心α={ca} 偏低（3x3最大α={ma3}），建议看红点图确认')
            if data_json and i < len(data_json.get('data', [])):
                hots = data_json['data'][i].get('hots', [])
                for si, fr in enumerate(frames):
                    if si < len(hots) and list((fr['hx'], fr['hy'])) != list(hots[si]):
                        problems.append(f'{fn} ({fr["w"]}px): CUR 热点 {(fr["hx"], fr["hy"])} 与 data.json {hots[si]} 不一致')
        else:
            with open(p, 'rb') as fh:
                raw = fh.read()
            icon_blobs = iter_ani_curs(raw)
            per_size = {}
            for bi, blob in enumerate(icon_blobs):
                _, frames = decode_cur(blob)
                szs = [fr['w'] for fr in frames]
                if sorted(szs) != ANI_SIZES:
                    problems.append(f'{fn} 帧 {bi}: 动态 ANI 尺寸档异常 {szs}，期望 {ANI_SIZES}')
                for fr in frames:
                    ok, ca, ma3 = check_frame_alpha(fn, fr['w'], fr)
                    if not ok:
                        problems.append(f'{fn} 帧 {bi} ({fr["w"]}px): 热点下方透明！中心α={ca} 3x3最大α={ma3}')
                    per_size.setdefault(fr['w'], []).append(fr)
            f32 = per_size.get(32, [None])[0]
            f48 = per_size.get(48, [None])[0]
            if f32 is None or f48 is None:
                problems.append(f'{fn}: 动态缺少 32 或 48 尺寸档')
                continue
            ca32, ma32 = check_frame_alpha(fn, 32, f32)[1:]
            ca48, ma48 = check_frame_alpha(fn, 48, f48)[1:]

        # 生成对照卡片数据
        if make_sheet and os.path.isdir(tp_dir):
            tp_match = [f for f in os.listdir(tp_dir) if f.startswith(f'{i + 1:02d}-') and f.endswith('.png')]
            if tp_match:
                im = Image.open(os.path.join(tp_dir, tp_match[0])).convert('RGBA').resize((176, 176), Image.Resampling.LANCZOS)
                if ext == '.cur':
                    ca32, ma32 = check_frame_alpha(fn, 32, f32)[1:]
                    ca48, ma48 = check_frame_alpha(fn, 48, f48)[1:]
                cards.append({
                    'title': f'{i + 1:02d} {label_cn} {KEYS[i] if i < 17 else ""}',
                    'thumb384': im,
                    'frames32': f32, 'frames48': f48,
                    'ca32': ca32, 'ma32': ma32, 'ca48': ca48, 'ma48': ma48,
                })

    sheets = []
    if make_sheet and cards:
        if not out_base:
            out_base = os.path.join(os.path.dirname(pack_dir), 'qa_completeness_32_48.png')
        sheets = render_sheets(cards, out_base, base_name)
    return problems, warnings, sheets


def check_zip(zip_path):
    problems = []
    with zipfile.ZipFile(zip_path) as z:
        ns = [i.filename for i in z.infolist() if not i.is_dir()]
        for n in ns:
            if '\\' in n:
                problems.append(f'ZIP 含反斜杠路径 {n}')
            if '透明图片' in n.split('/'):
                problems.append(f'ZIP 不应包含透明图片 {n}')
        cur_cnt = sum(1 for n in ns if n.lower().endswith(('.cur', '.ani')))
        if cur_cnt != 17:
            problems.append(f'ZIP 内光标数应为 17（13 CUR + 4 ANI），实际 {cur_cnt}')
        top_folder = os.path.basename(os.path.normpath(os.path.dirname(os.path.dirname(zip_path))))
        # 单风格包：除 17 枚光标外还有 6 个顶层文件（共 23）；多风格合集按风格数核对
        non_cursor_top = [n for n in ns if n.count('/') == 1]
        style_dirs = set(n.split('/')[0] for n in ns if n.count('/') >= 1)
        if len(style_dirs) == 1 and len(non_cursor_top) == 6 and len(ns) != 23:
            problems.append(f'单风格 ZIP 条目应为 23，实际 {len(ns)}')
    return problems, len(ns)


def cmd_audit(args):
    root = os.path.abspath(args.path)
    packs = find_pack_dirs(root)
    all_p, all_w, all_s = [], [], []
    if not packs:
        print(f'WARN 未在 {root} 下找到含 CUR 的「光标」目录（若只核对 ZIP 请继续看 ZIP 结果）')
    for pd in packs:
        print(f'== 检查套装目录: {pd}')
        p, w, s = audit_one(pd, make_sheet=True, out_base=args.out if len(packs) == 1 and args.out else None)
        all_p += [f'[{os.path.basename(pd)}] {x}' for x in p]
        all_w += [f'[{os.path.basename(pd)}] {x}' for x in w]
        all_s += s
    if args.zip:
        zp = os.path.abspath(args.zip)
        zp_p, nent = check_zip(zp)
        print(f'== 检查 ZIP: {zp}（有效文件条目 {nent}）')
        all_p += zp_p
    for x in all_w:
        print('WARN', x)
    for x in all_p:
        print('FAIL', x)
    for s in all_s:
        print('SHEET', s)
    if all_p:
        print(f'RESULT FAIL（{len(all_p)} 个问题）')
        return 1
    print(f'RESULT PASS（17 枚光标结构/尺寸/热点实心像素检查通过；请务必 Read 上方 SHEET 图做人物完整性目检）')
    return 0


def cmd_bust(args):
    im = Image.open(args.src).convert('RGBA')
    arr = np.array(im)
    ys, xs = np.where(arr[:, :, 3] > 24)
    if len(xs) == 0:
        raise SystemExit('输入图全透明')
    x0, x1, y0, y1 = int(xs.min()), int(xs.max()) + 1, int(ys.min()), int(ys.max()) + 1
    crop = im.crop((x0, y0, x1, y1))
    w, h = crop.size
    S = args.size
    canvas = Image.new('RGBA', (S, S), (0, 0, 0, 0))

    if args.mode == 'circle':
        # 圆形徽章柔边胸像窗：缩放后胸像中心在圆心附近，下摆超出部分由圆弧自然收边（无直切方框）。
        rfrac = args.rfrac
        R = S * rfrac
        target_w = S * args.wfrac
        scale = target_w / w
        nw, nh = max(1, round(w * scale)), max(1, round(h * scale))
        sc = crop.resize((nw, nh), Image.Resampling.LANCZOS)
        # bbox 顶边位置：圆心高度 - 顶距比例偏移（top_frac 越小头顶越靠上，默认把脸放在圆心偏上）
        left = int(round(S / 2 - nw / 2))
        top = int(round(S * (0.5 - rfrac) + S * args.top_frac))
        layer = Image.new('RGBA', (S, S), (0, 0, 0, 0))
        layer.alpha_composite(sc, (left, top))
        yy, xx = np.mgrid[0:S, 0:S]
        d = np.sqrt((xx + 0.5 - S / 2) ** 2 + (yy + 0.5 - S / 2) ** 2)
        feather = max(1.5, S * 0.004)
        mask = np.clip((R - d) / feather, 0.0, 1.0)
        la = (np.array(layer)[:, :, 3].astype(np.float32) * mask).round().astype(np.uint8)
        out_arr = np.array(layer)
        out_arr[:, :, 3] = la
        out = Image.fromarray(out_arr, 'RGBA')
        # 外圈 2px 强制全透明
        oa = np.array(out)
        oa[:2, :, 3] = 0; oa[-2:, :, 3] = 0; oa[:, :2, 3] = 0; oa[:, -2:, 3] = 0
        out = Image.fromarray(oa, 'RGBA')
    else:
        margin = max(1.08, args.margin)
        side = max(w, h) * margin
        pad = Image.new('RGBA', (int(round(side)), int(round(side))), (0, 0, 0, 0))
        px = (pad.width - w) // 2
        py = (pad.height - h) // 2
        pad.alpha_composite(crop, (px, py))
        out = pad.resize((S, S), Image.Resampling.LANCZOS)
        oa = np.array(out)
        oa[:2, :, 3] = 0; oa[-2:, :, 3] = 0; oa[:, :2, 3] = 0; oa[:, -2:, 3] = 0
        out = Image.fromarray(oa, 'RGBA')

    os.makedirs(os.path.dirname(os.path.abspath(args.dst)), exist_ok=True)
    out.save(args.dst)
    if args.preview:
        # 模拟 render.cjs 的 17 Person 叠放：先画圆章底（外圆半径46、内圆39，128 坐标），
        # 再在 s=66 的方框中心叠 F0 胸像。深/浅底各一枚，便于直接 Read 检查切边与徽章层次。
        pv = Image.new('RGBA', (800, 420), (255, 255, 255, 255))
        box = 240  # 对应 render.cjs 的 s=66 框边长
        unit = box / 66.0
        for k, bgc in enumerate([(245, 247, 251, 255), (32, 38, 54, 255)]):
            cell = Image.new('RGBA', (360, 360), bgc)
            pd2 = ImageDraw.Draw(cell)
            c = 180
            if args.mode == 'circle':
                r_out = 46 * unit
                r_in = 39 * unit
                pd2.ellipse([c - r_out, c - r_out, c + r_out, c + r_out], fill=(245, 245, 242), outline=(37, 52, 88), width=max(3, int(3.8 * unit)))
                pd2.ellipse([c - r_in, c - r_in, c + r_in, c + r_in], fill=(214, 169, 78))
            cell.alpha_composite(out.resize((box, box), Image.Resampling.LANCZOS), (int(c - box / 2), int(c - box / 2)))
            pv.alpha_composite(cell, (30 + k * 390, 30))
        pv.convert('RGB').save(args.preview)
    print('BUST OK', args.dst, args.mode, out.size)


def main():
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser(description='revo-cursor-skin-v2 深度自检与胸像补图')
    sub = ap.add_subparsers(dest='cmd', required=True)
    a = sub.add_parser('audit', help='检查 CUR/ANI 热点实心像素、透明图、ZIP 并生成 32/48px 对照图')
    a.add_argument('path', help='run 目录或风格目录')
    a.add_argument('--zip', help='可选：成品 ZIP 路径，核对无透明图片与条目数')
    a.add_argument('--out', help='可选：对照图输出路径（多枚时自动加 _1/_2）')
    a.set_defaults(fn=cmd_audit)
    b = sub.add_parser('bust', help='生成圆形徽章胸像窗或完整胸像透明补方')
    b.add_argument('src')
    b.add_argument('dst')
    b.add_argument('--mode', choices=['circle', 'square'], default='circle')
    b.add_argument('--size', type=int, default=768)
    b.add_argument('--rfrac', type=float, default=0.465, help='圆半径占画布宽比例')
    b.add_argument('--wfrac', type=float, default=1.0, help='胸像切片宽占画布宽比例')
    b.add_argument('--top-frac', type=float, default=0.06, help='胸像顶边相对圆顶再下移的比例')
    b.add_argument('--margin', type=float, default=1.14, help='square 模式补方留白倍数')
    b.add_argument('--preview', help='可选：输出深/浅底模拟圆章预览图')
    b.set_defaults(fn=cmd_bust)
    args = ap.parse_args()
    sys.exit(args.fn(args))


if __name__ == '__main__':
    main()
