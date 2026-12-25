#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Inventory of upstream-authored code in dine-atl and GPL-headed files in dine-art.

inventory.py --out DIR [--repo .] [--aosp <dir of the frameworks/base clone, made if missing; DIR/aosp-base>]
Writes the TSVs into DIR, and left.json: each file's upstream lines that AOSP's file of its path lacks. Needs the three ATL builds' compile_commands.json and the network.
"""
import argparse
import collections
import json
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I leaves the script's folder out
from lanetable import AUTHOR, BEFORE_SWAPS, REAL  # noqa: E402

AOSP_URL = "https://android.googlesource.com/platform/frameworks/base"
TAGS = [
    "android-4.4.4_r2", "android-5.1.1_r38", "android-6.0.1_r81", "android-7.1.2_r39",
    "android-8.1.0_r81", "android-security-10.0.0_r75", "android-11.0.0_r48",
    "android-13.0.0_r84", "android-15.0.0_r36", "android-16.0.0_r4", "android-17.0.0_r2",
]
# java/ of platform/frameworks/libs/modules-utils, which has the annotations since Android 13
MODULES = "out/aosp/modules-utils-android-17.0.0_r2/java"
# res/framework-res was updated to this untagged commit
COMMITS = ["3d916f71dfbb5477c40a46c9b19c125f4c719045"]
SPARSE = [
    "core/java", "core/res", "core/jni", "graphics", "media", "location", "opengl", "telephony",
    "drm", "sax", "wifi", "keystore", "test-runner", "test-base", "test-mock", "data/fonts",
]
CODE = (".c", ".h", ".java", ".m")
BUILDS = {
    "ios": "out/ios/build/dine-atl",
    "headless": "out/linux/build/dine-atl-headless",
    "gtk": "out/linux/build/dine-atl",
}


def run(*args):
    return subprocess.run(args, capture_output=True, text=True, errors="replace").stdout


def git(repo, *args):
    return run("git", "-C", repo, *args)


def norm(line):
    return " ".join(line.split())


def trivial(line):
    return len(line) < 4 or line.startswith(("import ", "package ", "*", "/*", "//", "<!--", "<?xml"))


def tree(repo, rev):
    """path -> blob sha"""
    out = {}
    for row in git(repo, "ls-tree", "-r", rev).split("\n"):
        if row:
            meta, path = row.split("\t", 1)
            mode, kind, sha = meta.split()
            if kind == "blob" and mode != "120000":
                out[path] = sha
    return out


def header_class(path, head):
    if "AUTO-GENERATED FILE" in head or "/generated_headers/" in path:
        return "generated"
    if "Portions Copyright" in head:
        return "portions"
    if "The Android Open Source Project" in head or "Apache License" in head:
        return "aosp"
    return "none"


def area(path):
    parts = path.split("/")
    if parts[0] in ("src", "res") and len(parts) > 2:
        return "/".join(parts[:2])
    return parts[0] if len(parts) > 1 else "(top)"


def aosp_tail(path):
    for prefix in ("src/api-impl/", "src/test-runner/"):
        if path.startswith(prefix):
            return path[len(prefix):]
    if path == "res/fonts.xml":
        return "data/fonts/fonts.xml"
    if path.startswith("res/framework-res/"):
        return "core/res/" + path[len("res/framework-res/"):]
    return None


def scan_file(atl, path, rev):
    with open(os.path.join(atl, path), "rb") as f:
        data = f.read()
    row = {"path": path, "binary": int(b"\0" in data[:8000]), "lines": 0, "upstream_lines": 0,
           "code": [], "header": "none"}
    if row["binary"]:
        authors = set(git(atl, "log", "--format=%an", "--", path).split("\n")) - {""}
        row["ours"] = authors <= {AUTHOR}
        return row
    head = "\n".join(data.decode(errors="replace").split("\n")[:40])
    row["header"] = header_class(path, head)
    row["permissive"] = "Permission is hereby granted" in head or "Permission to use, copy" in data.decode(errors="replace")[:4000]
    author = None
    for line in git(atl, "blame", "-M", "-C", "-C", "--line-porcelain", rev, "--", path).split("\n"):
        if line.startswith("author "):
            author = line[len("author "):]
        elif line.startswith("\t"):
            row["lines"] += 1
            if author != AUTHOR:
                row["upstream_lines"] += 1
                text = norm(line[1:])
                if not trivial(text):
                    row["code"].append(text)
    row["ours"] = row["upstream_lines"] == 0
    return row


def compare_aosp(clone, modules, rows):
    if not os.path.isdir(clone):
        subprocess.run(["git", "clone", "-q", "--depth", "1", "--filter=blob:none", "--sparse",
                        "-b", TAGS[5], AOSP_URL, clone], check=True)
    git(clone, "sparse-checkout", "set", *SPARSE)
    wanted = {r["path"]: aosp_tail(r["path"]) for r in rows}
    seen = collections.defaultdict(set)
    found, blobs = {}, set()
    for tag in TAGS + COMMITS:
        ref = ["tag", tag] if tag in TAGS else [tag]
        subprocess.run(["git", "-C", clone, "fetch", "-q", "--depth", "1", "--filter=blob:none", "--no-tags",
                        "origin", *ref], check=True)
        subprocess.run(["git", "-C", clone, "checkout", "-q", "-f", tag], check=True, capture_output=True)
        blobs.update(tree(clone, tag).values())
        index = collections.defaultdict(list)
        for folder, dirs, files in os.walk(clone):
            dirs[:] = [d for d in dirs if d != ".git"]
            for name in files:
                index[name].append(os.path.relpath(os.path.join(folder, name), clone))
        for r in rows:
            tail = wanted[r["path"]]
            if not tail or r["binary"] or not r["upstream_lines"]:
                continue
            for cand in index.get(os.path.basename(tail), []):
                if cand == tail or cand.endswith("/" + tail):
                    found[r["path"]] = cand
                    with open(os.path.join(clone, cand), errors="replace") as f:
                        seen[r["path"]].update(map(norm, f))
        print("compared", tag, flush=True)
    for r in rows:
        tail = wanted[r["path"]]
        file = os.path.join(modules, tail or "")
        if r["path"] not in found and os.path.isfile(file):
            found[r["path"]] = "java/" + tail
            with open(file) as f:
                seen[r["path"]].update(map(norm, f))
    return seen, found, blobs


def ancestry(atl, rows):
    """Tier for our own source files: what upstream code could they descend from."""
    upstream = tree(atl, "upstream/master")
    symbol = re.compile(r"\b(Java_[A-Za-z0-9_]+)")
    natives = set()
    for path in upstream:
        if path.startswith("src/") and path.endswith(".c"):
            natives.update(symbol.findall(git(atl, "show", "upstream/master:" + path)))
    cuts = {}

    def cuts_upstream(commit):
        if commit not in cuts:
            cuts[commit] = False
            for stat in git(atl, "show", "-M", "--numstat", "--format=", commit).split("\n"):
                f = stat.split("\t")
                if len(f) == 3 and f[1].isdigit() and int(f[1]) >= 20 and f[2].startswith("src/") and f[2] in upstream:
                    cuts[commit] = True
        return cuts[commit]

    for r in rows:
        path = r["path"]
        if not (r["ours"] and not r["binary"] and r["header"] in ("none", "portions") and path.startswith("src/")
                and path.endswith(CODE)):
            continue
        with open(os.path.join(atl, path), errors="replace") as f:
            if natives & set(symbol.findall(f.read())):
                r["ancestry"] = "ours_review_jni"
                continue
        added = git(atl, "log", "--diff-filter=A", "--format=%H", "--", path).split()
        r["ancestry"] = "ours_review_cut" if added and cuts_upstream(added[-1]) else "ours_no_signal"


def category(r):
    path, header = r["path"], r["header"]
    if os.path.basename(path).startswith(("LICENSE", "NOTICE")):
        return "license_text"
    if header == "generated":
        return "generated"
    if r["identical"]:
        return "aosp_identical"
    if r["ours"]:
        if header == "aosp":
            return "ours_aosp"
        return r.get("ancestry", "ours")
    if r.get("permissive"):
        return "third_party_permissive"
    if path.startswith("doc/"):
        return "upstream_doc"
    if path.startswith("tests/"):
        return "upstream_test"
    if r["aosp_file"]:
        if header == "none":
            return "upstream_file_aosp_original"
        return "aosp_with_upstream_lines" if r["upstream_not_in_aosp"] else "aosp_clean"
    if r["binary"]:
        return "upstream_binary"
    return "aosp_unmatched" if header == "aosp" else "upstream_only"


def write(out, name, columns, rows):
    with open(os.path.join(out, name), "w") as f:
        f.write("\t".join(columns) + "\n")
        for row in rows:
            f.write("\t".join(str(row[c]) for c in columns) + "\n")


def atl_inventory(repo, clone, out):
    atl = os.path.join(repo, "dine-atl")
    head = tree(atl, "HEAD")
    with ThreadPoolExecutor(os.cpu_count()) as pool:
        before = tree(atl, BEFORE_SWAPS)
        rows = list(pool.map(lambda p: scan_file(atl, p, BEFORE_SWAPS if before.get(p) == head[p] else "HEAD"),
                             sorted(head)))
    print("blamed", len(rows), flush=True)
    seen, found, blobs = compare_aosp(clone, os.path.join(repo, MODULES), rows)
    ancestry(atl, rows)

    builds = {}
    for name, folder in BUILDS.items():
        with open(os.path.join(repo, folder, "compile_commands.json")) as f:
            builds[name] = {os.path.realpath(os.path.join(e["directory"], e["file"])) for e in json.load(f)}

    for r in rows:
        path = r["path"]
        full = os.path.realpath(os.path.join(atl, path))
        r["area"] = area(path)
        r["our_lines"] = r["lines"] - r["upstream_lines"]
        r["aosp_file"] = found.get(path, "")
        r["identical"] = int(head[path] in blobs)
        r["upstream_code_lines"] = len(r["code"])
        r["upstream_not_in_aosp"] = 0 if r["identical"] else sum(s not in seen.get(path, ()) for s in r["code"])
        r["left"] = [] if r["identical"] else [t for t in r["code"] if t not in seen.get(path, ())]
        r["builds"] = ",".join(n for n, files in builds.items() if full in files)
        r["category"] = category(r)

    write(out, "dine-atl-files.tsv",
          ["path", "area", "category", "header", "binary", "lines", "our_lines", "upstream_lines",
           "upstream_code_lines", "upstream_not_in_aosp", "builds", "aosp_file"], rows)

    with open(os.path.join(out, "left.json"), "w") as f:
        json.dump({r["path"]: r["left"] for r in rows if r["left"]}, f, indent=0)

    totals = collections.defaultdict(collections.Counter)
    for r in rows:
        t = totals[(r["area"], r["category"])]
        t["files"] += 1
        for key in ("lines", "upstream_lines", "upstream_not_in_aosp"):
            t[key] += r[key]
    write(out, "dine-atl-summary.tsv",
          ["area", "category", "files", "lines", "upstream_lines", "upstream_not_in_aosp"],
          [{"area": a, "category": c, "files": t["files"], "lines": t["lines"],
            "upstream_lines": t["upstream_lines"], "upstream_not_in_aosp": t["upstream_not_in_aosp"]}
           for (a, c), t in sorted(totals.items())])

    hot = [r for r in rows if r["path"].startswith("src/api-impl/") and r["path"].endswith(".java")
           and r["upstream_not_in_aosp"] > 100 and r["category"] != "generated"]
    write(out, "java-hotspots.tsv",
          ["path", "category", "lines", "upstream_not_in_aosp", "aosp_file"],
          sorted(hot, key=lambda r: -r["upstream_not_in_aosp"]))


def art_license(head):
    if "dual licensed" in head:
        return "Apache-2.0 or GPL-2 (dual)"
    if "Lesser General Public" in head:
        return "LGPL"
    if "Classpath" in head:
        return "GPL, Classpath exception"
    version = re.search(r"version\s+([23])", head)
    return f"GPL-{version.group(1)} per header, no Classpath exception" if version else "GPL, version not in header"


def art_inventory(repo, out):
    art = os.path.join(repo, "dine-art")
    totals = collections.defaultdict(collections.Counter)
    for path in sorted(tree(art, "HEAD")):
        with open(os.path.join(art, path), "rb") as f:
            data = f.read()
        if b"\0" in data[:8000]:
            continue
        lines = data.decode(errors="replace").split("\n")
        head = " ".join(norm(s.strip(" *#/")) for s in lines[:60])
        if "GNU General Public" not in head and "GNU Lesser General Public" not in head:
            continue
        t = totals[("/".join(path.split("/")[:-1][:3]), art_license(head))]
        t["files"] += 1
        t["lines"] += len(lines) - 1
    write(out, "dine-art-gpl.tsv", ["folder", "license", "files", "lines"],
          [{"folder": d, "license": lic, "files": t["files"], "lines": t["lines"]}
           for (d, lic), t in sorted(totals.items())])


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo", default=str(REAL))
    parser.add_argument("--aosp")
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    out = os.path.abspath(args.out)
    os.makedirs(out, exist_ok=True)
    repo = os.path.abspath(args.repo)
    art_inventory(repo, out)
    atl_inventory(repo, os.path.abspath(args.aosp or os.path.join(out, "aosp-base")), out)


if __name__ == "__main__":
    main()
