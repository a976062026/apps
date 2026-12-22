#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""批量从网盘 IPA 的 Info.plist 读取 MinimumOSVersion（仅 Range 读必要字节，不下载整个 IPA）。

输出 minios_cache.json: { "<AList IPA 路径>": { "minOS": "15.0", "bundle": "...", "version": "..." } }
可重复运行（已成功的路径直接跳过）。
"""
import json
import ssl
import struct
import sys
import threading
import time
import urllib.request
import zlib
import plistlib
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ICONS_JSON = ROOT / "icons.json"
OUT = ROOT / "scripts" / "minios_cache.json"
UA = "Mozilla/5.0"
CTX = ssl._create_unverified_context()
OPENER = urllib.request.build_opener(
    urllib.request.ProxyHandler({}),
    urllib.request.HTTPSHandler(context=CTX),
)

lock = threading.Lock()


def api_post(base, endpoint, body, timeout=25):
    req = urllib.request.Request(
        base.rstrip("/") + endpoint,
        data=json.dumps(body).encode("utf-8"),
        method="POST",
        headers={**{"User-Agent": UA, "Content-Type": "application/json"}},
    )
    with OPENER.open(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def ranged(url, start, end, timeout=40):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Range": f"bytes={start}-{end}"})
    with OPENER.open(req, timeout=timeout) as r:
        return r.read()


def extract_one(base, path):
    d = api_post(base, "/api/fs/get", {"path": path, "password": "", "redirect": False})
    data = d.get("data") or {}
    url = data.get("raw_url")
    size = data.get("size") or 0
    if not url or not size:
        raise RuntimeError("no raw_url/size")
    tail_len = min(65557, size)
    tail = ranged(url, size - tail_len, size - 1)
    e = tail.rfind(b"PK\x05\x06")
    if e < 0:
        raise RuntimeError("no EOCD")
    cd_size, cd_off = struct.unpack("<II", tail[e + 12:e + 20])
    if not cd_size or cd_off == 0xFFFFFFFF:
        raise RuntimeError("bad EOCD")
    cd = ranged(url, cd_off, cd_off + cd_size - 1)
    pos = 0
    info = None
    while pos + 46 <= len(cd) and cd[pos:pos + 4] == b"PK\x01\x02":
        fnlen, exlen, cmtlen = struct.unpack("<HHH", cd[pos + 28:pos + 34])
        method = struct.unpack("<H", cd[pos + 10:pos + 12])[0]
        csize = struct.unpack("<I", cd[pos + 20:pos + 24])[0]
        lho = struct.unpack("<I", cd[pos + 42:pos + 46])[0]
        name = cd[pos + 46:pos + 46 + fnlen].decode("utf-8", "replace")
        if name.count("/") == 2 and name.endswith("/Info.plist"):
            info = (name, method, csize, lho)
            break
        pos += 46 + fnlen + exlen + cmtlen
    if not info:
        raise RuntimeError("no Info.plist")
    name, method, csize, lho = info
    lh = ranged(url, lho, lho + 29)
    if lh[:4] != b"PK\x03\x04":
        raise RuntimeError("bad local header")
    fnlen, exlen = struct.unpack("<HH", lh[26:30])
    start = lho + 30 + fnlen + exlen
    comp = ranged(url, start, start + csize - 1)
    raw = comp if method == 0 else zlib.decompress(comp, -15)
    pl = plistlib.loads(raw)
    return {
        "minOS": pl.get("MinimumOSVersion"),
        "bundle": pl.get("CFBundleIdentifier"),
        "version": pl.get("CFBundleShortVersionString"),
        "name": pl.get("CFBundleDisplayName") or pl.get("CFBundleName"),
    }


def main():
    icons = json.loads(ICONS_JSON.read_text(encoding="utf-8"))
    apps_cfg = json.loads((ROOT / "apps.json").read_text(encoding="utf-8"))
    bases = [s["baseUrl"] for s in apps_cfg.get("alist_sources", []) if s.get("baseUrl")]

    cache = {}
    if OUT.exists():
        try:
            cache = json.loads(OUT.read_text(encoding="utf-8"))
        except Exception:
            cache = {}

    tasks = []
    for k, v in icons.items():
        if not k.lower().endswith((".ipa", ".tipa")):
            continue
        if k in cache and cache[k].get("minOS"):
            continue
        # 按 source 名匹配 baseUrl；否则依次尝试
        base = None
        src_name = v.get("source")
        for s in apps_cfg.get("alist_sources", []):
            if s.get("name") == src_name:
                base = s.get("baseUrl")
                break
        if base is None:
            base = bases[0] if bases else None
        if base is None:
            continue
        tasks.append((k, base))

    print(f"待提取 {len(tasks)} 个 IPA（缓存 {len(cache)}）", flush=True)
    done = 0
    ok = 0

    def work(k, base):
        try:
            return k, extract_one(base, k), None
        except Exception as e1:
            # 换默认源重试一次（source 名称可能已改）
            if bases and base != bases[0]:
                try:
                    return k, extract_one(bases[0], k), None
                except Exception:
                    pass
            return k, None, f"{type(e1).__name__}: {e1}"

    t0 = time.time()
    with ThreadPoolExecutor(max_workers=12) as ex:
        futs = {ex.submit(work, k, b): k for k, b in tasks}
        for fut in as_completed(futs):
            k, res, err = fut.result()
            done += 1
            with lock:
                if res is not None:
                    cache[k] = res
                    ok += 1
                else:
                    cache.setdefault(k, {})["error"] = (err or "")[:160]
                if done % 25 == 0:
                    OUT.write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding="utf-8")
                    print(f"  {done}/{len(tasks)} ok={ok} {time.time()-t0:.0f}s", flush=True)

    OUT.write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"完成: {done} 个，成功 {ok}，耗时 {time.time()-t0:.0f}s -> {OUT}", flush=True)


if __name__ == "__main__":
    main()
