#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""修复 icons.json 中的占位/劣质图标：用 iTunes Search/Lookup API 换官方图标。

占位图标来源：build_icons.py 从 IPA 提取图标时，重打包应用内 AppIcon60x60 可能
实际是通用占位素材（person.crop.circle / doc / list 等单色 SF Symbols 风格 PNG）。

修复策略：
  1. KNOWN_BUNDLEID 有 bundleId 的 → /lookup?bundleId= 精确取官方图标；
  2. 没有 bundleId 的 → /search?term=名称，只接受 trackName 规范化后完全相等的
     结果（避免 Helium→Helium10 式误匹配），找不到就跳过、保留原样（不瞎换）。

用法：
  python fix_bad_icons.py           # 按 bad_icons.json 修复
  python fix_bad_icons.py --check   # 只列出待修复项
"""
import io
import json
import ssl
import sys
import urllib.parse
import urllib.request
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
ICONS_DIR = ROOT / "icons"
BAD_JSON = Path(__file__).with_name("bad_icons.json")

CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE
OPENER = urllib.request.build_opener(
    urllib.request.ProxyHandler({}),
    urllib.request.HTTPSHandler(context=CTX),
)


# bundleId 白名单（官方应用，lookup 精确命中；经 iTunes 搜索人工核对）
KNOWN_BUNDLEID = {
    "Instagram": "com.burbn.instagram",
    "QQ": "com.tencent.mqq",
    "X": "com.atebits.Tweetie2",
    "YouTube": "com.google.ios.youtube",
    "ChatGPT": "com.openai.chat",
    "网易云音乐": "com.netease.163music",
    "网易云音乐Pro": "com.netease.163music",
    "百度地图": "com.baidu.map",
    "AdGuard": "com.adguard.AdguardExtension",
    "AdGuardPro": "com.adguard.AdguardPro",
    "Telegram": "ph.telegra.Telegraph",
    "Threads": "com.burbn.barcelona",
    "Pinterest": "pinterest",
    "WPS": "com.kingsoft.www.office.wpsoffice",
    "酷狗概念版": "com.kugou.kgyouth",
    "搜狗输入法": "com.sogou.sogouinput",
    "Swiftgram": "app.swiftgram.ios",
}


def http_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    return json.loads(OPENER.open(req, timeout=25).read().decode("utf-8"))


def norm(s):
    return (s or "").strip().lower().replace(" ", "")


def artwork_url(result, size=180):
    a = result.get("artworkUrl512") or result.get("artworkUrl100") or ""
    return a.replace("100x100bb", f"{size}x{size}bb").replace("512x512bb", f"{size}x{size}bb")


def fetch_icon(name, why):
    """返回 (png_bytes, 来源描述) 或 None。"""
    if name in KNOWN_BUNDLEID:
        bid = KNOWN_BUNDLEID[name]
        d = http_json("https://itunes.apple.com/lookup?bundleId=" +
                      urllib.parse.quote(bid) + "&country=cn")
        for r in d.get("results") or []:
            url = artwork_url(r)
            if url:
                return OPENER.open(urllib.request.Request(
                    url, headers={"User-Agent": "Mozilla/5.0"}), timeout=25).read(), f"lookup:{bid}"
        # 中国区没查到（部分应用仅海外区），换美国区
        d = http_json("https://itunes.apple.com/lookup?bundleId=" +
                      urllib.parse.quote(bid) + "&country=us")
        for r in d.get("results") or []:
            url = artwork_url(r)
            if url:
                return OPENER.open(urllib.request.Request(
                    url, headers={"User-Agent": "Mozilla/5.0"}), timeout=25).read(), f"lookup-us:{bid}"
        return None, f"lookup 无结果: {bid}"

    # 无 bundleId：search + trackName 完全相等才接受
    for country in ("cn", "us"):
        d = http_json("https://itunes.apple.com/search?" + urllib.parse.urlencode(
            {"term": name, "entity": "software", "limit": 8, "country": country}))
        for r in d.get("results") or []:
            if norm(r.get("trackName")) != norm(name):
                continue
            url = artwork_url(r)
            if url:
                return OPENER.open(urllib.request.Request(
                    url, headers={"User-Agent": "Mozilla/5.0"}), timeout=25).read(), \
                f"search-{country}:{r.get('trackName')}"
    return None, "search 无精确匹配"


def main():
    check_only = "--check" in sys.argv
    bad = json.loads(BAD_JSON.read_text(encoding="utf-8"))
    print(f"待检查: {len(bad)} 个图标", flush=True)

    fixed, skipped = [], []
    for fname, info in bad.items():
        name, why = info.get("name"), info.get("why", "")
        png, src = fetch_icon(name, why)
        if not png:
            skipped.append((fname, name, src))
            print(f"  跳过 {name!r} ({fname}): {src}", flush=True)
            continue
        if check_only:
            fixed.append((fname, name, src))
            continue
        im = Image.open(io.BytesIO(png)).convert("RGBA")
        im.thumbnail((180, 180), Image.LANCZOS)
        # 确保至少 120x180 可用尺寸（官方 artwork 一般 180+）
        out = ICONS_DIR / fname
        im.save(out, "PNG")
        fixed.append((fname, name, src))
        print(f"  已修复 {name!r} ({fname}) <- {src}", flush=True)

    print(f"\n完成: 可修复 {len(fixed)}, 跳过 {len(skipped)}", flush=True)
    if skipped:
        print("跳过清单（未找到可靠官方图标，保留原样）:")
        for fname, name, src in skipped:
            print(f"  {name!r} ({fname}): {src}")


if __name__ == "__main__":
    main()
