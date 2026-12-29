#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Builds an authored test APK: tests/harness/apk.py <src dir> <out.apk> [--atl DIR] [--classpath JAR]... [--key P12] [--copies N]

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
from scenario import renamed, source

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
          key: Path | None = None, manifest: Path | None = None, atl: Path = HEADLESS,
          copies: dict[str, Path] | None = None) -> None:
    """link_args go to aapt2 link (e.g. --version-code, --rename-manifest-package); manifest replaces
    src's AndroidManifest.xml; atl is the ATL build dir whose android.* classes and framework
    resources the APK compiles against; copies: package names to further APKs of the same code."""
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

        def finish(linked: Path, out: Path) -> None:
            # stored and 4-byte aligned, so ART maps the dex instead of inflating a copy
            with zipfile.ZipFile(linked, "a") as apk:
                if sources:
                    apk.write(tmp / "classes.dex", "classes.dex", compress_type=zipfile.ZIP_STORED)
                if native:
                    apk.write(lib, f"lib/{ABI[platform.machine()]}/{lib.name}")
            aligned = tmp / "aligned.apk"
            subprocess.run(["zipalign", "-f", "4", linked, aligned], check=True)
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

        finish(base, out)
        for package, copy in (copies or {}).items():
            linked = tmp / "copy.apk"
            linked.unlink(missing_ok=True)
            subprocess.run([*link, "-o", linked, "--rename-manifest-package", package], check=True)
            finish(linked, copy)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("src", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--atl", type=Path, default=HEADLESS, help="ATL build dir to compile against (default: headless)")
    p.add_argument("--classpath", type=Path, action="append", default=[])
    p.add_argument("--key", type=Path)
    p.add_argument("--copies", type=int, default=0, metavar="N",
                   help="also <out>-1.apk to <out>-N.apk, the app-ui suite's renamed() copies")
    a = p.parse_args()
    copies = [renamed(source(a.src.name), n) for n in range(1, a.copies + 1)]
    build(a.src, a.out, tuple(a.classpath), key=a.key, atl=a.atl,
          copies={c.package: a.out.with_name(f"{c.name}.apk") for c in copies})
