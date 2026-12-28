#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""角色光标人物放大·固定画布分层合成通用脚本（D-Compose 落地版，2026-12-27 实测回灌）。

用途：把「11 种纯符号层 + 若干枚无遮挡小半身贴纸 + 五官核心区比例表」在固定 1024² 画布上
先贴人物、再贴符号合成，避免抠残块放大撕裂、符号遮脸、斜杆穿身与热点被发色污染。

CLI：
  python scripts/compose_bust_layered.py <config.json>

config.json 示例键：
{
  "symbols_dir": "纯符号png目录（命名见 S1_KEYS/S2_KEYS，已抠好透明PNG）",
  "busts_dir": "小半身贴纸png目录",
  "out_dir": "输出目录",
  "face_table": {"calm": [0.37, 0.55, 0.24, 0.23], ...},   // fx, fy, fw, fh 相对 tight bbox 比例
  "slots": [
    {"key":"master","sym":"arrow","bust":"sword","mode":"w","sym_sz":78,"bw_px":700,
     "prefer_sym":"lefttop","fx_pref":86,"fy_pref":40,
     "face_box":[0.48,0.54,0.44,0.31]},   // 可选：只覆盖本槽所用 bust 的脸部框（解决 A0/A1 箭头压脸颊；fw/fh 调大且可配合更小 sym_sz/bw_px，勿全局放大 face_table）
    {"key":"A0","sym":"arrow2","bust":"happy","mode":"w","sym_sz":64,"bw_px":650,
     "prefer_sym":"lefttop","fx_pref":80,"fy_pref":40,"badge_c":[100,100,23]},
    {"key":"B2","sym":"nwse","bust":"calm","mode":"w","sym_sz":66,"bw_px":600,"axis":"B2"},
    ...其余 A1..B5 键
  ],
  "windows": [
    {"key":"F0","src":"front","mode":"circle","rfrac":0.505,"face_h_frac":0.37},
    {"key":"F2","src":"front","mode":"circle","rfrac":0.46,"face_h_frac":0.37,"fill":"#FFF5FB","ring":"#E63E8C"},
    {"key":"F4","src":"calm","mode":"circle","rfrac":0.51,"face_h_frac":0.38},
    {"key":"F0_sq","src":"front","mode":"square","face_h_frac":0.37}   // 键名按需在 slots 或 fix 里映射
  ]
}

