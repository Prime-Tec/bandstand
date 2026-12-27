# SPDX-License-Identifier: Apache-2.0
"""Build the site into site/ from apps/, data/live.json and web/.    python tools/build.py [outdir]"""
import html
import json
import os
import shutil
import sys
from urllib.parse import quote

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = "Prime-Tec/bandstand"
BASE = "https://prime-tec.github.io/bandstand/"
GH = "https://github.com/"
TK = GH + "yksen/fit3-toolkit"
CATS = ["Games", "Everyday", "Maps", "Tools"]
WHAT = {"Games": "Game", "Everyday": "App", "Maps": "Navigation app", "Tools": "Tool"}
HERO = [("lofi-pomodoro", 78), ("katita", 158), ("companion", 100), ("paint", 184), ("inferno", 122)]
e = lambda s: html.escape(str(s), quote=True)

LOGO = ('<svg viewBox="0 0 22 36" aria-hidden="true"><path d="M5 0h12v8H5zM5 28h12v8H5z" fill="currentColor" opacity=".55"/>'
        '<rect y="5" width="22" height="26" rx="6.5" fill="currentColor"/><rect x="3" y="8" width="16" height="20" rx="4" fill="#ffd34f"/></svg>')

STAR = ('<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 2.8l2.8 5.9 6.4.8-4.7 4.4 1.2 6.4L12 17.2l-5.7 3.1 1.2-6.4L2.8 9.5l6.4-.8z" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/></svg>')


def load():
    with open(os.path.join(ROOT, "data", "live.json"), encoding="utf-8") as f:
        live = json.load(f)
    out = []
    for i in sorted(os.listdir(os.path.join(ROOT, "apps"))):
        with open(os.path.join(ROOT, "apps", i, "app.json"), encoding="utf-8") as f:
            a = json.load(f)
        a["id"] = i
        a["live"] = live.get(i, {})
        a["date"] = max(a["added"], a["live"].get("updated") or a["added"])
        out.append(a)
    return sorted(out, key=lambda a: (a["date"], a["added"]), reverse=True)


def page(path, title, desc, body, up="", image="og.png", here="", extra="", scripts=("store.js",), color=""):
    url = BASE + path
    nav = lambda k, href, t, c="": '<a class="%s" href="%s%s"%s>%s</a>' % (c, up, href, ' aria-current="page"' if here == k else "", t)
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="{url}">
<meta property="og:type" content="website"><meta property="og:site_name" content="Bandstand">
<meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{url}"><meta property="og:image" content="{BASE}{image}">
<meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#ff5f3c">
<link rel="icon" href="{up}icon.svg" type="image/svg+xml">
<link rel="preload" href="{up}fonts/gabarito.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{up}style.css">
<link rel="preload" as="image" href="{up}band.webp">
{extra}</head>
<body{f" style='--f:{e(color)}'" if color else ""}>
<a class="skip" href="#main">Skip to content</a>
<header class="top"><div class="wrap">
<a class="logo" href="{up or './'}">{LOGO}Bandstand</a>
<nav>{nav("apps", "#apps", "Apps", "plain")}{nav("setup", "setup/", "Set up")}<a class="btn ghost star" href="{GH}{REPO}">{STAR}<span>Star on GitHub</span></a>{nav("add", "add/", "Add<span>&nbsp;an app</span>", "btn")}</nav>
</div></header>
<main id="main">
{body}
</main>
<footer><div class="wrap">
<div><span class="logo">{LOGO}Bandstand</span>
<p>Made by Galaxy Fit3 owners for Galaxy Fit3 owners. Not affiliated with Samsung. Every download comes from its author's own GitHub page or is built from the author's code by the store's robot, the app's page says which.</p>
<p>The store checks that a file is a complete .f3x for the right firmware and that the app's source code is public. It does not review the code inside, and an app can do anything on your band. Install only what you trust.</p></div>
<ul><li><a href="{up or './'}">All apps</a></li><li><a href="{up}setup/">Set up your band</a></li><li><a href="{up}add/">Add an app</a></li></ul>
<ul><li><a href="{GH}{REPO}">Bandstand on GitHub</a></li><li><a href="{GH}{REPO}/issues/new?template=problem.yml">Report a problem</a></li><li><a href="{TK}">fit3-toolkit by yksen</a></li></ul>
</div></footer>
{"".join('<script src="%s%s"></script>' % (up, s) for s in scripts)}
</body>
</html>
"""


def tile(a, up=""):
    text = " ".join([a["name"], a["author"], a["tagline"], a["category"], *a["about"], *a["languages"]])
    return (f'<a class="tile" href="{up}app/{a["id"]}/" data-name="{e(a["name"])}" data-cat="{a["category"]}" data-date="{a["date"]}" '
            f'data-down="{a["live"].get("downloads") or 0}" data-text="{e(text)}">'
            f'<span class="field" style="--f:{e(a["color"])}"><span class="band"><img src="{up}app/{a["id"]}/1.png" width="256" height="402" loading="lazy" alt=""></span></span>'
            f'<span class="who"><img src="{up}app/{a["id"]}/icon.png" width="46" height="46" alt="" loading="lazy"><span><b>{e(a["name"])}</b><small>{e(a["author"])}</small></span></span>'
            f'<p>{e(a["tagline"])}</p></a>')


def front(apps):
    by = {a["id"]: a for a in apps}
    rail = "".join(f'<a href="app/{i}/" style="--drop:{d}px" aria-label="{e(by[i]["name"])}"><span class="band"><img src="app/{i}/1.png" width="256" height="402" alt=""></span></a>'
                   for i, d in HERO if i in by)
    chips = "".join('<button type="button" value="%s" aria-pressed="%s">%s</button>' % (c, str(not c).lower(), c or "All") for c in [""] + [c for c in CATS if any(a["category"] == c for a in apps)])
    ld = {"@context": "https://schema.org", "@type": "ItemList", "name": "Apps for the Samsung Galaxy Fit3",
          "itemListElement": [{"@type": "ListItem", "position": n, "name": a["name"], "url": f"{BASE}app/{a['id']}/"} for n, a in enumerate(apps, 1)]}
    body = f"""<section class="hero"><div class="wrap">
