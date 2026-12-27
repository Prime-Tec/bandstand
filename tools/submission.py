# SPDX-License-Identifier: Apache-2.0
"""Turn an "Add an app" issue into a store entry.

    python tools/submission.py check   issue.json out.md     look at everything, write the answer for the issue; exit 1 if something must change
    python tools/submission.py publish issue.json out.md     the same, then write apps/<id>/ and data/live.json

The issue is text from a stranger: it is only ever read as data. Files are taken from GitHub only and with a size limit, pictures are
decoded and saved again, and the program in the .f3x is never run."""
import hashlib
import html
import io
import json
import os
import re
import sys
import unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import f3x
import refresh

from PIL import Image

Image.MAX_IMAGE_PIXELS = 24_000_000
FIELDS = {"App name": "name", "Link to the .f3x file": "file", "One line about it": "tagline", "A little more": "about", "Category": "category",
          "Pictures of the screen": "pictures", "Languages": "languages", "Phone app": "phone", "Tested on": "tested"}
CATS = ("Games", "Everyday", "Maps", "Tools")
COLORS = ["#ff6a4d", "#ffa35c", "#ffd34f", "#9be07a", "#4fcdb0", "#7ed3e0", "#6fa8ff", "#a78bff", "#ff9ecb"]
HUES = [8, 28, 48, 95, 165, 190, 218, 255, 325]


def clean(s, limit):
    s = "".join(c for c in unicodedata.normalize("NFC", s) if c in "\n" or not unicodedata.category(c).startswith("C"))
    return re.sub(r"[ \t]+", " ", s).strip()[:limit].strip()


def fields(body):
    out = {}
    for part in re.split(r"(?m)^### ", "\n" + body.replace("\r\n", "\n"))[1:]:
        head, _, text = part.partition("\n")
        text = text.strip()
        if head.strip() in FIELDS:
            out[FIELDS[head.strip()]] = "" if text == "_No response_" else text
    return out


def source(url):
    """the author's link -> where to look for this and every later version"""
    url = url.strip().strip("<>")
    m = re.fullmatch(r"https://github\.com/([\w.-]+/[\w.-]+)/releases/(?:download/[^/\s]+|latest/download)/([^/\s?#]+)", url)
    if m:
        repo, name = m.group(1), refresh.urllib.parse.unquote(m.group(2))
        loose = re.sub(r"\d+(?:\.\d+)+", "*", re.sub(r"([\[\]*?])", r"[\1]", name))
        names = {a["name"] for r in refresh.api("repos/%s/releases?per_page=5" % repo) for a in r["assets"] if a["name"].endswith(".f3x")}
        first = [a["name"] for r in refresh.api("repos/%s/releases?per_page=1" % repo) for a in r["assets"] if refresh.fnmatch.fnmatchcase(a["name"], loose)]
        return {"type": "release", "repo": repo, "asset": loose if len(first) == 1 and name in names else name}
    m = (re.fullmatch(r"https://raw\.githubusercontent\.com/([\w.-]+/[\w.-]+)/(?:refs/heads/)?[^/\s]+/(\S+?\.f3x)", url)
         or re.fullmatch(r"https://github\.com/([\w.-]+/[\w.-]+)/(?:blob|raw)/[^/\s]+/(\S+?\.f3x)(?:\?raw=true)?", url))
    if m:
        return {"type": "file", "repo": m.group(1), "path": refresh.urllib.parse.unquote(m.group(2))}
    raise ValueError("The link must lead to an .f3x in a GitHub release or in a GitHub repository.")


def code(src):
    """the published source of the band app: native code only, the Kotlin or Java of a phone app does not count. The likeliest files first"""
    tree = refresh.api("repos/%s/git/trees/HEAD?recursive=1" % src["repo"])["tree"]
    hits = [t for t in tree if t["type"] == "blob" and re.search(r"\.(c|cc|cpp|cxx|rs|zig|s|asm)$", t["path"], re.I)]
    stem = lambda p: re.sub(r"[^a-z]", "", os.path.splitext(os.path.basename(p))[0].lower())
    want, home = stem(src.get("path") or src["asset"]), os.path.dirname(src.get("path", ""))
    return [t["path"] for t in sorted(hits, key=lambda t: (not (home and os.path.dirname(t["path"]) == home), stem(t["path"]) != want, -t.get("size", 0)))]


