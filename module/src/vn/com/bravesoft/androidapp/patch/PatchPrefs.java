package vn.com.bravesoft.androidapp.patch;

import android.content.Context;
import android.content.SharedPreferences;

/**
 * 各パッチの ON/OFF を保持する SharedPreferences ラッパ。
 *
 * <p>static フィールドは公式コードへ注入した trampoline から
 * {@code sget-boolean} で直接読まれる。フィールド名・型を変えると
 * classes4 側の参照が解決できなくなるので注意。
 *
 * <p>フィールドの初期値は {@link #defaultOf(String)} と揃えてあるため、{@link #load(Context)} が
 * 走る前でもトグル未設定時と同じ挙動になる。
 */
public final class PatchPrefs {

    static final String FILE = "domico_patch";

    static final String KEY_TOAST = "toast_clickthrough";
    static final String KEY_LOADING = "loading_clickthrough";
    static final String KEY_TELEMETRY = "telemetry_off";
    static final String KEY_FORCE_UPDATE = "force_update_skip";
    static final String KEY_SPLASH_NO_WAIT = "splash_no_wait";
    /** タブ切替ごとの更新確認通信 (v1/settings) を間引くか。 */
    static final String KEY_THROTTLE_UPDATE = "throttle_tab_update";
    /** 外泊届一覧・食事画面の固定待機時間を短縮するか。 */
    static final String KEY_UI_DELAY_SKIP = "ui_delay_skip";
    static final String KEY_OPEN_CHECKIN = "open_checkin_intent";
    static final String KEY_CHECKIN = "checkin_outoftime";
    static final String KEY_AUTO_CHECKIN = "checkin_autocheckin";
    static final String KEY_PUSH_DEBUG = "push_debug_log";
    /** ダークモードの3択 (int)。値は {@link PatchDarkMode} の MODE_* 。 */
    static final String KEY_DARK_MODE = "dark_mode";
    /** ダークモード中に WebView（お知らせ本文・アプリ内ブラウザ）へダーク CSS を適用するか。 */
    static final String KEY_WEBVIEW_DARK = "webview_dark";
    /** WebView 内でページ履歴があるとき、戻る操作で前のページへ戻るか。 */
    static final String KEY_WEBVIEW_BACK = "webview_back";
    /** お知らせ詳細（通常表示）の本文選択コピー・リンク化・一括コピーを有効にするか。 */
    static final String KEY_NOTICE_COPY = "notice_copy";
    /** PDF 閲覧画面の共有・外部アプリで開く・ダウンロード保存を有効にするか。 */
    static final String KEY_PDF_SHARE = "pdf_share";
    /** 起動時に最初に表示する下部タブ (0=ホーム, 1=食事予約, 2=メッセージ, 3=外泊届, 4=メニュー)。 */
    static final String KEY_START_TAB = "start_tab";
    /** アプリアイコン長押し動的ショートカットを有効にするか。 */
    static final String KEY_SHORTCUTS = "shortcuts_enabled";
    /** 動的ショートカットのなりすまし防止用インストール固有トークン。 */
    static final String KEY_SHORTCUT_TOKEN = "shortcut_token";
    /** メッセージ入力欄の下書き自動保存・復元を有効にするか。 */
    static final String KEY_MESSAGE_DRAFT = "message_draft";
    /** メッセージ画面の自動更新間隔 (秒: 0=標準3分, 60, 30, 15)。 */
    static final String KEY_MESSAGE_POLL_SEC = "message_poll_sec";
    /** 食堂混雑度の詳細表示・手動更新を有効にするか。 */
    static final String KEY_DENSITY_ENHANCE = "density_enhance";
    /** 食堂混雑度の自動更新間隔 (秒: 0=オフ, 60, 30)。 */
    static final String KEY_DENSITY_POLL_SEC = "density_poll_sec";
    /** カスタムテーマカラーの有効フラグ (boolean)。 */
    static final String KEY_THEME_CUSTOM_ENABLED = "theme_custom_enabled";
    /** カスタムテーマカラーの ARGB 値 (int, 0xFFRRGGBB)。 */
    static final String KEY_THEME_CUSTOM_COLOR = "theme_custom_color";

