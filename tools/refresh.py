# SPDX-License-Identifier: Apache-2.0
"""Look at every app's own repository and write data/live.json: newest file, version, size, checksum, downloads, licence.

    GITHUB_TOKEN=... python tools/refresh.py [--built DIR] [app ...]        (the token only raises the request limit)

The store links to the author's file. The exception is an app with "build" in its app.json: tools/compile.py makes the file from the
source, --built puts what it made into this repository's release "built-from-source" (needs gh), and the store links there."""
import concurrent.futures
import fnmatch
import functools
import hashlib
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import f3x

LIVE = os.path.join(ROOT, "data", "live.json")
STORE, TAG = "Prime-Tec/bandstand", "built-from-source"
HOSTS = ("github.com", "raw.githubusercontent.com", "release-assets.githubusercontent.com", "objects.githubusercontent.com",
         "user-images.githubusercontent.com", "private-user-images.githubusercontent.com", "camo.githubusercontent.com",
         "github-production-user-asset-6210df.s3.amazonaws.com")


class OnlyGitHub(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        check_host(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def check_host(url):
    u = urllib.parse.urlsplit(url)
    if u.scheme != "https" or u.hostname not in HOSTS:
        raise ValueError("only files on GitHub can be used, not " + (u.hostname or url)[:80])


@functools.lru_cache(maxsize=8)                       # GitHub counts every download of a release file, so never take one twice
def fetch(url, limit):
    """a file from GitHub, never more than `limit` bytes and never from another site"""
    check_host(url)
    req = urllib.request.Request(url, headers={"User-Agent": "bandstand"})
    with urllib.request.build_opener(OnlyGitHub).open(req, timeout=30) as r:
        data = r.read(limit + 1)
    if len(data) > limit:
        raise ValueError("the file is larger than %d kB" % (limit // 1024))
    return data


def api(path):
    head = {"Accept": "application/vnd.github+json", "User-Agent": "bandstand"}
    if os.environ.get("GITHUB_TOKEN"):
        head["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
    with urllib.request.urlopen(urllib.request.Request("https://api.github.com/" + path, headers=head), timeout=30) as r:
        return json.load(r)


def last_commit(repo, path):
    return api("repos/%s/commits?per_page=1&path=%s" % (repo, urllib.parse.quote(path)))[0]


def read_live():
    try:
        with open(LIVE, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {}


def look(source, old=None):
    """what the author offers right now. old = the last answer: a release file that is still the same is not downloaded again"""
    repo = source["repo"]
    info = api("repos/" + repo)
    out = {"license": (info.get("license") or {}).get("spdx_id"), "stars": info["stargazers_count"]}
    if out["license"] == "NOASSERTION":
        out["license"] = None
    if source["type"] == "release":
        rels = [r for r in api("repos/%s/releases?per_page=30" % repo) if not r["draft"]]
        hits = [(r, a) for r in rels for a in r["assets"] if fnmatch.fnmatchcase(a["name"], source["asset"])]
        if not hits:
            raise ValueError("no release has a file called " + source["asset"])
        rel, asset = hits[0]
        out.update(url=asset["browser_download_url"], version=rel["tag_name"], updated=asset["updated_at"][:10],
                   downloads=sum(a["download_count"] for _, a in hits), file=asset["name"])
        if old and old.get("sha256") and asset.get("digest") == "sha256:" + old["sha256"]:
            return {**out, **{k: old[k] for k in ("name", "size", "sha256")}}
    else:
        path = urllib.parse.quote(source["path"])
        out.update(url="https://raw.githubusercontent.com/%s/%s/%s" % (repo, info["default_branch"], path), version=None, downloads=None,
                   updated=last_commit(repo, source["path"])["commit"]["committer"]["date"][:10],
                   file=os.path.basename(source["path"]))
    data = fetch(out["url"], f3x.MAX_FILE)
    out.update(name=f3x.parse(data)["name"], size=len(data), sha256=hashlib.sha256(data).hexdigest())
    return out


def publish(built):
    """put freshly built files into the release and return {id: what live.json says about them}"""
    with open(os.path.join(built, "built.json"), encoding="utf-8") as f:
        told = json.load(f)
    out, files = {}, []
    for i, b in told["apps"].items():
        out[i] = {"tried": b["commit"]}
        if b.get("file"):
            path = os.path.join(built, os.path.basename(b["file"]))
            with open(path, "rb") as f:
                data = f.read(f3x.MAX_FILE + 1)
            out[i]["built"] = {"commit": b["commit"], "updated": b["updated"], "file": b["file"], "license": b["license"], "name": f3x.parse(data)["name"], "size": len(data),
                               "sha256": hashlib.sha256(data).hexdigest(), "compiler": told["compiler"]}
            files.append(path)
    if files:
        gh = lambda *a, **k: subprocess.run(["gh", *a, "-R", STORE], **k)
        if gh("release", "view", TAG, capture_output=True).returncode:
            gh("release", "create", TAG, "--title", "Apps built from source", "--notes",
               "The store's robot compiles these files from their authors' published code. The name says which app and which commit. Get them from the "
               "[store](https://prime-tec.github.io/bandstand/), every page there links to the source.", check=True)
        gh("release", "upload", TAG, *files, "--clobber", check=True)
    return out


def ours():
    """our own release files: {name: downloads}"""
    try:
        return {a["name"]: a["download_count"] for a in api("repos/%s/releases/tags/%s" % (STORE, TAG))["assets"]}
    except urllib.error.HTTPError as x:
        if x.code == 404:
            return {}
        raise


def use_built(i, new, built, counts):
    """the same answer, but with the file the store built"""
    return {**new, "url": "https://github.com/%s/releases/download/%s/%s" % (STORE, TAG, built["file"]), **{k: built[k] for k in ("file", "name", "size", "sha256", "updated", "license")},
            "downloads": sum(n for f, n in counts.items() if re.fullmatch(re.escape(i) + r"-[0-9a-f]{7}\.f3x", f)), "built": built}


def apps():
    base = os.path.join(ROOT, "apps")
    for i in sorted(os.listdir(base)):
        with open(os.path.join(base, i, "app.json"), encoding="utf-8") as f:
            yield i, json.load(f)


def main(only=None, built=None):
    live = read_live()
    items = [(i, a) for i, a in apps() if not only or i in only]
    fresh = publish(built) if built else {}
    counts = ours()

    def one(item):
        i, a = item
        old = live.get(i, {})
        try:
            new = look(a["source"], old)
            if a.get("build"):
                mine = {k: v for k, v in (fresh.get(i) or old).items() if k in ("tried", "built")}
                new = use_built(i, {**new, **mine}, mine["built"], counts) if mine.get("built") else {**new, **mine}
            return i, new, None
        except Exception as x:                       # one author's trouble must not stop the others
            return i, None, "%s: %s" % (type(x).__name__, x)

    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        for i, new, err in pool.map(one, items):
            if err:
                print("!", i, err)
                live.setdefault(i, {})["problem"] = True
            else:
                live[i] = new
                print(" ", i, new["version"], new["updated"], new["downloads"])
    known = {i for i, _ in apps()}
    live = {k: v for k, v in sorted(live.items()) if k in known}
    os.makedirs(os.path.dirname(LIVE), exist_ok=True)
    with open(LIVE, "w", encoding="utf-8", newline="\n") as f:
        json.dump(live, f, indent=1, sort_keys=True)
        f.write("\n")


if __name__ == "__main__":
    args = sys.argv[1:]
    main(set(args[2:]), args[1]) if args[:1] == ["--built"] else main(set(args))
