#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""After a run: one row per line that blame gives to upstream and that AOSP's file of the path lacks, with its
file, line, class, lane and text. Dirty side.

equal_lines.py OUTDIR EXPORT    OUTDIR: inventory.py's --out (read: dine-atl-files.tsv, left.json; written:
                                lines.tsv). EXPORT: dine-atl's tree at the commit inventoried, for the line
                                numbers; the checkout's dine-atl while it is at that commit.
"""
import argparse
import csv, json, os, re, sys, collections
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lanetable  # noqa: E402
from similarity import declares, loose  # noqa: E402

R = f'{lanetable.REAL}/'
norm = lambda l: ' '.join(l.split())
TEXT = ('.java', '.c', '.h', '.cpp', '.cc', '.xml', '.mm', '.m', '.aidl', '.kt', '.py', '.bp', '.mk', '.inc', '.txt')
ROOTS = [R + 'out/aosp/' + d for d in sorted(os.listdir(R + 'out/aosp'))] + [R + 'dine-art/' + d for d in ('bionic', 'system', 'libandroidfw', 'libnativehelper', 'libbase')]
def scan(job):
    files, want = job; hit = {}
    for f in files:
        try: data = open(f, errors='replace').read()
        except OSError: continue
        for l in set(map(norm, data.split('\n'))) :
            if l in want: hit.setdefault(l, f)
            else:
                m = loose(l) if '@' in l or 'final' in l else l
                if m in want: hit.setdefault(m, f)
    return hit
GLIB = re.compile(r'\b(?:g_|G_|gtk_|GTK_|gdk_|GDK_|gsk_|GSK_|graphene_|pango_|PANGO_|cairo_|webkit_|WEBKIT_|adw_|xdp_|Gtk[A-Z]|Gdk[A-Z]|Gsk[A-Z]|G[A-Z][a-z]+\b|Pango[A-Z]|gboolean|gpointer|guint|gint|gchar|gsize)')
JNI = re.compile(r'\bget_jni_env\b|\(\*env\)|\bJava_\w+|\bJNIEnv\b|\bJNIEXPORT\b|\b_(?:INT)?PTR\(|\bjc_\w+|\bj(?:object|class|string|int|long|boolean|float)\b')
NDK = re.compile(r'\b(?:A(?:NativeWindow|NativeActivity|Looper|Input|KeyEvent|MotionEvent|Media|Asset|Configuration|Sensor|Bitmap|Choreographer|Image|Hardware|Surface)\w*|EGL\w*|egl[A-Z]\w*|gl[A-Z]\w*|GL[A-Z_a-z]\w*|bionic_\w+|AV[A-Z]\w*|av_\w+|avcodec_\w+|sqlite3_\w+|SQLITE_\w+|wl_\w+|xkb_\w+)')
WORDS = set('public protected private static final abstract native synchronized void int long boolean float double char byte short return new if else this super null true false class for while const struct break continue default case switch do try catch finally throw NULL TRUE FALSE sizeof unsigned enum union Override Deprecated SuppressWarnings i j n x y ret'.split())
XMLP = ('org.unifiedpush', 'org.mpris')
def kind(path, line, aosp):
    if any(x in path for x in XMLP): return 'published protocol XML'
    if re.match(r'#\s*(?:include|pragma once|endif|ifndef|if |else|define \w+_H\b)', line): return 'include or guard'
    names = {w for w in re.findall(r'[A-Za-z_]\w*', re.sub(r'"[^"]*"', '', line))} - WORDS
    if not names and '"' not in line: return 'syntax only'
    if len(line) < 12: return 'under 12 characters'
    if line in aosp or loose(line) in aosp: return 'AOSP text'
    if re.search(r'\bJava_\w+\(', line) or re.match(r'JNIEXPORT', line): return 'JNI signature'
    if declares(line): return 'declaration'
    if JNI.search(line): return 'JNI call'
    if GLIB.search(line): return 'GLib or GTK call'
    if NDK.search(line): return 'NDK, GL or library call'
    return 'rest'
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('outdir')
    ap.add_argument('export')
    a = ap.parse_args(argv)
    out, export = a.outdir, a.export
    rows = {x['path']: x for x in csv.DictReader(open(out + '/dine-atl-files.tsv'), delimiter='\t')}
    left = json.load(open(out + '/left.json'))
    skip = ('upstream_test', 'generated', 'license_text', 'third_party_permissive')
    left = {p: l for p, l in left.items() if rows[p]['category'] not in skip}
    want = {l for v in left.values() for l in v}; want |= {loose(l) for l in want}
    lane = {p: name for name, paths in lanetable.lanes().items() if lanetable.lane_rel(name) == 'dine-atl' for p in paths}
    files = []
    for r in ROOTS:
        for b, d, n in os.walk(r):
            d[:] = [x for x in d if x != '.git']; files += [os.path.join(b, x) for x in n if x.endswith(TEXT)]
    chunk = [files[i::96] for i in range(96)]; aosp = {}
    import multiprocessing
    with ProcessPoolExecutor(12, mp_context=multiprocessing.get_context('fork')) as pool:
        for h in pool.map(scan, [(c, want) for c in chunk]):
            for k, v in h.items(): aosp.setdefault(k, v)
    with open(out + '/lines.tsv', 'w') as f:
        f.write('file\tline\tclass\towner\ttext\tevidence\n'); tot = collections.Counter(); own = collections.Counter()
        for p, l in sorted(left.items()):
            where = collections.defaultdict(list)
            for i, s in enumerate(open(export + '/' + p, errors='replace'), 1): where[norm(s)].append(i)
            for s in l:
                k = kind(p, s, aosp); no = where[s].pop(0) if where[s] else 0
                o = lane.get(p, 'nobody')
                e = aosp.get(s) or aosp.get(loose(s)) or ''
                f.write('\t'.join([p, str(no), k, o, s.replace('\t', ' '), e.replace(R, '')]) + '\n'); tot[k] += 1; own[o] += 1
    print(len(files), 'AOSP files;', sum(tot.values()), 'lines in', len(left)); print(tot.most_common()); print(own.most_common())
if __name__ == '__main__':
    sys.exit(main())
