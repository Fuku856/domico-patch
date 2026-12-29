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

import java.lang.reflect.Method;

import vn.com.bravesoft.androidapp.model.MenuForDayDTO;
import vn.com.bravesoft.androidapp.ui.CheckInCompletedDialog;

/**
 * Intent の extra ({@code domico_patch_open}) で、公式のチェックイン画面・完了画面・下部各タブを直接開く。
 *
 * <p>受け付ける値は 7 つ。
 * <ul>
 *   <li>{@code checkin_completed} (チェックインを API で送った後): サーバーが「予約あり・
 *       チェックイン済み」と返したときだけ完了画面 ({@code CheckInCompletedDialog}) を開く。</li>
 *   <li>{@code checkin}: 予約があれば、チェックイン済みなら完了画面、未チェックインなら
 *       ホームのチェックインボタンを押したのと同じ処理を呼ぶ。時間外は設定の
 *       「時間外チェックイン」がオンのときだけ。</li>
 *   <li>{@code home} / {@code meal} / {@code message} / {@code overnight} / {@code menu}:
 *       対応する下部タブを直接開く。</li>
 * </ul>
 *
 * <p>認可は「Domico Menu からチェックイン画面を開く」({@code open_checkin_intent}) がオンの場合、
 * または {@link PatchShortcuts} が発行したインストール固有トークン一致かつショートカット設定が
 * オンの場合のみ通す。予約 ID も状態も Intent からは受け取らない。完了画面は食堂で係の人に見せる
 * 証明なので、呼び出し側の指定で未チェックインの画面を出せる形にはしない。どちらの値でも、Intent だけで
 * チェックインが送られることはない (送信にはユーザーの操作が要る)。
 */
public final class PatchOpenCheckin {

    static final String EXTRA_OPEN = "domico_patch_open";
    static final String VALUE_CHECKIN_COMPLETED = "checkin_completed";
    static final String VALUE_CHECKIN = "checkin";

    private static final String TAG = "domico-patch";
    private static final String MAIN_ACTIVITY = "vn.com.bravesoft.androidapp.MainActivity";
    private static final String DIALOG_TAG = "CheckInCompletedDialog";
    private static final String CHECKIN_DIALOG_TAG = "CheckInDialog";

    /**
     * 要求の有効時間。未ログインや通信失敗で献立が届かなかった要求が、
     * 後の画面更新で突然ダイアログを出さないように切る。
     */
    private static final long REQUEST_TTL_MS = 30_000L;

