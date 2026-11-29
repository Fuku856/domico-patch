#!/usr/bin/env python3
"""patch_smali.patch_splash の単体テスト。

公式 SplashFragment.smali の構造を模した最小フィクスチャを使い、
  - 2 つの購読メソッドの postDelayed(runnable, J) 両方に注入できること
    (レジスタ番号が違っても、range 形式でも、元のレジスタ対を使うこと)
  - runnable フィールド以外を渡す postDelayed は対象外であること
  - --check (dry-run) がファイルを書き換えないこと
  - 2回目実行が冪等にスキップすること
  - アンカー欠落時に確実に FAIL (ok=False) になること
を標準 unittest のみで検証する。
"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import patch_smali  # noqa: E402

CLS = "Lvn/com/bravesoft/androidapp/ui/SplashFragment;"
CALL = "Landroid/os/Handler;->postDelayed(Ljava/lang/Runnable;J)Z"
HOOK = "Lvn/com/bravesoft/androidapp/patch/PatchSplash;->delay(J)J"

SAMPLE_SPLASH = f"""\
.class public final {CLS}
.super Lvn/com/bravesoft/androidapp/base/BaseMVVMFragment;

.field private handler:Landroid/os/Handler;
.field private final runnable:Ljava/lang/Runnable;
.field private other:Ljava/lang/Runnable;

.method public final onPassCheckUpdateEvent(Lvn/com/bravesoft/androidapp/event/CheckUpdateEvent;)V
    .locals 3

    iget-object p1, p0, {CLS}->handler:Landroid/os/Handler;

    iget-object v0, p0, {CLS}->runnable:Ljava/lang/Runnable;

    const-wide/16 v1, 0x3e8

    invoke-virtual {{p1, v0, v1, v2}}, {CALL}

    return-void
.end method

.method public final onPassUpdateEvent(Lvn/com/bravesoft/androidapp/event/PassUpdateEvent;)V
    .locals 6

    iget-object v5, p0, {CLS}->handler:Landroid/os/Handler;

    iget-object v4, p0, {CLS}->runnable:Ljava/lang/Runnable;

    const-wide/16 v2, 0x3e8

    invoke-virtual {{v5, v4, v2, v3}}, {CALL}

    return-void
.end method

.method public final unrelated()V
    .locals 3

    iget-object v0, p0, {CLS}->handler:Landroid/os/Handler;

    iget-object v1, p0, {CLS}->other:Ljava/lang/Runnable;

    const-wide/16 v2, 0x64

    invoke-virtual {{v0, v1, v2, v3}}, {CALL}

    return-void
