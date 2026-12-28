#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""词库与检测器自测（改动 check.py / lexicon.tsv 后必须跑）
用法：python selftest.py
"""
import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("bw_check", HERE / "check.py")
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)
LEX = check.load_lexicon()


def terms(text, strict=True, allow=()):
    return [h["term"] for h in check.scan(text, LEX, allow=set(allow), strict=strict)]


def main():
    errs = []
    # 1) 用户平台自检报告里的 10 个词必须全部命中（字面）
    sample = "精确 所有 最 胸 px 后台 官方 极 神 精准"
    got = set(terms(sample))
    for w in ["精确", "所有", "最", "胸", "px", "后台", "官方", "极", "神", "精准"]:
        if w not in got:
            errs.append(f"漏检：{w}")
    # 2) 干净平替文本 --strict 必须 0 命中
    clean = "运行中、准星选择、准头、32 像素、非商用同人、星港、霜原、表情、衣襟前饰针、相关权利方。"
    if terms(clean, strict=True):
        errs.append("误伤干净文本：" + ",".join(terms(clean, strict=True)))
    # 3) 长词优先：最高级只保留长词，不重复报单字
    t = terms("这是最高级的配置")
    if t.count("最高级") != 1 or "最" in t:
        errs.append(f"长词优先异常：{t}")
    # 4) 词间夹空格仍能命中
    if "后台" not in terms("后 台 运行"):
        errs.append("空格拆字变体漏检：后 台")
    # 5) --allow 白名单生效
    if "神" in terms("神域", allow=("神",)):
        errs.append("--allow 白名单未生效")
    # 6) 关键词冲突样例：含「神」的词会命中单字敏感；替代用的地区名干净
    if "神" not in terms("神域"):
        errs.append("关键词冲突样例异常：神域 未命中 神")
    if terms("星港 霜原", strict=True):
        errs.append("星港/霜原 不应命中")
    # 7) 2026-12-27 用户第三方检测软件实测新词与单字全部命中（长词优先不重复不影响清零）
    new_bad = "蕾丝 中心 首次 首 全套 大色 抢眼 点击热点 群青".split(" ")
    got_new = set(terms(" ".join(new_bad), strict=True))
    for w in ["蕾丝", "中心", "首次", "首", "全套", "大色", "抢", "点击", "群"]:
        if w not in got_new:
            errs.append("新词漏检：" + w)
    # 8) 本次平替表达与新统一声明句在 --strict 下 0 命中
    clean2 = ("白纱几何纹眼罩、宝蓝嵌条、落点就选在深色圆点正中、落点就在十字交汇的白面正中、"
              "恢复本套安装前备份的原设置、17 枚 Windows 鼠标指针整套、大块面套色、每张脸都很醒目。" + "个人同人二创，非商用，与游戏版权方无关。角色版权归原作者及相关权利方。图片与指针由 AI 辅助参与制作，已逐枚核对指向与定位坐标。")
    if terms(clean2, strict=True):
        errs.append("新平替文本误伤：" + ",".join(terms(clean2, strict=True)))
    # 9) 2026-12-27 第三批正文检测：试用 与 tm（含 html/htm 后缀内含 tm）全部命中，平替后 0 命中
    got_t = terms("光标试用预览", strict=True)
    if "试用" not in got_t:
        errs.append("新词漏检：试用")
    for s_html in ("光标试用.html", "网页文件.htm", "大写 HTML 后缀", "纯 TM 字样"):
        if "tm" not in terms(s_html, strict=True):
            errs.append(f"tm 漏检（应大小写与 html/htm 子串均命中）：{s_html} -> {terms(s_html, strict=True)}")
    clean3 = ("压缩包里附带一个网页预览文件，完整解压后用浏览器打开就能切换 17 个状态看效果，不会改电脑设置。"
              "17 枚 Windows 鼠标指针整套。交叉交汇处杆面清晰可见，针心嵌紫晶菱形。暂时点不了。"
              "个人同人二创，非商用，与游戏版权方无关。角色版权归原作者及相关权利方。图片与指针由 AI 辅助参与制作，已逐枚核对指向与定位坐标。")
    if terms(clean3, strict=True):
        errs.append("第三批平替干净句误伤：" + ",".join(terms(clean3, strict=True)))
    # 10) 2026-12-27 第 2 批外部检测补录：药、专属、甲 单字与词组全部命中，平替后干净句 0 命中
    got_k = terms("鼠标指针全套 琉璃药瓶 专属徽章 硬边甲面 点击点", strict=False)
    for w in ["全套", "药", "专属", "甲", "点击"]:
        if w not in got_k:
            errs.append("第 2 批实测词漏检：" + w)
    clean4 = ("17 枚 Windows 鼠标指针整套、深墨紫粗线与硬边切面高光、琉璃炼金瓶与琉璃小瓶、主题徽章、配套圆章、"
              "指针落点就在中央圆点、指针落点固定在十字靶心的正中位置。" +
              "个人同人二创，非商用，与游戏版权方无关。角色版权归原作者及相关权利方。图片与指针由 AI 辅助参与制作，已逐枚核对指向与定位坐标。")
    if terms(clean4, strict=True):
        errs.append("第 2 批平替干净句误伤：" + ",".join(terms(clean4, strict=True)))
    # 11) 2026-12-27 第四批正文报告：新增 操（单字，操作切出）与 标本（图标本身跨词子串）全部命中，平替后 0 命中
    got_r5 = terms("桌面上换操作时 图标本身很密 标本", strict=True)
    for w in ["操", "标本"]:
        if w not in got_r5:
            errs.append("第四批新词漏检：" + w)
    clean5 = ("桌面上切换不同动作时表情也会跟着变，如果你的桌面图标排得很密。" +
              "个人同人二创，非商用，与游戏版权方无关。角色版权归原作者及相关权利方。图片与指针由 AI 辅助参与制作，已逐枚核对指向与定位坐标。")
    if terms(clean5, strict=True):
        errs.append("第四批平替干净句误伤：" + ",".join(terms(clean5, strict=True)))
    # 12) 2026-12-28 第五批正文外部检测补录：色蝴蝶（蓝色蝴蝶结跨词子串）、习（单字，习惯切出）全部命中，平替后 0 命中
    got_l = terms("蓝色蝴蝶结领结 习惯深色粗描边", strict=True)
    for w in ["色蝴蝶", "习"]:
        if w not in got_l:
            errs.append("第五批新词漏检：" + w)
    clean6 = ("湖蓝蝴蝶结领结、蓝蝴蝶结、蓝色领结、偏好深色粗描边、平时常用素净桌面。" +
              "个人同人二创，非商用，与游戏版权方无关。角色版权归原作者及相关权利方。图片与指针由 AI 辅助参与制作，已逐枚核对指向与定位坐标。")
    if terms(clean6, strict=True):
        errs.append("第五批平替干净句误伤：" + ",".join(terms(clean6, strict=True)))
    # 13) 2026-12-28 预检：小三角 跨词切出 小三（跨词子串，公开词库模拟），平替「三角」后 0 命中
    got_c = terms("粉色小三角 亮粉小三角", strict=True)
    if "小三" not in got_c:
        errs.append("跨词子串漏检：小三")
    clean7 = ("玄石圆环与粉色三角、外沿点一颗亮粉三角、紫蓝双色弧与蓝紫双弧、修身上衣、荷叶边睡裙。" +
              "个人同人二创，非商用，与游戏版权方无关。角色版权归原作者及相关权利方。图片与指针由 AI 辅助参与制作，已逐枚核对指向与定位坐标。")
    if terms(clean7, strict=True):
        errs.append("第六批平替干净句误伤：" + ",".join(terms(clean7, strict=True)))
    # 14) 2026-12-28 外部检测扩展排查补录：服饰类（制服/水手服/无袖/背心/背带/奶白）与单字/词（腰/露）全部命中，平替后 0 命中
    got_w = terms("白色水手帽制服造型 水手服 黑色高领无袖上衣 深蓝金扣背心加背带 配奶白壁纸 不画腰 眼影露了出来 执行官", strict=True)
    for w in ["制服", "水手服", "无袖", "背心", "背带", "奶白", "腰", "露"]:
        if w not in got_w:
            errs.append("第七批新词漏检：" + w)
    clean8 = ("白色水手帽造型、立领白衬衫配大领结，外搭深蓝金扣坎肩，肩头白斗篷；喜欢手账、水手风和浅色桌面的朋友，配米白、浅蓝壁纸。"
              "黑色高领上衣与白外袍；不画下半身；都看得清了；执行官。" +
              "个人同人二创，非商用，与游戏版权方无关。角色版权归原作者及相关权利方。图片与指针由 AI 辅助参与制作，已逐枚核对指向与定位坐标。")
    if terms(clean8, strict=True):
        errs.append("第七批平替干净句误伤：" + ",".join(terms(clean8, strict=True)))
    if errs:
        print("SELFTEST FAIL:")
        for e in errs:
            print(" -", e)
        return 1
    print(f"SELFTEST OK：词库 {len(LEX)} 条，14 组用例全部通过。")
    return 0


if __name__ == "__main__":
    sys.exit(main())