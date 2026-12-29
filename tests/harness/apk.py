#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Builds an authored test APK: tests/harness/apk.py <src dir> <out.apk> [--atl DIR] [--classpath JAR]... [--key P12]

<src dir> holds AndroidManifest.xml, src/**/*.java and an optional res/ and assets/; an optional file
`sources` names further source folders, one per line, relative to <src dir>; the Java, with the
link's R.java, compiles against ATL's android.* classes and any --classpath jars (not dexed into the
APK). An app without Java has none. An optional jni/*.c becomes lib/<this machine's ABI>/lib<src dir's
name>.so, for ATL's gtk build: its NDK functions stay undefined, for the loader to find.
With --key the APK is v1-signed (JAR signing only: ATL reads no v2/v3 block) by the PKCS12 store,
whose alias is its file stem and whose password is KEY_PASSWORD.
"""

import argparse
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from common import CORE_JAR, D8, PREFIX, ROOT

HEADLESS = ROOT / "out/linux/build/dine-atl-headless"
KEY_PASSWORD = "dine-test"
ABI = {"x86_64": "x86_64", "aarch64": "arm64-v8a"}
JDK_INCLUDE = Path(os.environ.get("JAVA_HOME") or "/usr/lib/jvm/java-8-openjdk") / "include"   # as env.sh


def build_native(sources: list[Path], out: Path) -> None:
    includes = (ROOT / "dine-atl/src/api-impl-jni", PREFIX / "include", JDK_INCLUDE, JDK_INCLUDE / "linux")
    # no glibc in it: bionic's loader and libc run it
    subprocess.run(["cc", "-shared", "-fPIC", "-nostdlib", "-O1", "-g", "-Wall", "-fno-stack-protector", "-fvisibility=hidden",
                    "-D_LARGEFILE64_SOURCE", "-D__INTRODUCED_IN(api)=", "-Wl,--hash-style=sysv", *(f"-I{d}" for d in includes),
                    *sources, "-o", out], check=True)


def source_dirs(src: Path) -> list[Path]:
    listed = src / "sources"
    dirs = [src / "src", *(src / line for line in (listed.read_text().split() if listed.exists() else []))]
    for d in dirs[1:]:
        if not d.is_dir():
            sys.exit(f"{listed}: no folder {d}")
    return dirs


def build(src: Path, out: Path, classpath: tuple[Path, ...] = (), link_args: tuple[str, ...] = (),
          key: Path | None = None, manifest: Path | None = None, atl: Path = HEADLESS) -> None:
    """link_args go to aapt2 link (e.g. --version-code); manifest replaces
    src's AndroidManifest.xml; atl is the ATL build dir whose android.* classes and framework
    resources the APK compiles against."""
    hax_jar = atl / "src/api-impl/hax.jar"   # ATL's android.*, not dexed
    framework_res = atl / "res/framework-res/framework-res.apk"
    for f in (hax_jar, framework_res, CORE_JAR, *classpath):
        if not f.exists():
            sys.exit(f"missing {f}: run tools/dine linux build")
    cp = ":".join(str(f) for f in (hax_jar, *classpath))
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        classes = tmp / "classes"
        classes.mkdir()
        gen = tmp / "gen"
        link = ["aapt2", "link", "--manifest", manifest or src / "AndroidManifest.xml", "-I", framework_res,
                *link_args]
        compiled = tmp / "res.zip" if (src / "res").is_dir() else None
        if compiled:
            subprocess.run(["aapt2", "compile", "--dir", src / "res", "-o", compiled], check=True)
            link.append(compiled)
        if (src / "assets").is_dir():
            link += ["-A", src / "assets"]
        base = tmp / "base.apk"
        subprocess.run([*link, "-o", base, *(["--java", gen] if compiled else [])], check=True)
        sources = [f for d in source_dirs(src) for f in sorted(d.rglob("*.java"))] + sorted(gen.rglob("*.java"))
        if sources:
            subprocess.run(["javac", "-g", "-Xlint:-options", "-source", "1.8", "-target", "1.8",
                            "-bootclasspath", CORE_JAR, "-cp", cp, "-d", classes, *sources], check=True)
            subprocess.run([D8, "--min-api", "27", "--lib", CORE_JAR,
                            *(a for f in (hax_jar, *classpath) for a in ("--classpath", f)),
                            "--output", tmp, *sorted(classes.rglob("*.class"))], check=True)
        lib = tmp / f"lib{src.name}.so"
        if native := sorted((src / "jni").glob("*.c")):
            build_native(native, lib)

        # stored and 4-byte aligned, so ART maps the dex instead of inflating a copy
        with zipfile.ZipFile(base, "a") as apk:
            if sources:
                apk.write(tmp / "classes.dex", "classes.dex", compress_type=zipfile.ZIP_STORED)
            if native:
                apk.write(lib, f"lib/{ABI[platform.machine()]}/{lib.name}")
        aligned = tmp / "aligned.apk"
        subprocess.run(["zipalign", "-f", "4", base, aligned], check=True)
        if key:
            subprocess.run(["apksigner", "sign", "--ks", key, "--ks-key-alias", key.stem,
                            "--ks-pass", f"pass:{KEY_PASSWORD}", "--v1-signing-enabled", "true",
                            "--v2-signing-enabled", "false", "--v3-signing-enabled", "false",
                            "--v4-signing-enabled", "false", "--min-sdk-version", "21", aligned], check=True)
        # renamed into place: a VM that maps the old file keeps it, and no reader sees half an APK
        out.parent.mkdir(parents=True, exist_ok=True)
        staged = out.with_name(f".{out.name}.{os.getpid()}")
        shutil.copyfile(aligned, staged)
        staged.replace(out)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("src", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--atl", type=Path, default=HEADLESS, help="ATL build dir to compile against (default: headless)")
    p.add_argument("--classpath", type=Path, action="append", default=[])
    p.add_argument("--key", type=Path)
    a = p.parse_args()
    build(a.src, a.out, tuple(a.classpath), key=a.key, atl=a.atl)
