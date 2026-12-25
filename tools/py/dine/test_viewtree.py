# SPDX-License-Identifier: MIT
import unittest

from dine.viewtree import Tree, shape_problem

DUMP = """\
viewtree: com.android.internal.policy.DecorView 0,0 960x540
viewtree:   android.widget.LinearLayout 10,20 900x500
viewtree:     android.widget.Button 5,6 100x40 "PUSH" pressed
textcolor: #ff336699
viewtree:     android.widget.ScrollView 0,100 900x300 scroll 0,50
viewtree:       android.widget.LinearLayout 0,0 900x800
viewtree:         android.widget.TextView 0,120 200x20 "row"
textruns: 0-3 bold;
viewtree:     android.widget.TextView -12,3 80x10 "edge" disabled ellipsize end
viewtree: window dialog 100,50 400x300 panel 110,60 380x280
viewtree:   android.widget.FrameLayout 0,0 400x300
viewtree:     android.widget.Button 8,8 60x20 "OK"
viewtree: end""".splitlines()


class TreeTest(unittest.TestCase):
    def test_a_node_under_no_parent_is_an_error(self):
        with self.assertRaisesRegex(ValueError, "depth 2 under no parent"):
            Tree.parse(["viewtree: a.B 0,0 10x10", "viewtree:     a.C 0,0 1x1", "viewtree: end"])

    def test_frames_are_absolute(self):
        t = Tree.parse(DUMP)
        push = t.find(text="PUSH")
        self.assertEqual((push.x, push.y, push.w, push.h), (15, 26, 100, 40))
        self.assertEqual(push.centre, (65, 46))
        self.assertEqual(push.states, ("pressed",))

    def test_a_scrolled_parent_moves_its_children(self):
        row = Tree.parse(DUMP).find(text="row")
        self.assertEqual((row.x, row.y), (10, 20 + 100 - 50 + 0 + 120))
        self.assertEqual(Tree.parse(DUMP).find(cls="android.widget.ScrollView").scroll, (0, 50))

    def test_a_dialog_root_starts_at_its_window(self):
        t = Tree.parse(DUMP)
        ok = t.find(text="OK")
        self.assertEqual((ok.x, ok.y), (108, 58))
        self.assertEqual(ok.window.kind, "dialog")
        self.assertEqual((ok.window.x, ok.window.y, ok.window.panel), (100, 50, (110, 60, 380, 280)))
        self.assertIsNone(t.find(text="PUSH").window)
        self.assertEqual([w.kind for w in t.windows], ["dialog"])

    def test_negative_frames_and_states(self):
        edge = Tree.parse(DUMP).find(text="edge")
        self.assertEqual((edge.x, edge.y), (-2, 23))
        self.assertEqual(edge.states, ("disabled", "ellipsize end"))

    def test_color_and_runs_attach_to_the_last_node(self):
        t = Tree.parse(DUMP)
        self.assertEqual(t.find(text="PUSH").color, "#ff336699")
        self.assertEqual(t.find(text="row").runs, "textruns: 0-3 bold;")
        self.assertIsNone(t.find(text="OK").color)

    def test_a_log_line_between_a_node_and_its_color(self):
        lines = [DUMP[0], 'viewtree:   android.widget.TextView 0,0 10x10 "a"', "I/app     (  12): busy",
                 "textcolor: #ff000001", "viewtree: end"]
        self.assertEqual(Tree.parse(lines).find(text="a").color, "#ff000001")

    def test_a_text_holding_a_newline(self):
        lines = [DUMP[0], 'viewtree:   android.widget.EditText 0,0 10x10 "1', "I/app     (  12): busy", '2" checked',
                 "viewtree: end"]
        node = Tree.parse(lines).find(cls="android.widget.EditText")
        self.assertEqual((node.text, node.states), ("1\n2", ("checked",)))

    def test_find_needs_one_match_unless_nth(self):
        t = Tree.parse(DUMP)
        with self.assertRaisesRegex(LookupError, "2 nodes of class android.widget.Button"):
            t.find(cls="android.widget.Button")
        self.assertEqual(t.find(cls="android.widget.Button", nth=1).text, "OK")
        with self.assertRaisesRegex(LookupError, 'no node with text "nope"'):
            t.find(text="nope")


GOLDEN = """viewtree: android.widget.FrameLayout 0,0 960x540
viewtree:   android.widget.LinearLayout 0,0 960x540
viewtree:     android.widget.TextView 0,0 135x17 "hello PoC world!"
viewtree:     android.widget.TextView 0,17 160x17 "second one (static)"
viewtree: end
"""
PHONE = """since launch #3
5 matches
viewtree: android.widget.FrameLayout 0,0 1170x2391
viewtree:   android.widget.LinearLayout 0,0 1170x2391 
viewtree:     android.widget.TextView 0,0 351x51 "hello PoC world!"
viewtree:     android.widget.TextView 0,51 402x51 "second one (static)"
viewtree: end
cursor 40"""


class ShapeTest(unittest.TestCase):
    def test_viewtree_shape_against_golden(self):
        self.assertIsNone(shape_problem(GOLDEN, GOLDEN))
        self.assertIsNone(shape_problem(PHONE, GOLDEN))
        # a view's state follows its text: part of no shape
        stated = PHONE.replace('"hello PoC world!"', '"hello PoC world!" checked').replace(
            '"second one (static)"', '"second one (static)" pressed scroll 0,20 disabled')
        self.assertIsNone(shape_problem(stated, GOLDEN))
        self.assertIsNone(shape_problem(PHONE, GOLDEN.replace('"hello PoC world!"', '"hello PoC world!" checked')))
        cases = [
            ("another tree", PHONE.replace('viewtree:     android.widget.TextView 0,51 402x51 "second one (static)"\n', "")),
            ("line 3: another view", PHONE.replace("hello PoC", "hello")),
            ("line 3: another x", PHONE.replace("0,0 351x51", "4,0 351x51")),
            ("line 4: not below its previous sibling", PHONE.replace("0,51 402x51", "0,50 402x51")),
            ("line 2: doesn't fill the window", PHONE.replace("0,0 1170x2391 ", "0,0 1170x2000")),
            ("line 3: empty text", PHONE.replace("351x51", "0x51")),
            ("another tree", PHONE.replace("viewtree: end", "")),
        ]
        for problem, log in cases:
            with self.subTest(problem):
                self.assertIn(f"({problem})", shape_problem(log, GOLDEN) or "")


if __name__ == "__main__":
    unittest.main()
