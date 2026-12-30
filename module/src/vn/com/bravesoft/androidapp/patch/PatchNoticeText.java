package vn.com.bravesoft.androidapp.patch;

import android.content.ActivityNotFoundException;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Context;
import android.content.res.Resources;
import android.graphics.Typeface;
import android.text.Layout;
import android.text.Spannable;
import android.text.SpannableString;
import android.text.Spanned;
import android.text.method.ArrowKeyMovementMethod;
import android.text.style.ClickableSpan;
import android.text.style.URLSpan;
import android.util.Patterns;
import android.view.MotionEvent;
import android.view.View;
import android.view.ViewConfiguration;
import android.widget.TextView;
import android.widget.Toast;
import androidx.fragment.app.Fragment;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * お知らせ詳細画面（通常テキスト表示）の UX 改善。
 *
 * <ul>
 *   <li>日付・見出し・本文のテキスト選択コピーを有効化する</li>
 *   <li>既存の URL リンク（{@code TouchableSpan}）を保持したまま、メール・電話番号リンクを追加する</li>
 *   <li>ツールバー右側に「コピー」ボタンを出し、見出し＋本文を一括コピーできるようにする</li>
 * </ul>
 */
public final class PatchNoticeText {

    private static final int COLOR_ACTION_BLUE = 0xFF1976D2;
    private static final String PHONE_SEP = "[- \\t\\u00A0\\u2010-\\u2015\\u2212\\uFF0D]";
    private static final Pattern PHONE_PATTERN = Pattern.compile(
            "(?<![0-9A-Za-z+\\-])"
                    + "(?:\\+\\d{1,3}" + PHONE_SEP + "?\\d{1,4}" + PHONE_SEP + "?\\d{1,4}" + PHONE_SEP + "?\\d{3,4}"
                    + "|0[1-9]\\d{0,3}" + PHONE_SEP + "?\\d{1,4}" + PHONE_SEP + "?\\d{3,4})"
                    + "(?![0-9A-Za-z\\-])");

    private PatchNoticeText() {}

    /**
     * {@code NoticeDetailFragment.displayContentNormal} から呼ばれる入口。
     * {@code CustomTextViewLink.setAutoLinkOnClickListener} の直後に実行する。
     */
    public static void enhance(Fragment fragment) {
        if (!PatchPrefs.noticeCopyEnabled || fragment == null) {
            return;
        }
        try {
            if (!fragment.isAdded()) {
                return;
            }
            final Context ctx = fragment.getContext();
            View root = fragment.getView();
            if (ctx == null || root == null) {
                return;
            }
            Resources res = ctx.getResources();
            String pkg = ctx.getPackageName();

            TextView tvCreated = findTextView(root, res, pkg, "tvCreated");
            // 公式レイアウトの誤字 ID "tvTitile" にそのまま合わせる。
            TextView tvTitle = findTextView(root, res, pkg, "tvTitile");
            TextView tvContent = findTextView(root, res, pkg, "tvContent");
            TextView tvRight = findTextView(root, res, pkg, "tvRight");

            if (tvCreated != null) {
                tvCreated.setTextIsSelectable(true);
            }
            if (tvTitle != null) {
                tvTitle.setTextIsSelectable(true);
            }
            if (tvContent != null) {
                enhanceContent(tvContent);
            }
            if (tvRight != null) {
                installCopyButton(ctx, tvRight, tvTitle, tvContent);
            }
        } catch (Throwable ignored) {
            // お知らせ詳細の表示自体を壊さない。
        }
    }

    static TextView findTextView(View root, Resources res, String pkg, String name) {
        int id = res.getIdentifier(name, "id", pkg);
        if (id == 0) {
            return null;
        }
        View v = root.findViewById(id);
        return v instanceof TextView ? (TextView) v : null;
    }

