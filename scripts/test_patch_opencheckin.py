#!/usr/bin/env python3
"""patch_smali.patch_opencheckin_intent / patch_opencheckin_menu の単体テスト。"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import patch_smali  # noqa: E402

PKG = "Lvn/com/bravesoft/androidapp"
HOME = f"{PKG}/ui/HomeFragment;"
DTO = f"{PKG}/model/MenuForDayDTO;"
MAIN = f"{PKG}/MainActivity;"

SAMPLE_MAIN = f"""\
.class public final {MAIN}

.method protected onNewIntent(Landroid/content/Intent;)V
    .registers 2

    invoke-super {{p0, p1}}, Landroidx/appcompat/app/AppCompatActivity;->onNewIntent(Landroid/content/Intent;)V

    invoke-virtual {{p0, p1}}, {MAIN}->checkPushMessage(Landroid/content/Intent;)Z

    return-void
.end method
"""


def observer(name):
    return f"""\
.method private static final {name}({HOME}{DTO})Lkotlin/Unit;
    .registers 4

    invoke-direct {{p0, p1}}, {HOME}->setupHomeData({DTO})V

    return-object p0
.end method

"""


# showUIDefault はキャッシュ値を setupHomeData へ渡すので、対象にしてはいけない
SAMPLE_HOME = f"""\
.class public final {HOME}

.method private final showUIDefault()V
    .registers 2

    invoke-direct {{p0, v0}}, {HOME}->setupHomeData({DTO})V

    return-void
.end method

""" + observer("setupObserveModelView$lambda$6")


class PatchOpenCheckinTests(unittest.TestCase):
    def _run(self, fn, rel, content, check_only=False):
        """2 回適用して (1回目の結果, 2回目の結果, 書き込み後の内容) を返す。"""
        with tempfile.TemporaryDirectory() as root:
            path = os.path.join(root, "smali_classes4", rel)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                f.write(content)
            first = fn(root, check_only)
            second = fn(root, check_only)
            with open(path, encoding="utf-8") as f:
                out = f.read()
            return first, second, out

    def test_new_intent_hooked_after_super_once(self):
        first, second, out = self._run(
            patch_smali.patch_opencheckin_intent, patch_smali.REL_MAINACTIVITY, SAMPLE_MAIN)
        self.assertEqual(first[:2], (True, True))
        self.assertEqual(second[:2], (True, False))
        self.assertEqual(out.count("PatchOpenCheckin;->onNewIntent"), 1)
        self.assertLess(out.index("invoke-super"), out.index("PatchOpenCheckin"))
        self.assertLess(out.index("PatchOpenCheckin"), out.index("checkPushMessage"))

    def test_menu_hooked_only_in_observer(self):
        first, second, out = self._run(
            patch_smali.patch_opencheckin_menu, patch_smali.REL_HOME, SAMPLE_HOME)
        self.assertEqual(first[:2], (True, True))
        self.assertEqual(second[:2], (True, False))
        self.assertEqual(out.count("PatchOpenCheckin;->onMenuForDay"), 1)
        self.assertGreater(out.index("PatchOpenCheckin"), out.index("setupObserveModelView"))

    def test_check_only_does_not_write(self):
        for fn, rel, src in (
            (patch_smali.patch_opencheckin_intent, patch_smali.REL_MAINACTIVITY, SAMPLE_MAIN),
            (patch_smali.patch_opencheckin_menu, patch_smali.REL_HOME, SAMPLE_HOME),
        ):
            first, _second, out = self._run(fn, rel, src, check_only=True)
            self.assertEqual(first[:2], (True, False))
            self.assertEqual(out, src)

    def test_menu_fails_without_exactly_one_observer(self):
        none = SAMPLE_HOME.replace("setupObserveModelView$lambda$6", "renamed")
        two = SAMPLE_HOME + observer("setupObserveModelView$lambda$7")
        for src in (none, two):
            first, _second, out = self._run(
                patch_smali.patch_opencheckin_menu, patch_smali.REL_HOME, src)
            self.assertFalse(first[0])
            self.assertEqual(out, src)

    def test_new_intent_fails_without_anchor(self):
        src = SAMPLE_MAIN.replace("invoke-super", "invoke-virtual")
        first, _second, out = self._run(
            patch_smali.patch_opencheckin_intent, patch_smali.REL_MAINACTIVITY, src)
        self.assertFalse(first[0])
        self.assertEqual(out, src)


if __name__ == "__main__":
    unittest.main()
