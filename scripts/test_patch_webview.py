#!/usr/bin/env python3
"""patch_smali の webview-dark / webview-back パッチの単体テスト。"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import patch_smali  # noqa: E402

SAMPLE_NOTICE = """\
.class public final Lvn/com/bravesoft/androidapp/ui/NoticeDetailFragment;

.method private final displayWebViewContent(Lvn/com/bravesoft/androidapp/model/NoticeDTO;)V
    .registers 12

    iget-object p1, v0, Lvn/com/bravesoft/androidapp/databinding/NoticeDetailLayoutBinding;->contentWebView:Landroid/webkit/WebView;

    new-instance v1, Lvn/com/bravesoft/androidapp/ui/NoticeDetailFragment$displayWebViewContent$1$2;

    invoke-direct {v1, p0, v0}, Lvn/com/bravesoft/androidapp/ui/NoticeDetailFragment$displayWebViewContent$1$2;-><init>(Lvn/com/bravesoft/androidapp/ui/NoticeDetailFragment;Lvn/com/bravesoft/androidapp/databinding/NoticeDetailLayoutBinding;)V

    check-cast v1, Landroid/webkit/WebViewClient;

    invoke-virtual {p1, v1}, Landroid/webkit/WebView;->setWebViewClient(Landroid/webkit/WebViewClient;)V

    :cond_11e
    return-void
.end method
"""

SAMPLE_WEBVIEW = """\
.class public final Lvn/com/bravesoft/androidapp/ui/WebViewFragment;

.method private final setupWebView()V
    .registers 6

    iget-object v4, v0, Lvn/com/bravesoft/androidapp/databinding/WebviewLayoutBinding;->webView:Landroid/webkit/WebView;

    check-cast v1, Landroid/webkit/WebViewClient;

    invoke-virtual {v4, v1}, Landroid/webkit/WebView;->setWebViewClient(Landroid/webkit/WebViewClient;)V

    return-void
.end method
"""

SAMPLE_BACK = """\
.class public final Lvn/com/bravesoft/androidapp/MainActivity$setUpBackPress$1;

.method public handleOnBackPressed()V
    .registers 3

    iget-object v0, p0, Lvn/com/bravesoft/androidapp/MainActivity$setUpBackPress$1;->this$0:Lvn/com/bravesoft/androidapp/MainActivity;

    invoke-static {v0}, Lvn/com/bravesoft/androidapp/MainActivity;->access$deniedBackPress(Lvn/com/bravesoft/androidapp/MainActivity;)Z

    move-result v0

    if-eqz v0, :cond_9

    return-void

    :cond_9
    iget-object v0, p0, Lvn/com/bravesoft/androidapp/MainActivity$setUpBackPress$1;->this$0:Lvn/com/bravesoft/androidapp/MainActivity;

    invoke-virtual {v0}, Lvn/com/bravesoft/androidapp/MainActivity;->getSupportFragmentManager()Landroidx/fragment/app/FragmentManager;

    return-void
