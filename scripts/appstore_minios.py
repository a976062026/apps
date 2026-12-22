#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""通过 Apple iTunes Search API 补全缺失的最低系统版本。

背景：部分 IPA 从网盘 Range 提取 Info.plist 一直失败（加密包/失效直链），
但其中不少是 App Store 上架的知名应用（WhatsApp、Discord、ChatGPT…）。
iTunes Search API 免费无 key，返回 minimumOsVersion。

诚实性说明：API 返回的是 App Store 当前上架版本的最低系统要求，
与网盘里的修改版/历史版 IPA 可能不一致，因此结果标记 source=appstore，
由展示层标注「参考值」。

输出: scripts/appstore_minios.json  { key: {minOS, trackName, bundleId} }
"""
import json
import re
import ssl
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "scripts" / "appstore_minios.json"

CTX = ssl._create_unverified_context()
import os

PROXY = os.environ.get("HTTPS_PROXY") or os.environ.get("HTTP_PROXY")
HANDLERS = [urllib.request.HTTPSHandler(context=CTX)]
if PROXY:
    HANDLERS.append(urllib.request.ProxyHandler({"https": PROXY, "http": PROXY}))
OPENER = urllib.request.build_opener(*HANDLERS)


def get_json(url, timeout=25):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    return json.loads(OPENER.open(req, timeout=timeout).read())


def norm_name(n):
    """去掉修饰后缀，得到适合检索的干净应用名。"""
    s = re.sub(r"\u200e", "", n)
    s = re.sub(r"[_ ]?\d+\.\d+.*$", "", s)
    s = re.sub(r"[（(].*?[)）]", "", s)
    s = re.sub(r"(破解|去广告|多开|折腾版|纯净版|修改版|赞助版|免费版|无广告|Plus|QY|巨魔砸壳).*$", "", s, flags=re.I)
    s = s.strip(" _-（()）")
    return s


def name_similarity(a, b):
    a, b = a.lower(), b.lower()
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    if a in b or b in a:
        return 0.85
    sa, sb = set(a), set(b)
    inter = len(sa & sb)
    return inter / max(len(sa | sb), 1)


def search_app(term, country):
    q = urllib.parse.quote(term)
    url = f"https://itunes.apple.com/search?term={q}&country={country}&entity=software&limit=5"
    try:
        return get_json(url).get("results", [])
    except Exception:
        return []


def lookup_name(key):
    """对一个应用名做 App Store 检索，返回 (minOS, trackName, bundleId) 或 None。"""
    term = norm_name(key)
    if not term or len(term) < 2:
        return None
    for country in ("cn", "us"):
        results = search_app(term, country)
        best = None
        best_score = 0.0
        for r in results:
            score = name_similarity(term, r.get("trackName", ""))
            if score > best_score:
                best_score = score
                best = r
        if best and best_score >= 0.6:
            mo = best.get("minimumOsVersion")
            if mo:
                return {
                    "minOS": str(mo),
                    "trackName": best.get("trackName", ""),
                    "bundleId": best.get("bundleId", ""),
                    "matchScore": round(best_score, 2),
                }
        time.sleep(0.4)
    return None


def main():
    descriptions = json.loads((ROOT / "descriptions.json").read_text(encoding="utf-8"))
    targets = [k for k, v in descriptions.items() if not v.get("minOS") and not v.get("system")]
    print(f"待补全 {len(targets)} 条")

    existing = {}
    if OUT.exists():
        existing = json.loads(OUT.read_text(encoding="utf-8"))

    got = 0
    for i, key in enumerate(targets):
        if key in existing:
            got += 1
            continue
        r = lookup_name(key)
        if r:
            existing[key] = r
            got += 1
            print(f"  [{i+1}/{len(targets)}] {key} -> iOS {r['minOS']} ({r['trackName']}, match={r['matchScore']})")
        else:
            print(f"  [{i+1}/{len(targets)}] {key} -> 未找到")
        time.sleep(0.3)

    OUT.write_text(json.dumps(existing, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"补全 {got}/{len(targets)}，输出 {OUT}")


if __name__ == "__main__":
    sys.exit(main())
