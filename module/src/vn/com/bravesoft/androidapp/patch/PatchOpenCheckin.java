package vn.com.bravesoft.androidapp.patch;

import android.app.Activity;
import android.content.Context;
import android.content.Intent;
import android.os.Bundle;
import android.os.SystemClock;
import android.util.Log;
import android.widget.Toast;

import androidx.fragment.app.Fragment;
import androidx.fragment.app.FragmentManager;

import vn.com.bravesoft.androidapp.model.MenuForDayDTO;
import vn.com.bravesoft.androidapp.ui.CheckInCompletedDialog;

/**
 * Intent の extra で、公式のチェックイン完了画面 ({@code CheckInCompletedDialog}) を直接開く。
 *
 * <p>別アプリ (チェックインを API で送った側) が {@code MainActivity} を
 * {@code domico_patch_open=checkin_completed} 付きで起動すると、ホームが今日の献立を
 * サーバーから取り直したときに完了画面を開く。
 *
 * <p>開くのはサーバーが「予約あり・チェックイン済み」と返したときだけ。予約 ID も状態も
 * Intent からは受け取らない。完了画面は食堂で係の人に見せる証明なので、呼び出し側の
 * 指定で未チェックインの画面を出せる形にはしない。
 */
public final class PatchOpenCheckin {

    static final String EXTRA_OPEN = "domico_patch_open";
    static final String VALUE_CHECKIN_COMPLETED = "checkin_completed";

    private static final String TAG = "domico-patch";
    private static final String MAIN_ACTIVITY = "vn.com.bravesoft.androidapp.MainActivity";
    private static final String DIALOG_TAG = "CheckInCompletedDialog";

    /**
     * 要求の有効時間。未ログインや通信失敗で献立が届かなかった要求が、
     * 後の画面更新で突然ダイアログを出さないように切る。
     */
    private static final long REQUEST_TTL_MS = 30_000L;

    /** 要求の期限 ({@link SystemClock#elapsedRealtime()} 基準)。0 は要求なし。 */
    private static long pendingUntil;

    private PatchOpenCheckin() {
    }

    /**
     * {@link PatchActivityTracker} から呼ぶ。起動 Intent の要求を取り込む。
     * 再生成 (savedInstanceState あり) と、最近のアプリ履歴からの起動は対象外。
     */
    static void onActivityCreated(Activity activity, Bundle savedInstanceState) {
        try {
            if (savedInstanceState != null || !MAIN_ACTIVITY.equals(activity.getClass().getName())) {
                return;
            }
            Intent intent = activity.getIntent();
            if (!isRequest(intent)
                    || (intent.getFlags() & Intent.FLAG_ACTIVITY_LAUNCHED_FROM_HISTORY) != 0) {
                return;
            }
            // 同じ Intent で二度開かないように消費する
            intent.removeExtra(EXTRA_OPEN);
            pendingUntil = SystemClock.elapsedRealtime() + REQUEST_TTL_MS;
            Log.i(TAG, "open check-in: requested");
        } catch (Throwable t) {
            Log.w(TAG, "open check-in: onActivityCreated failed", t);
        }
    }

    /**
     * {@code MainActivity.onNewIntent} から呼ぶ。起動中のアプリに要求が届いた場合は、
     * タスクを作り直して通常の起動経路を通す。ホームが表示中でなくても、また
     * 画面に残っている古い献立データに頼らずに、取り直した状態で判定できる。
     */
    public static void onNewIntent(Activity activity, Intent intent) {
        try {
            if (!PatchPrefs.openCheckinEnabled || !isRequest(intent)) {
                return;
            }
            Intent restart = new Intent(intent);
            restart.setClass(activity, activity.getClass());
            // addFlags だと SINGLE_TOP が残り、onNewIntent を繰り返しうるので置き換える
            restart.setFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TASK);
            activity.startActivity(restart);
        } catch (Throwable t) {
            Log.w(TAG, "open check-in: onNewIntent failed", t);
        }
    }

    /**
     * ホームがサーバーから今日の献立を受け取った直後に呼ぶ
     * ({@code HomeFragment} の {@code onGetMenuForDaySuccess} 観測ラムダ)。
     */
    public static void onMenuForDay(Fragment home, MenuForDayDTO dto) {
        try {
            if (pendingUntil == 0L) {
                return;
            }
            if (SystemClock.elapsedRealtime() > pendingUntil) {
                pendingUntil = 0L;
                return;
            }
            // 画面が使えない間は要求を残し、次の応答で開く
            if (home == null || dto == null || !home.isAdded() || home.isStateSaved()) {
                return;
            }
            pendingUntil = 0L;
            if (!PatchPrefs.openCheckinEnabled) {
                return;
            }
            Integer checkIn = dto.getCheckIn();
            Integer reservationId = dto.getReservationId();
            if (!dto.isReserved() || checkIn == null || checkIn.intValue() != 1
                    || reservationId == null) {
                Context ctx = home.getContext();
                if (ctx != null) {
                    Toast.makeText(ctx, "チェックインはまだ完了していません", Toast.LENGTH_LONG).show();
                }
                Log.i(TAG, "open check-in: not checked in");
                return;
            }
            FragmentManager fm = home.getChildFragmentManager();
            if (fm.findFragmentByTag(DIALOG_TAG) != null) {
                return;
            }
            CheckInCompletedDialog.Companion
                    .newInstance(reservationId.intValue())
                    .show(fm, DIALOG_TAG);
            Log.i(TAG, "open check-in: dialog shown");
        } catch (Throwable t) {
            // 公式のホーム描画の途中なので、失敗しても止めない
            Log.w(TAG, "open check-in: onMenuForDay failed", t);
        }
    }

    private static boolean isRequest(Intent intent) {
        return intent != null && VALUE_CHECKIN_COMPLETED.equals(intent.getStringExtra(EXTRA_OPEN));
    }
}
