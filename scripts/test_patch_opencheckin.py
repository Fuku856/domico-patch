#!/usr/bin/env python3
"""patch_smali.patch_opencheckin_intent / patch_opencheckin_menu と PatchOpenCheckinRule の単体テスト。"""
import os
import shutil
import subprocess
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


CHECKIN_ACTION = f"""\
.method private final checkInAction({DTO})V
    .registers 4

    return-void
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

""" + CHECKIN_ACTION + observer("setupObserveModelView$lambda$6")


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

    def test_menu_fails_without_check_in_action(self):
        # PatchOpenCheckin が反射で呼ぶメソッドがない版は、ビルドで落とす
        src = SAMPLE_HOME.replace("checkInAction", "renamed")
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

RULE_JAVA = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "module", "src", "vn", "com", "bravesoft", "androidapp", "patch",
    "PatchOpenCheckinRule.java")

# 全組み合わせを 1 行ずつ出す。列は decide の引数と、結果の定数名。
HARNESS = """\
package vn.com.bravesoft.androidapp.patch;

public final class Harness {
    private static String nameOf(int r) {
        switch (r) {
            case PatchOpenCheckinRule.NOT_RESERVED: return "NOT_RESERVED";
            case PatchOpenCheckinRule.SHOW_COMPLETED: return "SHOW_COMPLETED";
            case PatchOpenCheckinRule.NOT_COMPLETED: return "NOT_COMPLETED";
            case PatchOpenCheckinRule.PRESS_BUTTON: return "PRESS_BUTTON";
            case PatchOpenCheckinRule.OUT_OF_TIME_OFF: return "OUT_OF_TIME_OFF";
            case PatchOpenCheckinRule.UNAVAILABLE: return "UNAVAILABLE";
            case PatchOpenCheckinRule.AUTO_SENT: return "AUTO_SENT";
            default: throw new AssertionError("unexpected result: " + r);
        }
    }

    public static void main(String[] args) {
        boolean[] bools = {false, true};
        Integer[] ids = {null, 10};
        Integer[] states = {null, 0, 1, 2};
        for (boolean screen : bools)
        for (boolean reserved : bools)
        for (Integer id : ids)
        for (Integer state : states)
        for (boolean inTime : bools)
        for (boolean outOfTime : bools)
        for (boolean autoSent : bools) {
            int r = PatchOpenCheckinRule.decide(
                    screen, reserved, id, state, inTime, outOfTime, autoSent);
            System.out.println(screen + " " + reserved + " " + id + " " + state + " "
                    + inTime + " " + outOfTime + " " + autoSent + " " + nameOf(r));
        }
    }
}
"""


def find_tool(name):
    home = os.environ.get("JAVA_HOME")
    if home:
        path = os.path.join(home, "bin", name + (".exe" if os.name == "nt" else ""))
        if os.path.isfile(path):
            return path
    return shutil.which(name)


@unittest.skipUnless(find_tool("javac") and find_tool("java"), "JDK がない")
class PatchOpenCheckinRuleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as work:
            harness = os.path.join(work, "Harness.java")
            with open(harness, "w", encoding="utf-8") as f:
                f.write(HARNESS)
            subprocess.run(
                [find_tool("javac"), "-encoding", "UTF-8", "-d", work, RULE_JAVA, harness],
                check=True)
            out = subprocess.run(
                [find_tool("java"), "-cp", work, "vn.com.bravesoft.androidapp.patch.Harness"],
                check=True, capture_output=True, text=True).stdout
        parse = {"true": True, "false": False, "null": None}
        cls.rows = []
        for line in out.splitlines():
            *args, result = line.split()
            cls.rows.append(
                tuple(parse[a] if a in parse else int(a) for a in args) + (result,))

    def results(self, screen, **want):
        """条件に合う行の結果の集合。指定しない引数は全通り。"""
        keys = ("reserved", "rid", "state", "in_time", "out_of_time", "auto_sent")
        found = {
            row[-1] for row in self.rows
            if row[0] is screen
            and all(row[1 + keys.index(k)] == v for k, v in want.items())
        }
        self.assertTrue(found, want)
        return found

    def test_completed_value_opens_only_checked_in_reservation(self):
        shown = {row[1:4] for row in self.rows if not row[0] and row[-1] == "SHOW_COMPLETED"}
        self.assertEqual(shown, {(True, 10, 1)})
        self.assertEqual({row[-1] for row in self.rows if not row[0]},
                         {"SHOW_COMPLETED", "NOT_COMPLETED"})

    def test_screen_value_without_reservation(self):
        self.assertEqual(self.results(True, reserved=False), {"NOT_RESERVED"})
        self.assertEqual(self.results(True, rid=None), {"NOT_RESERVED"})

    def test_screen_value_with_reservation(self):
        have = {"reserved": True, "rid": 10, "auto_sent": False}
        self.assertEqual(self.results(True, state=1, **have), {"SHOW_COMPLETED"})
        self.assertEqual(self.results(True, state=0, in_time=True, **have), {"PRESS_BUTTON"})
        self.assertEqual(
            self.results(True, state=0, in_time=False, out_of_time=True, **have),
            {"PRESS_BUTTON"})
        self.assertEqual(
            self.results(True, state=0, in_time=False, out_of_time=False, **have),
            {"OUT_OF_TIME_OFF"})
        for state in (None, 2):
            self.assertEqual(
                self.results(True, reserved=True, rid=10, state=state),
                {"UNAVAILABLE"})

    def test_screen_value_right_after_auto_send(self):
        # 自動送信した直後は、時間や設定に関係なくチェックイン画面を開かない
        sent = {"reserved": True, "rid": 10, "auto_sent": True}
        self.assertEqual(self.results(True, state=0, **sent), {"AUTO_SENT"})
        # サーバーがチェックイン済みを返したら完了画面
        self.assertEqual(self.results(True, state=1, **sent), {"SHOW_COMPLETED"})

class PatchAutoCheckinRebindTests(unittest.TestCase):
    def test_check_and_fire_rebinds_polling_target(self):
        path = os.path.join(
            os.path.dirname(os.path.abspath(__file__)), "patch_assets",
            "vn", "com", "bravesoft", "androidapp", "patch", "PatchAutoCheckin.smali")
        with open(path, encoding="utf-8") as f:
            lines = f.read().splitlines()
        start = next(i for i, ln in enumerate(lines)
                     if ln.startswith(".method public static checkAndFire("))
        end = next(i for i in range(start, len(lines)) if lines[i] == ".end method")
        calls = [ln for ln in lines[start:end] if "->rebind(" in ln]
        # 保留ありと、送信後の結果確認待ちの 2 経路
        self.assertEqual(len(calls), 2)


if __name__ == "__main__":
    unittest.main()
