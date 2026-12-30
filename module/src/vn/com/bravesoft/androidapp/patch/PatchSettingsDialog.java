package vn.com.bravesoft.androidapp.patch;

import android.app.Dialog;
import android.content.Context;
import android.graphics.Typeface;
import android.graphics.drawable.ColorDrawable;
import android.graphics.drawable.GradientDrawable;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.view.Window;
import android.widget.CompoundButton;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.Switch;
import android.widget.TextView;

/**
 * パッチ設定画面。XML も新規 Activity も使わず、コードだけで組み立てた
 * 全画面 Dialog。
 *
 * <p>ヘッダは現在の実効テーマカラー（カスタムカラーまたは公式プリセット色）のバーに
 * 「←」と「パッチ設定」。本体はパッチ1件につき1行(スイッチ + 名前 + 説明)で、行間に細い区切り線。
 * ダークモード・テーマカラーは現在値を出す選択行。
 * フッタにパッチ版とクレジット。物理バックキーは Dialog 既定で閉じる。
 */
public final class PatchSettingsDialog {

    private static final int MATCH_PARENT = ViewGroup.LayoutParams.MATCH_PARENT;
    private static final int WRAP_CONTENT = ViewGroup.LayoutParams.WRAP_CONTENT;

    private static final int COLOR_WHITE = 0xFFFFFFFF;
    private static final int COLOR_BLACK = 0xFF000000;
    private static final int COLOR_BLACK_WOOD = 0xFF232A37;
    private static final int COLOR_DESC_GRAY = 0xFF888888;
    private static final int COLOR_SEPARATOR = 0xFFE0E0E0;
    private static final int COLOR_ROW_SEPARATOR = 0xFFE8E8E8;

    static int dp(Context ctx, int value) {
        return (int) (ctx.getResources().getDisplayMetrics().density * value);
    }

    /** {@link #addRow} が組んだ行から、そのスイッチを取り出す。 */
    static View switchOf(LinearLayout row) {
        return row.getChildAt(1);
    }

    /**
     * 設定行を1つ追加する。行コンテナと、その下の区切り線の2つが親に足される。
     *
     * @return 追加した行コンテナ (子スイッチは index 1)
     */
    private static LinearLayout addRow(
            Context ctx, LinearLayout parent, String title, String desc, String key) {
        // スイッチ: キーごとの既定値は PatchPrefs.defaultOf で決まる
        Switch toggle = new Switch(ctx);
        toggle.setChecked(PatchPrefs.get(ctx, key, PatchPrefs.defaultOf(key)));
        toggle.setOnCheckedChangeListener(new PatchSwitchListener(ctx, key));
        return addRow(ctx, parent, title, desc, toggle);
    }

    /**
     * 3択などの選択行を追加する。右側に現在値を出し、行タップで選択ダイアログを開く。
     * 見た目 (余白・文字・区切り線) はスイッチ行と同じ。
     */
    private static LinearLayout addDarkModeRow(
            Context ctx, LinearLayout parent, Runnable afterChange) {
        TextView value = new TextView(ctx);
        value.setTextColor(COLOR_BLACK_WOOD);
        value.setTextSize(TypedValue.COMPLEX_UNIT_SP, 14.0f);
        value.setPadding(dp(ctx, 8), 0, 0, 0);
        PatchDarkModeChoiceListener listener =
                new PatchDarkModeChoiceListener(ctx, value, afterChange);
        listener.refreshLabel();

        LinearLayout row = addRow(ctx, parent,
                "ダークモード",
                "アプリの画面を自動で暗い配色にします。Android 10 以上。"
                        + "一部の画像は暗くならないことがあります。（既定オフ）",
                value);
        row.setClickable(true);
        row.setOnClickListener(listener);
        return row;
    }

    /** 起動時に最初に開くタブの 5 択行を追加する。 */
    private static LinearLayout addStartTabRow(Context ctx, LinearLayout parent) {
        TextView value = new TextView(ctx);
        value.setTextColor(COLOR_BLACK_WOOD);
        value.setTextSize(TypedValue.COMPLEX_UNIT_SP, 14.0f);
        value.setPadding(dp(ctx, 8), 0, 0, 0);
        PatchStartTabChoiceListener listener = new PatchStartTabChoiceListener(ctx, value);
        listener.refreshLabel();

        LinearLayout row = addRow(ctx, parent,
                "起動時のタブ",
                "アプリ起動時に最初に開く下部タブを選びます。（既定: ホーム）",
                value);
        row.setClickable(true);
        row.setOnClickListener(listener);
        return row;
    }