def picture(url):
    im = Image.open(io.BytesIO(refresh.fetch(url, 4_000_000)))
    if im.format not in ("PNG", "JPEG", "WEBP", "GIF"):
        raise ValueError("it is not a PNG, JPEG or WebP")
    im = im.convert("RGB")
    w, h = im.size
    if w < 128 or not 0.55 <= w / h <= 0.74:
        raise ValueError("it is %d by %d. One picture shows one screen, 256 by 402 or the same shape" % (w, h))
    if w / h > 256 / 402:
        cut = round(h * 256 / 402)
        im = im.crop(((w - cut) // 2, 0, (w - cut) // 2 + cut, h))
    else:
        cut = round(w * 402 / 256)
        im = im.crop((0, (h - cut) // 2, w, (h - cut) // 2 + cut))
    return im if im.size == (256, 402) else im.resize((256, 402), Image.LANCZOS)


def colour(rgba):
    n = [0] * len(HUES)
    for i in range(0, len(rgba), 4):
        r, g, b, a = rgba[i:i + 4]
        top, c = max(r, g, b), max(r, g, b) - min(r, g, b)
        if a < 128 or c < 40:
            continue
        h = 60 * (((g - b) / c) % 6 if top == r else (b - r) / c + 2 if top == g else (r - g) / c + 4)
        n[min(range(len(HUES)), key=lambda k: min(abs(HUES[k] - h), 360 - abs(HUES[k] - h)))] += c
    return COLORS[n.index(max(n))] if max(n) else "#ffd34f"


def look(issue):
    f, bad, app, pics, icon, live = fields(issue.get("body") or ""), [], {}, [], None, None
    name, tagline = clean(f.get("name", ""), 28), clean(f.get("tagline", ""), 110).replace("\n", " ")
    if not name:
        bad.append("Give the app a name.")
    if len(tagline) < 10:
        bad.append("Write one line about the app.")
    cat = next((c for c in CATS if c.lower() == f.get("category", "").strip().lower()), None)
    if not cat:
        bad.append("Choose a category: " + ", ".join(CATS) + ".")
    try:
        src = source(f.get("file", ""))
        live = refresh.look(src)
        icon = f3x.icon_rgba(f3x.parse(refresh.fetch(live["url"], f3x.MAX_FILE))["icon"])
    except f3x.Error as x:
        bad.append("The .f3x file: %s." % x)
    except refresh.urllib.error.HTTPError as x:
        bad.append("GitHub answers %d for the .f3x link. Is the repository public?" % x.code)
    except Exception as x:
        bad.append("The .f3x link: %s" % clean(str(x), 200))
    if live:
        try:
            live["code"] = code(src)
            if not live["code"]:
                bad.append("Publish the source code of the band app in `%s` (its .c files, for example), so people can see what they install." % src["repo"])
        except Exception as x:
            bad.append("The source code could not be looked up: %s" % clean(str(x), 200))
    urls = list(dict.fromkeys(html.unescape(u) for u in re.findall(r"https://[^\s)\"'<>\]]+", f.get("pictures", ""))))[:4]
    for n, u in enumerate(urls, 1):
        try:
            pics.append(picture(u))
        except Exception as x:
            bad.append("Picture %d: %s." % (n, clean(str(x), 160).rstrip(".")))
    if not urls:
        bad.append("Add at least one picture of the screen.")
    if bad:
        return bad, None, None, None, None
    phone = clean(f.get("phone", ""), 80).replace("\n", " ")
    if phone.lower() in ("no", "none", "-", "not needed"):
        phone = ""
    owner = src["repo"].split("/")[0]
    about = [clean(p, 500).replace("\n", " ") for p in re.split(r"\n\s*\n", clean(f.get("about", ""), 900)) if p.strip()] or [tagline]
    tested = f.get("tested", "").lower()
    app = {"name": name, "author": owner, "source": src, "category": cat, "tagline": tagline, "about": about,
           "languages": [clean(x, 24) for x in re.split(r"[,\n]", f.get("languages", "")) if x.strip()][:8] or ["English"],
           "phone_app": {"name": phone.split(",")[0].strip(), "os": phone.partition(",")[2].strip() or "Android"} if phone else None,
           "tested": "The author tested it on a real band." if "real" in tested else "Tested in the emulator only so far." if "emulator" in tested else None,
           "pictures": len(pics), "pictures_by": "sent", "added": issue["created_at"][:10], "color": colour(icon), "issue": issue["number"]}
    if src["type"] == "file" and live["code"][0].endswith(".c") and os.path.dirname(live["code"][0]) == os.path.dirname(src["path"]):
        app["build"] = live["code"][0]                       # tools/compile.py tries it; if it does not build, the author's file stays
    return [], app, pics, icon, live


def place(app):
    """the folder name: the same app of the same repository keeps its page, another app with that name gets the author's name too"""
    slug = re.sub(r"[^a-z0-9]+", "-", unicodedata.normalize("NFKD", app["name"]).encode("ascii", "ignore").decode().lower()).strip("-")[:40] or "app-%d" % app["issue"]
    for i, a in refresh.apps():
        if a["source"]["repo"].lower() == app["source"]["repo"].lower() and (i == slug or {**a["source"], "repo": 0} == {**app["source"], "repo": 0}):
            return i, a
    taken = {i for i, _ in refresh.apps()}
    if slug in taken:
        slug += "-" + re.sub(r"[^a-z0-9]+", "-", app["author"].lower()).strip("-")
    return slug, None


def main(mode, issue_file, out):
    with open(issue_file, encoding="utf-8") as f:
        issue = json.load(f)
    issue = issue.get("issue", issue)
    bad, app, pics, icon, live = look(issue)
    mark = "<!-- bandstand %s -->\n" % hashlib.sha256((issue.get("body") or "").encode()).hexdigest()[:16]
    if bad:
        text = "Almost there. Please change this and save, the check runs again by itself:\n\n" + "\n".join("- " + b.replace("@", "@\u200b") for b in bad)
    else:
        slug, old = place(app)
        found = ", ".join("`%s`" % re.sub(r"[`|\n]", "'", p) for p in live["code"][:3]) + (" and %d more" % (len(live["code"]) - 3) if len(live["code"]) > 3 else "")
        text = ("Everything checks out.\n\n| | |\n|---|---|\n| On the band | `%s` |\n| File | `%s`, %d bytes |\n| SHA-256 | `%s` |\n| Repository | `%s` |\n| Source code | %s |\n| Pictures | %d |\n| %s | `app/%s/` |\n\n"
                "A person has a look next, then the app goes live. The code inside the file is not reviewed.") % (
            live["name"].replace("`", "'"), live["file"].replace("`", "'"), live["size"], live["sha256"], app["source"]["repo"], found, app["pictures"], "Updates the page" if old else "New page", slug)
        if mode == "publish":
            d = os.path.join(ROOT, "apps", slug)
            os.makedirs(d, exist_ok=True)
            for n in range(1, 9):
                if os.path.exists(os.path.join(d, "%d.png" % n)):
                    os.remove(os.path.join(d, "%d.png" % n))
            for n, im in enumerate(pics, 1):
                im.save(os.path.join(d, "%d.png" % n), optimize=True)
            Image.frombytes("RGBA", (64, 64), icon).save(os.path.join(d, "icon.png"), optimize=True)
            if old:
                app["added"], app["color"] = old["added"], old["color"]
            with open(os.path.join(d, "app.json"), "w", encoding="utf-8", newline="\n") as f:
                json.dump(app, f, ensure_ascii=False, indent=2)
            refresh.main({slug})
            text = "It is live: https://prime-tec.github.io/bandstand/app/%s/ (give it two minutes to appear). Thank you!\n\nNew releases show up there by themselves within a day. To change the text or pictures, send the form again." % slug
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        f.write(mark + text + "\n")
    print(text)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:4]))
