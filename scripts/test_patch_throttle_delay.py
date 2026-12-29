#!/usr/bin/env python3
"""patch_smali の force-update-throttle / delay-overnight / delay-meal の単体テスト。"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import patch_smali  # noqa: E402

SAMPLE_MAIN = """\
.class public final Lvn/com/bravesoft/androidapp/MainActivity;

.method private static final observeViewModel$lambda$4(Lvn/com/bravesoft/androidapp/MainActivity;Lvn/com/bravesoft/androidapp/model/ForceUpdateDTO;)V
    .registers 6

    invoke-virtual {p1}, Lvn/com/bravesoft/androidapp/model/ForceUpdateDTO;->isForceUpdate()Ljava/lang/Boolean;

    :cond_8b
    iget-boolean p1, p0, Lvn/com/bravesoft/androidapp/MainActivity;->isSendEventUpdate:Z

    return-void

    :cond_b0
    iget-boolean p1, p0, Lvn/com/bravesoft/androidapp/MainActivity;->isSendEventUpdate:Z

    return-void
.end method

.method public final onForceUpdateEvent(Lvn/com/bravesoft/androidapp/event/ForceUpdateEvent;)V
    .registers 3

    const-string v0, "event"

    invoke-static {p1, v0}, Lkotlin/jvm/internal/Intrinsics;->checkNotNullParameter(Ljava/lang/Object;Ljava/lang/String;)V

    iget-object p1, p0, Lvn/com/bravesoft/androidapp/MainActivity;->viewModel:Lvn/com/bravesoft/androidapp/modelview/AppModelView;

    invoke-virtual {p1}, Lvn/com/bravesoft/androidapp/modelview/AppModelView;->forceUpdate()V

    return-void
.end method
"""

SAMPLE_OVERNIGHT = """\
.class public final Lvn/com/bravesoft/androidapp/ui/OvernightReportFragment$iniRecyclerView$1$2;

.method public onInfiniteScroll()V
    .registers 6

    const-wide/16 v3, 0x3e8

    invoke-virtual {v0, v2, v3, v4}, Landroid/os/Handler;->postDelayed(Ljava/lang/Runnable;J)Z

    return-void
.end method
"""

SAMPLE_MEAL = """\
.class public final Lvn/com/bravesoft/androidapp/ui/MealAppFragment$callBackPageChange$1;

.method private static final onPageSelected$lambda$9(Lvn/com/bravesoft/androidapp/ui/MealAppFragment;I)V
    .registers 4

    const-wide/16 p0, 0x258

    invoke-virtual {v0, v1, p0, p1}, Landroid/os/Handler;->postDelayed(Ljava/lang/Runnable;J)Z

    return-void