    /** メッセージ画面の自動更新間隔の 4 択行を追加する。 */
    private static LinearLayout addMessagePollRow(Context ctx, LinearLayout parent) {
        TextView value = new TextView(ctx);
        value.setTextColor(COLOR_BLACK_WOOD);
        value.setTextSize(TypedValue.COMPLEX_UNIT_SP, 14.0f);
        value.setPadding(dp(ctx, 8), 0, 0, 0);
        PatchMessagePollChoiceListener listener = new PatchMessagePollChoiceListener(ctx, value);
        listener.refreshLabel();

        LinearLayout row = addRow(ctx, parent,
                "メッセージ自動更新の間隔",
                "メッセージ画面を開いている間の自動更新間隔を変更します。（既定: 標準 3 分、最小 15 秒）",
                value);
        row.setClickable(true);
        row.setOnClickListener(listener);
        return row;
    }

    /** 食堂混雑度の自動更新間隔の 3 択行を追加する。 */
    private static LinearLayout addDensityPollRow(Context ctx, LinearLayout parent) {
        TextView value = new TextView(ctx);
        value.setTextColor(COLOR_BLACK_WOOD);
        value.setTextSize(TypedValue.COMPLEX_UNIT_SP, 14.0f);
        value.setPadding(dp(ctx, 8), 0, 0, 0);
        PatchDensityPollChoiceListener listener = new PatchDensityPollChoiceListener(ctx, value);
        listener.refreshLabel();

        LinearLayout row = addRow(ctx, parent,
                "食堂混雑度の自動更新",
                "ホーム画面の表示中かつチェックイン受付時間内のみ、食堂の混雑状況を自動更新します。"
                        + "通信エラー時は自動で間隔を広げます。（既定: オフ、最小 30 秒）",
                value);
        row.setClickable(true);
        row.setOnClickListener(listener);
        return row;
    }

    /** ヘッダーバーの背景色・文字色を現在の実効テーマカラーに合わせる。 */
    static void applyHeaderTheme(
            Context ctx, View header, TextView back, TextView title) {
        int bg = PatchThemeColor.resolveEffectiveColor(ctx);
        int fg = PatchThemeColor.onPrimaryColor(bg);
        header.setBackgroundColor(bg);
        PatchColorPickerView.disableForceDark(header);
        back.setTextColor(fg);
        title.setTextColor(fg);
    }