    public static volatile boolean toastEnabled = true;
    public static volatile boolean loadingEnabled = true;
    public static volatile boolean telemetryOff = true;
    public static volatile boolean forceUpdateSkip = true;
    /** 起動画面の固定待機 (公式 1000ms) を 0ms にするか。 */
    public static volatile boolean splashNoWait = true;
    /** タブ切替ごとの更新確認通信 (v1/settings) を 15 分間隔に間引くか。 */
    public static volatile boolean throttleTabUpdateCheck = true;
    /** 外泊届一覧・食事画面の固定待機時間を短縮するか。 */
    public static volatile boolean uiDelaySkip = true;
    /** Intent の extra でチェックイン画面・完了画面を開く要求を受け付けるか。既定はオフ。 */
    public static volatile boolean openCheckinEnabled;
    public static volatile boolean checkinEnabled;
    public static volatile boolean autoCheckinEnabled;
    /** 0=オフ / 1=端末設定に従う / 2=常にダーク。既定はオフ。 */
    public static volatile int darkMode;
    /** ダークモード有効時に WebView へダーク CSS を適用するか（既定オン）。 */
    public static volatile boolean webViewDarkEnabled = true;
    /** WebView の戻る履歴ナビゲーション（既定オン）。 */
    public static volatile boolean webViewBackEnabled = true;
    /** お知らせ本文の選択コピー・リンク化・一括コピー（既定オン）。 */
    public static volatile boolean noticeCopyEnabled = true;
    /** PDF 共有・外部アプリで開く・ダウンロード保存（既定オン）。 */
    public static volatile boolean pdfShareEnabled = true;
    /** 起動時の既定タブ (0..4、既定 0=ホーム)。 */
    public static volatile int startTab;
    /** アプリアイコン長押しショートカット（既定オン）。 */
    public static volatile boolean shortcutsEnabled = true;
    /** メッセージ下書き自動保存（既定オン）。 */
    public static volatile boolean messageDraftEnabled = true;
    /** メッセージ自動更新間隔（秒。0=標準3分、15/30/60）。 */
    public static volatile int messagePollSec;
    /** 食堂混雑度の詳細表示・手動更新（既定オン）。 */
    public static volatile boolean densityEnhanceEnabled = true;
    /** 食堂混雑度の自動更新間隔（秒。0=オフ、30/60）。 */
    public static volatile int densityPollSec;
    /** カスタムテーマカラーが有効か（既定オフ＝公式プリセットを使用）。 */
    public static volatile boolean customThemeEnabled;
    /** カスタムテーマカラー（不透明 ARGB、既定 #FFDD00）。プリセット復帰時も記憶保持する。 */
    public static volatile int customThemeColor = 0xFFFFDD00;
    /** カスタムカラーが一度でも保存されているか。 */
    public static volatile boolean hasSavedCustomColor;

    public static boolean get(Context ctx, String key, boolean def) {
        if (ctx == null) {
            return def;
        }
        return ctx.getSharedPreferences(FILE, 0).getBoolean(key, def);
    }

    /**
     * キーごとの既定値。裏機能 (時間外チェックイン / 自動チェックイン)、他アプリから画面を開く要求の
     * 受け付け、デバッグ用の push ログは既定 OFF、他 (強制更新スキップ含む) は既定 ON。
     */
    public static boolean defaultOf(String key) {
        return !(KEY_OPEN_CHECKIN.equals(key)
                || KEY_CHECKIN.equals(key)
                || KEY_AUTO_CHECKIN.equals(key)
                || KEY_PUSH_DEBUG.equals(key));
    }

