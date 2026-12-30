#!/usr/bin/env python3
"""設定画面（キー網羅性・クレジット・絵文字禁止・選択ダイアログ・単一dexビルド）の単体テスト。"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATCH_DIR = os.path.join(
    ROOT, "module", "src", "vn", "com", "bravesoft", "androidapp", "patch"
)

SETTINGS_FILES = (
    "PatchSettingsDialog.java",
    "PatchSettingsStyle.java",
    "PatchSettingsIcons.java",
    "PatchSettingsSwitch.java",
    "PatchInfo.java",
    "PatchDarkModeChoiceListener.java",
    "PatchStartTabChoiceListener.java",
    "PatchMessagePollChoiceListener.java",
    "PatchDensityPollChoiceListener.java",
)

# 内部管理・カスタムカラー専用ヘルパー経由で扱うキー
INTERNAL_PREF_KEYS = {
    "KEY_SHORTCUT_TOKEN",
    "KEY_THEME_CUSTOM_ENABLED",
    "KEY_THEME_CUSTOM_COLOR",
}

# 一般的な Unicode 絵文字ブロック (U+1F000..U+1FAFF, U+2600..U+27BF, U+2B50 等)
EMOJI_RE = re.compile(
    r"[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B50\u2B55\u231A\u231B\u23E9-\u23F3\u23F8-\u23FA\uFE0F]"
)


def read_patch(filename):
    path = os.path.join(PATCH_DIR, filename)
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


class PatchSettingsTests(unittest.TestCase):
    def test_all_user_pref_keys_are_wired_in_settings_ui(self):
        prefs_src = read_patch("PatchPrefs.java")
        defined_keys = set(re.findall(r"static final String (KEY_[A-Z0-9_]+)\s*=", prefs_src))
        self.assertGreaterEqual(len(defined_keys), 20)

        ui_blob = "\n".join(
            read_patch(name)
            for name in (
                "PatchSettingsDialog.java",
                "PatchDarkModeChoiceListener.java",
                "PatchStartTabChoiceListener.java",
                "PatchMessagePollChoiceListener.java",
                "PatchDensityPollChoiceListener.java",
            )
        )

        missing = [
            key
            for key in sorted(defined_keys - INTERNAL_PREF_KEYS)
            if f"PatchPrefs.{key}" not in ui_blob
        ]
        self.assertEqual(missing, [], f"設定画面に未接続の設定キー: {missing}")

        # テーマカラー行は customThemeEnabled / setCustomThemeColor 経由で接続されている
        dialog_src = read_patch("PatchSettingsDialog.java")
        self.assertIn("PatchPrefs.setCustomThemeColor", dialog_src)
        self.assertIn("PatchPrefs.setCustomThemeEnabled", dialog_src)

    def test_public_and_internal_signatures_preserved(self):
        dialog_src = read_patch("PatchSettingsDialog.java")
        self.assertIn("public static void show(Context ctx)", dialog_src)
        self.assertIn("static int dp(Context ctx, int value)", dialog_src)

    def test_patch_info_has_credits_and_github_repo(self):
        info_src = read_patch("PatchInfo.java")
        self.assertIn('APP_NAME = "domico-patch"', info_src)
        self.assertIn("CREDIT =", info_src)
        self.assertIn("COPYRIGHT =", info_src)
        self.assertIn("VERSION =", info_src)
        self.assertIn('REPO_URL = "https://github.com/Fuku856/domico-patch"', info_src)
        self.assertIn('REPO_LABEL = "Fuku856/domico-patch"', info_src)

    def test_no_emojis_in_settings_sources(self):
        found = []
        for name in SETTINGS_FILES:
            src = read_patch(name)
            for m in EMOJI_RE.finditer(src):
                found.append((name, repr(m.group(0))))
        self.assertEqual(found, [], f"絵文字が検出されました: {found}")

    def test_icon_license_is_noted(self):
        icons_src = read_patch("PatchSettingsIcons.java")
        self.assertIn("Simple Icons", icons_src)
        self.assertIn("CC0-1.0", icons_src)

    def test_choice_listeners_use_shared_dialog(self):
        for name in (
            "PatchDarkModeChoiceListener.java",
            "PatchStartTabChoiceListener.java",
            "PatchMessagePollChoiceListener.java",
            "PatchDensityPollChoiceListener.java",
        ):
            src = read_patch(name)
            self.assertNotIn("AlertDialog.Builder", src, name)
            self.assertIn("PatchSettingsStyle.showChoiceDialog(", src, name)

    def test_module_builds_single_dex(self):
        tmp = tempfile.mkdtemp(prefix="domico_settings_test_")
        try:
            out_dex = os.path.join(tmp, "patch.dex")
            work_dir = os.path.join(tmp, "module")
            script = os.path.join(ROOT, "scripts", "build_module.py")
            p = subprocess.run(
                [sys.executable, script, "--out", out_dex, "--work", work_dir],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            self.assertEqual(p.returncode, 0, msg=p.stdout + "\n" + p.stderr)
            self.assertTrue(os.path.isfile(out_dex))
            self.assertGreater(os.path.getsize(out_dex), 1024)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
