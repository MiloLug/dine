#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""After a run, for every file with equal lines: runs of 3 or more such lines in a row, and functions whose equal
lines keep upstream's order over most of the body. Order is compared with upstream/master's file of the same
name that holds most of the lines. Dirty side.

runs.py REV    REV: the commit of dine-atl that was inventoried. Reads lines.tsv of equal_lines.py in
               out/cleanroom/<run>/inventory/ and writes runs.tsv there.
"""
import argparse
import csv, collections, os, re, difflib, sys, tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lanetable  # noqa: E402
from room import extract  # noqa: E402


def n(line):
    return ' '.join(line.split())


def find(out_dir, tree):
    rows=[r for r in csv.DictReader(open(out_dir/'lines.tsv'),delimiter='\t',quoting=csv.QUOTE_NONE) if r['file']!='res/framework-res/AndroidManifest.xml']
    by=collections.defaultdict(list)
    for r in rows: by[r['file']].append(r)
    read_=lambda p: open(p,errors='replace').read().split('\n')
    index=collections.defaultdict(list)
    for b,d,f in os.walk(tree/'up-master'):
        for x in f:
            if x.endswith(('.java','.c','.h','.build','.xml','.list')): index[x].append(b+'/'+x)
    TRIV=re.compile(r'^(?:[{}()\[\];,]*|import .*|package .*|#include .*|#(?:if|ifndef|define|endif|else)\b.*|//.*|/?\*.*|return[^;]*;|break;|\} else \{|@Override|@Deprecated)$')
    out=[]
    for f,rs in sorted(by.items()):
        L=read_(tree/'atl'/f); eq={int(r['line']) for r in rs}
        ups=index.get(os.path.basename(f),[])
        best=None
        if ups:
            want=[n(L[i-1]) for i in sorted(eq)]
            best=max(ups,key=lambda p:len(set(want)&set(map(n,read_(p)))))
        U=list(map(n,read_(best))) if best else []
        us=set(U)
        # a run is of lines that upstream's file has, listed or not; blank lines bridge it
        run=[]
        def flush():
            code=[i for i in run if n(L[i-1]) and not TRIV.match(n(L[i-1]))]
            if len(code)>=3 and len(eq&set(run))>=1: out.append((f,run[0],run[-1],len(code),'run',best))
        for i,l in enumerate(L,1):
            l=n(l)
            if not l:
                if run: run.append(i)
                continue
            if l in us: run.append(i)
            else: flush(); run=[]
        flush()
        # functions: from a line at the lowest indent that opens a brace to its closing one
        if f.endswith(('.c','.java')):
            i=0
            while i<len(L):
                m=re.match(r'^(\t?)(?=\S)(?!\}|//|/\*|\*|#|import|package|typedef|struct|enum|static const|public (?:final |abstract |static )*(?:class|interface|enum))[^;=]*\(.*',L[i])
                if m and not L[i].rstrip().endswith(';'):
                    ind=m.group(1); j=i
                    while j<len(L) and not re.match('^'+ind+r'\}',L[j]): j+=1
                    body=[k for k in range(i+1,min(j,len(L))) if n(L[k]) and not TRIV.match(n(L[k]))]
                    same=[k for k in body if n(L[k]) in us]
                    if len(same)>=3 and len(same)*2>len(body):
                        a=[n(L[k]) for k in same]; sm=difflib.SequenceMatcher(None,a,U,autojunk=False); order=sum(b.size for b in sm.get_matching_blocks())
                        if order*2>len(body): out.append((f,i+1,j+1,f'{order}/{len(body)}','order',best))
                    i=j
                i+=1
    with open(out_dir/'runs.tsv','w') as o:
        o.write('file\tfrom\tto\tcount\tkind\tupstream file\n')
        for x in out: o.write('\t'.join([x[0],str(x[1]),str(x[2]),str(x[3]),x[4],(x[5] or '').replace(f'{tree}/up-master/','')])+'\n')
    print(len(by),'files;',len(out),'finds in',len({x[0] for x in out}),'files'); print(collections.Counter(x[4] for x in out))
    for x in out: print(*x[:5])


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('rev')
    rev = ap.parse_args(argv).rev
    out_dir = lanetable.REAL / 'out/cleanroom' / lanetable.run_dir().name / 'inventory'
    with tempfile.TemporaryDirectory() as tmp:
        tree = Path(tmp)
        extract(lanetable.ATL, rev, tree / 'atl')
        extract(lanetable.ATL, 'upstream/master', tree / 'up-master')
        find(out_dir, tree)


if __name__ == '__main__':
    sys.exit(main())