    public static void load(Context ctx) {
        if (ctx == null) {
            return;
        }
        SharedPreferences sp = ctx.getSharedPreferences(FILE, 0);
        toastEnabled = sp.getBoolean(KEY_TOAST, defaultOf(KEY_TOAST));
        loadingEnabled = sp.getBoolean(KEY_LOADING, defaultOf(KEY_LOADING));
        telemetryOff = sp.getBoolean(KEY_TELEMETRY, defaultOf(KEY_TELEMETRY));
        forceUpdateSkip = sp.getBoolean(KEY_FORCE_UPDATE, defaultOf(KEY_FORCE_UPDATE));
        splashNoWait = sp.getBoolean(KEY_SPLASH_NO_WAIT, defaultOf(KEY_SPLASH_NO_WAIT));
        throttleTabUpdateCheck = sp.getBoolean(KEY_THROTTLE_UPDATE, defaultOf(KEY_THROTTLE_UPDATE));
        uiDelaySkip = sp.getBoolean(KEY_UI_DELAY_SKIP, defaultOf(KEY_UI_DELAY_SKIP));
        openCheckinEnabled = sp.getBoolean(KEY_OPEN_CHECKIN, defaultOf(KEY_OPEN_CHECKIN));
        checkinEnabled = sp.getBoolean(KEY_CHECKIN, defaultOf(KEY_CHECKIN));
        autoCheckinEnabled = sp.getBoolean(KEY_AUTO_CHECKIN, defaultOf(KEY_AUTO_CHECKIN));
        darkMode = sp.getInt(KEY_DARK_MODE, 0);
        webViewDarkEnabled = sp.getBoolean(KEY_WEBVIEW_DARK, defaultOf(KEY_WEBVIEW_DARK));
        webViewBackEnabled = sp.getBoolean(KEY_WEBVIEW_BACK, defaultOf(KEY_WEBVIEW_BACK));
        noticeCopyEnabled = sp.getBoolean(KEY_NOTICE_COPY, defaultOf(KEY_NOTICE_COPY));
        pdfShareEnabled = sp.getBoolean(KEY_PDF_SHARE, defaultOf(KEY_PDF_SHARE));
        int tab = sp.getInt(KEY_START_TAB, 0);
        startTab = (tab >= 0 && tab <= 4) ? tab : 0;
        shortcutsEnabled = sp.getBoolean(KEY_SHORTCUTS, defaultOf(KEY_SHORTCUTS));
        messageDraftEnabled = sp.getBoolean(KEY_MESSAGE_DRAFT, defaultOf(KEY_MESSAGE_DRAFT));
        int pollSec = sp.getInt(KEY_MESSAGE_POLL_SEC, 0);
        messagePollSec = (pollSec == 15 || pollSec == 30 || pollSec == 60) ? pollSec : 0;
        densityEnhanceEnabled = sp.getBoolean(KEY_DENSITY_ENHANCE, defaultOf(KEY_DENSITY_ENHANCE));
        int dPoll = sp.getInt(KEY_DENSITY_POLL_SEC, 0);
        densityPollSec = (dPoll == 30 || dPoll == 60) ? dPoll : 0;
        customThemeEnabled = sp.getBoolean(KEY_THEME_CUSTOM_ENABLED, false);
        hasSavedCustomColor = sp.contains(KEY_THEME_CUSTOM_COLOR);
        customThemeColor = 0xFF000000 | sp.getInt(KEY_THEME_CUSTOM_COLOR, 0xFFFFDD00);
    }

    /** カスタムテーマカラーを保存して有効化する。 */
    public static void setCustomThemeColor(Context ctx, int color) {
        if (ctx == null) {
            return;
        }
        int opaque = 0xFF000000 | color;
        ctx.getSharedPreferences(FILE, 0)
                .edit()
                .putInt(KEY_THEME_CUSTOM_COLOR, opaque)
                .putBoolean(KEY_THEME_CUSTOM_ENABLED, true)
                .commit();
        load(ctx);
    }

    /** カスタムテーマカラーの有効/無効を切り替える（保存済みの色自体は保持）。 */
    public static void setCustomThemeEnabled(Context ctx, boolean enabled) {
        if (ctx == null) {
            return;
        }
        ctx.getSharedPreferences(FILE, 0)
                .edit()
                .putBoolean(KEY_THEME_CUSTOM_ENABLED, enabled)
                .commit();
        load(ctx);
    }

    public static int getInt(Context ctx, String key, int def) {
        if (ctx == null) {
            return def;
        }
        return ctx.getSharedPreferences(FILE, 0).getInt(key, def);
    }

    /**
     * int 設定を保存する。{@code commit()} で同期書き込みするのは、直後に
     * プロセスが落ちても値が残っている必要があるクラッシュガードでも使うため。
     */
    public static void setInt(Context ctx, String key, int value) {
        if (ctx == null) {
            return;
        }
        ctx.getSharedPreferences(FILE, 0).edit().putInt(key, value).commit();
        load(ctx);
    }

    public static void set(Context ctx, String key, boolean value) {
        if (ctx == null) {
            return;
        }
        ctx.getSharedPreferences(FILE, 0).edit().putBoolean(key, value).apply();
        load(ctx);
    }
}
