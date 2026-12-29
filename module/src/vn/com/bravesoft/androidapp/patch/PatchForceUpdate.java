package vn.com.bravesoft.androidapp.patch;

import android.app.Activity;
import android.content.Context;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.widget.Toast;

import org.greenrobot.eventbus.EventBus;

import vn.com.bravesoft.androidapp.event.PassUpdateEvent;
import vn.com.bravesoft.androidapp.model.ForceUpdateDTO;

/**
 * 公式アプリの強制アップデートダイアログをスキップし、控えめに通知する。
 *
 * <p>{@code domico-patch} 版は再署名されているため Google Play からの直接更新が
 * できない。公式サーバー ({@code GET v1/settings}) が強制アップデートを要求した際に
 * そのままキャンセル不可のダイアログを出すと、Play ストアへ飛ばされて
 * {@code MainActivity.finish()} され、アプリが操作不能になる。
 *
 * <p>また {@code SplashFragment} は {@code MainActivity} が更新確認後に投げる
 * {@code CheckUpdateEvent} / {@code PassUpdateEvent} を待って画面遷移するため、
 * {@code AppModelView.forceUpdate()} 自体を止めるとスプラッシュ画面で停止する。
 * そこで {@code MainActivity} の {@code onForceUpdateApp} 観測メソッド内で
 * バージョン比較が成立した直後に {@link #shouldSkip(Activity, ForceUpdateDTO)} を呼び、
 * スキップ有効時は公式の通常通過パスへジャンプさせてイベント配信を維持する。
 */
public final class PatchForceUpdate {

    /** タブ切替ごとの更新確認 (ForceUpdateEvent) を間引く最小間隔 (15 分)。 */
    static final long THROTTLE_WINDOW_MS = 15L * 60L * 1000L;

    private static final Handler MAIN = new Handler(Looper.getMainLooper());

    /** 現プロセス内で検知した強制要求先の公式バージョン文字列 (未検知時は null)。 */
    private static volatile String detectedVersion;

    /** 現プロセス内で控えめな Toast 通知を既に出したかどうか。 */
    private static volatile boolean toastShown;

    /** 前回 v1/settings の更新確認を通した時刻 (elapsedRealtime, 0 は未確認)。 */
    private static volatile long lastCheckElapsedMs;

    private PatchForceUpdate() {
    }

    /**
     * 強制アップデート判定成立時に {@code MainActivity} から呼ばれるゲート。
     *
     * @return {@code true} なら公式ダイアログを出さず通常通過パスへ合流させる。
     *         {@code false} なら公式の強制アップデートダイアログを表示させる。
     */
    public static boolean shouldSkip(Activity activity, ForceUpdateDTO dto) {
        try {
            String ver = null;
            if (dto != null) {
                String raw = dto.getAndroidVersion();
                if (raw != null) {
                    String trimmed = raw.trim();
                    if (!trimmed.isEmpty()) {
                        ver = trimmed;
                    }
                }
            }
            if (ver != null) {
                detectedVersion = ver;
            }
            if (!PatchPrefs.forceUpdateSkip) {
                return false;
            }
            if (!toastShown && activity != null && !activity.isFinishing()) {
                toastShown = true;
                Context ctx = activity.getApplicationContext();
                if (ctx == null) {
                    ctx = activity;
                }
                String msg = (ver != null)
                        ? "公式アプリの新バージョン (v" + ver + ") が公開されています（強制更新をスキップ中）"
                        : "公式アプリの新バージョンが公開されています（強制更新をスキップ中）";
                Toast.makeText(ctx, msg, Toast.LENGTH_SHORT).show();
            }
            return true;
        } catch (Throwable ignored) {
            // 通知表示等で失敗しても、設定が ON であれば操作不能回避を優先する。
            return PatchPrefs.forceUpdateSkip;
        }
    }

    /**
     * 現プロセス内で強制アップデート要求を検知していれば、その公式バージョン名を返す。
     * 未検知時は {@code null}。
     */
    public static String getDetectedVersion() {
        return detectedVersion;
    }

    /**
     * {@code MainActivity} の {@code ForceUpdateDTO} 観測メソッドで、通信成功かつ
     * 強制更新ダイアログで止まらず通常通過が確定した直前に時刻を記録する。
     * オフライン失敗時や強制更新ブロック時に誤って間引き状態にしないための配置。
     */
    public static void markChecked() {
        lastCheckElapsedMs = SystemClock.elapsedRealtime();
    }

    /**
     * {@code MainActivity.onForceUpdateEvent()}（下部タブ切替等）を間引くべきか判定する。
     *
     * @return {@code true} なら {@code forceUpdate()} 通信をスキップする。
     */
    public static boolean shouldThrottleEvent() {
        long now = SystemClock.elapsedRealtime();
        long last = lastCheckElapsedMs;
        if (PatchPrefs.throttleTabUpdateCheck
                && last > 0L
                && now >= last
                && (now - last) < THROTTLE_WINDOW_MS) {
            // openTab() の commit() → Fragment.onStart() より先に同期送信すると
            // MealAppFragment の初回チュートリアル等が未登録で取り逃がすため次フレームへ遅延させる。
            MAIN.post(() -> {
                try {
                    EventBus.getDefault().post(new PassUpdateEvent(true));
                } catch (Throwable ignored) {
                }
            });
            return true;
        }
        // 実際の v1/settings 応答が成功して通過したときだけ markChecked() で記録する。
        return false;
    }
}
