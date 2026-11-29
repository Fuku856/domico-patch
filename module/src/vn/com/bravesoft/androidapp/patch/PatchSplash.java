package vn.com.bravesoft.androidapp.patch;

/**
 * 起動画面 ({@code SplashFragment}) の固定待機を省略する。
 *
 * <p>{@code SplashFragment} は {@code MainActivity} が更新確認 ({@code GET v1/settings})
 * の応答後に投げる {@code CheckUpdateEvent} / {@code PassUpdateEvent} を受けると、
 * {@code handler.postDelayed(runnable, 1000L)} で 1 秒待ってから {@code processUI()}
 * (トークン更新 → ホーム / ログイン遷移) へ進む。この 1 秒は機能上の意味がない。
 *
 * <p>{@code patch_smali.py} が各 {@code postDelayed} の直前で {@link #delay(long)} を挟み、
 * 遅延値だけを差し替える。遷移トリガー (イベント受信 → {@code postDelayed}) は公式のまま
 * 残すので、{@code onStop} の {@code removeCallbacks} による取り消しや
 * {@code checkPushMessage} 経路はそのまま動く。
 */
public final class PatchSplash {

    private PatchSplash() {
    }

    /**
     * {@code SplashFragment} の {@code postDelayed} に渡す遅延値を返す。
     *
     * @param original 公式コードが渡そうとしていた遅延 (ms)
     * @return 設定 ON なら {@code 0}、OFF なら {@code original}
     */
    public static long delay(long original) {
        try {
            return PatchPrefs.splashNoWait ? 0L : original;
        } catch (Throwable ignored) {
            return original;
        }
    }
}
