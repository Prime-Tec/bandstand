# Bandstand

**Apps and games for the Samsung Galaxy Fit3 (SM-R390), in one place: [prime-tec.github.io/bandstand](https://prime-tec.github.io/bandstand/)**

[![Bandstand, a store with apps for the Galaxy Fit3](docs/store.png)](https://prime-tec.github.io/bandstand/)

The Galaxy Fit3 has no app store. Since [yksen/fit3-toolkit](https://github.com/yksen/fit3-toolkit) gave it an app hub, people have made timers, maps, a book reader, an AI assistant and plenty of games, each in its own repository. Bandstand collects them: screenshots, a direct download, and a [guide for setting up the band](https://prime-tec.github.io/bandstand/setup/).

[![All apps in the store](https://prime-tec.github.io/bandstand/apps.png)](https://prime-tec.github.io/bandstand/)

## Add your app

Open **[Add an app](https://prime-tec.github.io/bandstand/add/)**, drop your `.f3x` and paste your repository. The page reads the name and the icon from the file, finds your release and your pictures, and opens a filled-in form here. A robot checks the file, a person approves it, and it goes live.

- Your file stays on your GitHub and the store links to it.
- If your app is a single C file kept in the repository next to its `.f3x`, with a licence, the store compiles it itself and offers that build, marked "Built from source". So people know the file really comes from the code they can read. The program comes only from your source, the name and the icon from your `.f3x`. If it does not build, the link to your file stays.
- New releases show up within a day, without a new request.
- To change the text or the pictures, send the form again.
- Your app is listed and you would rather not have it here? [Open an issue](https://github.com/Prime-Tec/bandstand/issues/new?template=problem.yml) and it goes away.

## For other tools

[`apps.json`](https://prime-tec.github.io/bandstand/apps.json) has every app with its download link, version, size and SHA-256. It is made for phone apps that want to show the list and install from it. Use it freely.

## What is checked, and what is not

The robot makes sure a file is a complete `.f3x` for firmware `R390XXU0AZA3`: header, sizes, checksum, name, icon. A new app also needs its source code public in the same repository, so anyone can look at it. The robot does not review the code. Apps on the band run without a sandbox, so install only what you trust.

## How it works

| | |
|---|---|
| `apps/<id>/` | one folder for each app: text, icon, screenshots |
| `data/live.json` | version, size, checksum and downloads, updated every day by `tools/refresh.py` |
| `tools/compile.py` | builds the simple apps from source with [fit3-toolkit](https://github.com/yksen/fit3-toolkit), the files are in the release [built-from-source](https://github.com/Prime-Tec/bandstand/releases/tag/built-from-source) |
| `tools/build.py` | makes the site, `python tools/build.py` (needs Pillow) |
| `tools/submission.py` | checks an "Add an app" issue and writes the entry |
| `tools/band_render.py` | the 3D model behind the picture of the band, `web/band.webp` (needs Blender) |
| `web/` | styles, scripts, the setup guide and the add page (the `.txt` there is an IndexNow key, it is meant to be public) |

Everything runs on GitHub: Pages for the site, Actions for the robot, issues for the requests.

## Credits and licence

The hub, the `.f3x` format and the emulator that drew most screenshots are from [yksen/fit3-toolkit](https://github.com/yksen/fit3-toolkit). App names, icons and pictures belong to their authors. The code of this store is under the [Apache License 2.0](LICENSE). The fonts Gabarito and Figtree are under the SIL Open Font License.

Made with the help of an AI assistant (Claude). Not affiliated with Samsung.
