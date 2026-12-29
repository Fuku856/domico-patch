#!/usr/bin/env python3
"""patch_smali の message-draft / message-poll の単体テスト。"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import patch_smali  # noqa: E402

SAMPLE_MESSAGE = """\
.class public final Lvn/com/bravesoft/androidapp/ui/MessageDetailFragment;

.field private final fetchDataMessage:Ljava/lang/Runnable;

.method public final getUserCtrl()Lvn/com/bravesoft/androidapp/helper/UserCtrl;
    .registers 2
    const/4 v0, 0x0
    return-object v0
.end method

.method private final fetchData()V
    .registers 5

    iget-object v0, p0, Lvn/com/bravesoft/androidapp/ui/MessageDetailFragment;->handler:Landroid/os/Handler;

    iget-object v1, p0, Lvn/com/bravesoft/androidapp/ui/MessageDetailFragment;->fetchDataMessage:Ljava/lang/Runnable;

    const-wide/32 v2, 0x2bf20

    invoke-virtual {v0, v1, v2, v3}, Landroid/os/Handler;->postDelayed(Ljava/lang/Runnable;J)Z

    return-void
.end method

.method protected init(Landroid/view/View;)V
    .registers 5

    iget-object p1, p0, Lvn/com/bravesoft/androidapp/ui/MessageDetailFragment;->handler:Landroid/os/Handler;

    iget-object v0, p0, Lvn/com/bravesoft/androidapp/ui/MessageDetailFragment;->fetchDataMessage:Ljava/lang/Runnable;

    const-wide/32 v1, 0x2bf20

    invoke-virtual {p1, v0, v1, v2}, Landroid/os/Handler;->postDelayed(Ljava/lang/Runnable;J)Z

    return-void
.end method

.method private final otherScroll()V
    .registers 5

    const-wide/16 v2, 0xc8

    invoke-virtual {v0, v1, v2, v3}, Landroid/os/Handler;->postDelayed(Ljava/lang/Runnable;J)Z

    return-void
.end method

.method private final initViews()V
    .registers 3

    invoke-virtual {v0, v1}, Landroid/widget/EditText;->addTextChangedListener(Landroid/text/TextWatcher;)V

    return-void
