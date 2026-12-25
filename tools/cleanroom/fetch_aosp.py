#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Fetches AOSP files that out/aosp lacks: frameworks/base into the release's own folder, other projects into
<project>-<tag>/. Files that are there stay.

fetch_aosp.py PROJECT TAG PATH...    PROJECT under android.googlesource.com/platform/ (frameworks/base); a PATH that
                                     ends in "/" is the folder's .java and .h files
"""
import argparse
import base64, json, sys, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lanetable import AOSP  # noqa: E402

SITE = 'https://android.googlesource.com/platform/'
def get(url):
    with urllib.request.urlopen(url, timeout=60) as r: return r.read()
def one(job):
    project, tag, path, dest = job
    try: data = base64.b64decode(get(f'{SITE}{project}/+/refs/tags/{tag}/{path}?format=TEXT'))
    except urllib.error.HTTPError as e: return f'{e.code} {project} {tag} {path}'
    dest.parent.mkdir(parents=True, exist_ok=True); dest.write_bytes(data)
    return f'ok {dest.relative_to(AOSP)} {len(data)}'
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('project')
    ap.add_argument('tag')
    ap.add_argument('paths', nargs='+', metavar='PATH')
    a = ap.parse_args(argv)
    project, tag, paths = a.project, a.tag, a.paths
    jobs = []
    root = AOSP / (tag if project == 'frameworks/base' else f'{project.replace("/", "-")}-{tag}')
    for p in paths:
        names = [p]
        if p.endswith('/'):
            try: tree = json.loads(get(f'{SITE}{project}/+/refs/tags/{tag}/{p}?format=JSON').split(b'\n', 1)[1])
            except urllib.error.HTTPError as e: print(e.code, project, tag, p); continue
            names = [p + e['name'] for e in tree['entries'] if e['type'] == 'blob' and e['name'].endswith(('.java', '.h'))]
        jobs += [(project, tag, n, root / n) for n in names if not (root / n).exists()]
    with ThreadPoolExecutor(4) as ex:
        for line in ex.map(one, jobs): print(line)


if __name__ == '__main__':
    sys.exit(main())
