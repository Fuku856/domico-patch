#!/usr/bin/env python3
"""patch_smali の density-home / density-failure の単体テスト。"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import patch_smali  # noqa: E402

SAMPLE_HOME = """\
.class public final Lvn/com/bravesoft/androidapp/ui/HomeFragment;

.method private final getDensityReservation(Ljava/lang/Integer;)V
    .registers 2
    return-void
.end method

.method private final setupHomeData(Lvn/com/bravesoft/androidapp/model/MenuForDayDTO;)V
    .registers 5

    invoke-virtual {p1}, Lvn/com/bravesoft/androidapp/model/MenuForDayDTO;->getReservationId()Ljava/lang/Integer;

    move-result-object v0

    invoke-direct {p0, v0}, Lvn/com/bravesoft/androidapp/ui/HomeFragment;->getDensityReservation(Ljava/lang/Integer;)V

    return-void
.end method

.method private static final setupObserveModelView$lambda$7(Lvn/com/bravesoft/androidapp/ui/HomeFragment;Lvn/com/bravesoft/androidapp/model/DensityDTO;)Lkotlin/Unit;
    .registers 3

    invoke-direct {p0, p1}, Lvn/com/bravesoft/androidapp/ui/HomeFragment;->displayDensity(Lvn/com/bravesoft/androidapp/model/DensityDTO;)V

    sget-object p0, Lkotlin/Unit;->INSTANCE:Lkotlin/Unit;

    return-object p0
.end method

.method public onStart()V
    .registers 2

    invoke-super {p0}, Lvn/com/bravesoft/androidapp/base/BaseMVVMFragment;->onStart()V

    return-void
.end method

.method public onStop()V
    .registers 2

    invoke-super {p0}, Lvn/com/bravesoft/androidapp/base/BaseMVVMFragment;->onStop()V

    return-void
.end method

.method public onDestroyView()V
    .registers 2

    invoke-super {p0}, Lvn/com/bravesoft/androidapp/base/BaseMVVMFragment;->onDestroyView()V

    return-void
.end method
"""

SAMPLE_CONSUMER = """\
.class public final Lvn/com/bravesoft/androidapp/modelview/HomeModelView$getDensityReservation$1;

.method public onFailure(Ljava/lang/Throwable;)V
    .registers 3

    const-string v0, "throwable"

    invoke-static {p1, v0}, Lkotlin/jvm/internal/Intrinsics;->checkNotNullParameter(Ljava/lang/Object;Ljava/lang/String;)V

    return-void