输出：<out_dir>/<slot.key>.png（1024² RGBA，与 128 逻辑坐标按 8:1 严格对应）、<out_dir>/hots.json、
<out_dir>/gate_board.png（浅深底各半 + 红点初检板）。注意：若槽位含 master，输出 master.png 供 01。
"""
import os, sys, json, math
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

S = 1024
S1_KEYS = ["arrow", "ibeam", "pen", "no", "glove", "up"]
S2_KEYS = ["ns", "we", "nwse", "nesw", "all", "arrow2"]

def load_tight(path):
    im = Image.open(path).convert("RGBA")
    a = np.array(im)[..., 3]
    ys, xs = np.where(a > 20)
    if len(xs) == 0:
        raise ValueError(f"图片全透明: {path}")
    return im.crop((int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1))

def cut_white_flood(im, th=236):
    arr = np.array(im.convert("RGB")).astype(np.int16)
    near_w = (arr[..., 0] >= th) & (arr[..., 1] >= th) & (arr[..., 2] >= th) & ((arr.max(axis=2) - arr.min(axis=2)) <= 18)
    labels, _ = ndimage.label(near_w)
    bl = set(np.unique(np.concatenate([labels[0, :], labels[-1, :], labels[:, 0], labels[:, -1]]))) - {0}
    bg = np.isin(labels, list(bl)) if bl else np.zeros(near_w.shape, bool)
    fg = ~bg
    flab, _ = ndimage.label(fg)
    sizes = np.bincount(flab.ravel()); sizes[0] = 0
    if sizes.max() > 0:
        keep_ids = [i for i in range(1, len(sizes)) if sizes[i] >= max(80, sizes.max() * 0.01)]
        fg = np.isin(flab, keep_ids)
    from PIL import ImageFilter
    alpha = np.array(Image.fromarray((fg * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.65)))
    alpha[alpha < 16] = 0
    ys, xs = np.where(alpha > 20)
    x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    out = np.dstack([arr[y0:y1, x0:x1].astype(np.uint8), alpha[y0:y1, x0:x1]])
    return Image.fromarray(out, "RGBA")

def cut_pure_sheets(s1_path, s2_path, outdir):
    os.makedirs(outdir, exist_ok=True)
    for path, keys in [(s1_path, S1_KEYS), (s2_path, S2_KEYS)]:
        im = Image.open(path).convert("RGB")
        w, h = im.size
        cw, ch = w / 2.0, h / 3.0
        for idx, key in enumerate(keys):
            r, c = divmod(idx, 2)
            m = 14
            cell = im.crop((int(c * cw) + m, int(r * ch) + m, int((c + 1) * cw) - m, int((r + 1) * ch) - m))
            sym = cut_white_flood(cell)
            side = int(max(sym.width, sym.height) * 1.06)
            sq = Image.new("RGBA", (side, side), (0, 0, 0, 0))
            sq.alpha_composite(sym, ((side - sym.width) // 2, (side - sym.height) // 2))
            if side > 1024:
                sq = sq.resize((1024, 1024), Image.Resampling.LANCZOS)
            a = np.array(sq)
            a[:3, :, 3] = 0; a[-3:, :, 3] = 0; a[:, :3, 3] = 0; a[:, -3:, 3] = 0
            Image.fromarray(a).save(os.path.join(outdir, key + ".png"))

def compute_local_hotspot(sim, sk):
    a = np.array(sim)[..., 3]
    H, W = a.shape
    solid = a >= 245
    ys, xs = np.where(solid)
    cx, cy = float(xs.mean()), float(ys.mean())
    minx, maxx, miny = int(xs.min()), int(xs.max()), int(ys.min())
    def near(tx, ty, max_r, patch=7):
        half = patch // 2
        uni = ndimage.uniform_filter(solid.astype(np.float32), size=patch, mode='constant') >= (1.0 - 1e-6)
        best, bestd = None, 1e18
        for dy in range(-max_r, max_r + 1):
            for dx in range(-max_r, max_r + 1):
                px, py = int(round(tx + dx)), int(round(ty + dy))
                if px < half or py < half or px >= W - half or py >= H - half:
                    continue
                if uni[py, px]:
                    d = dx * dx + dy * dy
                    if d < bestd: bestd, best = d, (px, py)
        return best
    if sk in ('arrow', 'arrow2', 'pen'):
        s = (xs - ys) if sk == 'pen' else (xs + ys)
        m = s <= s.min() + max(4, int(0.012 * W))
        tx, ty = float(xs[m].mean()), float(ys[m].mean())
        fracs = (0.18, 0.23, 0.28, 0.34) if sk == 'pen' else (0.16, 0.20, 0.24)
        for f in fracs:
            p = near(tx + (cx - tx) * f, ty + (cy - ty) * f, max(8, int(0.03 * W)), 9)
            if p: return p
        return near(tx, ty, int(0.08 * W), 5) or (int(tx), int(ty))
    if sk == 'no':
        bx, by = (minx + maxx) / 2.0, (miny + int(ys.max())) / 2.0
        return near(bx, by, max(10, int(0.04 * W)), 9) or (int(bx), int(by))
    if sk in ('glove', 'up'):
        m = ys <= miny + max(4, int(0.012 * H))
        tx = float(xs[m].mean())
        dyfs = (0.055, 0.07, 0.085) if sk == 'glove' else (0.07, 0.09, 0.11)
        for dyf in dyfs:
            p = near(tx, miny + H * dyf, max(6, int(0.025 * W)), 7)
            if p: return p
        return (int(tx), int(miny + H * 0.06))
    if sk == 'ns':
        band = (ys > H * 0.43) & (ys < H * 0.57)
        tx = float(np.median(xs[band])) if band.any() else (minx + maxx) / 2.0
        by = (miny + int(ys.max())) / 2.0
        return near(tx, by, int(0.06 * W), 9) or (int(tx), int(by))
    if sk == 'we':
        band = (xs > W * 0.43) & (xs < W * 0.57)
        ty = float(np.median(ys[band])) if band.any() else (miny + int(ys.max())) / 2.0
        bx = (minx + maxx) / 2.0
        return near(bx, ty, int(0.06 * H), 9) or (int(bx), int(ty))
    if sk == 'ibeam':
        band = (ys > H * 0.35) & (ys < H * 0.65)
        tx = float(np.median(xs[band])) if band.any() else (minx + maxx) / 2.0
        by = (miny + int(ys.max())) / 2.0
        return near(tx, by, int(0.05 * W), 9) or (int(tx), H // 2)
    # nwse / nesw / all: central band median + snap
    bx, by = (minx + maxx) / 2.0, (miny + int(ys.max())) / 2.0
    return near(bx, by, int(0.08 * W), 11) or (int(bx), int(by))

def compose_slot(sims, busts, face_table, spec):
    sk, bk = spec['sym'], spec['bust']
    sim0, bim0 = sims[sk], busts[bk]
    mode = spec.get('mode', 'w')
    sw_list = spec.get('sym_sz_list', [spec['sym_sz']])
    sym_opts = []
    for sw128 in sw_list:
        if mode == 'w':
            nw_s = int(round(sw128 * 8)); nh_s = int(round(sim0.height * nw_s / sim0.width))
        else:
            nh_s = int(round(sw128 * 8)); nw_s = int(round(sim0.width * nh_s / sim0.height))
        if nw_s > S - 40 or nh_s > S - 40: continue
        sim_r = sim0.resize((nw_s, nh_s), Image.Resampling.LANCZOS)
        la = np.array(sim_r)[..., 3]
        ys, xs = np.where(la > 20)
        lx0, lx1, ly0, ly1 = int(xs.min()), int(xs.max()) + 1, int(ys.min()), int(ys.max()) + 1
        sym_opts.append((nw_s, nh_s, sim_r, lx0, lx1, ly0, ly1, compute_local_hotspot(sim_r, sk)))

    fcx_f, fcy_f, fwf, fhf = face_table[bk]
    Q = 256; qs = Q / S
    M = 22
    coarse = []
    for (nw_s, nh_s, sim_r, lx0, lx1, ly0, ly1, sim_hot) in sym_opts:
        sxs_lo, sxs_hi, sys_lo, sys_hi = M - lx0, S - M - lx1, M - ly0, S - M - ly1
        sx_grid = np.unique(np.linspace(sxs_lo, sxs_hi, 13).astype(int))
        sy_grid = np.unique(np.linspace(sys_lo, sys_hi, 13).astype(int))
        pref = spec.get('prefer_sym', 'none')
        if pref in ('left', 'lefttop', 'bottomleft'):
            sx_grid = np.unique(np.linspace(sxs_lo, min(sxs_hi, int(S * (0.22 if pref != 'left' else 0.24))), 9).astype(int))
        if pref == 'lefttop':
            sy_grid = np.unique(np.linspace(sys_lo, min(sys_hi, int(S * 0.22)), 9).astype(int))
        if pref == 'bottomleft':
            sy_grid = np.unique(np.linspace(max(sys_lo, int(S * 0.16)), sys_hi, 11).astype(int))
        if pref == 'top':
            sy_grid = np.unique(np.linspace(sys_lo, min(sys_hi, int(S * 0.26)), 9).astype(int))

        sim_small = np.array(sim_r.resize((round(nw_s * qs), round(nh_s * qs)), Image.Resampling.BILINEAR))[..., 3] > 100
        sim_q_t = sim_small[round(ly0 * qs):round(ly1 * qs), round(lx0 * qs):round(lx1 * qs)]
        char_list = []
        for bw_t in spec.get('bw_list', [spec.get('bw_px', 640)]):
            bw_px = int(round(bw_t)); bh_px = int(round(bim0.height * bw_px / bim0.width))
            if bw_px > S - 2 * M or bh_px > S - 2 * M: continue
            bq = np.array(bim0.resize((round(bw_px * qs), round(bh_px * qs)), Image.Resampling.BILINEAR))[..., 3] > 110
            fcx_off, fcy_off = fcx_f * bw_px, fcy_f * bh_px
            chw, chh = fwf * 0.41 * bw_px, fhf * 0.41 * bh_px
            for px0 in np.unique(np.linspace(M, S - M - bw_px, 17).astype(int)):
                for py0 in np.unique(np.linspace(M, S - M - bh_px, 17).astype(int)):
                    char_list.append((bw_px, bh_px, int(px0), int(py0), bq, fcx_off, fcy_off, chw, chh))

        badge = spec.get('badge_c')
        bc_mask = None
        if badge:
            yy, xx = np.ogrid[0:Q, 0:Q]
            bc_mask = ((xx - badge[0] * 8 * qs) ** 2 + (yy - badge[1] * 8 * qs) ** 2) <= (badge[2] * 8 * qs) ** 2
        for sx0 in sx_grid:
            for sy0 in sy_grid:
                th_q, tw_q = sim_q_t.shape
                x0q, y0q = round(int(sx0) * qs), round(int(sy0) * qs)
                if x0q < 0 or y0q < 0 or y0q + th_q > Q or x0q + tw_q > Q: continue
                sym_a = np.zeros((Q, Q), dtype=bool)
                sym_a[y0q:y0q + th_q, x0q:x0q + tw_q] = sim_q_t
                sym_cnt = max(1.0, float(sym_a.sum()))
                scx, scy = int(sx0) + nw_s / 2.0, int(sy0) + nh_s / 2.0
                psx, psy = spec.get('sym_center_pref', (48.0 * 8, 56.0 * 8))
                for (bw_px, bh_px, px0, py0, bq, fcx_off, fcy_off, chw, chh) in char_list:
                    char_a = np.zeros((Q, Q), dtype=bool)
                    xq, yq = round(px0 * qs), round(py0 * qs)
                    hh_q, ww_q = bq.shape
                    if xq < 0 or yq < 0 or yq + hh_q > Q or xq + ww_q > Q: continue
                    char_a[yq:yq + hh_q, xq:xq + ww_q] = bq
                    fcx, fcy = px0 + fcx_off, py0 + fcy_off
                    fx0q, fx1q = max(0, int(round((fcx - chw) * qs))), min(Q, int(round((fcx + chw) * qs)))
                    fy0q, fy1q = max(0, int(round((fcy - chh) * qs))), min(Q, int(round((fcy + chh) * qs)))
                    if fx1q <= fx0q or fy1q <= fy0q: continue
                    fov = float(sym_a[fy0q:fy1q, fx0q:fx1q].mean())
                    if fov > spec.get('max_fov', 0.045): continue
                    axis_pen = 0.0
                    if spec.get('axis') == 'B2':
                        diff = (fcx - fcy) - (scx - scy)
                        req = 0.42 * (bw_px * 0.55 + nw_s * 0.35)
                        if diff < req: axis_pen = (req - diff) * 0.06 + 60.0
                    elif spec.get('axis') == 'B3':
                        diff = (fcx + fcy) - (scx + scy)
                        req = 0.42 * (bw_px * 0.55 + nw_s * 0.35)
                        if diff > -req: axis_pen = (diff + req) * 0.06 + 60.0
                    bdp = float((char_a & bc_mask).sum()) / max(1.0, float(bc_mask.sum())) * 900.0 if bc_mask is not None else 0.0
                    pov = float((char_a & sym_a).sum()) / sym_cnt
                    pen = (fov * 6000.0 + max(0.0, pov - 0.30) * 55.0
                           + (abs(fcx / 8.0 - spec.get('fx_pref', 64)) + abs(fcy / 8.0 - spec.get('fy_pref', 48))) * 0.35
                           + (abs(scx - psx) + abs(scy - psy)) / 8.0 * 0.45 + axis_pen + bdp)
                    coarse.append((pen, px0, py0, int(sx0), int(sy0), nw_s, nh_s, bw_px, bh_px, lx0, ly0, sim_hot,
                                   char_a, sym_a, min(Q - 1, max(0, int(round(fcx * qs)))), min(Q - 1, max(0, int(round(fcy * qs))))))
    if not coarse:
        raise RuntimeError(f"槽位无候选: {spec['key']}")
    coarse.sort(key=lambda x: x[0])
    best = None
    for item in coarse[:150]:
        pen = item[0]; char_a, sym_a = item[12], item[13]; fcx_px, fcy_px = item[14], item[15]
        vis = char_a & (~sym_a)
        vlab, _ = ndimage.label(vis)
        vsz = np.bincount(vlab.ravel())
        if len(vsz) > 1: vsz[0] = 0
        fl = vlab[fcy_px, fcx_px]; ml = int(vsz.argmax())
        if fl == 0: fl = ml
        other_big = sum(float(s) for l, s in enumerate(vsz) if l not in (fl, ml) and s > Q * Q * 0.0018)
        ofr = (other_big + (float(vsz[ml]) if (ml != fl and vsz[ml] > Q * Q * 0.004) else 0.0)) / max(1.0, float(char_a.sum()))
        pen2 = pen + ofr * 3200.0 + (120.0 if fl != ml else 0.0)
        if best is None or pen2 < best[0]: best = (pen2, item[1:12], ofr)
    px0, py0, sx0, sy0, nw_s, nh_s, bw_px, bh_px, lx0, ly0, sim_hot = best[1]
    comp = Image.new('RGBA', (S, S), (0, 0, 0, 0))
    comp.alpha_composite(bim0.resize((bw_px, bh_px), Image.Resampling.LANCZOS), (int(round(px0)), int(round(py0))))
    comp.alpha_composite(sim0.resize((nw_s, nh_s), Image.Resampling.LANCZOS), (int(round(sx0 - lx0)), int(round(sy0 - ly0))))
    oa = np.array(comp)
    oa[:4, :, 3] = 0; oa[-4:, :, 3] = 0; oa[:, :4, 3] = 0; oa[:, -4:, 3] = 0
    comp = Image.fromarray(oa)
    hx = min(126.5, max(1.0, round((sx0 + sim_hot[0] - lx0) / 8.0, 1)))
    hy = min(126.5, max(1.0, round((sy0 + sim_hot[1] - ly0) / 8.0, 1)))
    return comp, [hx, hy]

def make_window(src, fcx_f, fcy_f, fhf, spec):
    S0 = 1024
    canvas = Image.new('RGBA', (S0, S0), (0, 0, 0, 0))
    if spec['mode'] == 'circle':
        R = S0 * spec['rfrac']
        scale = (2.0 * R * spec.get('face_h_frac', 0.37)) / max(1.0, fhf * src.height)
        nw, nh = max(1, int(round(src.width * scale))), max(1, int(round(src.height * scale)))
        left = int(round(S0 * 0.5 - fcx_f * nw)); top = int(round(S0 * 0.53 - fcy_f * nh))
        layer = Image.new('RGBA', (S0, S0), (0, 0, 0, 0))
        layer.alpha_composite(src.resize((nw, nh), Image.Resampling.LANCZOS), (left, top))
        yy, xx = np.mgrid[0:S0, 0:S0]
        d = np.sqrt((xx + 0.5 - S0 / 2.0) ** 2 + (yy + 0.5 - S0 / 2.0) ** 2)
        if spec.get('fill'):
            fcol = spec['fill'].lstrip('#')
            rgb = [int(fcol[i:i+2], 16) for i in (0, 2, 4)]
            bg = np.zeros((S0, S0, 4), dtype=np.uint8); bg[..., 0], bg[..., 1], bg[..., 2], bg[..., 3] = *rgb, 255
            base = Image.fromarray(bg, 'RGBA')
            base.alpha_composite(layer)
            layer = base
            if spec.get('ring'):
                from PIL import ImageDraw as _D
                _D.Draw(layer).ellipse([S0/2-R*0.96, S0/2-R*0.96, S0/2+R*0.96, S0/2+R*0.96], outline=spec['ring'], width=10)
        mask = np.clip((R - d) / 3.0, 0.0, 1.0)
        arr = np.array(layer)
        arr[..., 3] = (arr[..., 3].astype(np.float32) * mask).round().astype(np.uint8)
        arr[:2, :, 3] = 0; arr[-2:, :, 3] = 0; arr[:, :2, 3] = 0; arr[:, -2:, 3] = 0
        return Image.fromarray(arr, 'RGBA')
    scale = (S0 * spec.get('face_h_frac', 0.37)) / max(1.0, fhf * src.height)
    nw, nh = max(1, int(round(src.width * scale))), max(1, int(round(src.height * scale)))
    while nw > S0 - 48 or nh > S0 - 48:
        nw = int(nw * 0.95); nh = int(nh * 0.95)
    left = max(24, min(S0 - 24 - nw, int(round(S0 * 0.5 - fcx_f * nw))))
    top = max(24, min(S0 - 24 - nh, int(round(S0 * 0.53 - fcy_f * nh))))
    canvas.alpha_composite(src.resize((nw, nh), Image.Resampling.LANCZOS), (left, top))
    return canvas

def run_compose_config(cfg_path):
    cfg = json.load(open(cfg_path, encoding="utf-8"))
    if "symbol_sheets" in cfg:
        cut_pure_sheets(cfg["symbol_sheets"]["s1"], cfg["symbol_sheets"]["s2"], cfg["symbols_dir"])
    sdir, bdir, outdir = cfg["symbols_dir"], cfg["busts_dir"], cfg["out_dir"]
    os.makedirs(outdir, exist_ok=True)
    face_t = cfg["face_table"]
    busts = {k: load_tight(os.path.join(bdir, k + ".png")) for k in face_t}
    hots = {}
    previews = {}
    for spec in cfg["slots"]:
        sim_keys = set([s["sym"] for s in cfg["slots"]])
    sims = {fn[:-4]: load_tight(os.path.join(sdir, fn)) for fn in os.listdir(sdir) if fn.endswith(".png")}
    for spec in cfg["slots"]:
        ft = face_t
        if spec.get("face_box"):
            ft = dict(face_t)
            ft[spec["bust"]] = spec["face_box"]
        comp, hot = compose_slot(sims, busts, ft, spec)
        comp.save(os.path.join(outdir, spec["key"] + ".png"))
        previews[spec["key"]] = (comp, hot)
        hots[spec.get("hot_key", spec["key"])] = hot
        a384 = np.array(comp.resize((384, 384), Image.Resampling.LANCZOS))[..., 3]
        px, py = int(round(hot[0] * 3)), int(round(hot[1] * 3))
        assert a384[py, px] == 255 and a384[py-2:py+3, px-2:px+3].min() >= 200, f"热点实心度不足: {spec['key']}"
    for wspec in cfg.get("windows", []):
        src = load_tight(os.path.join(bdir, wspec["src"] + ".png"))
        fcx_f, fcy_f, fwf, fhf = face_t[wspec["src"]]
        make_window(src, fcx_f, fcy_f, fhf, wspec).save(os.path.join(outdir, wspec["key"] + ".png"))
    json.dump(hots, open(os.path.join(outdir, "hots.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    # gate board
    n = len(previews)
    cols = min(5, max(1, n)); rows = math.ceil(n / cols)
    board = Image.new("RGBA", (cols * 280, rows * 300), (230, 230, 235, 255))
    dr = ImageDraw.Draw(board)
    for i, (k, (comp, hot)) in enumerate(previews.items()):
        r, c = divmod(i, cols)
        bg = Image.new("RGBA", (264, 264), (245, 245, 248, 255))
        dd = ImageDraw.Draw(bg); dd.rectangle([0, 0, 131, 264], fill=(54, 50, 60, 255))
        bg.alpha_composite(comp.resize((264, 264), Image.Resampling.LANCZOS))
        px, py = hot[0] / 128 * 264, hot[1] / 128 * 264
        dd.ellipse([px - 3, py - 3, px + 3, py + 3], fill=(255, 0, 0, 255))
        board.alpha_composite(bg, (c * 280 + 8, r * 300 + 28))
        dr.text((c * 280 + 10, r * 300 + 6), k, fill=(20, 20, 20, 255))
    board.convert("RGB").save(os.path.join(outdir, "gate_board.png"))
    print(f"OK composed {len(previews)} slots -> {outdir}; hotspots all pass 5x5 alpha>=200")

# ---------------------------------------------------------------------------
# 纯符号图集连通块切抠 & 斜轴 axis_probe 本地预检（2026-12-27 复盘回灌）
# 默认 `python compose_bust_layered.py <config.json>` 行为完全不变；新增两个子命令：
#   python compose_bust_layered.py --cut-symbols <s1.png> <s2.png> <out_dir> [--strict-axis]
#   python compose_bust_layered.py --check-axis <目录或png路径> [<更多路径>...]
# ---------------------------------------------------------------------------

def axis_probe(arr, sign):
    """与构建器 axisProbe 同判据的向量化版本：返回 (reason, (x,y), frac)。
    arr 为 (N, N, 4) uint8 RGBA；sign 对角 \\ 方向 +1、/ 方向 -1。
    判据：min(r,g,b)>167 且 max-min<64 且 alpha>145 的最大 4 连通块做 PCA 角度与 40 段宽度比。"""
    n = arr.shape[0]
    r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
    mx = np.maximum(np.maximum(r, g), b)
    mn = np.minimum(np.minimum(r, g), b)
    mask = (arr[:, :, 3] > 145) & (mn > 167) & ((mx - mn) < 64)
    lab, nl = ndimage.label(mask)  # scipy 默认 4 连通结构元
    if nl == 0:
        return "未找到清晰的浅色双向箭杆 (<2.4%)", None, 0.0
    sizes = np.bincount(lab.ravel())
    sizes[0] = 0
    best_id = int(np.argmax(sizes))
    best_size = int(sizes[best_id])
    if best_size < n * n * 0.024:
        return "未找到清晰的浅色双向箭杆 (<2.4%)", None, best_size / float(n * n)
    ys, xs = np.where(lab == best_id)
    xs = xs.astype(float); ys = ys.astype(float)
    x, y = float(xs.mean()), float(ys.mean())
    xx, yy, xy = float((xs * xs).mean()), float((ys * ys).mean()), float((xs * ys).mean())
    angle = math.atan2(2.0 * (xy - x * y), xx - x * x - yy + y * y) / 2.0
    if abs(angle - sign * math.pi / 4.0) > 0.38:
        return f"斜向可能错误或主体被遮挡 angle={angle:.2f} want={sign*math.pi/4:.2f}", None, best_size / float(n * n)
    c, s = math.cos(angle), math.sin(angle)
    u = (xs - x) * c + (ys - y) * s
    v = -(xs - x) * s + (ys - y) * c
    lo, hi = float(u.min()), float(u.max())
    length = hi - lo
    widths = [0] * 40
    center = []
    for uu, vv in zip(u, v):
        t = (uu - lo) / length if length > 0 else 0
        idx = min(39, int(t * 40))
        widths[idx] += 1
        if 0.4 < t < 0.6:
            center.append(vv)
    avg = sum(widths[16:24]) / 8.0
    s0 = max(widths[0:14]) / avg if avg else 0.0
    s1 = max(widths[26:40]) / avg if avg else 0.0
    if not center or length < n * 0.65:
        reason = f"箭杆被遮断或过短 len/n={length/n:.2f} center={len(center)}"
    elif s0 < 1.30:
        reason = f"左端疑似缺少三角箭尖 s0={s0:.2f} s1={s1:.2f}"
    elif s1 < 1.30:
        reason = f"右端疑似缺少三角箭尖 s0={s0:.2f} s1={s1:.2f}"
    else:
        reason = f"OK s0={s0:.2f} s1={s1:.2f} len/n={length/n:.2f}"
    return reason, (x, y), best_size / float(n * n)


def keep_major_islands(im_rgba, min_ratio=0.18):
    """单枚贴纸内部去掉面积 < min_ratio*主块 的悬空小碎片（如断开的装饰月亮），不跨枚操作。"""
    arr = np.array(im_rgba.convert("RGBA"))
    solid = arr[..., 3] > 128
    lab, nl = ndimage.label(solid)
    if nl <= 1:
        return Image.fromarray(arr, "RGBA")
    sizes = np.bincount(lab.ravel())
    sizes[0] = 0
    keep = np.zeros(nl + 1, dtype=bool)
    for i in range(1, nl + 1):
        if sizes[i] >= max(200, sizes.max() * min_ratio):
            keep[i] = True
    arr[..., 3] = np.where(keep[lab], arr[..., 3], 0).astype(np.uint8)
    return Image.fromarray(arr, "RGBA")


def extract_components_ordered(im, expected_n=6):
    """整图外缘泛洪去白底 -> 桥接闭运算 -> 大连通块 -> 按质心分行聚类、行内按 cx 排序。
    不按固定格线硬切，避免模型排成 3×2 或偏移时削指尖/混入邻格碎弧。"""
    rgb = np.array(im.convert("RGB")).astype(np.int16)
    h, w, _ = rgb.shape
    mx, mn = rgb.max(axis=2), rgb.min(axis=2)
    near_w = (mn >= 228) & ((mx - mn) <= 22)
    lab, _ = ndimage.label(near_w)
    bl = set(np.unique(np.concatenate([lab[0, :], lab[-1, :], lab[:, 0], lab[:, -1]]))) - {0}
    bg = np.isin(lab, list(bl)) if bl else np.zeros(near_w.shape, dtype=bool)
    fg = ~bg
    fg_c = ndimage.binary_closing(fg, structure=np.ones((5, 5)), iterations=2)
    clab, cn = ndimage.label(fg_c)
    sizes = np.bincount(clab.ravel())
    if len(sizes) <= 1:
        raise ValueError("整张图未找到非白符号连通块")
    sizes[0] = 0
    big = sizes.max()
    keep_ids = [i for i in range(1, cn + 1) if sizes[i] >= big * 0.012]
    comps = []
    for cid in keep_ids:
        m = (clab == cid) & fg
        ys, xs = np.where(m)
        x0, x1, y0, y1 = int(xs.min()), int(xs.max()) + 1, int(ys.min()), int(ys.max()) + 1
        comps.append({"cid": cid, "cx": (x0 + x1) / 2.0, "cy": (y0 + y1) / 2.0, "mask": m, "bbox": (x0, y0, x1, y1)})
    comps.sort(key=lambda c: c["cy"])
    rows = []
    for c in comps:
        placed = False
        for row in rows:
            rmean = sum(x["cy"] for x in row) / len(row)
            if abs(c["cy"] - rmean) < h * 0.11:
                row.append(c)
                placed = True
                break
        if not placed:
            rows.append([c])
    rows.sort(key=lambda r: sum(x["cy"] for x in r) / len(r))
    ordered = []
    for r in rows:
        r.sort(key=lambda x: x["cx"])
        ordered.extend(r)
    if len(ordered) != expected_n:
        desc = [(c["bbox"], round(c["cx"]), round(c["cy"])) for c in ordered]
        raise ValueError(f"期望 {expected_n} 个符号连通块，实际识别 {len(ordered)} 个（可能有粘连或碎片）：{desc}；请调大图集格间距或单枚重画，切勿硬配")
    return rgb.astype(np.uint8), ordered


def save_square_symbol(full_rgb, comp, out_path, pad_frac=1.06):
    x0, y0, x1, y1 = comp["bbox"]
    sub = full_rgb[y0:y1, x0:x1].astype(np.uint8)
    alpha = np.where(comp["mask"][y0:y1, x0:x1], 255, 0).astype(np.uint8)
    fg_im = keep_major_islands(Image.fromarray(np.dstack([sub, alpha]), "RGBA"))
    side = int(round(max(fg_im.width, fg_im.height) * pad_frac))
    sq = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    sq.alpha_composite(fg_im, ((side - fg_im.width) // 2, (side - fg_im.height) // 2))
    if sq.width > 1024 or sq.height > 1024:
        sq = sq.resize((1024, 1024), Image.Resampling.LANCZOS)
    else:
        # 统一输出 1024²，保证后续 compose_slot 等比一致
        sq = sq.resize((1024, 1024), Image.Resampling.LANCZOS)
    a = np.array(sq)
    a[:3, :, 3] = 0; a[-3:, :, 3] = 0; a[:, :3, 3] = 0; a[:, -3:, 3] = 0
    Image.fromarray(a).save(out_path)


def draw_symbols_checker_board(outdir, keys, out_png):
    CW, CH = 290, 320
    cols = 6
    rows = (len(keys) + cols - 1) // cols
    board = Image.new("RGBA", (cols * CW + 10, rows * CH + 36), (248, 249, 252, 255))
    dr = ImageDraw.Draw(board)
    dr.text((10, 10), "Symbol component cut (checkerboard = transparent)", fill=(20, 28, 48))
    for i, k in enumerate(keys):
        p = os.path.join(outdir, k + ".png")
        if not os.path.isfile(p):
            continue
        im = Image.open(p).convert("RGBA")
        a = np.array(im)[..., 3]
        ys, xs = np.where(a > 20)
        t = im.crop((xs.min(), ys.min(), xs.max() + 1, ys.max() + 1)).resize((250, 250), Image.Resampling.LANCZOS)
        bg = Image.new("RGBA", (256, 256), (255, 255, 255, 255))
        dd = ImageDraw.Draw(bg)
        for yy in range(0, 256, 32):
            for xx in range(0, 256, 32):
                if (xx // 32 + yy // 32) % 2 == 0:
                    dd.rectangle([xx, yy, xx + 31, yy + 31], fill=(215, 222, 234))
        bg.alpha_composite(t, (3, 3))
        r, c = divmod(i, cols)
        x, y = 10 + c * CW, 34 + r * CH
        board.alpha_composite(bg, (x, y))
        dr.text((x, y + 260), k, fill=(25, 35, 55))
    board.convert("RGB").save(out_png)


def cmd_cut_symbols(s1_path, s2_path, outdir, strict_axis=False):
    """一次调用同时切 S1、S2 两张图集，只覆盖对应 12 个键文件，绝不清空目录内其他批次文件。"""
    os.makedirs(outdir, exist_ok=True)
    pairs = [(s1_path, S1_KEYS), (s2_path, S2_KEYS)]
    cut_keys = []
    for path, keys in pairs:
        im = Image.open(path).convert("RGB")
        full_rgb, ordered = extract_components_ordered(im, expected_n=6)
        for key, comp in zip(keys, ordered):
            save_square_symbol(full_rgb, comp, os.path.join(outdir, key + ".png"))
            cut_keys.append(key)
            print(f"CUT {key}: bbox={comp['bbox']}")
    all_keys = S1_KEYS + S2_KEYS
    draw_symbols_checker_board(outdir, all_keys, os.path.join(outdir, "symbols_board.png"))
    axis_bad = []
    for k, sg in [("nwse", 1), ("nesw", -1)]:
        arr = np.array(Image.open(os.path.join(outdir, k + ".png")).convert("RGBA").resize((384, 384), Image.Resampling.LANCZOS))
        reason, _, _ = axis_probe(arr, sg)
        print(f"AXIS {k}: {reason}")
        if not str(reason).startswith("OK"):
            axis_bad.append((k, reason))
    print(f"SYMBOLS OK -> {outdir} (12 keys + symbols_board.png)")
    if axis_bad and strict_axis:
        print("STRICT-AXIS FAIL: 斜轴纯符号未过 axis_probe，请重画宽贯浅色杆心斜箭（蓝只做窄边、无颈楔、无中段弯月）后再合成")
        return 3
    if axis_bad:
        print("提示：nwse/nesw 有斜轴预警，可先用宽贯浅色杆心斜箭替换后跑 --check-axis 确认")
    return 0


def cmd_check_axis(targets):
    pairs = []  # (label, path, sign)
    for t in targets:
        if os.path.isdir(t):
            for k, sg in [("B2", 1), ("B3", -1), ("nwse", 1), ("nesw", -1)]:
                p = os.path.join(t, k + ".png")
                if os.path.isfile(p):
                    pairs.append((k, p, sg))
        elif os.path.isfile(t):
            bn = os.path.basename(t).lower()
            if bn.startswith("b2") or bn.startswith("nwse"):
                sg = 1
            elif bn.startswith("b3") or bn.startswith("nesw"):
                sg = -1
            else:
                print(f"SKIP {t}: 文件名无法判定斜轴方向（请命名含 B2/B3/nwse/nesw，或直接传含这些文件的目录）")
                continue
            pairs.append((os.path.basename(t), t, sg))
        else:
            print(f"MISSING {t}")
            return 2
    if not pairs:
        print("未找到可检测的 B2/B3/nwse/nesw PNG 文件")
        return 2
    bad = 0
    for label, p, sg in pairs:
        arr = np.array(Image.open(p).convert("RGBA").resize((384, 384), Image.Resampling.LANCZOS))
        reason, pt, frac = axis_probe(arr, sg)
        ok = str(reason).startswith("OK")
        print(f"{'AXIS OK ' if ok else 'AXIS FAIL'} {label} ({p}): {reason}")
        if not ok:
            bad += 1
    return 1 if bad else 0


def main():
    argv = sys.argv[1:]
    if not argv:
        print(__doc__)
        return 2
    if argv[0] == "--cut-symbols":
        if len(argv) < 4:
            print("用法: python compose_bust_layered.py --cut-symbols <s1.png> <s2.png> <out_dir> [--strict-axis]")
            return 2
        return cmd_cut_symbols(argv[1], argv[2], argv[3], strict_axis="--strict-axis" in argv[4:])
    if argv[0] == "--check-axis":
        return cmd_check_axis(argv[1:])
    run_compose_config(argv[0])
    return 0


if __name__ == "__main__":
    sys.exit(main())