.end method
"""


class PatchThrottleDelayTests(unittest.TestCase):
    def _run(self, fn, rel, content, check_only=False):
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

    def test_throttle_injects_both_pass_paths_and_event_and_is_idempotent(self):
        first, second, out = self._run(
            patch_smali.patch_forceupdate_throttle, patch_smali.REL_MAINACTIVITY, SAMPLE_MAIN
        )
        self.assertEqual(first[:2], (True, True))
        self.assertEqual(second[:2], (True, False))
        self.assertEqual(out.count("PatchForceUpdate;->markChecked()V"), 2)
        self.assertEqual(out.count("PatchForceUpdate;->shouldThrottleEvent()Z"), 1)
        self.assertLess(
            out.index("PatchForceUpdate;->markChecked()V"),
            out.index("isSendEventUpdate:Z"),
        )
        self.assertLess(
            out.index("checkNotNullParameter"),
            out.index("PatchForceUpdate;->shouldThrottleEvent()Z"),
        )

    def test_throttle_reuses_dynamic_scratch_register(self):
        src = SAMPLE_MAIN.replace('const-string v0, "event"', 'const-string v1, "event"').replace(
            "invoke-static {p1, v0}", "invoke-static {p1, v1}"
        )
        first, second, out = self._run(
            patch_smali.patch_forceupdate_throttle, patch_smali.REL_MAINACTIVITY, src
        )
        self.assertEqual(first[:2], (True, True))
        self.assertEqual(second[:2], (True, False))
        self.assertIn("move-result v1", out)
        self.assertIn("if-eqz v1, :domico_fu_throttle_pass", out)

    def test_throttle_fails_when_scratch_register_out_of_range(self):
        src = (
            SAMPLE_MAIN.replace(".registers 3", ".registers 19")
            .replace('const-string v0, "event"', 'const-string v16, "event"')
            .replace("invoke-static {p1, v0}", "invoke-static {p1, v16}")
        )
        first, _second, out = self._run(
            patch_smali.patch_forceupdate_throttle, patch_smali.REL_MAINACTIVITY, src
        )
        self.assertFalse(first[0])
        self.assertIn("4-bit range", first[2])
        self.assertEqual(out, src)

    def test_throttle_check_only_does_not_write(self):
        first, _second, out = self._run(
            patch_smali.patch_forceupdate_throttle,
            patch_smali.REL_MAINACTIVITY,
            SAMPLE_MAIN,
            check_only=True,
        )
        self.assertEqual(first[:2], (True, False))
        self.assertEqual(out, SAMPLE_MAIN)

    def test_throttle_fails_on_partial_marker(self):
        partial = SAMPLE_MAIN.replace(
            "    return-void\n", f"    {patch_smali.M_FORCEUPDATE_MARK}\n    return-void\n", 1
        )
        first, _second, out = self._run(
            patch_smali.patch_forceupdate_throttle, patch_smali.REL_MAINACTIVITY, partial
        )
        self.assertFalse(first[0])
        self.assertIn("inconsistent", first[2])
        self.assertEqual(out, partial)

    def test_throttle_fails_when_pass_path_count_mismatch(self):
        one_only = SAMPLE_MAIN.replace(
            "    iget-boolean p1, p0, Lvn/com/bravesoft/androidapp/MainActivity;->isSendEventUpdate:Z\n",
            "",
            1,
        )
        three = SAMPLE_MAIN.replace(
            "    :cond_b0\n",
            "    iget-boolean p1, p0, Lvn/com/bravesoft/androidapp/MainActivity;->isSendEventUpdate:Z\n\n    :cond_b0\n",
        )
        for src in (one_only, three):
            first, _second, out = self._run(
                patch_smali.patch_forceupdate_throttle, patch_smali.REL_MAINACTIVITY, src
            )
            self.assertFalse(first[0])
            self.assertEqual(out, src)

    def test_throttle_fails_when_missing_targets(self):
        with tempfile.TemporaryDirectory() as root:
            self.assertFalse(patch_smali.patch_forceupdate_throttle(root, False)[0])
        cases = [
            SAMPLE_MAIN.replace("isForceUpdate()Ljava/lang/Boolean;", "other()Ljava/lang/Boolean;"),
            SAMPLE_MAIN.replace("onForceUpdateEvent(", "otherEvent("),
            SAMPLE_MAIN.replace("forceUpdate()V", "other()V"),
            SAMPLE_MAIN.replace("checkNotNullParameter", "otherCheck"),
            SAMPLE_MAIN.replace(".registers 3", ".locals 0"),
        ]
        for src in cases:
            first, _second, out = self._run(
                patch_smali.patch_forceupdate_throttle, patch_smali.REL_MAINACTIVITY, src
            )
            self.assertFalse(first[0])
            self.assertEqual(out, src)

    def test_delay_overnight_injects_and_is_idempotent(self):
        first, second, out = self._run(
            patch_smali.patch_delay_overnight, patch_smali.REL_OVERNIGHT_SCROLL, SAMPLE_OVERNIGHT
        )
        self.assertEqual(first[:2], (True, True))
        self.assertEqual(second[:2], (True, False))
        self.assertEqual(out.count("PatchDelay;->overnightScrollDelay(J)J"), 1)
        self.assertIn("invoke-static {v3, v4},", out)
        self.assertIn("move-result-wide v3", out)
        self.assertLess(
            out.index("PatchDelay;->overnightScrollDelay(J)J"), out.index("postDelayed")
        )

    def test_delay_meal_matches_renamed_lambda_and_p_regs(self):
        first, second, out = self._run(
            patch_smali.patch_delay_meal, patch_smali.REL_MEAL_PAGE, SAMPLE_MEAL
        )
        self.assertEqual(first[:2], (True, True))
        self.assertEqual(second[:2], (True, False))
        self.assertEqual(out.count("PatchDelay;->mealPageDelay(J)J"), 1)
        self.assertIn("invoke-static {p0, p1},", out)
        self.assertIn("move-result-wide p0", out)

    def test_delay_range_form_uses_invoke_static_range(self):
        src = SAMPLE_OVERNIGHT.replace(".registers 6", ".registers 22").replace(
            "invoke-virtual {v0, v2, v3, v4}",
            "invoke-virtual/range {v16 .. v19}",
        ).replace("const-wide/16 v3, 0x3e8", "const-wide/16 v18, 0x3e8")
        first, _second, out = self._run(
            patch_smali.patch_delay_overnight, patch_smali.REL_OVERNIGHT_SCROLL, src
        )
        self.assertEqual(first[:2], (True, True))
        self.assertIn("invoke-static/range {v18 .. v19},", out)
        self.assertIn("move-result-wide v18", out)

    def test_delay_fails_when_non_range_out_of_4bit_range(self):
        src = SAMPLE_OVERNIGHT.replace(".registers 6", ".registers 20").replace(
            "invoke-virtual {v0, v2, v3, v4}",
            "invoke-virtual {v0, v2, v16, v17}",
        )
        first, _second, out = self._run(
            patch_smali.patch_delay_overnight, patch_smali.REL_OVERNIGHT_SCROLL, src
        )
        self.assertFalse(first[0])
        self.assertIn("4-bit range", first[2])
        self.assertEqual(out, src)

    def test_delay_fails_when_beyond_move_result_wide_limit(self):
        src = SAMPLE_OVERNIGHT.replace(".registers 6", ".registers 260").replace(
            "invoke-virtual {v0, v2, v3, v4}",
            "invoke-virtual/range {v254 .. v257}",
        )
        first, _second, out = self._run(
            patch_smali.patch_delay_overnight, patch_smali.REL_OVERNIGHT_SCROLL, src
        )
        self.assertFalse(first[0])
        self.assertIn("v255", first[2])
        self.assertEqual(out, src)

    def test_delay_check_only_and_error_cases(self):
        first, _second, out = self._run(
            patch_smali.patch_delay_overnight,
            patch_smali.REL_OVERNIGHT_SCROLL,
            SAMPLE_OVERNIGHT,
            check_only=True,
        )
        self.assertEqual(first[:2], (True, False))
        self.assertEqual(out, SAMPLE_OVERNIGHT)

        with tempfile.TemporaryDirectory() as root:
            self.assertFalse(patch_smali.patch_delay_overnight(root, False)[0])
            self.assertFalse(patch_smali.patch_delay_meal(root, False)[0])

        no_method = SAMPLE_OVERNIGHT.replace("onInfiniteScroll()V", "other()V")
        no_call = SAMPLE_OVERNIGHT.replace("postDelayed", "post")
        dup_call = SAMPLE_OVERNIGHT.replace(
            "    return-void\n",
            "    invoke-virtual {v0, v2, v3, v4}, Landroid/os/Handler;->postDelayed(Ljava/lang/Runnable;J)Z\n\n    return-void\n",
        )
        for src in (no_method, no_call, dup_call):
            first, _second, out = self._run(
                patch_smali.patch_delay_overnight, patch_smali.REL_OVERNIGHT_SCROLL, src
            )
            self.assertFalse(first[0])
            self.assertEqual(out, src)


if __name__ == "__main__":
    unittest.main()
