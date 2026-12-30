package vn.com.bravesoft.androidapp.patch;

/**
 * 画面操作時に公式が入れる固定 {@code Handler.postDelayed} 待機を短縮する。
 */
public final class PatchDelay {

    /**
     * 外泊届一覧の無限スクロール読み込み待機（公式 1000ms -&gt; 50ms）。
     * 直前の addLoadingView() / smoothScrollToPosition() のレイアウト反映を 1〜2 フレーム待つ。
     */
    static final long OVERNIGHT_SCROLL_DELAY_MS = 50L;
    /** 食事画面のページスワイプ後カレンダー同期待機（公式 600ms -&gt; 100ms）。 */
    static final long MEAL_PAGE_DELAY_MS = 100L;

    private PatchDelay() {
    }

    /** 外泊届一覧の無限スクロール読み込み遅延を返す。 */
    public static long overnightScrollDelay(long officialMs) {
        return PatchPrefs.uiDelaySkip
                ? Math.max(0L, Math.min(officialMs, OVERNIGHT_SCROLL_DELAY_MS))
                : officialMs;
    }

    /** 食事画面のページ切替後カレンダー同期遅延を返す。 */
    public static long mealPageDelay(long officialMs) {
        return PatchPrefs.uiDelaySkip
                ? Math.max(0L, Math.min(officialMs, MEAL_PAGE_DELAY_MS))
                : officialMs;
    }
}