    /** 要求の期限 ({@link SystemClock#elapsedRealtime()} 基準)。0 は要求なし。 */
    private static long pendingUntil;
    /** 要求の値が {@code checkin} か。{@code pendingUntil} が 0 でない間だけ意味を持つ。 */
    private static boolean pendingWantsScreen;
    /** 要求がランチャーショートカット由来か。実行時の設定再検証に使う。 */
    private static boolean pendingFromShortcut;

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
            if (intent != null
                    && (intent.getFlags() & Intent.FLAG_ACTIVITY_LAUNCHED_FROM_HISTORY) != 0) {
                pendingUntil = 0L;
                pendingFromShortcut = false;
                PatchStartTab.clearPending();
                return;
            }
            boolean fromShortcut = PatchShortcuts.isValidShortcutIntent(activity, intent);
            if (!(PatchPrefs.openCheckinEnabled || fromShortcut) || !isRequest(intent)) {
                pendingUntil = 0L;
                pendingFromShortcut = false;
                PatchStartTab.clearPending();
                return;
            }
            String value = intent.getStringExtra(EXTRA_OPEN);
            // 同じ Intent で二度開かないように消費する
            intent.removeExtra(EXTRA_OPEN);
            intent.removeExtra(PatchShortcuts.EXTRA_SHORTCUT_TOKEN);
            int tabIndex = PatchStartTab.tabIndexOf(value);
            if (tabIndex >= 0) {
                pendingUntil = 0L;
                pendingFromShortcut = false;
                PatchStartTab.requestTab(tabIndex);
                Log.i(TAG, "open tab: requested (tab=" + tabIndex + ")");
                return;
            }
            pendingWantsScreen = VALUE_CHECKIN.equals(value);
            pendingFromShortcut = fromShortcut;
            pendingUntil = SystemClock.elapsedRealtime() + REQUEST_TTL_MS;
            // 既定の起動タブが別タブでもチェックイン画面を確実に開けるようホームタブを強制選択する
            PatchStartTab.requestTab(PatchStartTab.TAB_HOME);
            Log.i(TAG, "open check-in: requested (screen=" + pendingWantsScreen + ")");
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
            if (!isAuthorized(activity, intent) || !isRequest(intent)) {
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
                pendingFromShortcut = false;
                return;
            }
            // 画面が使えない間は要求を残し、次の応答で開く
            if (home == null || dto == null || !home.isAdded() || home.isStateSaved()) {
                return;
            }
            pendingUntil = 0L;
            boolean fromShortcut = pendingFromShortcut;
            pendingFromShortcut = false;
            if (!(PatchPrefs.openCheckinEnabled || (fromShortcut && PatchPrefs.shortcutsEnabled))) {
                return;
            }
            Integer reservationId = dto.getReservationId();
            int action = PatchOpenCheckinRule.decide(pendingWantsScreen, dto.isReserved(),
                    reservationId, dto.getCheckIn(), dto.isCheckInTime(),
                    PatchPrefs.checkinEnabled,
                    reservationId != null
                            && PatchNotify.isAwaitingResultOf(reservationId.intValue()));
            switch (action) {
                case PatchOpenCheckinRule.SHOW_COMPLETED:
                    showCompleted(home, reservationId.intValue());
                    break;
                case PatchOpenCheckinRule.PRESS_BUTTON:
                    pressCheckInButton(home, dto);
                    break;
                case PatchOpenCheckinRule.NOT_RESERVED:
                    toast(home, "この食事は予約されていません");
                    break;
                case PatchOpenCheckinRule.NOT_COMPLETED:
                    toast(home, "チェックインはまだ完了していません");
                    break;
                case PatchOpenCheckinRule.AUTO_SENT:
                    toast(home, "自動チェックインを送信しました。結果を確認しています");
                    break;
                case PatchOpenCheckinRule.OUT_OF_TIME_OFF:
                    toast(home, "時間外チェックインがオフになっています");
                    break;
                default:
                    toast(home, "チェックインできる状態ではありません");
                    break;
            }
        } catch (Throwable t) {
            // 公式のホーム描画の途中なので、失敗しても止めない
            Log.w(TAG, "open check-in: onMenuForDay failed", t);
        }
    }

    private static void showCompleted(Fragment home, int reservationId) {
        FragmentManager fm = home.getChildFragmentManager();
        if (fm.findFragmentByTag(DIALOG_TAG) != null) {
            return;
        }
        CheckInCompletedDialog.Companion
                .newInstance(reservationId)
                .show(fm, DIALOG_TAG);
        Log.i(TAG, "open check-in: completed dialog shown");
    }

    /**
     * ホームのチェックインボタンと同じ {@code HomeFragment.checkInAction} を呼ぶ。
     * 時間内なら公式の {@code CheckInDialog} が、成功後に完了画面へ進むコールバック付きで開く。
     * 時間外はパッチが入れた確認ゲート ({@code PatchCheckIn.confirmOutOfTime}) を通る。
     * private なので反射で呼ぶ。メソッドがあることはビルド時に patch_smali.py が確かめる。
     */
    private static void pressCheckInButton(Fragment home, MenuForDayDTO dto) {
        if (home.getChildFragmentManager().findFragmentByTag(CHECKIN_DIALOG_TAG) != null) {
            return;
        }
        try {
            Method action = home.getClass().getDeclaredMethod("checkInAction", MenuForDayDTO.class);
            action.setAccessible(true);
            action.invoke(home, dto);
            Log.i(TAG, "open check-in: check-in action invoked");
        } catch (Throwable t) {
            // 黙って終わると、利用者には設定の問題か不具合か分からない
            Log.w(TAG, "open check-in: check-in action failed", t);
            toast(home, "チェックイン画面を開けませんでした");
        }
    }

    private static void toast(Fragment home, String message) {
        Context ctx = home.getContext();
        if (ctx != null) {
            Toast.makeText(ctx, message, Toast.LENGTH_LONG).show();
        }
        Log.i(TAG, "open check-in: " + message);
    }

    private static boolean isAuthorized(Context ctx, Intent intent) {
        return PatchPrefs.openCheckinEnabled || PatchShortcuts.isValidShortcutIntent(ctx, intent);
    }

    private static boolean isRequest(Intent intent) {
        if (intent == null) {
            return false;
        }
        String value = intent.getStringExtra(EXTRA_OPEN);
        return VALUE_CHECKIN_COMPLETED.equals(value)
                || VALUE_CHECKIN.equals(value)
                || PatchStartTab.tabIndexOf(value) >= 0;
    }
}