.end method
"""


class PatchWebViewTests(unittest.TestCase):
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

    def test_webview_dark_notice_injects_and_is_idempotent(self):
        first, second, out = self._run(
            patch_smali.patch_webview_dark_notice, patch_smali.REL_NOTICE_DETAIL, SAMPLE_NOTICE
        )
        self.assertEqual(first[:2], (True, True))
        self.assertEqual(second[:2], (True, False))
        self.assertEqual(out.count("PatchWebViewDark;->wrap"), 1)
        self.assertIn("invoke-static {p1, v1},", out)
        self.assertIn("move-result-object v1", out)
        self.assertLess(out.index("PatchWebViewDark;->wrap"), out.index("setWebViewClient"))

    def test_webview_dark_frag_injects_and_is_idempotent(self):
        first, second, out = self._run(
            patch_smali.patch_webview_dark_frag, patch_smali.REL_WEBVIEW_FRAG, SAMPLE_WEBVIEW
        )
        self.assertEqual(first[:2], (True, True))
        self.assertEqual(second[:2], (True, False))
        self.assertEqual(out.count("PatchWebViewDark;->wrap"), 1)
        self.assertIn("invoke-static {v4, v1},", out)
        self.assertIn("move-result-object v1", out)
        self.assertLess(out.index("PatchWebViewDark;->wrap"), out.index("setWebViewClient"))

    def test_webview_dark_check_only_does_not_write(self):
        for fn, rel, src in (
            (patch_smali.patch_webview_dark_notice, patch_smali.REL_NOTICE_DETAIL, SAMPLE_NOTICE),
            (patch_smali.patch_webview_dark_frag, patch_smali.REL_WEBVIEW_FRAG, SAMPLE_WEBVIEW),
        ):
            first, _second, out = self._run(fn, rel, src, check_only=True)
            self.assertEqual(first[:2], (True, False))
            self.assertEqual(out, src)

    def test_webview_dark_fails_when_file_missing(self):
        with tempfile.TemporaryDirectory() as root:
            self.assertFalse(patch_smali.patch_webview_dark_notice(root, False)[0])
            self.assertFalse(patch_smali.patch_webview_dark_frag(root, False)[0])

    def test_webview_dark_fails_when_method_missing(self):
        src = SAMPLE_NOTICE.replace("displayWebViewContent", "otherMethod")
        first, _second, out = self._run(
            patch_smali.patch_webview_dark_notice, patch_smali.REL_NOTICE_DETAIL, src
        )
        self.assertFalse(first[0])
        self.assertEqual(out, src)

    def test_webview_dark_fails_when_anchor_missing_or_duplicate(self):
        missing = SAMPLE_WEBVIEW.replace("setWebViewClient", "setOtherClient")
        dup = SAMPLE_WEBVIEW.replace(
            "    return-void\n",
            "    invoke-virtual {v4, v1}, Landroid/webkit/WebView;->setWebViewClient(Landroid/webkit/WebViewClient;)V\n\n    return-void\n",
        )
        for src in (missing, dup):
            first, _second, out = self._run(
                patch_smali.patch_webview_dark_frag, patch_smali.REL_WEBVIEW_FRAG, src
            )
            self.assertFalse(first[0])
            self.assertEqual(out, src)

    def test_webview_dark_fails_when_register_out_of_range(self):
        src = SAMPLE_WEBVIEW.replace(".registers 6", ".registers 18").replace(
            "invoke-virtual {v4, v1}", "invoke-virtual {v16, v1}"
        )
        first, _second, out = self._run(
            patch_smali.patch_webview_dark_frag, patch_smali.REL_WEBVIEW_FRAG, src
        )
        self.assertFalse(first[0])
        self.assertIn("4-bit range", first[2])
        self.assertEqual(out, src)

    def test_webview_dark_fails_when_p_register_out_of_range(self):
        # .registers 18 + 引数 2 語 (p0=v16, p1=v17) -> p1 は 4-bit 範囲外
        src = SAMPLE_NOTICE.replace(".registers 12", ".registers 18")
        first, _second, out = self._run(
            patch_smali.patch_webview_dark_notice, patch_smali.REL_NOTICE_DETAIL, src
        )
        self.assertFalse(first[0])
        self.assertIn("4-bit range", first[2])
        self.assertEqual(out, src)

    def test_webview_dark_fails_when_identical_regs_or_no_check_cast(self):
        same_reg = SAMPLE_WEBVIEW.replace(
            "invoke-virtual {v4, v1}", "invoke-virtual {v1, v1}"
        )
        no_cast = SAMPLE_WEBVIEW.replace(
            "    check-cast v1, Landroid/webkit/WebViewClient;\n\n", ""
        )
        for src in (same_reg, no_cast):
            first, _second, out = self._run(
                patch_smali.patch_webview_dark_frag, patch_smali.REL_WEBVIEW_FRAG, src
            )
            self.assertFalse(first[0])
            self.assertEqual(out, src)

    def test_webview_back_injects_after_cond_label_and_is_idempotent(self):
        first, second, out = self._run(
            patch_smali.patch_webview_back, patch_smali.REL_BACKPRESS, SAMPLE_BACK
        )
        self.assertEqual(first[:2], (True, True))
        self.assertEqual(second[:2], (True, False))
        self.assertEqual(out.count("PatchWebViewBack;->handleBack"), 1)
        self.assertLess(out.index(":cond_9"), out.index("PatchWebViewBack;->handleBack"))
        self.assertLess(
            out.index("PatchWebViewBack;->handleBack"),
            out.index("getSupportFragmentManager"),
        )

    def test_webview_back_check_only_does_not_write(self):
        first, _second, out = self._run(
            patch_smali.patch_webview_back, patch_smali.REL_BACKPRESS, SAMPLE_BACK, check_only=True
        )
        self.assertEqual(first[:2], (True, False))
        self.assertEqual(out, SAMPLE_BACK)

    def test_webview_back_fails_when_file_missing(self):
        with tempfile.TemporaryDirectory() as root:
            self.assertFalse(patch_smali.patch_webview_back(root, False)[0])

    def test_webview_back_fails_when_method_or_anchor_missing(self):
        no_method = SAMPLE_BACK.replace("handleOnBackPressed", "other")
        no_anchor = SAMPLE_BACK.replace("access$deniedBackPress", "otherMethod")
        for src in (no_method, no_anchor):
            first, _second, out = self._run(
                patch_smali.patch_webview_back, patch_smali.REL_BACKPRESS, src
            )
            self.assertFalse(first[0])
            self.assertEqual(out, src)

    def test_webview_back_fails_when_no_local_register(self):
        src = SAMPLE_BACK.replace(".registers 3", ".locals 0")
        first, _second, out = self._run(
            patch_smali.patch_webview_back, patch_smali.REL_BACKPRESS, src
        )
        self.assertFalse(first[0])
        self.assertEqual(out, src)

    def test_webview_back_reuses_res_reg_v1(self):
        src = SAMPLE_BACK.replace("move-result v0", "move-result v1").replace(
            "if-eqz v0, :cond_9", "if-eqz v1, :cond_9"
        )
        first, second, out = self._run(
            patch_smali.patch_webview_back, patch_smali.REL_BACKPRESS, src
        )
        self.assertEqual(first[:2], (True, True))
        self.assertEqual(second[:2], (True, False))
        self.assertIn("invoke-static {v1},", out)
        self.assertIn("move-result v1", out)
        self.assertIn("if-eqz v1, :domico_wv_back_skip", out)

    def test_webview_back_fails_when_res_reg_out_of_range(self):
        src = (
            SAMPLE_BACK.replace(".registers 3", ".registers 18")
            .replace("move-result v0", "move-result v16")
            .replace("if-eqz v0, :cond_9", "if-eqz v16, :cond_9")
        )
        first, _second, out = self._run(
            patch_smali.patch_webview_back, patch_smali.REL_BACKPRESS, src
        )
        self.assertFalse(first[0])
        self.assertIn("4-bit range", first[2])
        self.assertEqual(out, src)


if __name__ == "__main__":
    unittest.main()
