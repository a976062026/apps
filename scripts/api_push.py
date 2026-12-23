# -*- coding: utf-8 -*-
# api_push.py: 经 GitHub Contents/Git Data API 推送本地 HEAD 的差异文件（代理 github.com 不可用时走 api.github.com）
import base64
import concurrent.futures
import json
import subprocess
import sys
import urllib.request

REPO = "a976062026/apps"
BRANCH = "main"
PROXY = "http://127.0.0.1:49440"
TOKEN_FILE = "C:/Users/14424/.tss_gh_token"

tok = open(TOKEN_FILE).read().strip()
op = urllib.request.build_opener(urllib.request.ProxyHandler({"http": PROXY, "https": PROXY}))


def api(method, path, body=None):
    req = urllib.request.Request("https://api.github.com" + path, method=method)
    req.add_header("Authorization", "Bearer " + tok)
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("User-Agent", "tss")
    data = json.dumps(body).encode() if body is not None else None
    if data:
        req.add_header("Content-Type", "application/json")
    r = op.open(req, data, timeout=120)
    return json.loads(r.read().decode())


def main():
    files = [f for f in subprocess.run(["git", "diff", "--name-only", f"origin/{BRANCH}..{BRANCH}"],
                                       capture_output=True, text=True).stdout.splitlines() if f.strip()]
    print("files to push:", len(files), flush=True)

    blobs = {}
    def put_blob(f):
        data = open(f, "rb").read()
        r = api("POST", f"/repos/{REPO}/git/blobs",
                {"content": base64.b64encode(data).decode(), "encoding": "base64"})
        return f, r["sha"]

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
        for f, sha in ex.map(put_blob, files):
            blobs[f] = sha
    print("blobs created:", len(blobs), flush=True)

    ref = api("GET", f"/repos/{REPO}/git/ref/heads/{BRANCH}")
    base_commit = ref["object"]["sha"]
    base_tree = api("GET", f"/repos/{REPO}/git/commits/{base_commit}")["tree"]["sha"]

    tree_items = [{"path": f, "mode": "100644", "type": "blob", "sha": s} for f, s in blobs.items()]
    tree = api("POST", f"/repos/{REPO}/git/trees", {"base_tree": base_tree, "tree": tree_items})
    print("tree:", tree["sha"], flush=True)

    msg = subprocess.run(["git", "log", "-1", "--pretty=%B"], capture_output=True, text=True).stdout.strip()
    commit = api("POST", f"/repos/{REPO}/git/commits",
                 {"message": msg, "tree": tree["sha"], "parents": [base_commit]})
    api("POST", f"/repos/{REPO}/git/refs/heads/{BRANCH}/sha" if False else f"/repos/{REPO}/git/refs/heads/{BRANCH}", None)
    print("commit:", commit["sha"], flush=True)
    # 更新引用
    req = urllib.request.Request(f"https://api.github.com/repos/{REPO}/git/refs/heads/{BRANCH}", method="PATCH")
    req.add_header("Authorization", "Bearer " + tok)
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("Content-Type", "application/json")
    req.add_header("User-Agent", "tss")
    body = json.dumps({"sha": commit["sha"], "force": False}).encode()
    r = op.open(req, body, timeout=60)
    print("ref updated:", json.loads(r.read().decode())["object"]["sha"], flush=True)


if __name__ == "__main__":
    main()
