#!/usr/bin/env python3
"""verify_patch_refs.py の単体テスト。"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import verify_patch_refs  # noqa: E402

SAMPLE_SYNTHETIC_SMALI = """\
.class public final Lvn/com/bravesoft/androidapp/patch/PatchSettingsDialog$Screen;
.super Ljava/lang/Object;

.field private final ctx:Landroid/content/Context;
.field private static final synthetic $VALUES:[I
.field private synthetic foo-bar:Z

.method public constructor <init>()V
    .registers 1
    return-void
.end method

.method static bridge synthetic -$$Nest$fgetctx(Lvn/com/bravesoft/androidapp/patch/PatchSettingsDialog$Screen;)Landroid/content/Context;
    .registers 2
    const/4 v0, 0x0
    return-object v0
.end method

.method static bridge synthetic -$$Nest$fputposition(Lvn/com/bravesoft/androidapp/patch/PatchSettingsSwitch;F)V
    .registers 2
    return-void
.end method
"""


class VerifyPatchRefsTests(unittest.TestCase):
    def test_parse_definitions_handles_d8_synthetic_and_hyphen_members(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "Screen.smali")
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                f.write(SAMPLE_SYNTHETIC_SMALI)
            defs = verify_patch_refs.parse_definitions([path])
        cls = "vn/com/bravesoft/androidapp/patch/PatchSettingsDialog$Screen"
        self.assertIn(cls, defs)
        members = defs[cls]
        self.assertIn("ctx:Landroid/content/Context;", members)
        self.assertIn("$VALUES:[I", members)
        self.assertIn("foo-bar:Z", members)
        self.assertIn("<init>()V", members)
        self.assertIn(
            "-$$Nest$fgetctx(Lvn/com/bravesoft/androidapp/patch/PatchSettingsDialog$Screen;)Landroid/content/Context;",
            members,
        )
        self.assertIn(
            "-$$Nest$fputposition(Lvn/com/bravesoft/androidapp/patch/PatchSettingsSwitch;F)V",
            members,
        )

    def test_ignores_inherited_member_lookup_within_module_dex(self):
        mod_src = os.path.abspath("/virtual/module/PatchSettingsDialog$Screen.smali")
        module_set = {mod_src}
        cls_switch = "vn/com/bravesoft/androidapp/patch/PatchSettingsSwitch"
        module_defs = {cls_switch: {"<init>(Landroid/content/Context;)V"}}
        tree_defs = {}
        refs = {(cls_switch, "isChecked()Z"): {mod_src}}

        missing = verify_patch_refs.find_missing_refs(refs, tree_defs, module_defs, module_set)
        self.assertEqual(missing, [])

    def test_detects_missing_module_member_referenced_from_classes4_or_both(self):
        mod_src = os.path.abspath("/virtual/module/Caller.smali")
        c4_src = os.path.abspath("/virtual/classes4/MainActivity.smali")
        module_set = {mod_src}
        cls_mod = "vn/com/bravesoft/androidapp/patch/PatchPrefs"
        module_defs = {cls_mod: {"toastEnabled:Z"}}
        tree_defs = {}

        refs_c4 = {(cls_mod, "missingFlag:Z"): {c4_src}}
        missing_c4 = verify_patch_refs.find_missing_refs(refs_c4, tree_defs, module_defs, module_set)
        self.assertEqual(len(missing_c4), 1)
        self.assertEqual(missing_c4[0][3], "メンバが見つからない")

        refs_both = {(cls_mod, "missingFlag:Z"): {c4_src, mod_src}}
        missing_both = verify_patch_refs.find_missing_refs(
            refs_both, tree_defs, module_defs, module_set
        )
        self.assertEqual(len(missing_both), 1)
        self.assertEqual(missing_both[0][3], "メンバが見つからない")

    def test_detects_missing_classes4_member_referenced_from_module_dex(self):
        mod_src = os.path.abspath("/virtual/module/PatchInit.smali")
        module_set = {mod_src}
        cls_c4 = "vn/com/bravesoft/androidapp/patch/PatchTelemetry"
        module_defs = {}
        tree_defs = {cls_c4: {"apply(Landroid/content/Context;)V"}}
        refs = {(cls_c4, "missingMethod()V"): {mod_src}}

        missing = verify_patch_refs.find_missing_refs(refs, tree_defs, module_defs, module_set)
        self.assertEqual(len(missing), 1)
        self.assertEqual(missing[0][3], "メンバが見つからない")

    def test_detects_missing_class_even_within_module_dex(self):
        mod_src = os.path.abspath("/virtual/module/PatchInit.smali")
        module_set = {mod_src}
        cls_missing = "vn/com/bravesoft/androidapp/patch/DoesNotExist"
        refs = {(cls_missing, "run()V"): {mod_src}}

        missing = verify_patch_refs.find_missing_refs(refs, {}, {}, module_set)
        self.assertEqual(len(missing), 1)
        self.assertEqual(missing[0][3], "クラスが見つからない")


if __name__ == "__main__":
    unittest.main()
