# -*- coding: utf-8 -*-
# fill_icons.py: 基线目录全量补齐 icons.json 缺失条目（只增不改）
# 复用 build_icons.py 的提取逻辑，扫描 baseline.json 中所有尚未收录的目录，
# 每个目录取最新 IPA 提取官方图标，写入「IPA 完整路径 + 所在目录」双 key。
import io
import json
import sys
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_icons import (APPS_JSON, MAP_JSON, OUT_DIR, api_post, decode_cgbi,
                         extract_icon_png, get_raw_url, list_dir, parse_central_dir,
                         safe_key, app_name_from_path)

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace", line_buffering=True)

BASELINE = Path(__file__).resolve().parent.parent / "baseline.json"
WORKERS = 16


def process_dir(src_name, base, path, old_mapping):
    """处理单个目录：返回 (ipa_path, dir_key, entry, name) 或 None。只处理未收录目录。"""
    dir_key = path.rstrip("/")
    if dir_key in old_mapping:
        return None
    items = list_dir(base, path)
    ipas = [x for x in items
            if not x.get("is_dir") and x["name"].lower().endswith((".ipa", ".tipa"))]
    if not ipas:
        return None
    ipas.sort(key=lambda x: x.get("modified") or 0, reverse=True)
    ipa = ipas[0]
    ipa_path = dir_key + "/" + ipa["name"]
    if ipa_path in old_mapping:
        return None
    url, total = get_raw_url(base, ipa_path)
    if not url or not total:
        return None
    entries = parse_central_dir(url, total)
    raw_png = extract_icon_png(url, entries)
    if not raw_png:
        return None
    w, h, rgba = decode_cgbi(raw_png)
    from PIL import Image
    im = Image.frombytes("RGBA", (w, h), rgba)
    im.thumbnail((180, 180), Image.LANCZOS)
    out_file = f"{safe_key(ipa_path)}.png"
    im.save(OUT_DIR / out_file, "PNG")
    name = app_name_from_path(path, ipa["name"])
    entry = {"file": out_file, "name": name, "source": src_name}
    return ipa_path, dir_key, entry, name, ipa["name"]


def main():
    cfg = json.loads(APPS_JSON.read_text(encoding="utf-8"))
    old_mapping = json.loads(MAP_JSON.read_text(encoding="utf-8")) if MAP_JSON.exists() else {}
    baseline = json.loads(BASELINE.read_text(encoding="utf-8"))
    src_by_name = {s.get("name"): s for s in cfg.get("alist_sources", []) if s.get("baseUrl")}

    disabled = set(cfg.get("disabled_paths") or [])
    tasks = []
    seen = set()
    for src_name, obj in baseline.items():
        src = src_by_name.get(src_name)
        if not src:
            continue
        base = src["baseUrl"]
        for d in obj.get("dirs", []):
            if d in seen:
                continue
            seen.add(d)
            if d.rstrip("/") in old_mapping:
                continue
            if any(dis and dis in d for dis in disabled):
                continue
            tasks.append((src_name, base, d))
    print(f"待补齐目录: {len(tasks)}（基线 {len(seen)}，已收录跳过）", flush=True)

    mapping = dict(old_mapping)
    new_entries = {}
    done = 0
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=WORKERS) as ex:
        from functools import partial
        proc = partial(process_dir, old_mapping=old_mapping)
        futures = {ex.submit(proc, *t): t for t in tasks}
        for fut in as_completed(futures):
            done += 1
            try:
                r = fut.result()
            except Exception as e:
                r = None
                if done % 200 == 0:
                    print(f"  err {type(e).__name__}: {str(e)[:80]}", flush=True)
            if r:
                ipa_path, dir_key, entry, name, ipa_name = r
                mapping[ipa_path] = entry
                mapping[dir_key] = entry
                new_entries[ipa_path] = (name, ipa_name)
            if done % 100 == 0:
                print(f"[{done}/{len(tasks)}] 新增 {len(new_entries)} 用时 {int(time.time()-t0)}s", flush=True)

    MAP_JSON.write_text(json.dumps(mapping, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n完成: 新增 {len(new_entries)} 目录, 映射表 {len(mapping)} 条, 用时 {int(time.time()-t0)}s", flush=True)
    # 抽样打印关键应用
    for k, (name, ipa) in new_entries.items():
        if any(p in name.lower() for p in ["trollrecorder", "trollfools", "qq", "wechat", "微信", "录音"]):
            print("  样本:", name, "<-", ipa)


if __name__ == "__main__":
    main()
