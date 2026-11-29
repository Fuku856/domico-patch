#!/usr/bin/env python3
"""patch_smali.patch_splash の単体テスト。

公式 SplashFragment.smali の構造を模した最小フィクスチャを使い、
  - 2 つの購読メソッドの postDelayed(runnable, J) 両方に注入できること
    (レジスタ番号が違っても、range 形式でも、元のレジスタ対を使うこと)
  - runnable フィールド以外を渡す postDelayed は対象外であること
  - --check (dry-run) がファイルを書き換えないこと
  - 2回目実行が冪等にスキップすること
  - アンカー欠落時・件数が 2 でないときに確実に FAIL (ok=False) になること
  - ラベル越し・wide 書き込みで runnable レジスタが上書きされる形は対象外になること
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
.field private runnable:Ljava/lang/Runnable;
.field private other:Ljava/lang/Runnable;

.method public final onPassCheckUpdateEvent(Lvn/com/bravesoft/androidapp/event/CheckUpdateEvent;)V
    .registers 5

    iget-object p1, p0, {CLS}->handler:Landroid/os/Handler;

    iget-object v0, p0, {CLS}->runnable:Ljava/lang/Runnable;

    const-wide/16 v1, 0x3e8

    invoke-virtual {{p1, v0, v1, v2}}, {CALL}

    return-void
.end method

.method public final onPassUpdateEvent(Lvn/com/bravesoft/androidapp/event/PassUpdateEvent;)V
    .registers 8

    iget-object v5, p0, {CLS}->handler:Landroid/os/Handler;

    iget-object v4, p0, {CLS}->runnable:Ljava/lang/Runnable;

    const-wide/16 v2, 0x3e8

    invoke-virtual {{v5, v4, v2, v3}}, {CALL}

    return-void
.end method

.method public final unrelated()V
    .registers 4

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

    def _assert_fails_with_one(self, src):
        """片方の購読メソッドだけが当たる形は、書き換えずに FAIL すること。"""
        with tempfile.TemporaryDirectory() as tmp:
            path = self._write_fixture(tmp, src)
            for check_only in (True, False):
                ok, changed, msg = patch_smali.patch_splash(tmp, check_only=check_only)
                self.assertFalse(ok, msg)
                self.assertFalse(changed)
                self.assertIn("expected 2", msg)
                self.assertIn("found 1", msg)
            self.assertEqual(self._read(path), src)

    def test_fails_when_only_one_subscriber_matches(self):
        # 片方の購読メソッドが runnable 以外を渡す版を想定。
        self._assert_fails_with_one(SAMPLE_SPLASH.replace(
            f"iget-object v4, p0, {CLS}->runnable:Ljava/lang/Runnable;",
            f"iget-object v4, p0, {CLS}->other:Ljava/lang/Runnable;",
        ))

    def test_runnable_register_overwritten_is_not_target(self):
        # runnable を読んだ後に同じレジスタを別値で上書きしていたら対象外。
        self._assert_fails_with_one(SAMPLE_SPLASH.replace(
            "    const-wide/16 v1, 0x3e8\n",
            "    const/4 v0, 0x0\n\n    const-wide/16 v1, 0x3e8\n",
        ))

    def test_runnable_register_overwritten_by_wide_pair_is_not_target(self):
        # const-wide v3 は v3 と v4 の両方に書く。runnable を入れた v4 が壊れるので対象外。
        self._assert_fails_with_one(SAMPLE_SPLASH.replace(
            "    const-wide/16 v2, 0x3e8\n",
            "    const-wide/16 v3, 0x0\n\n    const-wide/16 v2, 0x3e8\n",
        ))

    def test_label_between_load_and_call_is_not_target(self):
        # ラベルがあると別経路から合流しうるので、出どころを断定せず対象外にする。
        self._assert_fails_with_one(SAMPLE_SPLASH.replace(
            "    const-wide/16 v1, 0x3e8\n",
            "    :cond_0\n    const-wide/16 v1, 0x3e8\n",
        ))

    def test_long_compare_into_pair_low_is_not_an_overwrite(self):
        # cmp-long の結果は int (1 本) なので、v3 への書き込みは v4 を壊さない。
        src = SAMPLE_SPLASH.replace(
            "    const-wide/16 v2, 0x3e8\n",
            "    cmp-long v3, v0, v0\n\n    const-wide/16 v2, 0x3e8\n",
        )
        with tempfile.TemporaryDirectory() as tmp:
            self._write_fixture(tmp, src)
            ok, _changed, msg = patch_smali.patch_splash(tmp, check_only=True)
            self.assertTrue(ok, msg)
            self.assertIn("would gate 2", msg)

    def test_runnable_field_of_other_class_is_not_target(self):
        # 同名でも宣言クラスが SplashFragment 以外のフィールドは対象外。
        self._assert_fails_with_one(SAMPLE_SPLASH.replace(
            f"iget-object v4, p0, {CLS}->runnable:Ljava/lang/Runnable;",
            "iget-object v4, p0, Lvn/com/bravesoft/androidapp/ui/Other;->runnable:Ljava/lang/Runnable;",
        ))

    def test_wide_write_to_last_local_clobbers_p0(self):
        # .registers 8 で引数 2 本 (this + event) なら locals=6、p0 は v6 の別名。
        # const-wide v5 は v5 と v6 (= p0) に書くので、p0 に入れた runnable は壊れる。
        method = (
            f"    iget-object p1, p0, {CLS}->handler:Landroid/os/Handler;\n\n"
            f"    iget-object p0, p0, {CLS}->runnable:Ljava/lang/Runnable;\n\n"
            "    const-wide/16 v5, 0x0\n\n"
            "    const-wide/16 v2, 0x3e8\n\n"
            f"    invoke-virtual {{p1, p0, v2, v3}}, {CALL}\n"
        )
        original = (
            f"    iget-object v5, p0, {CLS}->handler:Landroid/os/Handler;\n\n"
            f"    iget-object v4, p0, {CLS}->runnable:Ljava/lang/Runnable;\n\n"
            "    const-wide/16 v2, 0x3e8\n\n"
            f"    invoke-virtual {{v5, v4, v2, v3}}, {CALL}\n"
        )
        self.assertIn(original, SAMPLE_SPLASH)
        self._assert_fails_with_one(SAMPLE_SPLASH.replace(original, method))
        # 同じ形でも上書きが無ければ対象になる (判定が別名だけで落ちていないこと)。
        ok_src = SAMPLE_SPLASH.replace(original, method.replace("    const-wide/16 v5, 0x0\n\n", ""))
        with tempfile.TemporaryDirectory() as tmp:
            self._write_fixture(tmp, ok_src)
            ok, _changed, msg = patch_smali.patch_splash(tmp, check_only=True)
            self.assertTrue(ok, msg)
            self.assertIn("would gate 2", msg)

    def test_runnable_in_p_register_is_target(self):
        # 別名を絶対番号で比べても、上書きの無い p レジスタの runnable は対象のまま。
        src = SAMPLE_SPLASH.replace(
            f"iget-object v4, p0, {CLS}->runnable:Ljava/lang/Runnable;",
            f"iget-object p1, p0, {CLS}->runnable:Ljava/lang/Runnable;",
        ).replace("invoke-virtual {v5, v4, v2, v3}", "invoke-virtual {v5, p1, v2, v3}")
        with tempfile.TemporaryDirectory() as tmp:
            self._write_fixture(tmp, src)
            ok, _changed, msg = patch_smali.patch_splash(tmp, check_only=True)
            self.assertTrue(ok, msg)
            self.assertIn("would gate 2", msg)

    def test_missing_register_count_is_not_target(self):
        # .registers / .locals が無いと p レジスタの位置が決まらないので対象外。
        self._assert_fails_with_one(SAMPLE_SPLASH.replace("    .registers 8\n", "", 1))

    def test_param_words(self):
        pw = patch_smali._param_words
        self.assertEqual(pw(".method public final f(Lcom/a/B;)V"), 2)
        self.assertEqual(pw(".method public static g(JI)V"), 3)
        self.assertEqual(pw(".method private static final h(Lx/Y;[J[[Ljava/lang/String;D)Z"), 5)
        self.assertEqual(pw(".method public constructor <init>()V"), 1)

    def _range_src(self, first):
        """2 つ目の購読メソッドを range 形式 {v<first> .. v<first+3>} にしたフィクスチャ。"""
        return SAMPLE_SPLASH.replace(
            "    .registers 8\n", f"    .registers {first + 6}\n",
        ).replace(
            f"iget-object v5, p0, {CLS}->handler:Landroid/os/Handler;",
            f"iget-object v{first}, p0, {CLS}->handler:Landroid/os/Handler;",
        ).replace(
            f"iget-object v4, p0, {CLS}->runnable:Ljava/lang/Runnable;",
            f"iget-object v{first + 1}, p0, {CLS}->runnable:Ljava/lang/Runnable;",
        ).replace(
            "const-wide/16 v2, 0x3e8", f"const-wide/16 v{first + 2}, 0x3e8",
        ).replace(
            f"invoke-virtual {{v5, v4, v2, v3}}, {CALL}",
            f"invoke-virtual/range {{v{first} .. v{first + 3}}}, {CALL}",
        )

    def test_range_delay_register_at_limit_is_patched(self):
        # 遅延値の対の下側が v255 なら move-result-wide v255 で組めるので注入する。
        with tempfile.TemporaryDirectory() as tmp:
            path = self._write_fixture(tmp, self._range_src(253))
            ok, changed, msg = patch_smali.patch_splash(tmp, check_only=False)
            self.assertTrue(ok, msg)
            self.assertTrue(changed)
            self.assertIn(
                f"    invoke-static/range {{v255 .. v256}}, {HOOK}\n    move-result-wide v255\n",
                self._read(path),
            )

    def test_range_delay_register_beyond_limit_fails(self):
        # 下側が v256 以上だと move-result-wide で指せないので、書き換えずに FAIL する。
        src = self._range_src(254)
        with tempfile.TemporaryDirectory() as tmp:
            path = self._write_fixture(tmp, src)
            for check_only in (True, False):
                ok, changed, msg = patch_smali.patch_splash(tmp, check_only=check_only)
                self.assertFalse(ok, msg)
                self.assertFalse(changed)
                self.assertIn("v255", msg)
            self.assertEqual(self._read(path), src)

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
