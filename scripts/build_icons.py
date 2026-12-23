#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从 AList 源批量提取 IPA 官方图标，生成 Pages 可托管的图标库。

流程：
  1. 读 apps.json 的 alist_sources，扫描候选目录下的 IPA（每个目录取最新版）
  2. 对 IPA 用 HTTP Range 只下载 zip 中央目录 + 图标文件（不下载整个 IPA）
  3. 提取 AppIcon*.png，若是 Apple CgBI 格式则解码成标准 PNG
  4. 归一化到 180x180，输出到 icons/ 目录
  5. 生成 icons.json 映射表：alistPath -> 图标文件名

用法：
  python build_icons.py                 # 全量（按每个目录最新版）
  python build_icons.py --limit 20      # 试点：只处理前 20 个
  python build_icons.py --source 5      # 只处理源5
"""
import argparse
import io
import json
import ssl
import struct
import sys
import urllib.parse
import urllib.request
import zlib
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
APPS_JSON = ROOT / "apps.json"
OUT_DIR = ROOT / "icons"
MAP_JSON = ROOT / "icons.json"

CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE
UA = {"User-Agent": "Mozilla/5.0"}

# 强制直连：系统 HTTPS_PROXY 不稳定，会对 AList 源返回 502 Tunnel connection failed
OPENER = urllib.request.build_opener(
    urllib.request.ProxyHandler({}),
    urllib.request.HTTPSHandler(context=CTX),
)


def api_post(base, endpoint, body):
    req = urllib.request.Request(
        base.rstrip("/") + endpoint,
        data=json.dumps(body).encode("utf-8"),
        method="POST",
        headers={**UA, "Content-Type": "application/json"},
    )
    return json.loads(OPENER.open(req, timeout=25).read().decode("utf-8"))


def ranged(url, start, end):
    req = urllib.request.Request(url, headers={**UA, "Range": f"bytes={start}-{end}"})
    r = OPENER.open(req, timeout=40)
    return r.read()


def ranged_suffix(url, n):
    """读取文件最后 n 字节（Range: bytes=-n），不依赖文件总大小。"""
    req = urllib.request.Request(url, headers={**UA, "Range": f"bytes=-{n}"})
    r = OPENER.open(req, timeout=40)
    return r.read()


def list_dir(base, path):
    d = api_post(base, "/api/fs/list", {
        "path": path, "password": "", "page": 1, "per_page": 200, "refresh": False,
    })
    if d.get("code") != 200:
        return []
    return (d.get("data") or {}).get("content") or []


def get_raw_url(base, path):
    d = api_post(base, "/api/fs/get", {
        "path": path, "password": "", "redirect": False,
    })
    if d.get("code") != 200:
        return None, None
    data = d.get("data") or {}
    return data.get("raw_url"), data.get("size")


def pick_latest_ipa(items):
    """取目录里最新的一个 IPA（按 AList modified 时间戳）。"""
    ipas = [x for x in items
            if not x.get("is_dir") and x["name"].lower().endswith((".ipa", ".tipa"))]
    if not ipas:
        return None
    ipas.sort(key=lambda x: x.get("modified") or 0, reverse=True)
    return ipas[0]


def parse_central_dir(url, total):
    """用 Range 读 zip 尾部 EOCD + 中央目录，返回 {name: (local_header_off, comp_size, method)}。

    不依赖 API 返回的 total：AList 防盗链可能把 raw_url 换成警告文档，size 与真实文件不符。
    改用负偏移读取尾部（覆盖 EOCD 最大 64KB 注释），从 EOCD 自身取中央目录偏移。
    """
    tail = ranged_suffix(url, 65557)
    e = tail.rfind(b"PK\x05\x06")
    if e < 0:
        return {}
    cd_size, cd_offset = struct.unpack("<II", tail[e + 12:e + 20])
    if cd_size == 0 or cd_offset == 0xFFFFFFFF:
        return {}
    cd = ranged(url, cd_offset, cd_offset + cd_size - 1)
    entries = {}
    pos = 0
    while pos + 46 <= len(cd) and cd[pos:pos + 4] == b"PK\x01\x02":
        fnlen, exlen, cmtlen = struct.unpack("<HHH", cd[pos + 28:pos + 34])
        comp_size = struct.unpack("<I", cd[pos + 20:pos + 24])[0]
        lho = struct.unpack("<I", cd[pos + 42:pos + 46])[0]
        method = struct.unpack("<H", cd[pos + 10:pos + 12])[0]
        name = cd[pos + 46:pos + 46 + fnlen].decode("utf-8", "replace")
        entries[name] = (lho, comp_size, method)
        pos += 46 + fnlen + exlen + cmtlen
    return entries


def unzip_entry(comp, method):
    """zip 条目解压：0=stored, 8=deflate, 14=LZMA（zip LZMA 头: 2B版本+2B属性长度+属性+LZMA1 raw 流）。"""
    if method == 0:
        return comp
    if method == 8:
        return zlib.decompress(comp, -15)
    if method == 14:
        import lzma
        psize = struct.unpack("<H", comp[2:4])[0]
        props = comp[4:4 + psize]
        d = props[0]
        lc, rem, lp, pb = d % 9, d // 9, (d // 9) % 5, (d // 9) // 5
        dict_size = struct.unpack("<I", props[1:5])[0]
        dec = lzma.LZMADecompressor(format=lzma.FORMAT_RAW, filters=[
            {"id": lzma.FILTER_LZMA1, "lc": lc, "lp": lp, "pb": pb, "dict_size": dict_size}])
        return dec.decompress(comp[4 + psize:])
    raise ValueError(f"unsupported zip method {method}")


def extract_icon_png(url, entries):
    """定位并 Range 提取图标 PNG，返回原始字节（可能是 CgBI）。"""
    candidates = [n for n in entries
                  if n.lower().endswith(".png") and "icon" in n.lower()
                  and "60x60" in n.lower()]
    if not candidates:
        candidates = [n for n in entries
                      if n.lower().endswith(".png") and "icon" in n.lower()]
    if not candidates:
        return None
    for name in candidates:
        try:
            lho, comp_size, method = entries[name]
            lh = ranged(url, lho, lho + 30)
            fnlen, exlen = struct.unpack("<HH", lh[26:30])
            data_start = lho + 30 + fnlen + exlen
            comp = ranged(url, data_start, data_start + comp_size - 1)
            return unzip_entry(comp, method)
        except Exception:
            continue
    return None


def decode_cgbi(png):
    """Apple CgBI PNG -> 标准 RGBA bytes + (w,h)。普通 PNG 直接解码。"""
    if b"CgBI" not in png[:32]:
        im = Image.open(io.BytesIO(png)).convert("RGBA")
        return im.size[0], im.size[1], im.tobytes()
    pos = 8
    idat = b""
    w = h = None
    while pos < len(png):
        ln = struct.unpack(">I", png[pos:pos + 4])[0]
        typ = png[pos + 4:pos + 8]
        chunk = png[pos + 8:pos + 8 + ln]
        if typ == b"IHDR":
            w, h = struct.unpack(">II", chunk[:8])
        elif typ == b"IDAT":
            idat += chunk
        pos += 12 + ln
    if not w or not h:
        raise ValueError("CgBI 无 IHDR")
    raw = zlib.decompress(idat, -15)
    bpp = 4
    stride = w * bpp
    rows = []
    prev = bytearray(stride)
    p = 0
    for _ in range(h):
        f = raw[p]
        p += 1
        line = bytearray(raw[p:p + stride])
        p += stride
        for i in range(stride):
            a = line[i - bpp] if i >= bpp else 0
            b = prev[i]
            cc = prev[i - bpp] if i >= bpp else 0
            if f == 1:
                line[i] = (line[i] + a) & 255
            elif f == 2:
                line[i] = (line[i] + b) & 255
            elif f == 3:
                line[i] = (line[i] + (a + b) // 2) & 255
            elif f == 4:
                pp = a + b - cc
                pa, pb, pc = abs(pp - a), abs(pp - b), abs(pp - cc)
                pr = a if pa <= pb and pa <= pc else (b if pb <= pc else cc)
                line[i] = (line[i] + pr) & 255
        rows.append(bytes(line))
        prev = line
    out = bytearray()
    for row in rows:
        for i in range(0, len(row), 4):
            bb, gg, rr, aa = row[i], row[i + 1], row[i + 2], row[i + 3]
            if 0 < aa < 255:
                rr = min(255, rr * 255 // aa)
                gg = min(255, gg * 255 // aa)
                bb = min(255, bb * 255 // aa)
            out += bytes((rr, gg, bb, aa))
    return w, h, bytes(out)


def app_name_from_path(path, filename):
    """从 IPA 文件名推断 app 名（去掉版本号和扩展名）。"""
    stem = filename.rsplit(".", 1)[0]
    import re
    name = re.split(r"[_ ]?\d+\.\d+", stem)[0]
    name = re.sub(r"[-_ ].*$", "", name).strip()
    return name or Path(path).name


def safe_key(path):
    """alistPath -> 安全文件名 key。"""
    h = 0
    for b in path.encode("utf-8"):
        h = ((h << 5) - h + b) & 0xFFFFFFFF
    return f"{h:08x}"


def process_one(src, path):
    """处理单个预设目录：找最新 IPA -> 提取图标 -> 落盘。返回 (ipa_path, dir_key, entry, name, w, h)。"""
    base = src.get("baseUrl")
    items = list_dir(base, path)
    ipa = pick_latest_ipa(items)
    if not ipa:
        return None
    ipa_path = path.rstrip("/") + "/" + ipa["name"]
    url, total = get_raw_url(base, ipa_path)
    if not url or not total:
        return None
    entries = parse_central_dir(url, total)
    raw_png = extract_icon_png(url, entries)
    if not raw_png:
        return None
    w, h, rgba = decode_cgbi(raw_png)
    im = Image.frombytes("RGBA", (w, h), rgba)
    im.thumbnail((180, 180), Image.LANCZOS)
    key = safe_key(ipa_path)
    out_file = f"{key}.png"
    im.save(OUT_DIR / out_file, "PNG")
    name = app_name_from_path(path, ipa["name"])
    entry = {"file": out_file, "name": name, "source": src.get("name")}
    return ipa_path, path.rstrip("/"), entry, name, w, h, ipa["name"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0, help="最多处理多少个 app")
    ap.add_argument("--source", type=int, default=0, help="只处理第 N 个源（1-based）")
    ap.add_argument("--workers", type=int, default=8, help="并发数（默认 8）")
    ap.add_argument("--force", action="store_true", help="忽略已有图标，强制重新提取")
    args = ap.parse_args()

    cfg = json.loads(APPS_JSON.read_text(encoding="utf-8"))
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    mapping = {}
    processed = 0
    failed = 0
    skipped_cached = 0

    # 已有映射：命中且图标文件存在的目录直接复用（--force 时忽略）
    old_mapping = {}
    if MAP_JSON.exists() and not args.force:
        try:
            old_mapping = json.loads(MAP_JSON.read_text(encoding="utf-8"))
        except Exception:
            old_mapping = {}

    sources = cfg.get("alist_sources", [])
    if args.source:
        sources = sources[args.source - 1:args.source]

    # 先收集所有任务（已缓存的目录直接复用旧映射）
    tasks = []
    for src in sources:
        base = src.get("baseUrl")
        if not base:
            continue
        for preset in src.get("presetDirs", []):
            path = preset.get("path") if isinstance(preset, dict) else preset
            if not path:
                continue
            dir_key = path.rstrip("/")
            if dir_key in old_mapping:
                cached = old_mapping[dir_key]
                if (OUT_DIR / cached.get("file", "")).exists():
                    for k, v in old_mapping.items():
                        if v.get("file") == cached.get("file"):
                            mapping[k] = v
                    skipped_cached += 1
                    continue
            tasks.append((src, path))
    if args.limit:
        tasks = tasks[:args.limit]

    total_tasks = len(tasks)
    print(f"待处理目录: {total_tasks} (缓存复用 {skipped_cached}), 并发: {args.workers}", flush=True)

    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        futures = {ex.submit(process_one, src, path): (src, path) for src, path in tasks}
        for idx, fut in enumerate(as_completed(futures), 1):
            src, path = futures[fut]
            try:
                result = fut.result()
                if not result:
                    continue
                ipa_path, dir_key, entry, name, w, h, ipa_name = result
                # 双 key：IPA 完整路径 + 所在目录（目录级回退，覆盖同目录其他版本）
                mapping[ipa_path] = entry
                mapping[dir_key] = entry
                processed += 1
                if processed % 20 == 0 or processed <= 5:
                    print(f"[{processed:4d}] OK {name} <- {ipa_name} ({w}x{h})", flush=True)
            except Exception as ex:
                failed += 1
                print(f"  FAIL {path}: {type(ex).__name__}: {str(ex)[:100]}", file=sys.stderr, flush=True)
            if idx % 100 == 0:
                print(f"  ...进度 {idx}/{total_tasks} (成功 {processed}, 失败 {failed})", flush=True)

    MAP_JSON.write_text(
        json.dumps(mapping, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"\n完成: {processed} 个图标, {failed} 失败, 映射表 {len(mapping)} 条", flush=True)
    print(f"映射表: {MAP_JSON}", flush=True)


if __name__ == "__main__":
    main()