.end method
"""


class PatchMessageUxTests(unittest.TestCase):
    def _run(self, fn, content, check_only=False):
        with tempfile.TemporaryDirectory() as root:
            path = os.path.join(root, "smali_classes4", patch_smali.REL_MESSAGE_DETAIL)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                f.write(content)
            first = fn(root, check_only)
            second = fn(root, check_only)
            with open(path, encoding="utf-8") as f:
                out = f.read()
            return first, second, out

    def test_draft_injects_and_is_idempotent(self):
        first, second, out = self._run(patch_smali.patch_message_draft, SAMPLE_MESSAGE)
        self.assertEqual(first[:2], (True, True))
        self.assertEqual(second[:2], (True, False))
        self.assertEqual(
            out.count("PatchMessageUx;->installDraft(Landroidx/fragment/app/Fragment;)V"), 1
        )
        self.assertLess(
            out.index("addTextChangedListener"),
            out.index("PatchMessageUx;->installDraft"),
        )
        self.assertIn("invoke-static/range {p0 .. p0},", out)

    def test_draft_check_only_and_error_cases(self):
        first, _second, out = self._run(
            patch_smali.patch_message_draft, SAMPLE_MESSAGE, check_only=True
        )
        self.assertEqual(first[:2], (True, False))
        self.assertEqual(out, SAMPLE_MESSAGE)

        with tempfile.TemporaryDirectory() as root:
            self.assertFalse(patch_smali.patch_message_draft(root, False)[0])

        no_user_ctrl = SAMPLE_MESSAGE.replace("getUserCtrl()", "otherCtrl()")
        no_init_views = SAMPLE_MESSAGE.replace("initViews()V", "otherViews()V")
        no_anchor = SAMPLE_MESSAGE.replace("addTextChangedListener", "otherWatcher")
        dup_anchor = SAMPLE_MESSAGE.replace(
            "    invoke-virtual {v0, v1}, Landroid/widget/EditText;->addTextChangedListener(Landroid/text/TextWatcher;)V\n",
            "    invoke-virtual {v0, v1}, Landroid/widget/EditText;->addTextChangedListener(Landroid/text/TextWatcher;)V\n"
            "    invoke-virtual {v0, v1}, Landroid/widget/EditText;->addTextChangedListener(Landroid/text/TextWatcher;)V\n",
        )
        clobber_p0 = SAMPLE_MESSAGE.replace(
            "    invoke-virtual {v0, v1}, Landroid/widget/EditText;",
            "    const/4 p0, 0x0\n\n    invoke-virtual {v0, v1}, Landroid/widget/EditText;",
        )
        # initViews: .registers 3, non-static 0 args => locals=2 (v0, v1), p0=v2; wide write to v1 spills into p0
        wide_spill_p0 = SAMPLE_MESSAGE.replace(
            "    invoke-virtual {v0, v1}, Landroid/widget/EditText;",
            "    const-wide/16 v1, 0x0\n\n    invoke-virtual {v0, v1}, Landroid/widget/EditText;",
        )
        for src in (
            no_user_ctrl,
            no_init_views,
            no_anchor,
            dup_anchor,
            clobber_p0,
            wide_spill_p0,
        ):
            first, _second, out = self._run(patch_smali.patch_message_draft, src)
            self.assertFalse(first[0], msg=first[2])
            self.assertEqual(out, src)

    def test_poll_injects_two_targets_only_and_is_idempotent(self):
        first, second, out = self._run(patch_smali.patch_message_poll, SAMPLE_MESSAGE)
        self.assertEqual(first[:2], (True, True))
        self.assertEqual(second[:2], (True, False))
        self.assertEqual(out.count("PatchMessageUx;->pollDelayMs(J)J"), 2)
        self.assertIn(patch_smali.M_MESSAGE_POLL, out)
        # otherScroll の 200ms postDelayed は変更しない
        scroll_seg = out[out.index(".method private final otherScroll()") :]
        self.assertNotIn("pollDelayMs", scroll_seg[: scroll_seg.index(".end method")])

    def test_poll_check_only_and_error_cases(self):
        first, _second, out = self._run(
            patch_smali.patch_message_poll, SAMPLE_MESSAGE, check_only=True
        )
        self.assertEqual(first[:2], (True, False))
        self.assertEqual(out, SAMPLE_MESSAGE)

        with tempfile.TemporaryDirectory() as root:
            self.assertFalse(patch_smali.patch_message_poll(root, False)[0])

        one_only = SAMPLE_MESSAGE.replace(
            "    invoke-virtual {p1, v0, v1, v2}, Landroid/os/Handler;->postDelayed(Ljava/lang/Runnable;J)Z\n",
            "",
        )
        three = SAMPLE_MESSAGE.replace(
            "    const-wide/16 v2, 0xc8\n",
            "    iget-object v1, p0, Lvn/com/bravesoft/androidapp/ui/MessageDetailFragment;->fetchDataMessage:Ljava/lang/Runnable;\n\n    const-wide/16 v2, 0xc8\n",
        )
        for src in (one_only, three):
            first, _second, out = self._run(patch_smali.patch_message_poll, src)
            self.assertFalse(first[0], msg=first[2])
            self.assertEqual(out, src)

    def test_poll_uses_range_for_high_registers_and_rejects_over_v255(self):
        high = SAMPLE_MESSAGE.replace(
            ".method private final fetchData()V\n    .registers 5",
            ".method private final fetchData()V\n    .registers 22",
        ).replace(
            "iget-object v1, p0, Lvn/com/bravesoft/androidapp/ui/MessageDetailFragment;->fetchDataMessage:Ljava/lang/Runnable;\n\n    const-wide/32 v2, 0x2bf20\n\n    invoke-virtual {v0, v1, v2, v3}",
            "iget-object v17, p0, Lvn/com/bravesoft/androidapp/ui/MessageDetailFragment;->fetchDataMessage:Ljava/lang/Runnable;\n\n    const-wide/32 v18, 0x2bf20\n\n    invoke-virtual/range {v16 .. v19}",
        )
        first, _second, out = self._run(patch_smali.patch_message_poll, high)
        self.assertEqual(first[:2], (True, True), msg=first[2])
        self.assertIn("invoke-static/range {v18 .. v19},", out)
        self.assertIn("move-result-wide v18", out)

        too_high = SAMPLE_MESSAGE.replace(
            ".method private final fetchData()V\n    .registers 5",
            ".method private final fetchData()V\n    .registers 260",
        ).replace(
            "iget-object v1, p0, Lvn/com/bravesoft/androidapp/ui/MessageDetailFragment;->fetchDataMessage:Ljava/lang/Runnable;\n\n    const-wide/32 v2, 0x2bf20\n\n    invoke-virtual {v0, v1, v2, v3}",
            "iget-object v255, p0, Lvn/com/bravesoft/androidapp/ui/MessageDetailFragment;->fetchDataMessage:Ljava/lang/Runnable;\n\n    const-wide/32 v256, 0x2bf20\n\n    invoke-virtual/range {v254 .. v257}",
        )
        first_err, _second_err, out_err = self._run(patch_smali.patch_message_poll, too_high)
        self.assertFalse(first_err[0])
        self.assertIn("v255", first_err[2])
        self.assertEqual(out_err, too_high)

        # 非 range の invoke-virtual で v16+ レジスタを使う場合は invoke-static/range へ自動昇格する
        promote = SAMPLE_MESSAGE.replace(
            ".method private final fetchData()V\n    .registers 5",
            ".method private final fetchData()V\n    .registers 19",
        ).replace(
            "const-wide/32 v2, 0x2bf20\n\n    invoke-virtual {v0, v1, v2, v3}",
            "const-wide/32 v16, 0x2bf20\n\n    invoke-virtual {v0, v1, v16, v17}",
        )
        first_p, _second_p, out_p = self._run(patch_smali.patch_message_poll, promote)
        self.assertEqual(first_p[:2], (True, True), msg=first_p[2])
        self.assertIn("invoke-static/range {v16 .. v17},", out_p)
        self.assertIn("move-result-wide v16", out_p)

        # 非連続 wide ペアは拒否してファイルを変更しない
        non_contig = SAMPLE_MESSAGE.replace(
            "invoke-virtual {v0, v1, v2, v3}",
            "invoke-virtual {v0, v1, v2, v4}",
        )
        first_nc, _second_nc, out_nc = self._run(patch_smali.patch_message_poll, non_contig)
        self.assertFalse(first_nc[0])
        self.assertIn("non-contiguous", first_nc[2])
        self.assertEqual(out_nc, non_contig)


if __name__ == "__main__":
    unittest.main()
