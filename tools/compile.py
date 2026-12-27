# SPDX-License-Identifier: Apache-2.0
"""Build the simple apps from their source, so the file in the store is known to come from the published code.

    python tools/compile.py plan             how many apps have new source since the last build
    python tools/compile.py OUT TOOLKIT      build them: OUT/<id>-<commit>.f3x and OUT/built.json   (needs arm-none-eabi-gcc and numpy)

An app takes part when its app.json has "build": the path of its one C file. TOOLKIT is a copy of yksen/fit3-toolkit, its own builder does
the work. The name and the icon come from the author's .f3x, the program only from the source. If it does not build, the store keeps
linking to the author's file. The source is compiled and never run; the job that does it has no rights to write anything."""
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import f3x
import refresh


def plan():
    """(id, app, commit, day) of every app whose folder changed since the last build, or since the last try"""
    live = refresh.read_live()
    for i, a in refresh.apps():
        if not a.get("build"):
            continue
        try:
            c = refresh.last_commit(a["source"]["repo"], os.path.dirname(a["build"]))
        except Exception as x:                       # one author's trouble must not stop the others
            print("!", i, x, file=sys.stderr)
            continue
        if c["sha"] != live.get(i, {}).get("tried"):
            yield i, a, c["sha"], c["commit"]["committer"]["date"][:10]


def build(app, sha, kit):
    raw = lambda path: refresh.fetch("https://raw.githubusercontent.com/%s/%s/%s" % (app["source"]["repo"], sha, urllib.parse.quote(path)), 400_000)
    theirs, code = f3x.parse(raw(app["source"]["path"])), raw(app["build"])
    said = re.search(rb"SPDX-License-Identifier: *([\w.+-]+)", code[:2000])
    licence = said.group(1).decode() if said else refresh.look(app["source"])["license"]
    if not licence:                                  # without one the store may link to a file, but not hand out its own copy
        raise ValueError("the author states no licence, neither in the file nor in the repository")
    with tempfile.TemporaryDirectory() as d:
        src = os.path.join(d, "app.c")
        with open(src, "wb") as f:
            f.write(code)
        image, off, rel = kit.compile_app(src, d, [kit.gen.generate(list(kit.gen.APPS), False, os.path.join(d, "gen"))])
    return kit.pack(theirs["name"], image, off, rel, theirs["icon"]), licence


def main(out, toolkit):
    spec = importlib.util.spec_from_file_location("toolkit_f3x", os.path.join(toolkit, "src", "f3x", "f3x.py"))
    kit = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(kit)                     # it puts the toolkit's folders on the path, gen.py is in one of them
    import gen
    kit.gen = gen
    os.makedirs(out, exist_ok=True)
    done = {}
    for i, a, sha, day in plan():
        done[i] = {"commit": sha, "updated": day}
        try:
            data, done[i]["license"] = build(a, sha, kit)
            f3x.parse(data)
            done[i]["file"] = "%s-%s.f3x" % (i, sha[:7])
            with open(os.path.join(out, done[i]["file"]), "wb") as f:
                f.write(data)
            print(" ", i, done[i]["file"], len(data))
        except Exception as x:
            print("!", i, "does not build, the author's file stays:", str(x)[:1500])
    with open(os.path.join(out, "built.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump({"compiler": subprocess.run(["arm-none-eabi-gcc", "--version"], capture_output=True, text=True).stdout.split("\n")[0], "apps": done}, f, indent=1)


if __name__ == "__main__":
    print(len(list(plan()))) if sys.argv[1] == "plan" else main(*sys.argv[1:3])
