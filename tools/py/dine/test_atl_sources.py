# SPDX-License-Identifier: MIT
"""Rules for dine-atl's C that no compiler checks (notes/decisions.md)."""

import re
import unittest
from pathlib import Path

from dine import paths, smoke

SRC = paths.ROOT / "dine-atl/src"
JNI_CALLS = SRC / "jni_calls"


def c_code() -> dict[Path, str]:
    """Each C and Objective-C source, its comments blanked out, newlines kept."""
    # literals match first: a "/**" or "//" in one starts no comment
    token = re.compile(r"""("(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*')|/\*.*?\*/|//[^\n]*""", re.S)
    blank = lambda m: m[0] if m[1] else re.sub(r"[^\n]", " ", m[0])
    return {path: token.sub(blank, path.read_text(errors="replace"))
            for path in sorted(SRC.rglob("*")) if path.suffix in (".c", ".m", ".h")}


class JniCallsTest(unittest.TestCase):
    def test_java_members_are_looked_up_by_the_generated_wrappers_only(self):
        lookup = re.compile(r"\b(FindClass|Get(Static)?(Method|Field)ID|FromReflected(Method|Field)|jmethodID|jfieldID)\b")
        hits = [f"{path.relative_to(SRC)}:{n}"
                for path, code in c_code().items() if JNI_CALLS not in path.parents
                for n, line in enumerate(code.splitlines(), 1) if lookup.search(line)]
        self.assertEqual(hits, [], 'use a jc_* wrapper: dine-atl/doc/QuickHelp.md, "calling Java from C"')

    def test_every_listed_member_is_used(self):
        code = "\n".join(text for path, text in c_code().items() if JNI_CALLS not in path.parents)
        used = set(re.findall(r"\b(?:jc|JC)_\w+", code))
        unused, klass, members = [], None, 0
        lines = [line.split("#")[0].rstrip() for line in (JNI_CALLS / "jni_calls.list").read_text().splitlines()]
        for line in [*filter(None, lines), "end"]:
            entry, _, name = line.strip().partition(" as ")
            if not line[0].isspace():
                if klass and not members and f"JC_CLASS_{klass}" not in used:
                    unused.append(klass)
                klass, members = name or entry.rsplit(".", 1)[-1].replace("$", "_"), 0
                continue
            members += 1
            field = entry.startswith("field ")
            name = name or entry.removeprefix("field ").split("(")[0].replace("$", "_")
            names = [f"jc_get_{klass}_{name}", f"jc_set_{klass}_{name}"] if field else [f"jc_{klass}_{name}", f"JC_{klass}_{name}"]
            if not used.intersection(names):
                unused.append(f"{klass} {entry}")
        self.assertEqual(unused, [], "no C uses these: drop them from jni_calls.list")


class ClearedExceptionLineTest(unittest.TestCase):
    # the line clear_app_exception prints is what the framework harness and the phone smoke look for
    def test_the_instruments_read_the_line_c_prints(self):
        line = "atl: app exception cleared"
        self.assertIn(f'"{line}:\\n"', (SRC / "api-impl-jni/util.c").read_text())
        self.assertIn(f'CLEARED = "{line}:"', (paths.ROOT / "tests/harness/framework.py").read_text())
        self.assertIn(line, smoke.FATAL)


if __name__ == "__main__":
    unittest.main()