<div class="say"><h1>Apps for your Galaxy Fit3</h1>
<p>{len(apps)} free apps and games made by people who wear one. Download, send it to the band, done in seconds.</p>
<div class="acts"><a class="btn" href="#apps">Browse apps</a><a class="btn ghost" href="setup/">Set up your band</a></div></div>
<div class="rail">{rail}</div>
</div></section>
<div class="bar"><div class="wrap">
<input id="q" type="search" placeholder="Search {len(apps)} apps" aria-label="Search apps" autocomplete="off">
<div class="chips" role="group" aria-label="Category">{chips}</div>
<select id="sort" aria-label="Order"><option value="new">Newest first</option><option value="name">By name</option><option value="down">Most downloaded</option></select>
</div></div>
<div class="wrap"><div class="grid" id="apps">{"".join(tile(a) for a in apps)}
<a class="tile own" style="background:none;color:inherit" href="add/"><span class="field" style="--f:var(--panel)"><span class="band empty"><b>+</b></span></span>
<span class="who" style="grid-template-columns:1fr"><span><b>Your app here</b><small>Two minutes, no code to write</small></span></span><p>Drop the file, paste your repository, press send.</p></a></div>
<p class="none" hidden>Nothing here by that name. Try a shorter word, or <a href="add/">add the app yourself</a>.</p></div>"""
    return page("", "Bandstand: apps and games for the Samsung Galaxy Fit3",
                f"{len(apps)} free apps and games for the Samsung Galaxy Fit3 (SM-R390): timers, maps, a book reader, an AI assistant, Tetris, a Game Boy emulator. With screenshots, downloads and a setup guide.",
                body, here="apps", extra='<script type="application/ld+json">%s</script>\n' % json.dumps(ld, ensure_ascii=False).replace("<", "\\u003c"))


def app_page(a, apps):
    v, up = a["live"], "../../"
    src = GH + a["source"]["repo"] + ("/tree/HEAD/" + os.path.dirname(a["source"]["path"]) if a["source"]["type"] == "file" else "")
    made = f'{GH}{a["source"]["repo"]}/blob/{v["built"]["commit"]}/{quote(a["build"])}' if v.get("built") and a.get("build") else ""
    kb = lambda n: "%d kB" % max(1, round(n / 1000))
    shots = "".join(f'<button type="button" aria-pressed="{str(n == 1).lower()}"><img src="{n}.png" width="256" height="402" alt="{e(a["name"])}, screen {n}"></button>' for n in range(1, a["pictures"] + 1))
    phone = a.get("phone_app")
    get = (f'<a class="btn" href="{e(v["url"])}" download>Download for the band</a>' if v.get("url") and not v.get("problem")
           else f'<a class="btn" href="{e(src)}">Open the author\'s page</a>')
    if phone:
        get += f'<a class="btn ghost" href="{GH}{e(a["source"]["repo"])}/releases/latest">Get the phone app</a>'
    facts = [("Author", f'<a href="{GH}{e(a["author"])}">{e(a["author"])}</a>'), ("Version", e(v["version"])) if v.get("version") else None,
             ("Updated", e(v.get("updated", a["added"]))), ("Size", kb(v["size"])) if v.get("size") else None,
             ("Downloads", e(v["downloads"])) if v.get("downloads") else None, ("Languages", e(", ".join(a["languages"]))),
             ("Phone app", e(f'{phone["name"]}, {phone["os"]}')) if phone else ("Phone app", "Not needed"), ("Firmware", "R390XXU0AZA3 with the app hub"),
             ("Licence", e(v["license"])) if v.get("license") else ("Licence", "Not stated by the author"), ("Source", f'<a href="{e(src)}">{e(a["source"]["repo"])}</a>'),
             ("Built from", f'commit <a href="{e(made)}">{e(v["built"]["commit"][:7])}</a>') if made else None]
    facts = "".join(f"<dt>{k}</dt><dd>{d}</dd>" for k, d in filter(None, facts))
    near = sorted((x for x in apps if x["id"] != a["id"]), key=lambda x: (x["category"] != a["category"], x["author"] == a["author"]))
    by_pic = "Screens from the author's page." if a.get("pictures_by") == "author" else "Screens made by running this app in the fit3-toolkit emulator." if a.get("pictures_by") == "emulator" else "Screens sent in with the app."
    names = "" if v.get("name", a["name"]) == a["name"] else f" On the band it is called <b>{e(v['name'])}</b>."
    second = f"<li><h3>Install the phone app</h3><p><b>{e(phone['name'])}</b> is on the same page as the band app ({e(phone['os'])}).</p></li>" if phone else ""
    body = f"""<section class="lead" style="--f:{e(a["color"])}"><div class="wrap">