.end method
"""


class PatchDensityTests(unittest.TestCase):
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

    def test_home_injects_all_five_sites_and_is_idempotent(self):
        first, second, out = self._run(
            patch_smali.patch_density_home, patch_smali.REL_HOME, SAMPLE_HOME
        )
        self.assertEqual(first[:2], (True, True), msg=first[2])
        self.assertEqual(second[:2], (True, False))
        self.assertIn(patch_smali.M_DENSITY_HOME, out)
        self.assertEqual(out.count("PatchDensity;->onMenuUpdated("), 1)
        self.assertEqual(out.count("PatchDensity;->onDensityDisplayed("), 1)
        self.assertEqual(out.count("PatchDensity;->onHomeStart("), 1)
        self.assertEqual(out.count("PatchDensity;->onHomeStop("), 1)
        self.assertEqual(out.count("PatchDensity;->onHomeDestroyView("), 1)
        # 挿入位置の順序確認
        self.assertLess(
            out.index("->getDensityReservation(Ljava/lang/Integer;)V\n"),
            out.index("PatchDensity;->onMenuUpdated("),
        )
        self.assertLess(
            out.index("->displayDensity("),
            out.index("PatchDensity;->onDensityDisplayed("),
        )
        self.assertLess(
            out.index("->onStart()V\n"),
            out.index("PatchDensity;->onHomeStart("),
        )
        self.assertLess(
            out.index("->onStop()V\n"),
            out.index("PatchDensity;->onHomeStop("),
        )
        # onDestroyView は invoke-super の直前
        self.assertLess(
            out.index("PatchDensity;->onHomeDestroyView("),
            out.index("->onDestroyView()V\n"),
        )

    def test_home_check_only_and_missing(self):
        first, _second, out = self._run(
            patch_smali.patch_density_home,
            patch_smali.REL_HOME,
            SAMPLE_HOME,
            check_only=True,
        )
        self.assertEqual(first[:2], (True, False))
        self.assertEqual(out, SAMPLE_HOME)

        with tempfile.TemporaryDirectory() as root:
            self.assertFalse(patch_smali.patch_density_home(root, False)[0])

    def test_home_error_cases(self):
        no_get_density = SAMPLE_HOME.replace(
            ".method private final getDensityReservation(Ljava/lang/Integer;)V",
            ".method private final otherDensity(Ljava/lang/Integer;)V",
        )
        no_setup = SAMPLE_HOME.replace("setupHomeData(", "otherSetup(")
        dup_get_density = SAMPLE_HOME.replace(
            "    invoke-direct {p0, v0}, Lvn/com/bravesoft/androidapp/ui/HomeFragment;->getDensityReservation(Ljava/lang/Integer;)V\n",
            "    invoke-direct {p0, v0}, Lvn/com/bravesoft/androidapp/ui/HomeFragment;->getDensityReservation(Ljava/lang/Integer;)V\n"
            "    invoke-direct {p0, v0}, Lvn/com/bravesoft/androidapp/ui/HomeFragment;->getDensityReservation(Ljava/lang/Integer;)V\n",
        )
        clobber_p1_setup = SAMPLE_HOME.replace(
            "    invoke-virtual {p1}, Lvn/com/bravesoft/androidapp/model/MenuForDayDTO;",
            "    const/4 p1, 0x0\n\n    invoke-virtual {p1}, Lvn/com/bravesoft/androidapp/model/MenuForDayDTO;",
        )
        # setupHomeData: .registers 5, non-static 1 arg => locals=3 (v0..v2), p0=v3, p1=v4; wide write to v2 spills into p0
        wide_spill_p0_setup = SAMPLE_HOME.replace(
            "    invoke-virtual {p1}, Lvn/com/bravesoft/androidapp/model/MenuForDayDTO;",
            "    const-wide/16 v2, 0x0\n\n    invoke-virtual {p1}, Lvn/com/bravesoft/androidapp/model/MenuForDayDTO;",
        )
        no_display = SAMPLE_HOME.replace(
            "    invoke-direct {p0, p1}, Lvn/com/bravesoft/androidapp/ui/HomeFragment;->displayDensity(Lvn/com/bravesoft/androidapp/model/DensityDTO;)V\n",
            "",
        )
        dup_display = SAMPLE_HOME.replace(
            "    invoke-direct {p0, p1}, Lvn/com/bravesoft/androidapp/ui/HomeFragment;->displayDensity(Lvn/com/bravesoft/androidapp/model/DensityDTO;)V\n",
            "    invoke-direct {p0, p1}, Lvn/com/bravesoft/androidapp/ui/HomeFragment;->displayDensity(Lvn/com/bravesoft/androidapp/model/DensityDTO;)V\n"
            "    invoke-direct {p0, p1}, Lvn/com/bravesoft/androidapp/ui/HomeFragment;->displayDensity(Lvn/com/bravesoft/androidapp/model/DensityDTO;)V\n",
        )
        no_onstart = SAMPLE_HOME.replace(".method public onStart()V", ".method public otherStart()V")
        no_onstop = SAMPLE_HOME.replace(".method public onStop()V", ".method public otherStop()V")
        no_ondestroy = SAMPLE_HOME.replace(
            ".method public onDestroyView()V", ".method public otherDestroy()V"
        )
        clobber_p0_onstop = SAMPLE_HOME.replace(
            "    invoke-super {p0}, Lvn/com/bravesoft/androidapp/base/BaseMVVMFragment;->onStop()V",
            "    const/4 p0, 0x0\n\n    invoke-super {p0}, Lvn/com/bravesoft/androidapp/base/BaseMVVMFragment;->onStop()V",
        )
        for src in (
            no_get_density,
            no_setup,
            dup_get_density,
            clobber_p1_setup,
            wide_spill_p0_setup,
            no_display,
            dup_display,
            no_onstart,
            no_onstop,
            no_ondestroy,
            clobber_p0_onstop,
        ):
            first, _second, out = self._run(
                patch_smali.patch_density_home, patch_smali.REL_HOME, src
            )
            self.assertFalse(first[0], msg=first[2])
            self.assertEqual(out, src)

    def test_home_display_high_registers_and_non_contiguous(self):
        high = SAMPLE_HOME.replace(
            "setupObserveModelView$lambda$7(Lvn/com/bravesoft/androidapp/ui/HomeFragment;Lvn/com/bravesoft/androidapp/model/DensityDTO;)Lkotlin/Unit;\n    .registers 3",
            "setupObserveModelView$lambda$7(Lvn/com/bravesoft/androidapp/ui/HomeFragment;Lvn/com/bravesoft/androidapp/model/DensityDTO;)Lkotlin/Unit;\n    .registers 20",
        ).replace(
            "invoke-direct {p0, p1}, Lvn/com/bravesoft/androidapp/ui/HomeFragment;->displayDensity(",
            "invoke-direct/range {p0 .. p1}, Lvn/com/bravesoft/androidapp/ui/HomeFragment;->displayDensity(",
        )
        first, _second, out = self._run(
            patch_smali.patch_density_home, patch_smali.REL_HOME, high
        )
        self.assertEqual(first[:2], (True, True), msg=first[2])
        self.assertIn("invoke-static/range {p0 .. p1},", out)

        non_contig = SAMPLE_HOME.replace(
            "setupObserveModelView$lambda$7(Lvn/com/bravesoft/androidapp/ui/HomeFragment;Lvn/com/bravesoft/androidapp/model/DensityDTO;)Lkotlin/Unit;\n    .registers 3",
            "setupObserveModelView$lambda$7(Lvn/com/bravesoft/androidapp/ui/HomeFragment;Lvn/com/bravesoft/androidapp/model/DensityDTO;)Lkotlin/Unit;\n    .registers 20",
        ).replace(
            "invoke-direct {p0, p1}, Lvn/com/bravesoft/androidapp/ui/HomeFragment;->displayDensity(",
            "invoke-direct {v16, p1}, Lvn/com/bravesoft/androidapp/ui/HomeFragment;->displayDensity(",
        )
        first_nc, _second_nc, out_nc = self._run(
            patch_smali.patch_density_home, patch_smali.REL_HOME, non_contig
        )
        self.assertFalse(first_nc[0])
        self.assertIn("non-contiguous", first_nc[2])
        self.assertEqual(out_nc, non_contig)

        # 非 range の invoke-direct で v16+ 連続レジスタを使う場合は invoke-static/range へ自動昇格する
        promote = SAMPLE_HOME.replace(
            "setupObserveModelView$lambda$7(Lvn/com/bravesoft/androidapp/ui/HomeFragment;Lvn/com/bravesoft/androidapp/model/DensityDTO;)Lkotlin/Unit;\n    .registers 3",
            "setupObserveModelView$lambda$7(Lvn/com/bravesoft/androidapp/ui/HomeFragment;Lvn/com/bravesoft/androidapp/model/DensityDTO;)Lkotlin/Unit;\n    .registers 20",
        ).replace(
            "invoke-direct {p0, p1}, Lvn/com/bravesoft/androidapp/ui/HomeFragment;->displayDensity(",
            "invoke-direct {v16, v17}, Lvn/com/bravesoft/androidapp/ui/HomeFragment;->displayDensity(",
        )
        first_p, _second_p, out_p = self._run(
            patch_smali.patch_density_home, patch_smali.REL_HOME, promote
        )
        self.assertEqual(first_p[:2], (True, True), msg=first_p[2])
        self.assertIn("invoke-static/range {v16 .. v17},", out_p)

    def test_failure_injects_and_is_idempotent(self):
        first, second, out = self._run(
            patch_smali.patch_density_failure,
            patch_smali.REL_DENSITY_CONSUMER,
            SAMPLE_CONSUMER,
        )
        self.assertEqual(first[:2], (True, True), msg=first[2])
        self.assertEqual(second[:2], (True, False))
        self.assertIn(patch_smali.M_DENSITY_FAILURE, out)
        self.assertLess(
            out.index("PatchDensity;->onDensityFailure(Ljava/lang/Throwable;)V"),
            out.index("return-void"),
        )

    def test_failure_check_only_and_error_cases(self):
        first, _second, out = self._run(
            patch_smali.patch_density_failure,
            patch_smali.REL_DENSITY_CONSUMER,
            SAMPLE_CONSUMER,
            check_only=True,
        )
        self.assertEqual(first[:2], (True, False))
        self.assertEqual(out, SAMPLE_CONSUMER)

        with tempfile.TemporaryDirectory() as root:
            self.assertFalse(patch_smali.patch_density_failure(root, False)[0])

        no_method = SAMPLE_CONSUMER.replace("onFailure(", "otherFailure(")
        dup_ret = SAMPLE_CONSUMER.replace(
            "    return-void\n", "    return-void\n    return-void\n"
        )
        clobber_p1 = SAMPLE_CONSUMER.replace(
            "    return-void", "    const/4 p1, 0x0\n\n    return-void"
        )
        # onFailure: .registers 4, non-static 1 arg => locals=2 (v0, v1), p0=v2, p1=v3; wide write to p0 spills into p1
        wide_spill_p1 = SAMPLE_CONSUMER.replace(
            ".registers 3", ".registers 4"
        ).replace(
            "    return-void", "    const-wide/16 p0, 0x0\n\n    return-void"
        )
        for src in (no_method, dup_ret, clobber_p1, wide_spill_p1):
            first, _second, out = self._run(
                patch_smali.patch_density_failure,
                patch_smali.REL_DENSITY_CONSUMER,
                src,
            )
            self.assertFalse(first[0], msg=first[2])
            self.assertEqual(out, src)


if __name__ == "__main__":
    unittest.main()
