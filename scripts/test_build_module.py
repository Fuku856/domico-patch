#!/usr/bin/env python3
"""build_module.py が書く @argfile の書式の単体テスト。

javac と d8 は解釈の仕方が違う (javac は引用符とエスケープを解釈し、
d8 は 1 行をそのまま 1 引数にする) ので、それぞれを固定する。
JDK や Android SDK は使わない。標準 unittest のみ。

  python scripts/test_build_module.py            # 直接実行
  python -m unittest scripts.test_build_module   # 発見実行
"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import build_module  # noqa: E402

# 空白・非 ASCII・"$" (内部クラス) を含む Windows パスと、POSIX パス。
PATHS = [
    r"C:\作業 フォルダ\classes\Patch$1.class",
    "/tmp/work/classes/Patch.class",
]


class ArgfileTests(unittest.TestCase):
    def write(self, writer, args):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "x.args")
            self.assertEqual(writer(path, args), "@" + path)
            with open(path, "rb") as f:
                return f.read().decode("utf-8")

    def test_d8_writes_each_arg_verbatim_on_its_own_line(self):
        self.assertEqual(
            self.write(build_module.write_d8_argfile, PATHS),
            PATHS[0] + "\n" + PATHS[1] + "\n",
        )

    def test_javac_quotes_args_and_escapes_backslashes(self):
        self.assertEqual(
            self.write(build_module.write_javac_argfile, PATHS),
            '"C:\\\\作業 フォルダ\\\\classes\\\\Patch$1.class"\n'
            '"/tmp/work/classes/Patch.class"\n',
        )

    def test_javac_escapes_double_quotes(self):
        self.assertEqual(
            self.write(build_module.write_javac_argfile, ['a"b']), '"a\\"b"\n'
        )

    def test_d8_rejects_comment_flagfile_or_empty_lines(self):
        for bad in ("#dir/A.class", "@other.args", ""):
            with self.assertRaises(ValueError):
                self.write(build_module.write_d8_argfile, [bad])

    def test_rejects_newlines_in_args(self):
        for writer in (build_module.write_javac_argfile, build_module.write_d8_argfile):
            for bad in ("a\nb", "a\rb"):
                with self.assertRaises(ValueError):
                    self.write(writer, [bad])


if __name__ == "__main__":
    unittest.main()