.end method
"""


class PatchSplashTests(unittest.TestCase):
    def _write_fixture(self, root, content=SAMPLE_SPLASH):
        path = os.path.join(root, "smali_classes4", patch_smali.REL_SPLASH)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(content)
        return path

    def _read(self, path):
        with open(path, encoding="utf-8") as f:
            return f.read()

    def test_check_only_does_not_modify_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self._write_fixture(tmp)
            ok, changed, msg = patch_smali.patch_splash(tmp, check_only=True)
            self.assertTrue(ok, msg)
            self.assertFalse(changed)
            self.assertIn("would gate 2", msg)
            self.assertNotIn("expected 2", msg)
            self.assertEqual(self._read(path), SAMPLE_SPLASH)

    def test_injects_both_subscribers_and_is_idempotent(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self._write_fixture(tmp)
            ok, changed, msg = patch_smali.patch_splash(tmp, check_only=False)
            self.assertTrue(ok, msg)
            self.assertTrue(changed)
            patched = self._read(path)
            self.assertIn(
                f"    {patch_smali.M_SPLASH}\n"
                f"    invoke-static {{v1, v2}}, {HOOK}\n"
                f"    move-result-wide v1\n"
                f"    invoke-virtual {{p1, v0, v1, v2}}, {CALL}\n",
                patched,
            )
            self.assertIn(
                f"    {patch_smali.M_SPLASH} (1)\n"
                f"    invoke-static {{v2, v3}}, {HOOK}\n"
                f"    move-result-wide v2\n"
                f"    invoke-virtual {{v5, v4, v2, v3}}, {CALL}\n",
                patched,
            )
            # runnable フィールド以外の postDelayed には触れない
            self.assertEqual(patched.count(HOOK), 2)
            self.assertIn(
                f"    const-wide/16 v2, 0x64\n\n    invoke-virtual {{v0, v1, v2, v3}}, {CALL}\n",
                patched,
            )

            ok2, changed2, msg2 = patch_smali.patch_splash(tmp, check_only=False)
            self.assertTrue(ok2, msg2)
            self.assertFalse(changed2)
            self.assertEqual(self._read(path), patched)

    def test_range_form_uses_range_hook(self):
        src = SAMPLE_SPLASH.replace(
            f"invoke-virtual {{v5, v4, v2, v3}}, {CALL}",
            f"invoke-virtual/range {{v1 .. v4}}, {CALL}",
        ).replace(
            f"iget-object v4, p0, {CLS}->runnable:Ljava/lang/Runnable;",
            f"iget-object v2, p0, {CLS}->runnable:Ljava/lang/Runnable;",
        ).replace("const-wide/16 v2, 0x3e8", "const-wide/16 v3, 0x3e8")
        with tempfile.TemporaryDirectory() as tmp:
            path = self._write_fixture(tmp, src)
            ok, changed, msg = patch_smali.patch_splash(tmp, check_only=False)
            self.assertTrue(ok, msg)
            self.assertTrue(changed)
            patched = self._read(path)
            self.assertIn(
                f"    invoke-static/range {{v3 .. v4}}, {HOOK}\n    move-result-wide v3\n",
                patched,
            )

    def test_reports_unexpected_count(self):
        # 片方の購読メソッドが runnable 以外を渡す版を想定。注入はするが件数を報告する。
        src = SAMPLE_SPLASH.replace(
            f"iget-object v4, p0, {CLS}->runnable:Ljava/lang/Runnable;",
            f"iget-object v4, p0, {CLS}->other:Ljava/lang/Runnable;",
        )
        with tempfile.TemporaryDirectory() as tmp:
            self._write_fixture(tmp, src)
            ok, changed, msg = patch_smali.patch_splash(tmp, check_only=False)
            self.assertTrue(ok, msg)
            self.assertTrue(changed)
            self.assertIn("expected 2, found 1", msg)

    def test_runnable_register_overwritten_is_not_target(self):
        # runnable を読んだ後に同じレジスタを別値で上書きしていたら対象外。
        src = SAMPLE_SPLASH.replace(
            "    const-wide/16 v1, 0x3e8\n",
            "    const/4 v0, 0x0\n\n    const-wide/16 v1, 0x3e8\n",
        )
        with tempfile.TemporaryDirectory() as tmp:
            self._write_fixture(tmp, src)
            ok, _changed, msg = patch_smali.patch_splash(tmp, check_only=True)
            self.assertTrue(ok, msg)
            self.assertIn("would gate 1", msg)

    def test_fails_when_splash_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            ok, changed, _msg = patch_smali.patch_splash(tmp, check_only=False)
            self.assertFalse(ok)
            self.assertFalse(changed)

    def test_fails_when_postdelayed_missing(self):
        broken = SAMPLE_SPLASH.replace(CALL, "Landroid/os/Handler;->post(Ljava/lang/Runnable;)Z")
        with tempfile.TemporaryDirectory() as tmp:
            path = self._write_fixture(tmp, broken)
            ok, changed, msg = patch_smali.patch_splash(tmp, check_only=False)
            self.assertFalse(ok)
            self.assertFalse(changed)
            self.assertIn("postDelayed", msg)
            self.assertEqual(self._read(path), broken)


if __name__ == "__main__":
    unittest.main()
