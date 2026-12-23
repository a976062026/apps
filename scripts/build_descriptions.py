#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成应用简介数据 descriptions.json（供 TrollStoreShop 详情页展示）。

数据来源（保持透明）：
  - 分类 / 简介：descriptions_ai.py 中由 AI 依据应用名与公开常识整理的内容（来源标记 ai-curated）；
  - 未收录/名称无法识别：只给出「暂无准确简介，请以应用内说明为准」，不做猜测（uncollected）；
  - 最低系统：从 IPA 的 Info.plist 读取 MinimumOSVersion（Range 读取，见 extract_min_ios.py）；
  - 最低系统（参考）：IPA 提取失败的应用，走 Apple iTunes Search API 按 App Store 目录
    补 minimumOsVersion（见 appstore_minios.py），并标记 minOSSource=appstore；
  - 系统范围标注：目录名中如果写了支持范围（如 iOS17.0-26.0.1）会提取为 system 字段。

输出按「归一化应用名」为 key，所有同名版本共享一份简介。
结构：{ name: { category, summary, features[], suitable, aiGenerated, source, minOS?, system? } }
"""
import json
import re
from pathlib import Path

from descriptions_ai import APPS
from descriptions_web import WEB, MANUAL as WEB_MANUAL
from descriptions_v2 import V2, DESC_ALIASES

ROOT = Path(__file__).resolve().parent.parent
ICONS_JSON = ROOT / "icons.json"
OUT = ROOT / "descriptions.json"
MINIOS = ROOT / "scripts" / "minios_cache.json"
APPSTORE_MINIOS = ROOT / "scripts" / "appstore_minios.json"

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
    appstore_minios = {}
    if APPSTORE_MINIOS.exists():
        appstore_minios = json.loads(APPSTORE_MINIOS.read_text(encoding="utf-8"))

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

    # 屏蔽词（与 apps.json blocked_keywords 一致）：命中的资源不生成简介条目
    # 注意：path_blocked 供下方 genexpr 闭包引用，必须先于循环定义
    blocked_kws = []
    apps_cfg = ROOT / "apps.json"
    if apps_cfg.exists():
        try:
            blocked_kws = json.loads(apps_cfg.read_text(encoding="utf-8")).get("blocked_keywords") or []
        except Exception:
            blocked_kws = []

    def path_blocked(p):
        return any(kw and kw in p for kw in blocked_kws)

    for nk in paths_by_key:
        if nk not in keys and not any(path_blocked(p) for p in paths_by_key[nk]):
            keys.append(nk)

    # 命名条目（/named/ 官方图标挂载的常见应用名）也生成简介 key
    for k, v in icons.items():
        if k.startswith("/named/"):
            nk = norm(clean(v.get("name", "")))
            if nk and nk not in keys:
                keys.append(nk)

    apps_clean = {clean(k): v for k, v in APPS.items()}
    web_clean = {clean(k): v for k, v in WEB.items()}
    v2_clean = {clean(k): v for k, v in V2.items()}

    # web 覆盖层中手工整理的 key（如微信多开变体「微信qy」）无同名 IPA 条目，也要生成
    for k in web_clean:
        if k not in keys:
            keys.append(k)

    # 别名 key（如 IPCCReplacer308 → IPCCReplacer）也要生成，最后复制规范条目内容
    for alias in DESC_ALIASES:
        if alias not in keys:
            keys.append(alias)

    result = {}
    curated = 0
    web_hits = 0
    uncollected = 0
    v2_hits = 0
    with_min = 0
    with_sys = 0

    for key in keys:
        # 屏蔽词命中的资源（如虚拟定位）不生成/保留简介条目
        if any(path_blocked(p) for p in paths_by_key.get(key, [])):
            continue
        v2_entry = v2_clean.get(clean(key))
        web_entry = web_clean.get(clean(key))
        entry = apps_clean.get(clean(key))
        os_note = None
        risk_note = None
        if v2_entry is not None:
            # V2 覆盖层优先：按「定义 + 具体特性 + 适用」模板重写的版本（来源仍标 ai-curated）
            cat = v2_entry.get("category", "其他")
            summary = v2_entry.get("summary", "")
            feats = v2_entry.get("features", [])
            suitable = v2_entry.get("suitable", "")
            os_note = v2_entry.get("osNote")
            risk_note = v2_entry.get("riskNote")
            source = "ai-curated"
            curated_ok = True
            curated += 1
            v2_hits += 1
        elif web_entry is not None:
            # web 覆盖层优先：公开文章人工核对内容（source=web-article）
            cat = web_entry.get("category", "其他")
            summary = web_entry.get("summary", "")
            feats = web_entry.get("features", [])
            suitable = web_entry.get("suitable", "")
            os_note = web_entry.get("osNote")
            risk_note = web_entry.get("riskNote")
            source = "manual" if clean(key) in WEB_MANUAL else "web-article"
            curated_ok = True
            web_hits += 1
        elif entry is None:
            cat, summary, feats, suitable = (
                "其他",
                "暂无该应用的简介信息，请以 App 内实际功能为准。",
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
        if os_note:
            item["osNote"] = os_note
        if risk_note:
            # 红字风险提示（详情页以红色字体展示）
            item["riskNote"] = risk_note
        if minvers:
            item["minOS"] = sorted(minvers, key=ver_tuple)[-1]
            item["minOSSource"] = "ipa"
            with_min += 1
        else:
            # IPA 提取失败 → 用 App Store 目录参考值（诚实标注来源）
            ref = appstore_minios.get(key) or appstore_minios.get(clean(key))
            if ref and ref.get("minOS"):
                item["minOS"] = str(ref["minOS"])
                item["minOSSource"] = "appstore"
                with_min += 1
        # 目录标注过滤：目录名里的 iOS 范围常与 IPA 真实 MinimumOSVersion 冲突
        # （如 FilzaJailedDS 目录写 iOS17-26，IPA 实际最低 7.0）。若标注下限比 minOS
        # 高出 3 个大版本以上，视为上传者针对特定越狱/巨魔环境的标注，不作为「支持系统」
        # 展示，避免给出与 IPA 元数据矛盾的信息。
        if sys_labels and minvers:
            ipa_major = (ver_tuple(sorted(minvers, key=ver_tuple)[-1]) or (0,))[0]
            compatible = []
            for lab in sys_labels:
                lo = (re.findall(r"\d+", lab) or [0])[0]
                lo = int(lo)
                if lo == 0 or ipa_major == 0 or lo - ipa_major <= 2:
                    compatible.append(lab)
            sys_labels = compatible
        if sys_labels:
            pretty = []
            for lab in sys_labels[:2]:
                t = re.sub(r"(?i)ios\s*", "iOS ", lab)
                t = re.sub(r"\s*-\s*", "–", t)
                pretty.append(t.strip())
            item["system"] = " / ".join(pretty)
            with_sys += 1
        result[key] = item

    # 别名 key：完整复制规范条目（含 minOS/system 等提取字段），保证别名与规范应用展示一致
    for alias, canon in DESC_ALIASES.items():
        if canon in result:
            result[alias] = dict(result[canon])
        elif alias in result:
            # 规范条目被屏蔽词过滤等未生成时，别名也不应出现
            del result[alias]

    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"生成 {len(result)} 条简介：web 文章 {web_hits}，AI 整理 {curated}，未收录 {uncollected}")
    print(f"含 minOS {with_min} 条，含目录系统标注 {with_sys} 条")
    print(f"输出: {OUT}")


if __name__ == "__main__":
    main()
