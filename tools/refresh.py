# SPDX-License-Identifier: Apache-2.0
"""Look at every app's own repository and write data/live.json: newest file, version, size, checksum, downloads, licence.

    GITHUB_TOKEN=... python tools/refresh.py            (the token only raises the request limit)

Nothing is mirrored: the store links to the author's file."""
import concurrent.futures
import fnmatch
import hashlib
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import f3x

LIVE = os.path.join(ROOT, "data", "live.json")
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


def look(source):
    """what the author offers right now"""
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
    else:
        path = urllib.parse.quote(source["path"])
        out.update(url="https://raw.githubusercontent.com/%s/%s/%s" % (repo, info["default_branch"], path), version=None, downloads=None,
                   updated=api("repos/%s/commits?per_page=1&path=%s" % (repo, path))[0]["commit"]["committer"]["date"][:10],
                   file=os.path.basename(source["path"]))
    data = fetch(out["url"], f3x.MAX_FILE)
    out.update(name=f3x.parse(data)["name"], size=len(data), sha256=hashlib.sha256(data).hexdigest())
    return out


def apps():
    base = os.path.join(ROOT, "apps")
    for i in sorted(os.listdir(base)):
        with open(os.path.join(base, i, "app.json"), encoding="utf-8") as f:
            yield i, json.load(f)


def main(only=None):
    try:
        with open(LIVE, encoding="utf-8") as f:
            live = json.load(f)
    except FileNotFoundError:
        live = {}
    items = [(i, a) for i, a in apps() if not only or i in only]

    def one(item):
        i, a = item
        try:
            return i, look(a["source"]), None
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
    main(set(sys.argv[1:]))
