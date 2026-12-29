#!/usr/bin/env python3
"""patch_smali の notice-text / pdf-share-notice / pdf-share-emergency の単体テスト。"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import patch_smali  # noqa: E402

SAMPLE_NOTICE_DETAIL = """\
.class public final Lvn/com/bravesoft/androidapp/ui/NoticeDetailFragment;

.method private final displayContentNormal(Lvn/com/bravesoft/androidapp/model/NoticeDTO;)V
    .registers 6

    iget-object v1, v0, Lvn/com/bravesoft/androidapp/databinding/NoticeDetailLayoutBinding;->tvContent:Lvn/com/bravesoft/androidapp/views/textviewlink/CustomTextViewLink;

    new-instance v2, Lvn/com/bravesoft/androidapp/ui/NoticeDetailFragment$displayContentNormal$1$1;

    invoke-direct {v2, p0}, Lvn/com/bravesoft/androidapp/ui/NoticeDetailFragment$displayContentNormal$1$1;-><init>(Lvn/com/bravesoft/androidapp/ui/NoticeDetailFragment;)V

    check-cast v2, Lvn/com/bravesoft/androidapp/views/textviewlink/CustomTextViewLink$AutoLinkOnClickListener;

    invoke-virtual {v1, v2}, Lvn/com/bravesoft/androidapp/views/textviewlink/CustomTextViewLink;->setAutoLinkOnClickListener(Lvn/com/bravesoft/androidapp/views/textviewlink/CustomTextViewLink$AutoLinkOnClickListener;)V

    return-void
.end method
"""

SAMPLE_PDF_DOWNLOAD = """\
.class public final Lvn/com/bravesoft/androidapp/ui/PDFViewFragment$init$2;

.method public onDownloadComplete()V
    .registers 3

    iget-object v0, p0, Lvn/com/bravesoft/androidapp/ui/PDFViewFragment$init$2;->this$0:Lvn/com/bravesoft/androidapp/ui/PDFViewFragment;

    invoke-virtual {v0}, Lvn/com/bravesoft/androidapp/ui/PDFViewFragment;->hideLoading()V

    return-void
.end method
"""

SAMPLE_EMERGENCY_PDF = """\
.class public final Lvn/com/bravesoft/androidapp/ui/EmergencyPDFFragment;

.method private final displayPDFWithPath()V
    .registers 3

    invoke-virtual {v0}, Lcom/github/barteksc/pdfviewer/PDFView$Configurator;->load()V

    :cond_2b
    return-void
