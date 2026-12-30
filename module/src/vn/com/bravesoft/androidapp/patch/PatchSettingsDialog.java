package vn.com.bravesoft.androidapp.patch;

import android.app.Dialog;
import android.content.Context;
import android.content.Intent;
import android.content.res.Configuration;
import android.graphics.Color;
import android.graphics.drawable.ColorDrawable;
import android.graphics.drawable.GradientDrawable;
import android.net.Uri;
import android.os.Build;
import android.text.SpannableStringBuilder;
import android.text.Spanned;
import android.text.style.ForegroundColorSpan;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.view.Window;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.view.WindowManager;
import android.view.accessibility.AccessibilityEvent;
import android.view.accessibility.AccessibilityNodeInfo;
import android.widget.FrameLayout;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.Switch;
import android.widget.TextView;
import android.widget.Toast;

/**
 * パッチ設定画面。XML も新規 Activity も使わず、コードだけで組み立てた全画面 Dialog。
 *
 * <p>戻る矢印と大見出しの下に、カテゴリ名と角丸カードを並べる。行はスイッチか、
 * 右端に現在値を出す選択行。最下部に枠なしでパッチ版と GitHub へのリンク。
 */
public final class PatchSettingsDialog {

    private static final int MATCH_PARENT = ViewGroup.LayoutParams.MATCH_PARENT;
    private static final int WRAP_CONTENT = ViewGroup.LayoutParams.WRAP_CONTENT;

    private static final String TITLE = "パッチ設定";

    private PatchSettingsDialog() {
    }

    /** 他クラス ({@link PatchDensity}) からも使う dp -> px 変換。 */
    static int dp(Context ctx, int value) {
        return (int) (ctx.getResources().getDisplayMetrics().density * value);
    }

    public static void show(Context ctx) {
        if (ctx != null) {
            new Screen(ctx).show();
        }
    }

    /** 開いている設定画面1枚。 */
    private static final class Screen {

        private final Context ctx;
        private final Dialog dialog;
        private final FrameLayout root;

        private PatchSettingsStyle s;
        /** View の生成に使う、明暗を合わせたテーマの Context。 */
        private Context ui;
        private ScrollView scroll;
        private LinearLayout list;
        /** 追加先のカード。{@link #section} が切り替える。 */
        private LinearLayout card;

        Screen(Context ctx) {
            this.ctx = ctx;
            dialog = new Dialog(ctx, PatchSettingsStyle.dialogTheme(PatchSettingsStyle.isDark()));
            root = new FrameLayout(dialog.getContext()) {
                @Override
                protected void onConfigurationChanged(Configuration newConfig) {
                    super.onConfigurationChanged(newConfig);
                    // 「端末設定に従う」のまま端末側の明暗が切り替わったとき
                    if (s != null && s.dark != PatchSettingsStyle.isDark()) {
                        rebuild();
                    }
                }
            };
            PatchSettingsStyle.excludeFromForceDark(root);
            root.setOnApplyWindowInsetsListener(new View.OnApplyWindowInsetsListener() {
                @Override
                public WindowInsets onApplyWindowInsets(View v, WindowInsets insets) {
                    applyInsets(insets);
                    return insets;
                }
            });
        }

        void show() {
            build();
            dialog.setContentView(root);
            Window window = dialog.getWindow();
            if (window != null) {
                window.setLayout(MATCH_PARENT, MATCH_PARENT);
                window.addFlags(WindowManager.LayoutParams.FLAG_DRAWS_SYSTEM_BAR_BACKGROUNDS);
                window.setStatusBarColor(Color.TRANSPARENT);
                window.setNavigationBarColor(Color.TRANSPARENT);
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
                    window.setDecorFitsSystemWindows(false);
                }
            }
            styleWindow();
            dialog.show();
        }

        /** 配色が変わったあとに、スクロール位置を保って作り直す。 */
        private void rebuild() {
            final int y = scroll.getScrollY();
            root.removeAllViews();
            build();
            styleWindow();
            root.requestApplyInsets();
            final ScrollView target = scroll;
            target.addOnLayoutChangeListener(new View.OnLayoutChangeListener() {
                @Override
                public void onLayoutChange(View v, int l, int t, int r, int b,
                        int ol, int ot, int or, int ob) {
                    target.removeOnLayoutChangeListener(this);
                    target.scrollTo(0, y);
                }
            });
        }

