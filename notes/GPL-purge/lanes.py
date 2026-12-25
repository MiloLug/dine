#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Assigns every upstream file of dine-atl-files.tsv to one lane of parallel-run.md: lanes.tsv.

python3 -I notes/GPL-purge/lanes.py [dine-atl-files.tsv]
Exits 1 when a file matches no rule. Without an argument it also writes lanes.tsv beside itself.
rewritten.txt lists the files the finished clean-room run wrote; their remaining matches were accepted.
"""
import collections
import csv
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TARGET = {"aosp_with_upstream_lines", "aosp_unmatched", "upstream_file_aosp_original", "upstream_only",
          "upstream_binary", "upstream_doc"}
# the first match wins
RULES = [(lane, re.compile(pattern)) for lane, pattern in [
    ("Z", r".*/org\.unifiedpush\.[^/]*\.xml$"),
    ("P11", r"res/framework-res/(meson\.build|remove_unused_resources\.py|framework-res\.apk|res/values/attrs\.xml)$"),
    ("D", r"doc/|README\.md$|src/\.clang-format$|\.gitignore$|screenshot"),
    ("T", r".*(org/conscrypt/|harmony/xnet/provider/jsse/|SSLSockets|X509TrustManagerExtensions)"),
    ("L0", r"src/api-impl-jni/(defines\.h|util\.[ch]|gtk_util\.[ch])$"),
    ("L2", r".*(SurfaceView|GLUtils|NativeActivity|native_activity|[iI]nput_?[mM]ethod_?[sS]ervice|inputmethodservice)"),
    ("L1", r".*(gles_jni|khronos|opengl|EGL|/egl)"),
    ("L3", r"src/libandroid/media|.*(android/media/|/media/|android_media_|hardware|[vV]ibrator)|src/backends/device/"),
    ("L2", r"src/libandroid/"),
    ("L4", r".*(database|sqlite|android/provider/|android_provider_)"),
    ("L5", r"res/|.*(content/res/|content_res_|AssetManager|AssetInputStream)"),
    ("L7", r".*(graphics/drawable|drawables?/|[dD]rawable|android/text/|android_text_|animation|transition|ninepatch)"),
    ("L6", r"src/backends/gfx/|.*(android/graphics/|/graphics/|android_graphics_|RenderNode|ATLCanvas)"),
    ("L12", r".*(com/htc/|os/Process|os_Process|android/util/|android_util_|android[/_]atl[/_](?!ATLKeyboardDialog))"),
    ("L9", r"src/backends/ui/|.*(android/view/|/views/|android_view_|webkit|WebView|gesture|ATLKeyboardDialog|accessibility)"),
    ("L8", r".*(android/widget/|/widgets/|android_widget_|appwidget)"),
    ("L10", r".*(android/app/|/app/|android_app_|android/os/|android_os_|android/preference/|internal/os)"),
    ("L11", r"src/api-impl(-jni)?/|src/shared/android_(content|net|location)"),
    ("L12", r"src/(main-executable|test-runner|ghax|gstub|slots|shared|backends)/|meson|[^/]+$"),
]]


def main():
    source = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "dine-atl-files.tsv"
    done = set((HERE / "rewritten.txt").read_text().split())
    with open(source) as f:
        rows = [r for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE)
                if r["category"] in TARGET and not r["path"].startswith("tests/")]
    skipped = [r for r in rows if r["path"] in done]
    out, missing = [], []
    for r in rows:
        if r["path"] in done:
            continue
        lane = next((name for name, pattern in RULES if pattern.match(r["path"])), None)
        if lane:
            out.append((lane, r["path"], r["category"], int(r["upstream_not_in_aosp"])))
        else:
            missing.append(r["path"])
    totals = collections.defaultdict(lambda: [0, 0, 0])
    for lane, _, _, lines in out:
        totals[lane][0] += 1
        totals[lane][1] += lines
        totals[lane][2] += lines <= 5
    order = sorted(totals, key=lambda n: (n[0] != "L", len(n), n))
    for lane in order:
        print(f"{lane}\t{totals[lane][0]}\t{totals[lane][1]:,}\t{totals[lane][2]} with 5 lines or fewer")
    print(f"files {len(out)}, lines {sum(o[3] for o in out):,}; rewritten and left out: {len(skipped)}")
    for path in missing:
        print("no lane:", path)
    if len(sys.argv) == 1 and not missing:
        with open(HERE / "lanes.tsv", "w") as f:
            f.write("lane\tpath\tcategory\tlines\n")
            for row in sorted(out, key=lambda o: (order.index(o[0]), o[1])):
                f.write("\t".join(map(str, row)) + "\n")
    return bool(missing)


if __name__ == "__main__":
    sys.exit(main())
