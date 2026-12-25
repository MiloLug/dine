#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Overlap of each function of our own files with any version of any upstream source of dine-atl (branch master
and the upstream remote), AOSP's text removed. Dirty side.

screen.py LIST OUT    LIST: paths of dine-atl, one per line. OUT: a TSV, one row per function.
raw: 8 tokens as they stand. shape: 16 tokens with every identifier that isn't called or a type-like or macro
name made ID.
"""
import argparse
import collections, os, re, subprocess, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lanetable import ATL, REAL  # noqa: E402
R, A = str(REAL), str(ATL)
TOK = re.compile(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|[A-Za-z_]\w*|\d[\w.]*|->|::|[-+*/%&|^=<>!]=|&&|\|\||<<|>>|\+\+|--|[^\s\w]')
COM = re.compile(r'/\*.*?\*/|//[^\n]*', re.S)
KW = set('if else for while do switch case break continue return static const struct void int char float double bool size_t NULL null true false sizeof unsigned long short new final public private protected class enum typedef extern gboolean gpointer jint jlong jobject jfloat jboolean jclass jstring JNIEnv env this'.split())
RAW, SHP = 8, 16

def strip(t):
    return COM.sub(lambda m: '\n' * m.group().count('\n') or ' ', t)

def toks(text):
    out = []
    for i, l in enumerate(strip(text).split('\n'), 1):
        if l.lstrip().startswith(('#include', '#import', 'import ', 'package ')):
            continue
        out += [(t, i) for t in TOK.findall(l)]
    return out

def shape(tk):
    r = []
    for i, t in enumerate(tk):
        nxt = tk[i + 1] if i + 1 < len(tk) else ''
        if (t[0].isalpha() or t[0] == '_') and t not in KW and nxt != '(' and not t.isupper() and not re.match(r'[A-Z]\w*[a-z]', t):
            r.append('ID')
        elif t[0] == '"':
            r.append('STR')
        else:
            r.append(t)
    return r

def shingles(tk, n):
    return [hash(tuple(tk[i:i + n])) for i in range(len(tk) - n + 1)]

def both(text):
    tk = [t for t, _ in toks(text)]
    return set(shingles(tk, RAW)), set(shingles(shape(tk), SHP))

def blob(job):
    sha, path = job
    t = subprocess.run(['git', '-C', A, 'cat-file', 'blob', sha], capture_output=True).stdout.decode(errors='replace')
    return path, sha, both(t)

def disk(p):
    with open(p, errors='replace') as f:
        return both(f.read())

def functions(text):
    """(name, first, last) of top level blocks of C, members of Java's classes, @implementation methods; the rest is '(file scope)'."""
    lines = strip(text).split('\n')
    java = bool(re.search(r'^\s*(public |final |abstract )*(class|interface|enum) \w+', '\n'.join(lines), re.M)) and '#include' not in text
    base = 1 if java else 0
    depth = 0; start = None; out = []; pend = 1
    for i, l in enumerate(lines, 1):
        s = re.sub(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'', '""', l)
        for ch in s:
            if ch == '{':
                if depth == base and start is None: start = pend
                depth += 1
            elif ch == '}':
                depth -= 1
                if depth == base and start is not None:
                    head = ' '.join(' '.join(lines[start - 1:i]).split('{')[0].split())
                    m = re.findall(r'([A-Za-z_]\w*)\s*\(', head)
                    out.append(((m[-1] if m and not java else (m[0] if m else head[-60:])) or '?', start, i)); start = None
        if depth == base and start is None and (s.strip().endswith((';', '}', '*/', '{')) or not s.strip() or s.startswith('#')):
            pend = i + 1
    return out

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('list')
    ap.add_argument('out')
    a = ap.parse_args(argv)
    paths = open(a.list).read().split()
    ours = {}
    want_r, want_s = set(), set()
    for p in paths:
        t = open(f'{A}/{p}', errors='replace').read()
        tk = toks(t); raw = [x for x, _ in tk]; ln = [i for _, i in tk]
        r, s = shingles(raw, RAW), shingles(shape(raw), SHP)
        ours[p] = (t, ln, r, s); want_r |= set(r); want_s |= set(s)
    aosp = []
    for d in ('android-security-10.0.0_r75', 'android-8.1.0_r81', 'android-17.0.0_r2'):
        for f, ds, fs in os.walk(f'{R}/out/aosp/{d}'):
            aosp += [os.path.join(f, x) for x in fs if x.endswith(('.java', '.c', '.cpp', '.h')) and os.path.exists(os.path.join(f, x))]
    objs = [l.split(' ', 1) for l in subprocess.run(['git', '-C', A, 'rev-list', '--objects', '--branches=master', '--remotes=upstream', '--', 'src'],
            capture_output=True, text=True).stdout.splitlines() if re.search(r'\.(c|h|java|m)$', l) and 'generated_headers' not in l and not re.search(r'/(R|Manifest)\.java$', l)]
    print(len(objs), 'upstream blobs', len(aosp), 'aosp files', flush=True)
    kr, ks = set(), set(); fr, fs_ = collections.defaultdict(set), collections.defaultdict(set)
    with ProcessPoolExecutor(12) as ex:
        for r, s in ex.map(disk, aosp, chunksize=64):
            kr |= r & want_r; ks |= s & want_s
        for path, sha, (r, s) in ex.map(blob, objs, chunksize=32):
            for h in r & want_r: fr[h].add(path)
            for h in s & want_s: fs_[h].add(path)
    with open(a.out, 'w') as out:
        out.write('path\tfunction\tfirst\tlast\ttokens\traw%\tshape%\tbest upstream files (raw+shape shingles)\n')
        for p in paths:
            t, ln, r, s = ours[p]
            fn = functions(t); cov = set()
            for a in fn: cov |= set(range(a[1], a[2] + 1))
            blocks = [(n, a, b, lambda i, a=a, b=b: a <= i <= b) for n, a, b in fn] + [('(file scope)', 0, 0, lambda i: i not in cov)]
            for n, a, b, inside in blocks:
                ri = [h for h, i in zip(r, ln) if inside(i)]; si = [h for h, i in zip(s, ln) if inside(i)]
                if not ri: continue
                hr = [h for h in ri if h in fr and h not in kr]; hs = [h for h in si if h in fs_ and h not in ks]
                c = collections.Counter(q for h in hr for q in fr[h]) + collections.Counter(q for h in hs for q in fs_[h])
                out.write(f"{p}\t{n}\t{a}\t{b}\t{len(ri)}\t{100*len(hr)//len(ri)}\t{100*len(hs)//max(1,len(si))}\t{' '.join(f'{k}:{v}' for k, v in c.most_common(3))}\n")
if __name__ == '__main__':
    sys.exit(main())