<div class="say"><img class="ic" src="icon.png" width="84" height="84" alt=""><h1>{e(a["name"])}</h1><p class="by">by <a href="{GH}{e(a["author"])}">{e(a["author"])}</a></p>
<p class="tag">{e(a["tagline"])}</p><div class="acts">{get}</div>{"<small>The author's file could not be reached at the last check.</small>" if v.get("problem") else f'<small><b>Built from source.</b> The store made this file from <a href="{e(made)}">{e(a["author"])}\'s code</a>.</small>' if made else ""}</div>
<div class="show"><span class="band"><img id="big" src="1.png" width="256" height="402" alt="{e(a["name"])} on the band"></span></div>
</div></section>
<div class="wrap cols"><div class="stack">
<section><h2>What it does</h2>{"".join(f"<p>{e(p)}</p>" for p in a["about"])}{f'<p class="quiet">{e(a["tested"])}</p>' if a.get("tested") else '<p class="quiet">The author does not say whether it was tested on a real band.</p>'}</section>
<section><h2>Put it on your band</h2><ol class="steps">
<li><h3>Download the .f3x file on your phone</h3><p>Your band needs the app hub first. If it does not have it yet, <a href="{up}setup/">set up your band</a>.{names}</p></li>
<li><h3>Install it from Fit3 Toolkit</h3><p>Open the <b>Apps</b> tab, tap <b>Choose a .f3x file</b> and pick the download.</p></li>{second}
<li><h3>Open the hub on the band</h3><p>The app is in the list. To remove it later, hold its row.</p></li></ol></section></div>
<div class="stack"><section><div class="shots" role="group" aria-label="Screens">{shots}</div><p class="quiet" style="margin-top:12px">{by_pic}</p></section>
<section class="panel"><dl>{facts}</dl></section>
{f'<section><p class="quiet">SHA-256 of the file at the last check:<br><code>{e(v["sha256"])}</code></p></section>' if v.get("sha256") else ""}
<p class="quiet"><a href="{GH}{REPO}/issues/new?template=problem.yml&amp;app={e(a["id"])}">Something wrong with this page?</a></p></div></div>
<section class="wrap more"><h2>More for your band</h2><div class="grid">{"".join(tile(x, up) for x in near[:4])}</div></section>"""
    ld = {"@context": "https://schema.org", "@type": "SoftwareApplication", "name": a["name"], "description": a["tagline"], "operatingSystem": "Samsung Galaxy Fit3 (SM-R390)",
          "applicationCategory": "GameApplication" if a["category"] == "Games" else "UtilitiesApplication", "author": {"@type": "Person", "name": a["author"]},
          "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"}, "image": f"{BASE}app/{a['id']}/og.png", "url": f"{BASE}app/{a['id']}/"}
    return page(f"app/{a['id']}/", f"{a['name']} for the Samsung Galaxy Fit3", f"{a['tagline']} {WHAT[a['category']]} for the Galaxy Fit3 (SM-R390) by {a['author']}, free to download.", body, up=up, color=a["color"],
                image=f"app/{a['id']}/og.png", extra='<script type="application/ld+json">%s</script>\n' % json.dumps(ld, ensure_ascii=False).replace("<", "\\u003c"))


def watch(file, w):
    """the band with a screenshot on it, for the cards. w = width of the case. Returns the picture and where the case starts in it"""
    band = Image.open(os.path.join(ROOT, "web", "band.webp")).convert("RGBA")
    k, h = w / 28.8, w * 429 / 288                          # the picture is 32 x 240 mm, the case in the middle 28.8 x 42.9
    im = band.resize((round(32 * k), round(240 * k)), Image.LANCZOS)
    dx, dy = 1.6 * k, 98.55 * k
    scr = Image.open(file).convert("RGB").resize((round(w * .777), round(h * .819)), Image.LANCZOS)
    m = Image.new("L", (scr.width * 4, scr.height * 4))
    ImageDraw.Draw(m).rounded_rectangle((0, 0, m.width - 1, m.height - 1), m.width * .088, fill=255)
    im.paste(scr, (round(dx + w * .1115), round(dy + h * .077)), m.resize(scr.size, Image.LANCZOS))
    return im, round(dx), round(dy)


def picture(path, color, title, line, screens):
    """the 1200 x 630 card that chats and social networks show for a link"""
    im = Image.new("RGB", (1200, 630), color)
    d = ImageDraw.Draw(im)

    def font(name, size, weight):
        f = ImageFont.truetype(os.path.join(ROOT, "web", "fonts", name), size)
        f.set_variation_by_axes([weight])
        return f

    def wrap(text, f, width):
        rows = [""]
        for w in text.split():
            t = (rows[-1] + " " + w).strip()
            if f.getlength(t) <= width or not rows[-1]:
                rows[-1] = t
            else:
                rows.append(w)
        return rows
    n = len(screens)
    w = 226 if n > 1 else 288
    x0 = 1200 - n * (w + 22) - 26 if n > 1 else 810
    for k, s in enumerate(screens):
        w_, dx, dy = watch(s, w)
        im.paste(w_, (x0 + k * (w + 22) - dx, ([56, 188, 104][k % 3] if n > 1 else 100) - dy), w_)
    room = x0 - 64 - 50
    size = 104
    while True:
        f = font("gabarito.woff2", size, 800)
        rows = wrap(title, f, room)
        if (len(rows) <= 3 and all(f.getlength(r) <= room for r in rows)) or size < 44:
            break
        size -= 4
    g = font("figtree.woff2", 34, 500)
    sub = wrap(line, g, room)[:5]
    y = (630 - len(rows) * size * 1.02 - 26 - len(sub) * 44) / 2
    for r in rows:
        d.text((64, y), r, font=f, fill="#1c0b05")
        y += size * 1.02
    y += 26
    for r in sub:
        d.text((64, y), r, font=g, fill="#1c0b05")
        y += 44
    d.text((64, 564), "Bandstand", font=font("gabarito.woff2", 34, 800), fill="#1c0b05")
    im.save(path, optimize=True)


def poster(path, apps, cols=8):
    """every app on one picture, for posts and the README"""
    tw, th, gap, k = 230, 276, 14, 2
    rows = -(-len(apps) // cols)
    im = Image.new("RGBA", (cols * (tw + gap) - gap, rows * (th + gap) - gap))
    m = Image.new("L", (tw * k, th * k))
    ImageDraw.Draw(m).rounded_rectangle((0, 0, tw * k - 1, th * k - 1), 24 * k, fill=255)
    m = m.resize((tw, th), Image.LANCZOS)
    for n, a in enumerate(apps):
        t = Image.new("RGB", (tw, th), a["color"])
        w = 150
        b, dx, dy = watch(os.path.join(ROOT, "apps", a["id"], "1.png"), w)
        t.paste(b, ((tw - w) // 2 - dx, (th - w * 429 // 288) // 2 - dy), b)
        im.paste(t, (n % cols * (tw + gap), n // cols * (th + gap)), m)
    im.save(path, optimize=True)


def main(out):
    apps = load()
    shutil.rmtree(out, ignore_errors=True)
    shutil.copytree(os.path.join(ROOT, "web"), out, ignore=shutil.ignore_patterns("*.html"), dirs_exist_ok=True)
    put = lambda path, text: (os.makedirs(os.path.dirname(os.path.join(out, path)) or ".", exist_ok=True), open(os.path.join(out, path), "w", encoding="utf-8", newline="\n").write(text))
    put("index.html", front(apps))
    screen = lambda i, n=1: os.path.join(ROOT, "apps", i, "%d.png" % n)
    ids = [a["id"] for a in apps]
    picture(os.path.join(out, "og.png"), "#ff5f3c", "Apps for your Galaxy Fit3", f"{len(apps)} free apps and games, with a setup guide", [screen(i) for i, _ in HERO if i in ids][:3])
    poster(os.path.join(out, "apps.png"), apps)
    for a in apps:
        d = os.path.join(out, "app", a["id"])
        shutil.copytree(os.path.join(ROOT, "apps", a["id"]), d, ignore=shutil.ignore_patterns("*.json"))
        put(f"app/{a['id']}/index.html", app_page(a, apps))
        picture(os.path.join(d, "og.png"), a["color"], a["name"], a["tagline"], [screen(a["id"])])
    texts = {}
    for name, title, desc, js in (
            ("setup", "How to install apps on the Samsung Galaxy Fit3", "Step by step: check the firmware, put the app hub on your Galaxy Fit3 (SM-R390) from an Android phone, install .f3x apps, and go back to stock.", ("store.js",)),
            ("add", "Add your Galaxy Fit3 app to Bandstand", "Made an app or a game for the Galaxy Fit3? Drop the .f3x file, paste your repository and send it to the store. Free, no account besides GitHub.", ("add.js",)),
            ("404", "Page not found", "This page does not exist.", ())):
        with open(os.path.join(ROOT, "web", name + ".html"), encoding="utf-8") as f:
            texts[name] = f.read().replace("{TK}", TK).replace("{REPO}", GH + REPO)
        if name == "404":
            put("404.html", page("404.html", title, desc, texts[name], up=BASE, scripts=js))
        else:
            put(name + "/index.html", page(name + "/", title, desc, texts[name], up="../", here=name, scripts=js))
    urls = [("", apps[0]["date"]), ("setup/", None), ("add/", None)] + [(f"app/{a['id']}/", a["date"]) for a in apps]
    put("sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' +
        "".join(f"<url><loc>{BASE}{u}</loc>{f'<lastmod>{d}</lastmod>' if d else ''}</url>\n" for u, d in urls) + "</urlset>\n")
    keep = ("id", "name", "author", "category", "tagline", "languages", "phone_app", "source", "added")
    put("apps.json", json.dumps([{**{k: a.get(k) for k in keep}, "page": f"{BASE}app/{a['id']}/", "icon": f"{BASE}app/{a['id']}/icon.png",
                                  **{k: a["live"].get(k) for k in ("url", "version", "updated", "size", "sha256", "downloads", "license")},
                                  "built_from": (a["live"].get("built") or {}).get("commit")} for a in apps], ensure_ascii=False, indent=1))
    print(len(apps), "apps ->", out)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "site"))
