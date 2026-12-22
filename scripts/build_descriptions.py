#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成应用简介数据 descriptions.json（供 TrollStoreShop 详情页展示）。

数据来源（保持透明）：
  - 分类 / 简介：descriptions_ai.py 中由 AI 依据应用名与公开常识整理的内容（来源标记 ai-curated）；
  - 未收录/名称无法识别：只给出「暂无准确简介，请以应用内说明为准」，不做猜测（uncollected）；
  - 最低系统：从 IPA 的 Info.plist 读取 MinimumOSVersion（Range 读取，见 extract_min_ios.py）；
  - 系统范围标注：目录名中如果写了支持范围（如 iOS17.0-26.0.1）会提取为 system 字段。

输出按「归一化应用名」为 key，所有同名版本共享一份简介。
结构：{ name: { category, summary, features[], suitable, aiGenerated, source, minOS?, system? } }
"""
import json
import re
from pathlib import Path

from descriptions_ai import APPS

ROOT = Path(__file__).resolve().parent.parent
ICONS_JSON = ROOT / "icons.json"
OUT = ROOT / "descriptions.json"
MINIOS = ROOT / "scripts" / "minios_cache.json"

BIDI = dict.fromkeys(map(ord, "\u200e\u200f\u202a\u202b\u202c\u202d\u202e"), None)


def norm(n):
    s = re.sub(r"[_ ]?\d+\.\d+.*$", "", n)
    s = re.sub(r"[（(].*?[)）]", "", s)
    s = re.sub(r"(破解|去广告|折腾版|纯净版|修改版|赞助版|免费版|dump|Crack|破解版|无广告).*$", "", s, flags=re.I)
    s = re.sub(r"[_ ]+(国际|海外|中文|版).*$", "", s)
    s = s.strip(" _-（()）")
    return s or n


def clean(s):
    return s.translate(BIDI).strip()


def ver_tuple(v):
    try:
        return tuple(int(x) for x in re.findall(r"\d+", str(v))[:3])
    except Exception:
        return (0,)


SYS_PAT = re.compile(
    r"(?:支持)?\s*iOS\s*\d+(?:\.\d+)?(?:\s*[-~–—至]\s*(?:iOS\s*)?\d+(?:\.\d+)?)?",
    re.I,
)


def main():
    icons = json.loads(ICONS_JSON.read_text(encoding="utf-8"))
    minios = {}
    if MINIOS.exists():
        minios = json.loads(MINIOS.read_text(encoding="utf-8"))

    # 已有键集合（保持设备端已有 key 不丢）；同时补上目录里出现的归一化名
    if OUT.exists():
        old = json.loads(OUT.read_text(encoding="utf-8"))
        keys = list(old.keys())
    else:
        keys = []

    paths_by_key = {}
    for k, v in icons.items():
        if not k.lower().endswith((".ipa", ".tipa")):
            continue
        nk = norm(clean(v.get("name", "")))
        paths_by_key.setdefault(nk, []).append(k)

    for nk in paths_by_key:
        if nk not in keys:
            keys.append(nk)

    apps_clean = {clean(k): v for k, v in APPS.items()}

    result = {}
    curated = 0
    uncollected = 0
    with_min = 0
    with_sys = 0

    for key in keys:
        entry = apps_clean.get(clean(key))
        if entry is None:
            cat, summary, feats, suitable = (
                "其他",
                "该应用的准确简介暂未收录，请以应用内说明为准。",
                [],
                "",
            )
            source = "uncollected"
            curated_ok = False
            uncollected += 1
        else:
            cat, summary, feats, suitable = entry
            source = "ai-curated"
            curated_ok = True
            curated += 1

        # 最低系统：同一应用多个版本取最高 MinimumOSVersion（所需最低系统不低于该值）
        minvers = []
        sys_labels = []
        for p in paths_by_key.get(key, []):
            rec = minios.get(p) or {}
            mo = rec.get("minOS")
            if mo:
                minvers.append(str(mo))
            for m in SYS_PAT.findall(p):
                t = re.sub(r"\s+", "", m)
                t = re.sub(r"^支持", "", t)
                if t and t not in sys_labels:
                    sys_labels.append(t)

        item = {
            "category": cat,
            "summary": summary,
            "features": feats,
            "suitable": suitable,
            "aiGenerated": curated_ok,
            "source": source,
        }
        if minvers:
            item["minOS"] = sorted(minvers, key=ver_tuple)[-1]
            with_min += 1
        if sys_labels:
            pretty = []
            for lab in sys_labels[:2]:
                t = re.sub(r"(?i)ios\s*", "iOS ", lab)
                t = re.sub(r"\s*-\s*", "–", t)
                pretty.append(t.strip())
            item["system"] = " / ".join(pretty)
            with_sys += 1
        result[key] = item

    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"生成 {len(result)} 条简介：AI 整理 {curated}，未收录 {uncollected}")
    print(f"含 minOS {with_min} 条，含目录系统标注 {with_sys} 条")
    print(f"输出: {OUT}")


if __name__ == "__main__":
    main()