    static void enhanceContent(TextView tvContent) {
        CharSequence raw = tvContent.getText();
        if (raw != null && raw.length() > 0) {
            Spannable sp;
            if (raw instanceof Spannable) {
                sp = (Spannable) raw;
            } else {
                sp = new SpannableString(raw);
            }
            addNonOverlappingLinks(sp, Patterns.EMAIL_ADDRESS, true);
            addNonOverlappingLinks(sp, PHONE_PATTERN, false);
            tvContent.setText(sp, TextView.BufferType.SPANNABLE);
        }
        // 公式 AppTheme の colorAccent（黄色 #FFBD00）が既定のリンク色になり白背景で読めないため明示する。
        tvContent.setLinkTextColor(COLOR_ACTION_BLUE);
        // setTextIsSelectable(true) が ArrowKeyMovementMethod で上書きするため、
        // その後で選択コピーとリンクタップを両立する MovementMethod を差し込む。
        tvContent.setTextIsSelectable(true);
        tvContent.setMovementMethod(new SelectableLinkMovementMethod());
    }

    static void addNonOverlappingLinks(Spannable sp, Pattern pattern, boolean isEmail) {
        Matcher m = pattern.matcher(sp);
        while (m.find()) {
            int start = m.start();
            int end = m.end();
            if (start >= end || hasOverlappingClickableSpan(sp, start, end)) {
                continue;
            }
            String matched = m.group();
            String url;
            if (isEmail) {
                url = "mailto:" + matched;
            } else {
                String normalized = normalizePhone(matched);
                if (normalized == null) {
                    continue;
                }
                url = "tel:" + normalized;
            }
            sp.setSpan(new URLSpan(url), start, end, Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
        }
    }

    static boolean hasOverlappingClickableSpan(Spannable sp, int start, int end) {
        ClickableSpan[] spans = sp.getSpans(start, end, ClickableSpan.class);
        if (spans == null || spans.length == 0) {
            return false;
        }
        for (ClickableSpan span : spans) {
            int s = sp.getSpanStart(span);
            int e = sp.getSpanEnd(span);
            if (s < end && e > start) {
                return true;
            }
        }
        return false;
    }

    static String normalizePhone(String raw) {
        if (raw == null) {
            return null;
        }
        StringBuilder sb = new StringBuilder();
        int digits = 0;
        boolean international = false;
        for (int i = 0; i < raw.length(); i++) {
            char c = raw.charAt(i);
            if (c == '+' && sb.length() == 0) {
                sb.append(c);
                international = true;
            } else if (c >= '0' && c <= '9') {
                sb.append(c);
                digits++;
            }
        }
        if (international) {
            if (digits < 9 || digits > 15) {
                return null;
            }
        } else {
            if (digits < 10 || digits > 11) {
                return null;
            }
        }
        return sb.toString();
    }

    static void installCopyButton(
            final Context ctx,
            TextView tvRight,
            final TextView tvTitle,
            final TextView tvContent) {
        tvRight.setText("コピー");
        tvRight.setTextColor(COLOR_ACTION_BLUE);
        tvRight.setTypeface(tvRight.getTypeface(), Typeface.BOLD);
        tvRight.setVisibility(View.VISIBLE);
        tvRight.setClickable(true);
        tvRight.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                copyNotice(ctx, tvTitle, tvContent);
            }
        });
    }

    static void copyNotice(Context ctx, TextView tvTitle, TextView tvContent) {
        String title = tvTitle != null && tvTitle.getText() != null
                ? tvTitle.getText().toString().trim() : "";
        String body = tvContent != null && tvContent.getText() != null
                ? tvContent.getText().toString().trim() : "";
        String combined;
        if (!title.isEmpty() && !body.isEmpty()) {
            combined = title + "\n\n" + body;
        } else if (!title.isEmpty()) {
            combined = title;
        } else if (!body.isEmpty()) {
            combined = body;
        } else {
            return;
        }
        try {
            ClipboardManager cm = (ClipboardManager) ctx.getSystemService(Context.CLIPBOARD_SERVICE);
            if (cm != null) {
                cm.setPrimaryClip(ClipData.newPlainText("notice", combined));
                Toast.makeText(ctx, "お知らせをコピーしました", Toast.LENGTH_SHORT).show();
            }
        } catch (Throwable ignored) {
        }
    }

    static ClickableSpan findClickableSpan(TextView widget, Spannable buffer, MotionEvent event) {
        Layout layout = widget.getLayout();
        if (layout == null) {
            return null;
        }
        int x = (int) event.getX() - widget.getTotalPaddingLeft() + widget.getScrollX();
        int y = (int) event.getY() - widget.getTotalPaddingTop() + widget.getScrollY();
        if (y < 0 || y > layout.getHeight() || x < 0) {
            return null;
        }
        int line = layout.getLineForVertical(y);
        if (x < layout.getLineLeft(line) || x > layout.getLineRight(line)) {
            return null;
        }
        int lineStart = layout.getLineStart(line);
        int lineEnd = layout.getLineEnd(line);
        int off = layout.getOffsetForHorizontal(line, x);
        int charOff = (off > lineStart && x < layout.getPrimaryHorizontal(off)) ? off - 1 : off;
        if (charOff < lineStart || charOff >= lineEnd || charOff >= buffer.length()) {
            return null;
        }
        ClickableSpan[] spans = buffer.getSpans(charOff, charOff + 1, ClickableSpan.class);
        if (spans == null) {
            return null;
        }
        for (ClickableSpan span : spans) {
            int s = buffer.getSpanStart(span);
            int e = buffer.getSpanEnd(span);
            if (s <= charOff && charOff < e) {
                return span;
            }
        }
        return null;
    }

    /**
     * テキスト選択コピー（{@link ArrowKeyMovementMethod}）とリンクタップ（{@link ClickableSpan}）
     * を両立する MovementMethod。短タップかつ未選択時だけリンクを発火する。
     */
    static final class SelectableLinkMovementMethod extends ArrowKeyMovementMethod {
        private float downX;
        private float downY;
        private int touchSlop;
        private boolean dragged;
        private ClickableSpan pressedSpan;

        @Override
        public boolean onTouchEvent(TextView widget, Spannable buffer, MotionEvent event) {
            int action = event.getActionMasked();
            if (action == MotionEvent.ACTION_DOWN) {
                downX = event.getX();
                downY = event.getY();
                touchSlop = ViewConfiguration.get(widget.getContext()).getScaledTouchSlop();
                dragged = false;
                pressedSpan = findClickableSpan(widget, buffer, event);
            } else if (action == MotionEvent.ACTION_MOVE) {
                if (pressedSpan != null && !dragged) {
                    float dx = event.getX() - downX;
                    float dy = event.getY() - downY;
                    if (dx * dx + dy * dy >= (float) touchSlop * touchSlop) {
                        dragged = true;
                        pressedSpan = null;
                    }
                }
            } else if (action == MotionEvent.ACTION_UP) {
                ClickableSpan candidate = pressedSpan;
                boolean wasDragged = dragged;
                pressedSpan = null;
                dragged = false;
                boolean hadSelection = widget.hasSelection();
                boolean handled = super.onTouchEvent(widget, buffer, event);
                long pressDuration = event.getEventTime() - event.getDownTime();
                long longPressTimeout = ViewConfiguration.getLongPressTimeout();
                if (candidate != null
                        && !wasDragged
                        && !hadSelection
                        && pressDuration < longPressTimeout
                        && findClickableSpan(widget, buffer, event) == candidate) {
                    try {
                        candidate.onClick(widget);
                    } catch (ActivityNotFoundException e) {
                        Toast.makeText(
                                widget.getContext(),
                                "対応するアプリが見つかりません",
                                Toast.LENGTH_SHORT).show();
                    } catch (Throwable ignored) {
                    }
                    return true;
                }
                return handled;
            } else if (action == MotionEvent.ACTION_CANCEL) {
                pressedSpan = null;
                dragged = false;
            }
            return super.onTouchEvent(widget, buffer, event);
        }
    }
}