        private void styleWindow() {
            Window window = dialog.getWindow();
            if (window == null) {
                return;
            }
            window.setBackgroundDrawable(new ColorDrawable(s.background));
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
                WindowInsetsController bars = window.getInsetsController();
                if (bars != null) {
                    int mask = WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS
                            | WindowInsetsController.APPEARANCE_LIGHT_NAVIGATION_BARS;
                    bars.setSystemBarsAppearance(s.dark ? 0 : mask, mask);
                }
                return;
            }
            int flags = View.SYSTEM_UI_FLAG_LAYOUT_STABLE
                    | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN
                    | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION;
            if (!s.dark) {
                flags |= View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR
                        | View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR;
            }
            window.getDecorView().setSystemUiVisibility(flags);
        }

        @SuppressWarnings("deprecation")
        private void applyInsets(WindowInsets insets) {
            int left = insets.getSystemWindowInsetLeft();
            int top = insets.getSystemWindowInsetTop();
            int right = insets.getSystemWindowInsetRight();
            int bottom = insets.getSystemWindowInsetBottom();
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
                android.graphics.Insets bars = insets.getInsets(
                        WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout());
                left = bars.left;
                top = bars.top;
                right = bars.right;
                bottom = bars.bottom;
            }
            root.setPadding(left, top, right, 0);
            list.setPadding(s.dp(16), 0, s.dp(16), s.dp(24) + bottom);
        }

        // ---- 画面の組み立て ------------------------------------------------------

        private void build() {
            s = new PatchSettingsStyle(ctx);
            ui = new android.view.ContextThemeWrapper(ctx, PatchSettingsStyle.dialogTheme(s.dark));
            root.setBackgroundColor(s.background);

            LinearLayout column = new LinearLayout(ui);
            column.setOrientation(LinearLayout.VERTICAL);
            root.addView(column, new FrameLayout.LayoutParams(MATCH_PARENT, MATCH_PARENT));

            final TextView barTitle = s.label(ui, TITLE, 20, s.text);
            column.addView(topBar(barTitle));
            final View barLine = new View(ui);
            barLine.setBackgroundColor(s.divider);
            barLine.setAlpha(0f);
            column.addView(barLine, new LinearLayout.LayoutParams(MATCH_PARENT, hairline()));

            scroll = new ScrollView(ui);
            scroll.setVerticalScrollBarEnabled(false);
            list = new LinearLayout(ui);
            list.setOrientation(LinearLayout.VERTICAL);
            list.setPadding(s.dp(16), 0, s.dp(16), s.dp(24));
            scroll.addView(list, new FrameLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT));
            column.addView(scroll, new LinearLayout.LayoutParams(MATCH_PARENT, 0, 1f));

            // 大見出しがスクロールで隠れたら、上のバーに小さい見出しを出す
            final float fadeStart = s.dp(16);
            final float fadeLength = s.dp(28);
            scroll.setOnScrollChangeListener(new View.OnScrollChangeListener() {
                @Override
                public void onScrollChange(View v, int x, int y, int oldX, int oldY) {
                    barTitle.setAlpha(Math.max(0f, Math.min(1f, (y - fadeStart) / fadeLength)));
                    barLine.setAlpha(y > 0 ? 1f : 0f);
                }
            });

            TextView title = s.label(ui, TITLE, 32, s.text);
            title.setTypeface(PatchSettingsStyle.MEDIUM);
            title.setPadding(s.dp(4), s.dp(4), s.dp(4), 0);
            list.addView(title);

            addAppearance();
            addStartup();
            addOperation();
            addMessages();
            addDining();
            addNetwork();
            addCheckin();
            addDebug();
            addFooter();
        }

        private View topBar(TextView title) {
            LinearLayout bar = new LinearLayout(ui);
            bar.setGravity(Gravity.CENTER_VERTICAL);
            bar.setPadding(s.dp(4), s.dp(6), s.dp(16), s.dp(6));

            ImageView back = new ImageView(ui);
            back.setImageDrawable(
                    new PatchSettingsIcons(PatchSettingsIcons.BACK, s.text, s.dp(24)));
            back.setScaleType(ImageView.ScaleType.CENTER);
            back.setContentDescription("戻る");
            PatchSettingsStyle.setRipple(back, android.R.attr.selectableItemBackgroundBorderless);
            back.setOnClickListener(new PatchDialogBackListener(dialog));
            bar.addView(back, new LinearLayout.LayoutParams(s.dp(48), s.dp(48)));

            title.setTypeface(PatchSettingsStyle.MEDIUM);
            title.setSingleLine(true);
            title.setAlpha(0f);
            title.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f);
            lp.setMarginStart(s.dp(12));
            bar.addView(title, lp);
            return bar;
        }

        private void addAppearance() {
            section("外観");
            addThemeColorRow();

            TextView mode = valueView();
            PatchDarkModeChoiceListener listener =
                    new PatchDarkModeChoiceListener(ctx, mode, new Runnable() {
                        @Override
                        public void run() {
                            rebuild();
                        }
                    });
            listener.refreshLabel();
            addRow("ダークモード",
                    "画面全体を暗くします（Android 10 以上）。",
                    mode).setOnClickListener(listener);

            View webView = addSwitch("WebView のダークモード",
                    "お知らせなどの HTML ページも暗くします。",
                    PatchPrefs.KEY_WEBVIEW_DARK, new Runnable() {
                        @Override
                        public void run() {
                            PatchWebViewDark.reapplyAll();
                        }
                    });
            setRowEnabled(webView, PatchPrefs.darkMode != PatchDarkMode.MODE_OFF);
        }

        private void addStartup() {
            section("起動");
            TextView tab = valueView();
            PatchStartTabChoiceListener listener = new PatchStartTabChoiceListener(ctx, tab);
            listener.refreshLabel();
            addRow("起動時のタブ", "アプリを開いたときに最初に表示するタブ。", tab)
                    .setOnClickListener(listener);
            addSwitch("起動時間の短縮",
                    "起動画面に入る固定 1 秒の待機を省きます。",
                    PatchPrefs.KEY_SPLASH_NO_WAIT, null);
            addSwitch("アプリアイコン長押しショートカット",
                    "チェックイン・食事予約・メッセージ・外泊届を直接開けます。",
                    PatchPrefs.KEY_SHORTCUTS, new Runnable() {
                        @Override
                        public void run() {
                            PatchShortcuts.sync(ctx);
                        }
                    });
            addSwitch("Domico Menu からチェックイン画面を開く",
                    "他のアプリからチェックイン画面や各タブを直接開けます。"
                            + "受付時間外に開くには「時間外チェックイン」も必要です。",
                    PatchPrefs.KEY_OPEN_CHECKIN, null);
        }

        private void addOperation() {
            section("操作");
            addSwitch("ログイントースト クリックスルー",
                    "自動ログインのトーストが出ている間も画面を操作できます。",
                    PatchPrefs.KEY_TOAST, null);
            addSwitch("ロード中の操作を許可",
                    "読み込み中も画面を操作できます。送信中は二重送信を防ぐため操作できません。",
                    PatchPrefs.KEY_LOADING, null);
            addSwitch("画面操作の待機時間を短縮",
                    "外泊届一覧の追加読み込みと、食事画面の日付スワイプに入る固定待機を縮めます。",
                    PatchPrefs.KEY_UI_DELAY_SKIP, null);
            addSwitch("WebView の戻る操作",
                    "アプリ内ブラウザで、戻る操作を前のページへ戻る動きにします。",
                    PatchPrefs.KEY_WEBVIEW_BACK, null);
        }

        private void addMessages() {
            section("お知らせ・メッセージ");
            addSwitch("お知らせ本文の選択コピー・リンク化",
                    "本文を選択してコピーでき、メールアドレスと電話番号はタップで開けます。",
                    PatchPrefs.KEY_NOTICE_COPY, null);
            addSwitch("PDF の共有・外部アプリで開く",
                    "PDF 画面の右上に共有ボタンを追加します。端末への保存もできます。",
                    PatchPrefs.KEY_PDF_SHARE, null);
            addSwitch("メッセージ下書きの自動保存",
                    "書きかけのメッセージを保存し、次に開いたときに復元します。",
                    PatchPrefs.KEY_MESSAGE_DRAFT, null);
            TextView interval = valueView();
            PatchMessagePollChoiceListener listener =
                    new PatchMessagePollChoiceListener(ctx, interval);
            listener.refreshLabel();
            addRow("メッセージ自動更新の間隔",
                    "メッセージ画面の表示中に更新します。", interval)
                    .setOnClickListener(listener);
        }

        private void addDining() {
            section("食堂の混雑度");
            final View[] poll = new View[1];
            addSwitch("食堂混雑度の詳細表示・手動更新",
                    "ホームの混雑度を％と 5 段階の色で表示します。タップで推移を確認できます。",
                    PatchPrefs.KEY_DENSITY_ENHANCE, new Runnable() {
                        @Override
                        public void run() {
                            setRowEnabled(poll[0], PatchPrefs.densityEnhanceEnabled);
                            PatchDensity.onSettingsChanged();
                        }
                    });
            TextView interval = valueView();
            PatchDensityPollChoiceListener listener =
                    new PatchDensityPollChoiceListener(ctx, interval);
            listener.refreshLabel();
            poll[0] = addRow("食堂混雑度の自動更新",
                    "ホームを表示中で、チェックイン受付時間内のときだけ更新します。", interval);
            poll[0].setOnClickListener(listener);
            setRowEnabled(poll[0], PatchPrefs.densityEnhanceEnabled);
        }

        private void addNetwork() {
            section("通信・アップデート");
            addSwitch("テレメトリ送信をブロック",
                    "Firebase の利用状況・クラッシュ情報と広告 ID を送信しません。通知は届きます。",
                    PatchPrefs.KEY_TELEMETRY, null);
            addSwitch("タブ切替時の更新確認を間引く",
                    "タブを切り替えるたびに走る更新確認の通信を 15 分に 1 回にします。",
                    PatchPrefs.KEY_THROTTLE_UPDATE, null);

            SpannableStringBuilder forceUpdate = new SpannableStringBuilder(
                    "公式の強制更新ダイアログで操作できなくなるのを防ぎます。");
            String detected = PatchForceUpdate.getDetectedVersion();
            if (detected != null && !detected.isEmpty()) {
                int start = forceUpdate.length();
                forceUpdate.append("\n公式 v").append(detected).append(" の強制更新を検知しました")
                        .append(PatchPrefs.forceUpdateSkip ? "（スキップ中）" : "")
                        .append("。GitHub で新しい版を確認してください。");
                forceUpdate.setSpan(new ForegroundColorSpan(s.warning),
                        start, forceUpdate.length(), Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
            }
            addSwitch("強制アップデートをスキップ", forceUpdate,
                    PatchPrefs.KEY_FORCE_UPDATE, null);
        }

        private void addCheckin() {
            section("チェックイン");
            final View[] auto = new View[1];
            addSwitch("時間外チェックイン",
                    "受付時間外でもボタンを押せるようにし、確認のうえチェックインします。",
                    PatchPrefs.KEY_CHECKIN, new Runnable() {
                        @Override
                        public void run() {
                            // 子の保存値は触らない。親を戻したときに元の状態へ復帰させるため。
                            setRowEnabled(auto[0], PatchPrefs.checkinEnabled);
                        }
                    });
            SpannableStringBuilder risk = new SpannableStringBuilder(
                    "時間外に確認しておくと、受付開始と同時に自動で送信します。\n");
            int start = risk.length();
            risk.append("ポーリングするため、サーバー側に発覚するリスクがあります。");
            risk.setSpan(new ForegroundColorSpan(s.warning),
                    start, risk.length(), Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
            auto[0] = addSwitch("開始時間に自動チェックイン（ハイリスク）", risk,
                    PatchPrefs.KEY_AUTO_CHECKIN, null);
            setRowEnabled(auto[0], PatchPrefs.checkinEnabled);
        }

        private void addDebug() {
            section("デバッグ");
            addSwitch("受信メッセージをファイルに保存",
                    "受信した通知の全内容を、アプリの外部データ領域に追記します。",
                    PatchPrefs.KEY_PUSH_DEBUG, null);
        }

        /** 最下部のクレジット。カードには載せず、中央にそのまま置く。 */
        private void addFooter() {
            LinearLayout footer = new LinearLayout(ui);
            footer.setOrientation(LinearLayout.VERTICAL);
            footer.setGravity(Gravity.CENTER_HORIZONTAL);
            footer.setPadding(0, s.dp(32), 0, 0);

            TextView name = s.label(ui, PatchInfo.APP_NAME, 14, s.text);
            name.setTypeface(PatchSettingsStyle.MEDIUM);
            footer.addView(name, new LinearLayout.LayoutParams(WRAP_CONTENT, WRAP_CONTENT));

            TextView credit = s.label(ui,
                    PatchInfo.VERSION + "\n" + PatchInfo.COPYRIGHT, 12, s.textSecondary);
            credit.setGravity(Gravity.CENTER_HORIZONTAL);
            credit.setLineSpacing(s.dp(2), 1f);
            credit.setPadding(0, s.dp(4), 0, 0);
            footer.addView(credit, new LinearLayout.LayoutParams(WRAP_CONTENT, WRAP_CONTENT));

            LinearLayout link = new LinearLayout(ui);
            link.setOrientation(LinearLayout.VERTICAL);
            link.setGravity(Gravity.CENTER);
            link.setMinimumHeight(s.dp(48));
            link.setPadding(s.dp(16), s.dp(8), s.dp(16), s.dp(8));
            PatchSettingsStyle.setRipple(link, android.R.attr.selectableItemBackground);
            TextView site = s.label(ui, "GitHub", 14, s.text);
            site.setTypeface(PatchSettingsStyle.MEDIUM);
            site.setGravity(Gravity.CENTER_VERTICAL);
            site.setCompoundDrawablePadding(s.dp(8));
            site.setCompoundDrawablesRelative(new PatchSettingsIcons(
                    PatchSettingsIcons.GITHUB, s.text, s.dp(18)), null, null, null);
            link.addView(site, new LinearLayout.LayoutParams(WRAP_CONTENT, WRAP_CONTENT));
            TextView repository = s.label(ui, PatchInfo.REPO_LABEL, 12, s.textSecondary);
            repository.setPadding(0, s.dp(2), 0, 0);
            link.addView(repository, new LinearLayout.LayoutParams(WRAP_CONTENT, WRAP_CONTENT));
            link.setOnClickListener(new View.OnClickListener() {
                @Override
                public void onClick(View v) {
                    openRepository();
                }
            });
            LinearLayout.LayoutParams linkLp =
                    new LinearLayout.LayoutParams(WRAP_CONTENT, WRAP_CONTENT);
            linkLp.topMargin = s.dp(8);
            footer.addView(link, linkLp);
            list.addView(footer, new LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT));
        }

        private void openRepository() {
            try {
                Intent intent = new Intent(Intent.ACTION_VIEW, Uri.parse(PatchInfo.REPO_URL));
                intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                ctx.startActivity(intent);
            } catch (Throwable t) {
                Toast.makeText(ctx, "リンクを開けませんでした", Toast.LENGTH_SHORT).show();
            }
        }

        // ---- 部品 ----------------------------------------------------------------

        /** カテゴリ名と空のカードを足し、以後の行の追加先にする。 */
        private void section(String name) {
            TextView header = s.label(ui, name, 14, s.accentText);
            header.setTypeface(PatchSettingsStyle.MEDIUM);
            header.setPadding(s.dp(16), s.dp(26), s.dp(16), s.dp(8));
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.P) {
                header.setAccessibilityHeading(true);
            }
            list.addView(header);

            card = new LinearLayout(ui);
            card.setOrientation(LinearLayout.VERTICAL);
            card.setBackground(s.rounded(s.surface, 20));
            card.setClipToOutline(true); // リップルを角丸の内側に収める
            list.addView(card, new LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT));
        }

        /** 行を足す。{@code trailing} は右端に置く部品 (スイッチや現在値)。不要なら null。 */
        private LinearLayout addRow(CharSequence title, CharSequence summary, View trailing) {
            if (card.getChildCount() > 0) {
                View line = new View(ui);
                line.setBackgroundColor(s.divider);
                LinearLayout.LayoutParams lp =
                        new LinearLayout.LayoutParams(MATCH_PARENT, hairline());
                lp.setMarginStart(s.dp(16));
                lp.setMarginEnd(s.dp(16));
                card.addView(line, lp);
            }

            LinearLayout row = new LinearLayout(ui);
            row.setGravity(Gravity.CENTER_VERTICAL);
            row.setPadding(s.dp(16), s.dp(14), s.dp(16), s.dp(14));
            PatchSettingsStyle.setRipple(row, android.R.attr.selectableItemBackground);

            LinearLayout texts = new LinearLayout(ui);
            texts.setOrientation(LinearLayout.VERTICAL);
            texts.addView(s.label(ui, title, 16, s.text));
            TextView description = s.label(ui, summary, 13, s.textSecondary);
            description.setLineSpacing(s.dp(1.5f), 1f);
            description.setPadding(0, s.dp(3), 0, 0);
            texts.addView(description);
            row.addView(texts, new LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f));

            if (trailing != null) {
                LinearLayout.LayoutParams lp =
                        new LinearLayout.LayoutParams(WRAP_CONTENT, WRAP_CONTENT);
                lp.setMarginStart(s.dp(16));
                row.addView(trailing, lp);
            }
            card.addView(row, new LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT));
            return row;
        }

        /** スイッチ行を足す。行全体がスイッチとして働き、読み上げもスイッチになる。 */
        private View addSwitch(
                CharSequence title, CharSequence summary, String key, Runnable afterChange) {
            final PatchSettingsSwitch toggle = new PatchSettingsSwitch(ui, s);
            toggle.setChecked(PatchPrefs.get(ctx, key, PatchPrefs.defaultOf(key)));
            toggle.setOnCheckedChangeListener(new PatchSwitchListener(ctx, key, afterChange));
            toggle.setClickable(false);
            toggle.setFocusable(false);
            toggle.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);

            View row = addRow(title, summary, toggle);
            describeState(row, toggle.isChecked());
            row.setOnClickListener(new View.OnClickListener() {
                @Override
                public void onClick(View v) {
                    toggle.toggle();
                    describeState(v, toggle.isChecked());
                }
            });
            row.setAccessibilityDelegate(new View.AccessibilityDelegate() {
                @Override
                public void onInitializeAccessibilityNodeInfo(
                        View host, AccessibilityNodeInfo info) {
                    super.onInitializeAccessibilityNodeInfo(host, info);
                    info.setClassName(Switch.class.getName());
                    info.setCheckable(true);
                    info.setChecked(toggle.isChecked());
                }

                @Override
                public void onInitializeAccessibilityEvent(View host, AccessibilityEvent event) {
                    super.onInitializeAccessibilityEvent(host, event);
                    event.setClassName(Switch.class.getName());
                    event.setChecked(toggle.isChecked());
                }
            });
            return row;
        }

        /**
         * 行の状態を読み上げへ伝える。値が変わると、Android 11 以降では状態の変化も通知される。
         * それより前は、クリックのイベントに載せた checked で伝わる。
         */
        private void describeState(View row, boolean checked) {
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
                row.setStateDescription(checked ? "オン" : "オフ");
            }
        }

        /** 選択行の右端に出す現在値。 */
        private TextView valueView() {
            TextView value = s.label(ui, "", 14, s.textSecondary);
            value.setSingleLine(true);
            return value;
        }

        /** テーマカラー行。右端に色見本と現在値を出し、タップでカラーピッカーを開く。 */
        private void addThemeColorRow() {
            LinearLayout trailing = new LinearLayout(ui);
            trailing.setGravity(Gravity.CENTER_VERTICAL);
            // 背景ではなく画像にする (背景だと PatchDarkTint が白い色見本を塗り替えるため)
            ImageView swatch = new ImageView(ui);
            GradientDrawable dot = new GradientDrawable();
            dot.setShape(GradientDrawable.OVAL);
            dot.setColor(PatchThemeColor.resolveEffectiveColor(ctx));
            dot.setStroke(hairline(), s.outline);
            dot.setSize(s.dp(20), s.dp(20));
            swatch.setImageDrawable(dot);
            trailing.addView(swatch, new LinearLayout.LayoutParams(s.dp(20), s.dp(20)));
            TextView value = valueView();
            value.setText(PatchThemeColor.currentStatusLabel(ctx));
            value.setPadding(s.dp(8), 0, 0, 0);
            trailing.addView(value);

            addRow("テーマカラー", "好きな色に変更します。", trailing)
                    .setOnClickListener(new View.OnClickListener() {
                        @Override
                        public void onClick(View v) {
                            showColorPicker();
                        }
                    });
        }

        private void showColorPicker() {
            PatchColorPickerDialog.show(
                    ctx,
                    PatchThemeColor.resolveEffectiveColor(ctx),
                    PatchPrefs.customThemeEnabled,
                    "適用",
                    new PatchColorPickerDialog.Callback() {
                        @Override
                        public void onColorSelected(int color) {
                            PatchPrefs.setCustomThemeColor(ctx, color);
                            PatchThemeColor.broadcastColorChanged();
                            rebuild();
                        }

                        @Override
                        public void onResetToPreset() {
                            PatchPrefs.setCustomThemeEnabled(ctx, false);
                            PatchThemeColor.broadcastColorChanged();
                            rebuild();
                        }
                    });
        }

        /** 親の設定に従属する行の有効・無効を切り替える。 */
        private void setRowEnabled(View row, boolean enabled) {
            row.setEnabled(enabled);
            row.setAlpha(enabled ? 1f : 0.4f);
        }

        private int hairline() {
            return Math.max(1, Math.round(s.density * 0.75f));
        }
    }
}
