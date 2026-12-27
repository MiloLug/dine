#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""dine-atl's C after a JNI call that gives a string's or an array's memory or makes one: without memory the call gives
NULL with an OutOfMemoryError pending, and of a null object NULL, so its result is looked at before anything else is
called. The same for jstring_to_utf8 (src/api-impl-jni/util.h) and the functions that return what it gave: a look at the
pending exception. Statements are read in their order, not followed, so some wrong code isn't found: a call after `if (made) ...;`, which NULL
reaches too, a read through `*made`, and a member or element of what jstring_to_utf8 gave."""

import re
import unittest

from dine import paths

SRC = paths.ROOT / "dine-atl/src"
GET = re.compile(r"\b(?:Get(?:String(?:UTF)?Chars|StringCritical|\w+ArrayElements|PrimitiveArrayCritical)|_CSTRING)\s*\(")
MAKE = re.compile(r"\b(?:New(?:String(?:UTF)?|\w+Array)|_JSTRING|utf8_to_jstring)\s*\(")
CONVERT = {"jstring_to_utf8"}
# may come between the call and the look: they work with an exception pending, or call nothing
HARMLESS = re.compile(r"g_(?:free|clear_pointer|clear_object|object_unref|variant_unref|mutex_unlock)|Release\w+|DeleteLocalRef|PopLocalFrame|"
                      r"free|malloc|calloc|sizeof|if|for|while|switch|return|_PTR|_INTPTR")
# looks at the pending exception, or ends it
LOOKS = {"ExceptionCheck", "ExceptionClear", "cleared", "clear_app_exception", "exit_on_exception", "outside_exception"}
NOISE = re.compile(r"/\*.*?\*/|//[^\n]*|\"(?:\\.|[^\"\\\n])*\"|'(?:\\.|[^'\\])+'", re.S)
FUNCTION = re.compile(r"^[A-Za-z_][^\n;{}]*\b(?P<name>\w+)\((?:[^;{}])*\)\s*\n\{\n(?P<body>.*?)^\}", re.M | re.S)
BLOCK = re.compile(r"\s*(?:(?:case\b[^:]*|\w+):\s*)*(?:(?:else\s+)?(?:if|for|while|switch|else|do)\b|$)")

# a test of {0} itself, not of a member or an element
TEST = r"!\*?{0}(?![\w.\[]|->)|(?<![\w>.]){0} (?:\?|&&|\|\||[!=]= NULL)|^(?:else )?if \(\*?{0}\)|&& {0}[;)]"


def statements(body: str) -> list[tuple[str, int]]:
    """(text, index of the innermost loop's header or -1) of what `;`, `{` and `}` end; an initializer's braces belong
    to its statement."""
    found, loops, start, depth, braces = [], [], 0, 0, 0
    inner = -1
    for i, c in enumerate(body):
        if c in "([":
            depth += 1
        elif c in ")]":
            depth -= 1
        elif c == "{" and (depth or braces or not BLOCK.match(body[start:i]) and body[start:i].strip()):
            braces += 1
        elif c == "}" and braces:
            braces -= 1
        elif c in ";{}" and not depth and not braces:
            text = " ".join(body[start:i].split())
            if text:
                found.append((text, inner))
            if c == "{":
                loops.append(inner)
                if re.match(r"(?:for|while|do)\b", text):
                    inner = len(found) - 1
            elif c == "}":
                inner = loops.pop() if loops else -1
            start = i + 1
    return found


def after(steps: list[tuple[str, int]], i: int) -> list[str]:
    """What follows step i, without the else of an if that it is all of."""
    other = steps[i][0].startswith("if (") and i + 1 < len(steps) and steps[i + 1][0].startswith("else ")
    return [text for text, _ in steps[i + 1 + other:]]


def looked_in_loop(steps: list[tuple[str, int]], loop: int, more: set[str] = frozenset()) -> bool:
    """Whether the loop, header or body, asks for the exception."""
    return any({*calls(text)} & (LOOKS | more) for k, (text, inner) in enumerate(steps) if k == loop or k > loop and inner >= loop)


def leaves_loop(steps: list[tuple[str, int]], i: int, loop: int, result: str) -> bool:
    """Whether the loop of step i ends where result, or what is made from it, is NULL."""
    names = [result]
    if re.search(TEST.format(result), steps[loop][0]):
        return True
    for k in range(i + 1, len(steps)):
        text, inner = steps[k]
        if inner < loop:
            break
        missing = any(re.search(rf"!{n}(?![\w.\[]|->)|\b{n} == NULL|NULL == {n}\b", text) for n in names)
        if missing and text.startswith("if (") and any(re.search(r"\b(?:return|break|goto)\b", t) for t, _ in steps[k:k + 6]) \
                or re.match(r"else (?:return|break|goto)\b", text):
            return True
        if (made := re.match(r"(?:[\w\s]*?[\s\*])?(\w+) = ", text)) and any(re.search(rf"= {n} \?", text) for n in names):
            names.append(made[1])
    return False


def calls(text: str) -> list[str]:
    return re.findall(r"\b(\w+)\s*\(", text)


def look(text: str, converters: set[str], result: str | None, get: bool) -> bool | str:
    """True when text looks at the result or the exception before it calls something, the name of what it calls first, or
    False for neither. NULL of a conversion may be a null string's: only `if (!result)` alone covers both."""
    if result and re.search(TEST.format(result) if get else rf"^if \((?:{result} == NULL\)|!{result}(?:\)| && \(\*env\)->ExceptionCheck))", text):
        return True
    if get and result and re.search(rf"(?<![\w>.]){result}(?:\[|->)", text):
        return "a read of it"
    for name in calls(text):
        if name in LOOKS:
            return not get
        if name not in converters and not HARMLESS.fullmatch(name):
            return name
    return False


def problems_of(text: str, converters: set[str]) -> list[str]:
    """`function: what` for each result that isn't looked at in time."""
    found = []
    text = NOISE.sub(lambda m: re.sub(r"[^\n]", " ", m[0]) if m[0][0] == "/" else '""', text)
    for function in FUNCTION.finditer(text):
        steps = statements(function["body"])
        for i, (step, loop) in enumerate(steps):
            get = GET.search(step)
            if several(GET, step):
                found.append(f"{function['name']}: more than one Get* in a statement")
            names = [get[0].rstrip("( ")] if get else [c for c in calls(step) if c in converters]
            if not names or re.search(r"!\(\w+ = \(\*env\)->Get", step):
                continue
            target = re.match(r"(?:if \([^;]*?\) )?(?:[\w\s]*?[\s\*])?\*?([\w>.\-\[\]]+) = ", step)
            result = re.escape(target[1]) if target else None
            seen = next(filter(None, (look(later, converters, result, bool(get)) for later in after(steps, i))), False)
            if seen is not True and function["name"] not in converters:
                found.append(f"{function['name']}: {seen or 'its end'} before a look at what {names[0]} gave")
            elif loop >= 0 and not get and not looked_in_loop(steps, loop) and not (result and leaves_loop(steps, i, loop, result)):
                found.append(f"{function['name']}: a loop's next round before a look at what {names[0]} gave")
    return found


def unseen_makes(text: str) -> list[str]:
    """`function: what` for each new string or array that is passed on, or followed by a call, without a look."""
    found = []
    text = NOISE.sub(lambda m: re.sub(r"[^\n]", " ", m[0]) if m[0][0] == "/" else '""', text)
    for function in FUNCTION.finditer(text):
        steps = statements(function["body"])
        for i, (step, loop) in enumerate(steps):
            make = MAKE.search(step)
            if not make or returned(step[:make.start()]):
                continue
            name = make[0].rstrip("( ")
            if several(MAKE, step):
                found.append(f"{function['name']}: more than one {name} in a statement")
            target = re.match(r"(?:if \([^;]*\) )?(?:[\w\s]*?[\s\*])?\*?(\w+) = [^;]*$", step)
            if not target or not re.match(r"[^(]*(?:\(\*env\)->\w+\(env\)[^(]*)?(?:\(\*env\)->)?$", step[target.end(1):make.start()]):
                found.append(f"{function['name']}: {name} inside another call")
                continue
            seen = next(filter(None, (look_made(later, target[1]) for later in after(steps, i))), True)
            if seen is not True:
                found.append(f"{function['name']}: {seen} before a look at what {name} gave")
            elif loop >= 0 and not looked_in_loop(steps, loop, {"failed"}) and not leaves_loop(steps, i, loop, target[1]):
                found.append(f"{function['name']}: a loop's next round before a look at what {name} gave")
    return found


def returned(before: str) -> bool:
    """Whether what follows before, a statement's start, is returned as it is."""
    value = re.match(r"(?:if \(.*\) )?return (.*)", before)
    return bool(value) and value[1].count("(") == value[1].count(")")


def several(call: re.Pattern, step: str) -> bool:
    """Whether step has two of them, unless it chooses one."""
    depth, parts = 0, [""]
    for c in step:
        depth += (c in "([{") - (c in ")]}")
        if c == "," and not depth:
            parts.append("")
        parts[-1] += c
    found = [len(call.findall(part)) for part in parts]
    return sum(map(bool, found)) > 1 or any(n > 1 and "?" not in part for n, part in zip(found, parts))


def outside_functions(text: str) -> list[str]:
    """The calls that FUNCTION doesn't see, so nothing here checks them."""
    text = NOISE.sub('""', text)
    rest = re.sub(r"^[ \t]*#(?:.*\\\n)*.*", "", FUNCTION.sub("", text), flags=re.M)
    rest = re.sub(r"^[^\n;{}=]*\b(?:jstring_to_utf8|utf8_to_jstring)\([^)]*\)(?=\s*[;{])", "", rest, flags=re.M)
    return [m[0].rstrip("( ") for call in (GET, MAKE, re.compile(r"\bjstring_to_utf8\s*\(")) for m in call.finditer(rest)]


def look_made(text: str, result: str) -> bool | str:
    if re.search(TEST.format(result), text):
        return True
    for name in calls(text):
        if name in LOOKS | {"failed"}:
            return True
        if name != "return" and not HARMLESS.fullmatch(name):
            return name
    return False


def converters_of(texts: list[str]) -> set[str]:
    """jstring_to_utf8 and the C functions that leave the look at what it, or one of them, gave to their callers."""
    names = set(CONVERT)
    while True:
        more = {p.split(":")[0] for text in texts for p in problems_of(text, names) if ": its end before" in p}
        more = {m for m in more if not m.startswith("Java_")}
        if not more:
            return names
        names |= more


class Examples(unittest.TestCase):
    """Every rule on a small function: what passes and what is found."""

    def problems(self, body: str, name: str = "Java_f") -> list[str]:
        text = f"static void {name}(JNIEnv *env)\n{{\n{body}\n}}\n"
        return problems_of(text, converters_of([text]))

    def assert_good(self, *bodies: str) -> None:
        for body in bodies:
            with self.subTest(body=body):
                self.assertEqual(self.problems(body), [])

    def assert_bad(self, problem: str, *bodies: str) -> None:
        for body in bodies:
            with self.subTest(body=body):
                self.assertEqual(self.problems(body), [f"Java_f: {problem}"])

    def test_get(self):
        get = "	jint *a = (*env)->GetIntArrayElements(env, array, NULL);\n"
        self.assert_good(get + "	if (!a)\n		return;\n	use(a);",
                         get + "	use(a ? a : other);",
                         get + "	for (int i = 0; a && i < n; i++)\n		use(a[i]);",
                         get + "	if (a) {\n		use(a);\n	}",
                         get + "	free(b);\n	(*env)->ReleaseStringUTFChars(env, s, b);\n	if (!a)\n		return;\n	use(a);",
                         "	if (!(a = (*env)->GetIntArrayElements(env, array, NULL)))\n		return;\n	use(a);")
        self.assert_bad("use before a look at what GetIntArrayElements gave",
                        get + "	use(a);",
                        get + "	if ((*env)->ExceptionCheck(env))\n		return;\n	use(a);",
                        get + "	if (b)\n		return;\n	use(a);",
                        get + "	/* if (!a) return; */\n	use(a);")
        self.assert_good(get + "	if (a == NULL)\n		return;\n	use(a);", get + "	if (a != NULL)\n		use(a);")
        self.assert_bad("a read of it before a look at what GetIntArrayElements gave", get + "	int z = a[0];\n	if (!a)\n		return;")
        self.assert_bad("g_strdup before a look at what GetIntArrayElements gave", get + "	g_strdup(a);\n	if (!a)\n		return;")
        self.assert_bad("GetFloatArrayElements before a look at what GetIntArrayElements gave",
                        get + "	jfloat *b = (*env)->GetFloatArrayElements(env, other, NULL);\n	if (!a || !b)\n		return;\n	use(a, b);")
        self.assert_good("	if (x)\n		a = (*env)->GetIntArrayElements(env, x, NULL);\n	else\n"
                         "		a = (*env)->GetIntArrayElements(env, y, NULL);\n	if (!a)\n		return;\n	use(a);")
        self.assertIn("Java_f: more than one Get* in a statement",
                      self.problems("	jint *a = (*env)->GetIntArrayElements(env, x, NULL), *b = y ? (*env)->GetIntArrayElements(env, y, NULL) : NULL;\n"
                                    "	if (!a)\n		return;\n	use(b);"))
        self.assertIn("Java_f: more than one Get* in a statement",
                      self.problems("	jint *a = (*env)->GetIntArrayElements(env, x, NULL), *b = (*env)->GetIntArrayElements(env, y, NULL);\n"
                                    "	if (!a || !b)\n		return;"))
        self.assert_bad("its end before a look at what GetIntArrayElements gave", get)
        self.assert_bad("use before a look at what GetStringUTFChars gave",
                        "	const char *a = b ? (*env)->GetStringUTFChars(env, b, NULL) : NULL;\n	use(a);")

    def test_conversion(self):
        convert = "	char *a = jstring_to_utf8(env, s);\n"
        look = "	if (!a && (*env)->ExceptionCheck(env))\n		return;\n"
        self.assert_good(convert + look + "	use(a);",
                         convert + "	char *b = jstring_to_utf8(env, t);\n"
                         "	if ((*env)->ExceptionCheck(env)) {\n		free(a);\n		return;\n	}\n	use(a, b);",
                         convert + "	if (!a)\n		return;\n	use(a);",
                         convert + "	if (a == NULL)\n		return;\n	use(a);",
                         convert + "	bool done = !(*env)->ExceptionCheck(env) && use(a);",
                         convert + "	(*env)->DeleteLocalRef(env, s);\n	clear_app_exception(env);\n	use(a);")
        self.assert_bad("use before a look at what jstring_to_utf8 gave",
                        convert + "	use(a);",
                        convert + "	use(a ?: x);",
                        convert + "	bool done = use(a) && !(*env)->ExceptionCheck(env);",
                        convert + "	const char *b = \"ExceptionCheck(env)\";\n	use(a);")

        self.assertIn("Java_f: GetIntArrayElements before a look at what jstring_to_utf8 gave",
                      self.problems(convert + "	jint *b = (*env)->GetIntArrayElements(env, x, NULL);\n	if (!b)\n		return;\n" + look + "	use(a);"))

    def test_conversion_in_a_loop(self):
        body = ("	{}i < n{}; i++) {{\n		a[i] = jstring_to_utf8(env, s);\n		(*env)->DeleteLocalRef(env, s);\n	}}\n"
                "	if ((*env)->ExceptionCheck(env))\n		return;\n	use(a);")
        self.assert_good(body.format("for (int i = 0; ", " && !(*env)->ExceptionCheck(env)"))
        self.assert_bad("a loop's next round before a look at what jstring_to_utf8 gave", body.format("for (int i = 0; ", ""))

        self.assert_good("	for (int i = 0; i < n; i++) {\n		char *a = jstring_to_utf8(env, s);\n		if (!a)\n			return;\n		use(a);\n	}")
        text = f"static void of(JNIEnv *env)\n{{\n{body.format('for (int i = 0; ', '')[:-len('	use(a);')]}\n}}\n"
        self.assertEqual(problems_of(text, {*CONVERT, "of"}), ["of: a loop's next round before a look at what jstring_to_utf8 gave"])

    def test_a_function_that_leaves_the_look_to_its_callers(self):
        text = ("static char *of(JNIEnv *env)\n{\n	return jstring_to_utf8(env, s);\n}\n"
                "void Java_f(JNIEnv *env)\n{\n	char *a = of(env);\n	use(a);\n}\n")
        self.assertEqual(converters_of([text]), {"jstring_to_utf8", "of"})
        self.assertEqual(problems_of(text, converters_of([text])), ["Java_f: use before a look at what of gave"])
        self.assertEqual(outside_functions(text), [])
        self.assertEqual(outside_functions("- (void)f {\n	char *a = jstring_to_utf8(env, s);\n}\n"), ["jstring_to_utf8"])

    def test_a_made_string_or_array(self):
        make = "	jintArray a = (*env)->NewIntArray(env, n);\n"
        for good in (make + "	if (!a)\n		return;\n	use(a);", make + "	if (a)\n		use(a);", make + "	return a;",
                     make + "	for (int i = 0; a && i < n; i++)\n		use(a);", "	return utf8_to_jstring(env, s);",
                     *(f"	for (int i = 0; i < n; i++) {{\n		jstring a = _JSTRING(s[i]);\n{body}\n	}}" for body in (
                         "		if (a == NULL)\n			break;\n		use(a);", "		if (a)\n			use(a);\n		else\n			break;",
                         "		jstring b = a ? _JSTRING(t[i]) : NULL;\n		if (!b)\n			return;\n		use(a, b);",
                         "		if (!a) {\n			free(s);\n			return;\n		}\n		use(a);", "		if (a)\n			use(a);\n		if (failed(env))\n			return;")),
                     "	if (x)\n		a = _JSTRING(s);\n	else\n		a = _JSTRING(t);\n	if (!a)\n		return;\n	use(a);",
                     "	return f(env, &d) ? utf8_to_jstring(env, g(d)) : NULL;",
                     "	if (s)\n		return utf8_to_jstring(env, s);",
                     "	jstring a = utf8_to_jstring(env, s);\n	free(s);\n	if ((*env)->ExceptionCheck(env))\n		return;\n	use(a);",
                     "	jstring a = utf8_to_jstring(env, s);\n	jstring b = a ? _JSTRING(t) : NULL;\n	if (b)\n		use(a, b);"):
            with self.subTest(body=good):
                self.assertEqual(unseen_makes(f"static void f(JNIEnv *env)\n{{\n{good}\n}}\n"), [])
        for bad, found in ((make + "	(*env)->SetIntArrayRegion(env, a, 0, n, v);", "SetIntArrayRegion before a look at what NewIntArray gave"),
                           (make + "	if (n)\n		use(a);", "use before a look at what NewIntArray gave"),
                           ("	use(env, utf8_to_jstring(env, s));", "utf8_to_jstring inside another call"),
                           ("	switch (x) {\n		case 1: {\n" + make + "			use(a);\n		}\n	}", "use before a look at what NewIntArray gave"),
                           ("	x = use(env, _JSTRING(s));", "_JSTRING inside another call"),
                           ("	jstring a = _JSTRING(s);\n	jstring b = _JSTRING(t);\n	if (a && b)\n		use(a);", "_JSTRING before a look at what _JSTRING gave"),
                           ("	return use(env, utf8_to_jstring(env, s));", "utf8_to_jstring inside another call"),
                           ("	if (x)\n		return (*env)->CallObjectMethod(env, o, m, _JSTRING(s));", "_JSTRING inside another call"),
                           (make + "	if (!a->x)\n		use(a);", "use before a look at what NewIntArray gave"),
                           ("	jstring a = _JSTRING(s);\n	jint *b = (*env)->GetIntArrayElements(env, x, NULL);\n	if (!a || !b)\n		return;",
                            "GetIntArrayElements before a look at what _JSTRING gave"),
                           ("	for (int i = 0; i < n; i++) {\n		jstring a = _JSTRING(s[i]);\n		if (a)\n			use(a);\n	}",
                            "a loop's next round before a look at what _JSTRING gave"),
                           ("	for (int i = 0; strings && i < n; i++) {\n		jstring string = _JSTRING(s[i]);\n		if (string)\n			use(string);\n	}",
                            "a loop's next round before a look at what _JSTRING gave"),
                           ("	for (int i = 0; i < n; i++) {\n		jstring a = _JSTRING(s[i]);\n		if (!a)\n			continue;\n		use(a);\n	}",
                            "a loop's next round before a look at what _JSTRING gave")):
            with self.subTest(body=bad):
                self.assertEqual(unseen_makes(f"static void f(JNIEnv *env)\n{{\n{bad}\n}}\n"), [f"f: {found}"])


class Sources(unittest.TestCase):
    def test_every_new_string_and_array_is_looked_at(self):
        texts = {p: p.read_text() for p in sorted(SRC.rglob("*")) if p.suffix in (".c", ".m", ".cpp", ".mm")}
        self.assertGreater(sum(len(MAKE.findall(t)) for t in texts.values()), 60)
        self.assertEqual([f"{p.relative_to(SRC)}: {found}" for p, t in texts.items() for found in unseen_makes(t)], [])

    def test_every_result_is_looked_at(self):
        texts = {p: p.read_text() for p in sorted(SRC.rglob("*")) if p.suffix in (".c", ".m", ".cpp", ".mm")}
        self.assertGreater(sum(len(GET.findall(t)) for t in texts.values()), 40)
        self.assertEqual([f"{p.relative_to(SRC)}: {found}" for p, t in texts.items() for found in outside_functions(t)], [])
        converters = converters_of(list(texts.values()))
        self.assertEqual([f"{p.relative_to(SRC)}: {found}" for p, t in texts.items() for found in problems_of(t, converters)], [])


if __name__ == "__main__":
    unittest.main()
