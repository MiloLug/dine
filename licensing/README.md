<!-- SPDX-License-Identifier: MIT -->
# Licensing of Dine

Dine's own code is MIT (`../LICENSE`). The app also contains the two forks and other libraries, each under its own license. Nobody with legal
training has reviewed this.

| Where | What |
|---|---|
| [`app-store.md`](app-store.md) | the license of each part that the app ships, and what the App Store asks for |
| [`reimplementation-logs/gpl-purge-1/`](reimplementation-logs/gpl-purge-1/README.md) | the record of how upstream's GPL code was replaced: method, specs, session logs, results |
| [`../dine-atl/licensing/`](https://github.com/MiloLug/dine-atl/tree/dine/licensing) | dine-atl: MIT, with parts from AOSP and Skia |
| [`../dine-art/licensing/`](https://github.com/MiloLug/dine-art/tree/dine/licensing) | dine-art: mostly AOSP, OpenJDK and libraries; our part is MIT |
| `../apps/Dine/notices.list` | the license texts that the app carries; a build joins them into `licenses/Notices.txt` |

## What is MIT

All of this repo without its submodules, except:

- the icon from Microsoft's Fluent set in `apps/Dine/Resources/Icons.xcassets/`: MIT too, but Microsoft's (`LICENSE` there);
- upstream's and other people's code quoted in `reimplementation-logs/`, which keeps its license.

Files in formats without comments, like JSON and images, carry no mark. `third_party/` isn't in the repo: its libraries have their own licenses.

## What has to be MIT

- **Every new file that we write,** in all three repos. Its first lines say `SPDX-License-Identifier: MIT` where the format has comments.
- **Our edits** in other people's files.
- **Not ported code:** it keeps its license and notice. The forks' READMEs have the rules.
- **A new library in the app** needs a license that permits this use, a row in `app-store.md` and its text in `notices.list`. No GPL code without the
  Classpath exception.

## Open

- The app contains OpenJDK's code, under the GPL version 2 with the Classpath exception, and ships its license text, but doesn't say yet where to get the source. That is owed from
  the first copy given to somebody else.
- art_standalone's edits in dine-art state no license.
- Apple's store terms may conflict with OpenJDK's license.
