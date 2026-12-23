# -*- coding: utf-8 -*-
# add_name_icons.py: 常见应用官方图标补齐（按名字挂载）
# 从 iTunes Search API 拉取官方 App 图标，icons.json 增加「虚拟路径条目」/named/<名>，
# App 端同名兜底（looseName 相等）即可命中 → 任何未收录路径的同名文件都有正确图标。
# 同时使 build_descriptions.py 能为这些名字生成简介条目（需配合其 /named/ 支持）。
import io
import json
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "icons"
MAP_JSON = ROOT / "icons.json"
UA = {"User-Agent": "Mozilla/5.0"}
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}),
                                     urllib.request.HTTPSHandler(context=__import__("ssl")._create_unverified_context()))

APPS = [
    "QQ音乐", "网易云音乐", "酷狗音乐", "酷我音乐", "喜马拉雅", "荔枝FM",
    "百度输入法", "搜狗输入法", "讯飞输入法", "章鱼输入法", "vivo输入法",
    "腾讯视频", "爱奇艺", "优酷", "芒果TV", "哔哩哔哩", "抖音", "快手",
    "拼多多", "京东", "淘宝", "天猫", "闲鱼", "转转", "得物", "唯品会", "苏宁易购",
    "美团", "大众点评", "饿了么",
    "百度网盘", "阿里云盘", "迅雷", "夸克", "UC浏览器",
    "番茄小说", "七猫小说", "微信读书", "起点读书", "QQ阅读",
    "有道词典", "百度翻译", "有道云笔记", "腾讯文档", "WPS Office",
    "高德地图", "百度地图", "腾讯地图",
    "微博", "知乎", "小红书", "豆瓣", "虎牙直播", "斗鱼",
    "钉钉", "飞书", "携程", "铁路12306", "Keep", "好看视频", "B站",
]

from PIL import Image


def loose(name):
    s = re.sub(r"[_ ]?\d+\.\d+.*$", "", name or "")
    s = re.sub(r"[（(].*?[)）]", "", s)
    return re.sub(r"[^0-9A-Za-z\u4e00-\u9fff]", "", s).lower()


def fetch_itunes(term):
    url = ("https://itunes.apple.com/search?term=" + urllib.parse.quote(term)
           + "&country=cn&entity=software&limit=8")
    req = urllib.request.Request(url, headers=UA)
    data = json.loads(OPENER.open(req, timeout=25).read().decode("utf-8"))
    results = data.get("results") or []
    tgt = loose(term)
    exact = [r for r in results if loose(r.get("trackName") or "") == tgt]
    if exact:
        return exact[0]
    contains = [r for r in results if tgt and tgt in loose(r.get("trackName") or "")]
    if contains:
        return contains[0]
    return results[0] if results else None


def safe_key(name):
    h = 0
    for b in ("named:" + name).encode("utf-8"):
        h = ((h << 5) - h + b) & 0xFFFFFFFF
    return f"{h:08x}"


def main():
    mapping = json.loads(MAP_JSON.read_text(encoding="utf-8"))
    added, mismatched = 0, []
    for name in APPS:
        # 已有同名条目则跳过
        if any((v.get("name") or "") == name and v.get("source") == "appstore" for v in mapping.values()):
            continue
        try:
            r = fetch_itunes(name)
            if not r:
                print(f"  MISS {name}: 无搜索结果")
                mismatched.append((name, "none"))
                continue
            art = r.get("artworkUrl512") or (r.get("artworkUrl100") or "").replace("100x100bb", "512x512bb")
            if not art:
                print(f"  MISS {name}: 无图标URL")
                continue
            png = OPENER.open(urllib.request.Request(art, headers=UA), timeout=30).read()
            im = Image.open(io.BytesIO(png)).convert("RGBA")
            im = im.resize((180, 180), Image.LANCZOS)
            f = safe_key(name) + ".png"
            im.save(OUT_DIR / f, "PNG")
            mapping[f"/named/{name}"] = {"file": f, "name": name, "source": "appstore",
                                         "track": r.get("trackName"), "artist": r.get("artistName")}
            added += 1
            flag = "" if loose(r.get("trackName") or "") == loose(name) else f"  [注意: trackName={r.get('trackName')}]"
            print(f"  OK {name} <- {f} {r.get('artistName','')}{flag}", flush=True)
        except Exception as e:
            print(f"  ERR {name}: {type(e).__name__} {str(e)[:80]}")
            mismatched.append((name, "err"))

    MAP_JSON.write_text(json.dumps(mapping, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n完成: 新增 {added} 个命名条目, 映射表 {len(mapping)} 条")
    if mismatched:
        print("需人工核对:", mismatched)


if __name__ == "__main__":
    main()
