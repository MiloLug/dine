# SPDX-License-Identifier: MIT
import tempfile
import unittest
from pathlib import Path

import apk


class SourcesTest(unittest.TestCase):
    def setUp(self):
        self.d = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.app = self.d / "area/app"
        for folder in (self.app / "src", self.d / "helpers/src"):
            folder.mkdir(parents=True)

    def test_an_app_alone_has_its_own(self):
        self.assertEqual([self.app / "src"], apk.source_dirs(self.app))

    def test_the_listed_folders_join(self):
        (self.app / "sources").write_text("../../helpers/src\n")
        self.assertEqual([self.app / "src", self.app / "../../helpers/src"], apk.source_dirs(self.app))

    def test_a_missing_folder_stops_the_build(self):
        (self.app / "sources").write_text("../helpers/src\n")
        with self.assertRaisesRegex(SystemExit, "no folder"):
            apk.source_dirs(self.app)


if __name__ == "__main__":
    unittest.main()
