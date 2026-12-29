#!/usr/bin/env python3
"""patch_smali の start-tab の単体テスト。"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import patch_smali  # noqa: E402

SAMPLE_TABHOST = """\
.class public final Lvn/com/bravesoft/androidapp/ui/MainTabHostFragment;

.field private mSelectedTab:Ljava/lang/Integer;

.method private final getMNoticeId()Ljava/lang/Integer;
    .registers 2
    const/4 v0, 0x0
    return-object v0
.end method

.method private final getMSurveyId()Ljava/lang/Integer;
    .registers 2
    const/4 v0, 0x0
    return-object v0
.end method

.method protected init(Landroid/view/View;)V
    .registers 4

    iget-object v0, p0, Lvn/com/bravesoft/androidapp/ui/MainTabHostFragment;->mSelectedTab:Ljava/lang/Integer;

    return-void
.end method
"""


class PatchStartTabTests(unittest.TestCase):
    def _run(self, content, check_only=False):
        with tempfile.TemporaryDirectory() as root:
            path = os.path.join(root, "smali_classes4", patch_smali.REL_TABHOST)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                f.write(content)
            first = patch_smali.patch_start_tab(root, check_only)
            second = patch_smali.patch_start_tab(root, check_only)
            with open(path, encoding="utf-8") as f:
                out = f.read()
            return first, second, out

    def test_injects_and_is_idempotent(self):
        first, second, out = self._run(SAMPLE_TABHOST)
        self.assertEqual(first[:2], (True, True))
        self.assertEqual(second[:2], (True, False))
        self.assertEqual(
            out.count("PatchStartTab;->apply(Landroidx/fragment/app/Fragment;)V"), 1
        )
        self.assertLess(
            out.index("PatchStartTab;->apply"),
            out.index("mSelectedTab:Ljava/lang/Integer;\n\n    return-void"),
        )
        self.assertIn("invoke-static/range {p0 .. p0},", out)

    def test_check_only_does_not_write(self):
        first, _second, out = self._run(SAMPLE_TABHOST, check_only=True)
        self.assertEqual(first[:2], (True, False))
        self.assertEqual(out, SAMPLE_TABHOST)

    def test_fails_when_file_missing(self):
        with tempfile.TemporaryDirectory() as root:
            self.assertFalse(patch_smali.patch_start_tab(root, False)[0])

    def test_error_cases(self):
        no_field = SAMPLE_TABHOST.replace(
            ".field private mSelectedTab:Ljava/lang/Integer;\n", ""
        )
        no_notice = SAMPLE_TABHOST.replace("getMNoticeId()", "otherNotice()")
        no_survey = SAMPLE_TABHOST.replace("getMSurveyId()", "otherSurvey()")
        no_init = SAMPLE_TABHOST.replace("protected init(", "protected other(")
        no_anchor = SAMPLE_TABHOST.replace(
            "    iget-object v0, p0, Lvn/com/bravesoft/androidapp/ui/MainTabHostFragment;->mSelectedTab:Ljava/lang/Integer;\n",
            "",
        )
        dup_anchor = SAMPLE_TABHOST.replace(
            "    return-void\n",
            "    iget-object v0, p0, Lvn/com/bravesoft/androidapp/ui/MainTabHostFragment;->mSelectedTab:Ljava/lang/Integer;\n\n    return-void\n",
        )
        clobber_p0 = SAMPLE_TABHOST.replace(
            "    iget-object v0,",
            "    const/4 p0, 0x0\n\n    iget-object v0,",
        )
        # .registers 4 with non-static + 1 arg => locals=2 (v0, v1), p0=v2; wide write to v1 spills into v2 (p0)
        wide_spill_p0 = SAMPLE_TABHOST.replace(
            "    iget-object v0,",
            "    const-wide/16 v1, 0x0\n\n    iget-object v0,",
        )
        no_reg_decl = SAMPLE_TABHOST.replace("    .registers 4\n", "")
        for src in (
            no_field,
            no_notice,
            no_survey,
            no_init,
            no_anchor,
            dup_anchor,
            clobber_p0,
            wide_spill_p0,
            no_reg_decl,
        ):
            first, _second, out = self._run(src)
            self.assertFalse(first[0], msg=first[2])
            self.assertEqual(out, src)


if __name__ == "__main__":
    unittest.main()