    /**
     * テーマカラーの自由選択行を追加する。右側に丸い色見本と現在値（#RRGGBB または公式色名）を表示し、
     * タップでカラーピッカーを開いてヘッダーや背後画面へも即時反映する。
     */
    private static LinearLayout addThemeColorRow(
            final Context ctx,
            LinearLayout parent,
            final View header,
            final TextView back,
            final TextView headerTitle) {
        LinearLayout trailing = new LinearLayout(ctx);
        trailing.setOrientation(LinearLayout.HORIZONTAL);
        trailing.setGravity(Gravity.CENTER_VERTICAL);
        trailing.setPadding(dp(ctx, 8), 0, 0, 0);

        final View swatch = new View(ctx);
        PatchColorPickerView.disableForceDark(swatch);
        int swatchSize = dp(ctx, 20);
        trailing.addView(swatch, new LinearLayout.LayoutParams(swatchSize, swatchSize));

        final TextView label = new TextView(ctx);
        label.setTextColor(COLOR_BLACK_WOOD);
        label.setTextSize(TypedValue.COMPLEX_UNIT_SP, 14.0f);
        label.setTypeface(Typeface.MONOSPACE, Typeface.NORMAL);
        LinearLayout.LayoutParams labelLp =
                new LinearLayout.LayoutParams(WRAP_CONTENT, WRAP_CONTENT);
        labelLp.leftMargin = dp(ctx, 8);
        trailing.addView(label, labelLp);

        final Runnable refreshTrailing = new Runnable() {
            @Override
            public void run() {
                int eff = PatchThemeColor.resolveEffectiveColor(ctx);
                GradientDrawable dot = new GradientDrawable();
                dot.setShape(GradientDrawable.OVAL);
                dot.setColor(eff);
                dot.setStroke(Math.max(1, dp(ctx, 1)), 0x33000000);
                swatch.setBackground(dot);
                label.setText(PatchThemeColor.currentStatusLabel(ctx));
                applyHeaderTheme(ctx, header, back, headerTitle);
            }
        };
        refreshTrailing.run();

        LinearLayout row = addRow(ctx, parent,
                "テーマカラー",
                "カラーピッカーまたは HEX コードで任意のテーマカラーを設定します。"
                        + "公式のカラー変更とも連動します。",
                trailing);
        row.setClickable(true);
        row.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                int initColor = PatchThemeColor.resolveEffectiveColor(ctx);
                PatchColorPickerDialog.show(
                        ctx,
                        initColor,
                        PatchPrefs.customThemeEnabled,
                        "適用",
                        new PatchColorPickerDialog.Callback() {
                            @Override
                            public void onColorSelected(int color) {
                                PatchPrefs.setCustomThemeColor(ctx, color);
                                refreshTrailing.run();
                                PatchThemeColor.broadcastColorChanged();
                            }

                            @Override
                            public void onResetToPreset() {
                                PatchPrefs.setCustomThemeEnabled(ctx, false);
                                refreshTrailing.run();
                                PatchThemeColor.broadcastColorChanged();
                            }
                        });
            }
        });
        return row;
    }

    /** 行の共通部分。{@code trailing} は右端に置く部品 (スイッチや現在値表示)。 */
    private static LinearLayout addRow(
            Context ctx, LinearLayout parent, String title, String desc, View trailing) {
        // 外枠: 横並び, 中央揃え, 16dp 均等パディング
        LinearLayout row = new LinearLayout(ctx);
        row.setOrientation(LinearLayout.HORIZONTAL);
        row.setGravity(Gravity.CENTER_VERTICAL);
        int pad = dp(ctx, 16);
        row.setPadding(pad, pad, pad, pad);

        // テキスト列 (縦並び, weight=1)
        LinearLayout textColumn = new LinearLayout(ctx);
        textColumn.setOrientation(LinearLayout.VERTICAL);
        textColumn.setLayoutParams(new LinearLayout.LayoutParams(0, WRAP_CONTENT, 1.0f));

        TextView name = new TextView(ctx);
        name.setText(title);
        name.setTextColor(COLOR_BLACK);
        name.setTextSize(TypedValue.COMPLEX_UNIT_SP, 16.0f);
        textColumn.addView(name);

        TextView description = new TextView(ctx);
        description.setText(desc);
        description.setTextColor(COLOR_DESC_GRAY);
        description.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12.0f);
        textColumn.addView(description);

        row.addView(textColumn);
        row.addView(trailing);
        parent.addView(row, new LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT));

        // 行区切り線 (1px, 左マージン 16dp)
        View separator = new View(ctx);
        separator.setBackgroundColor(COLOR_ROW_SEPARATOR);
        LinearLayout.LayoutParams sepParams = new LinearLayout.LayoutParams(MATCH_PARENT, 1);
        sepParams.leftMargin = dp(ctx, 16);
        separator.setLayoutParams(sepParams);
        parent.addView(separator);

        return row;
    }

    public static void show(Context ctx) {
        if (ctx == null) {
            return;
        }

        Dialog dialog = new Dialog(ctx);
        dialog.requestWindowFeature(Window.FEATURE_NO_TITLE);

        LinearLayout root = new LinearLayout(ctx);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(COLOR_WHITE);

        // --- ヘッダーバー (高さ 56dp, 実効テーマ色) ---
        int headerHeight = dp(ctx, 56);
        LinearLayout header = new LinearLayout(ctx);
        header.setOrientation(LinearLayout.HORIZONTAL);
        header.setGravity(Gravity.CENTER_VERTICAL);
        header.setLayoutParams(new LinearLayout.LayoutParams(MATCH_PARENT, headerHeight));

        TextView back = new TextView(ctx);
        back.setText("←");
        back.setTextSize(TypedValue.COMPLEX_UNIT_SP, 24.0f);
        back.setClickable(true);
        back.setGravity(Gravity.CENTER);
        back.setLayoutParams(new LinearLayout.LayoutParams(headerHeight, headerHeight));
        back.setOnClickListener(new PatchDialogBackListener(dialog));

        TextView title = new TextView(ctx);
        title.setText("パッチ設定");
        title.setTextSize(TypedValue.COMPLEX_UNIT_SP, 18.0f);
        title.setTypeface(null, Typeface.BOLD);
        title.setGravity(Gravity.CENTER);
        title.setLayoutParams(new LinearLayout.LayoutParams(0, MATCH_PARENT, 1.0f));

        applyHeaderTheme(ctx, header, back, title);

        // 「←」と左右対称にするための右スペーサー
        View headerSpacer = new View(ctx);
        headerSpacer.setLayoutParams(new LinearLayout.LayoutParams(headerHeight, headerHeight));

        header.addView(back);
        header.addView(title);
        header.addView(headerSpacer);
        root.addView(header);

        View headerSeparator = new View(ctx);
        headerSeparator.setBackgroundColor(COLOR_SEPARATOR);
        headerSeparator.setLayoutParams(new LinearLayout.LayoutParams(MATCH_PARENT, 1));
        root.addView(headerSeparator);

        // --- 設定行 ---
        LinearLayout content = new LinearLayout(ctx);
        content.setOrientation(LinearLayout.VERTICAL);
        int contentPad = dp(ctx, 8);
        content.setPadding(contentPad, contentPad, contentPad, contentPad);

        addRow(ctx, content,
                "ログイントースト クリックスルー",
                "アプリ起動後の、自動ログイントースト表示中も画面を操作できるように。",
                PatchPrefs.KEY_TOAST);
        addRow(ctx, content,
                "ロード中の操作を許可",
                "画面遷移・取得ロード中も操作を可能に。（送信中は二重送信防止のため遮断）",
                PatchPrefs.KEY_LOADING);
        addRow(ctx, content,
                "テレメトリ送信をブロック",
                "Firebase Analytics / Crashlytics / Performance と広告 ID の送信をブロック。（アプリ通知は維持）",
                PatchPrefs.KEY_TELEMETRY);
        String forceUpdateDesc =
                "署名違いで Play ストアから更新できないため、公式の強制更新ダイアログによる操作不能を防ぎます。";
        String detectedVer = PatchForceUpdate.getDetectedVersion();
        if (detectedVer != null && !detectedVer.isEmpty()) {
            forceUpdateDesc = forceUpdateDesc
                    + "\n※ 公式 v" + detectedVer + " の強制更新要求を検知"
                    + (PatchPrefs.forceUpdateSkip ? "・スキップ中" : "")
                    + "（GitHub Release の更新を確認してください）";
        }
        addRow(ctx, content,
                "強制アップデートをスキップ",
                forceUpdateDesc,
                PatchPrefs.KEY_FORCE_UPDATE);
        addRow(ctx, content,
                "起動時間の短縮",
                "起動画面で更新確認後に入る固定 1 秒の待機を省き、起動を速くします。（通信待ちは短縮されません）",
                PatchPrefs.KEY_SPLASH_NO_WAIT);
        addRow(ctx, content,
                "タブ切替時の更新確認を間引く",
                "下部タブを切り替えるたびに走る公式の更新確認通信（v1/settings）を 15 分間隔に間引き、無駄な通信を減らします。",
                PatchPrefs.KEY_THROTTLE_UPDATE);
        addRow(ctx, content,
                "画面操作の待機時間を短縮",
                "外泊届一覧の追加読み込み（1 秒）と食事画面の日付スワイプ（0.6 秒）に入る固定待機を短縮します。",
                PatchPrefs.KEY_UI_DELAY_SKIP);
        addRow(ctx, content,
                "WebView の戻る操作",
                "アプリ内ブラウザやお知らせ WebView でページ遷移したあと、戻る操作で前のページへ戻れます"
                        + "（リダイレクト等で戻れない場合はもう一度押すと画面を閉じます）。",
                PatchPrefs.KEY_WEBVIEW_BACK);
        addRow(ctx, content,
                "お知らせ本文の選択コピー・リンク化",
                "お知らせ詳細の見出し・本文を選択コピーでき、メールアドレス・電話番号もタップ可能にします。右上に一括コピーボタンを追加します。",
                PatchPrefs.KEY_NOTICE_COPY);
        addRow(ctx, content,
                "PDF の共有・外部アプリで開く",
                "PDF 閲覧画面の右上に「共有」ボタンを追加し、外部アプリで開く・共有・ダウンロード保存を行えます。",
                PatchPrefs.KEY_PDF_SHARE);
        addRow(ctx, content,
                "メッセージ下書きの自動保存",
                "メッセージ入力欄の書きかけ文章をアカウントごとに自動保存し、タブ切替やアプリ再起動後に復元します（送信時に自動削除）。",
                PatchPrefs.KEY_MESSAGE_DRAFT);
        addMessagePollRow(ctx, content);
        LinearLayout densityEnhanceRow = addRow(ctx, content,
                "食堂混雑度の詳細表示・手動更新",
                "ホーム画面の混雑度バッジを％表示＋5段階カラーにし、タップで詳細・推移ダイアログ、"
                        + "更新ボタンで手動更新できるようにします。",
                PatchPrefs.KEY_DENSITY_ENHANCE);
        final LinearLayout densityPollRow = addDensityPollRow(ctx, content);
        Runnable densityPollGate = new Runnable() {
            @Override
            public void run() {
                boolean enabled = PatchPrefs.densityEnhanceEnabled;
                densityPollRow.setAlpha(enabled ? 1.0f : 0.5f);
                densityPollRow.setClickable(enabled);
                densityPollRow.setEnabled(enabled);
            }
        };
        densityPollGate.run();
        View densityEnhanceToggle = switchOf(densityEnhanceRow);
        if (densityEnhanceToggle instanceof CompoundButton) {
            ((CompoundButton) densityEnhanceToggle).setOnCheckedChangeListener(
                    new PatchSwitchListener(ctx, PatchPrefs.KEY_DENSITY_ENHANCE, () -> {
                        densityPollGate.run();
                        PatchDensity.onSettingsChanged();
                    }));
        }
        addRow(ctx, content,
                "Domico Menu からチェックイン画面を開く",
                "Domico Menu などからチェックイン画面・完了画面・各タブ"
                        + "（home / meal / message / overnight / menu）を直接開けるようにします。"
                        + "時間外にチェックイン画面を開くには「時間外チェックイン」もオンにします。（既定オフ）",
                PatchPrefs.KEY_OPEN_CHECKIN);
        addStartTabRow(ctx, content);
        LinearLayout shortcutsRow = addRow(ctx, content,
                "アプリアイコン長押しショートカット",
                "ホーム画面でアプリアイコンを長押しすると、チェックイン・食事予約・メッセージ・外泊届へ直接飛べるショートカットを表示します。",
                PatchPrefs.KEY_SHORTCUTS);
        View shortcutsToggle = switchOf(shortcutsRow);
        if (shortcutsToggle instanceof CompoundButton) {
            ((CompoundButton) shortcutsToggle).setOnCheckedChangeListener(
                    new PatchSwitchListener(ctx, PatchPrefs.KEY_SHORTCUTS,
                            () -> PatchShortcuts.sync(ctx)));
        }
        final LinearLayout[] webViewDarkRowHolder = new LinearLayout[1];
        Runnable webViewDarkGate = new Runnable() {
            @Override
            public void run() {
                LinearLayout target = webViewDarkRowHolder[0];
                if (target == null) {
                    return;
                }
                boolean enabled = PatchPrefs.darkMode != PatchDarkMode.MODE_OFF;
                target.setAlpha(enabled ? 1.0f : 0.5f);
                View toggle = switchOf(target);
                if (toggle != null) {
                    toggle.setEnabled(enabled);
                }
            }
        };
        addDarkModeRow(ctx, content, webViewDarkGate);
        LinearLayout webViewDarkRow = addRow(ctx, content,
                "WebView のダークモード",
                "お知らせ詳細などの HTML ページにもダーク配色を適用します。（ダークモード有効時）",
                PatchPrefs.KEY_WEBVIEW_DARK);
        webViewDarkRowHolder[0] = webViewDarkRow;
        View webViewDarkToggle = switchOf(webViewDarkRow);
        if (webViewDarkToggle instanceof CompoundButton) {
            ((CompoundButton) webViewDarkToggle).setOnCheckedChangeListener(
                    new PatchSwitchListener(ctx, PatchPrefs.KEY_WEBVIEW_DARK,
                            PatchWebViewDark::reapplyAll));
        }
        webViewDarkGate.run();
        addThemeColorRow(ctx, content, header, back, title);
        LinearLayout checkinRow = addRow(ctx, content,
                "時間外チェックイン",
                "受付時間外でもチェックインボタンを押せるようにし、確認後にチェックイン。（既定オフ）",
                PatchPrefs.KEY_CHECKIN);
        LinearLayout autoCheckinRow = addRow(ctx, content,
                "開始時間に自動チェックイン (ハイリスク)",
                "時間外確認後、チェックイン開始時間になったら自動送信。ボーリングするため、"
                        + "サーバー側に発覚するリスクがあります。（既定オフ）",
                PatchPrefs.KEY_AUTO_CHECKIN);

        // 親 (時間外チェックイン) が OFF なら子行をグレーアウトして無効化する。
        // 親トグルには gate 付きのリスナを貼り直し、画面を開き直さなくても
        // 切り替えが即座に反映されるようにする。
        PatchAutoCheckinGate gate = new PatchAutoCheckinGate(autoCheckinRow);
        gate.run();
        View parentToggle = switchOf(checkinRow);
        if (parentToggle instanceof CompoundButton) {
            ((CompoundButton) parentToggle).setOnCheckedChangeListener(
                    new PatchSwitchListener(ctx, PatchPrefs.KEY_CHECKIN, gate));
        }

        addRow(ctx, content,
                "受信メッセージをファイルに保存 (デバッグ)",
                "受信した通知の全内容を端末内ファイルに追記保存します(本文の調査用)。"
                        + "保存先はアプリの外部データ領域。（既定オフ）",
                PatchPrefs.KEY_PUSH_DEBUG);

        // --- フッター ---
        View footerSeparator = new View(ctx);
        footerSeparator.setBackgroundColor(COLOR_SEPARATOR);
        LinearLayout.LayoutParams footerSepParams =
                new LinearLayout.LayoutParams(MATCH_PARENT, 1);
        footerSepParams.topMargin = dp(ctx, 12);
        footerSeparator.setLayoutParams(footerSepParams);
        content.addView(footerSeparator);

        TextView credit = new TextView(ctx);
        credit.setText(PatchInfo.CREDIT);
        credit.setTextColor(COLOR_BLACK);
        credit.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13.0f);
        credit.setTypeface(null, Typeface.BOLD);
        credit.setGravity(Gravity.CENTER_HORIZONTAL);
        LinearLayout.LayoutParams creditParams =
                new LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT);
        creditParams.topMargin = dp(ctx, 12);
        credit.setLayoutParams(creditParams);
        content.addView(credit);

        TextView copyright = new TextView(ctx);
        copyright.setText(PatchInfo.COPYRIGHT + "\n" + PatchInfo.VERSION);
        copyright.setTextColor(COLOR_BLACK);
        copyright.setTextSize(TypedValue.COMPLEX_UNIT_SP, 11.0f);
        copyright.setGravity(Gravity.CENTER_HORIZONTAL);
        LinearLayout.LayoutParams copyrightParams =
                new LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT);
        copyrightParams.topMargin = dp(ctx, 4);
        copyright.setLayoutParams(copyrightParams);
        content.addView(copyright);

        View bottomSpacer = new View(ctx);
        bottomSpacer.setLayoutParams(
                new LinearLayout.LayoutParams(MATCH_PARENT, dp(ctx, 24)));
        content.addView(bottomSpacer);

        // --- スクロール領域として残り高さを全て使う ---
        ScrollView scroll = new ScrollView(ctx);
        scroll.addView(content);
        scroll.setLayoutParams(new LinearLayout.LayoutParams(MATCH_PARENT, 0, 1.0f));
        root.addView(scroll);

        dialog.setContentView(root);
        dialog.show();

        // 全画面化: 白背景 + MATCH_PARENT x MATCH_PARENT
        Window window = dialog.getWindow();
        window.setBackgroundDrawable(new ColorDrawable(COLOR_WHITE));
        window.setLayout(MATCH_PARENT, MATCH_PARENT);
    }
}