.end method
"""


class PatchContentUxTests(unittest.TestCase):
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

    def test_notice_text_injects_and_is_idempotent(self):
        first, second, out = self._run(
            patch_smali.patch_notice_text, patch_smali.REL_NOTICE_DETAIL, SAMPLE_NOTICE_DETAIL
        )
        self.assertEqual(first[:2], (True, True))
        self.assertEqual(second[:2], (True, False))
        self.assertEqual(
            out.count(
                "PatchNoticeText;->enhance(Landroidx/fragment/app/Fragment;Ljava/lang/Object;)V"
            ),
            1,
        )
        self.assertLess(
            out.index("setAutoLinkOnClickListener"),
            out.index("PatchNoticeText;->enhance"),
        )
        self.assertIn("invoke-static/range {p0 .. p1},", out)

    def test_notice_text_check_only_does_not_write(self):
        first, _second, out = self._run(
            patch_smali.patch_notice_text,
            patch_smali.REL_NOTICE_DETAIL,
            SAMPLE_NOTICE_DETAIL,
            check_only=True,
        )
        self.assertEqual(first[:2], (True, False))
        self.assertEqual(out, SAMPLE_NOTICE_DETAIL)

    def test_notice_text_error_cases(self):
        with tempfile.TemporaryDirectory() as root:
            self.assertFalse(patch_smali.patch_notice_text(root, False)[0])

        no_method = SAMPLE_NOTICE_DETAIL.replace("displayContentNormal(", "other(")
        no_anchor = SAMPLE_NOTICE_DETAIL.replace("setAutoLinkOnClickListener", "otherListener")
        dup_anchor = SAMPLE_NOTICE_DETAIL.replace(
            "    return-void\n",
            "    invoke-virtual {v1, v2}, Lvn/com/bravesoft/androidapp/views/textviewlink/CustomTextViewLink;->setAutoLinkOnClickListener(Lvn/com/bravesoft/androidapp/views/textviewlink/CustomTextViewLink$AutoLinkOnClickListener;)V\n\n    return-void\n",
        )
        clobber_p0 = SAMPLE_NOTICE_DETAIL.replace(
            "    iget-object v1,",
            "    const/4 p0, 0x0\n\n    iget-object v1,",
        )
        clobber_p1 = SAMPLE_NOTICE_DETAIL.replace(
            "    iget-object v1,",
            "    move-object p1, v0\n\n    iget-object v1,",
        )
        for src in (no_method, no_anchor, dup_anchor, clobber_p0, clobber_p1):
            first, _second, out = self._run(
                patch_smali.patch_notice_text, patch_smali.REL_NOTICE_DETAIL, src
            )
            self.assertFalse(first[0])
            self.assertEqual(out, src)

    def test_pdf_share_notice_injects_and_is_idempotent(self):
        first, second, out = self._run(
            patch_smali.patch_pdf_share_notice,
            patch_smali.REL_PDF_DOWNLOAD,
            SAMPLE_PDF_DOWNLOAD,
        )
        self.assertEqual(first[:2], (True, True))
        self.assertEqual(second[:2], (True, False))
        self.assertEqual(
            out.count("PatchPdfShare;->install(Landroidx/fragment/app/Fragment;)V"), 1
        )
        self.assertLess(out.index("hideLoading()V"), out.index("PatchPdfShare;->install"))
        self.assertIn("invoke-static {v0},", out)

    def test_pdf_share_notice_check_only_and_error_cases(self):
        first, _second, out = self._run(
            patch_smali.patch_pdf_share_notice,
            patch_smali.REL_PDF_DOWNLOAD,
            SAMPLE_PDF_DOWNLOAD,
            check_only=True,
        )
        self.assertEqual(first[:2], (True, False))
        self.assertEqual(out, SAMPLE_PDF_DOWNLOAD)

        with tempfile.TemporaryDirectory() as root:
            self.assertFalse(patch_smali.patch_pdf_share_notice(root, False)[0])

        no_method = SAMPLE_PDF_DOWNLOAD.replace("onDownloadComplete()V", "other()V")
        no_anchor = SAMPLE_PDF_DOWNLOAD.replace("hideLoading()V", "other()V")
        dup_anchor = SAMPLE_PDF_DOWNLOAD.replace(
            "    return-void\n",
            "    invoke-virtual {v0}, Lvn/com/bravesoft/androidapp/ui/PDFViewFragment;->hideLoading()V\n\n    return-void\n",
        )
        out_of_range = SAMPLE_PDF_DOWNLOAD.replace(".registers 3", ".registers 19").replace(
            "v0", "v16"
        )
        for src in (no_method, no_anchor, dup_anchor, out_of_range):
            first, _second, out = self._run(
                patch_smali.patch_pdf_share_notice, patch_smali.REL_PDF_DOWNLOAD, src
            )
            self.assertFalse(first[0])
            self.assertEqual(out, src)

    def test_pdf_share_emergency_injects_and_is_idempotent(self):
        first, second, out = self._run(
            patch_smali.patch_pdf_share_emergency,
            patch_smali.REL_EMERGENCY_PDF,
            SAMPLE_EMERGENCY_PDF,
        )
        self.assertEqual(first[:2], (True, True))
        self.assertEqual(second[:2], (True, False))
        self.assertEqual(
            out.count("PatchPdfShare;->install(Landroidx/fragment/app/Fragment;)V"), 1
        )
        self.assertLess(out.index("PatchPdfShare;->install"), out.index("return-void"))
        self.assertIn("invoke-static/range {p0 .. p0},", out)

    def test_pdf_share_emergency_check_only_and_error_cases(self):
        first, _second, out = self._run(
            patch_smali.patch_pdf_share_emergency,
            patch_smali.REL_EMERGENCY_PDF,
            SAMPLE_EMERGENCY_PDF,
            check_only=True,
        )
        self.assertEqual(first[:2], (True, False))
        self.assertEqual(out, SAMPLE_EMERGENCY_PDF)

        with tempfile.TemporaryDirectory() as root:
            self.assertFalse(patch_smali.patch_pdf_share_emergency(root, False)[0])

        no_method = SAMPLE_EMERGENCY_PDF.replace("displayPDFWithPath()V", "other()V")
        no_load = SAMPLE_EMERGENCY_PDF.replace(
            "PDFView$Configurator;->load()V", "PDFView$Configurator;->other()V"
        )
        dup_ret = SAMPLE_EMERGENCY_PDF.replace(
            "    :cond_2b\n", "    return-void\n\n    :cond_2b\n"
        )
        for src in (no_method, no_load, dup_ret):
            first, _second, out = self._run(
                patch_smali.patch_pdf_share_emergency, patch_smali.REL_EMERGENCY_PDF, src
            )
            self.assertFalse(first[0])
            self.assertEqual(out, src)


if __name__ == "__main__":
    unittest.main()
