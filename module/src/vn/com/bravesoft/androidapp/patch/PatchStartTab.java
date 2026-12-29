package vn.com.bravesoft.androidapp.patch;

import android.os.SystemClock;
import androidx.fragment.app.Fragment;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.util.WeakHashMap;

/**
 * 起動時の既定タブおよび Intent／ランチャーショートカットからのタブ指定を
 * {@code MainTabHostFragment.init} へ適用する。
 */
public final class PatchStartTab {

    static final int TAB_HOME = 0;
    static final int TAB_MEAL = 1;
    static final int TAB_MESSAGE = 2;
    static final int TAB_OVERNIGHT = 3;
    static final int TAB_MENU = 4;

    private static final long REQUEST_TTL_MS = 30_000L;
    private static final WeakHashMap<Fragment, Boolean> APPLIED = new WeakHashMap<>();

    private static int pendingTab = -1;
    private static long pendingUntil;

    private PatchStartTab() {}

    /** {@code domico_patch_open} のタブ値を下部タブ番号 (0..4) へ変換する。非対応は -1。 */
    static int tabIndexOf(String value) {
        if (value == null) {
            return -1;
        }
        switch (value) {
            case "home":
                return TAB_HOME;
            case "meal":
                return TAB_MEAL;
            case "message":
                return TAB_MESSAGE;
            case "overnight":
                return TAB_OVERNIGHT;
            case "menu":
                return TAB_MENU;
            default:
                return -1;
        }
    }

    /** 次の {@code MainTabHostFragment.init} で開くタブを予約する。 */
    static void requestTab(int tabIndex) {
        if (tabIndex < TAB_HOME || tabIndex > TAB_MENU) {
            return;
        }
        pendingTab = tabIndex;
        pendingUntil = SystemClock.elapsedRealtime() + REQUEST_TTL_MS;
    }

    static void clearPending() {
        pendingTab = -1;
        pendingUntil = 0L;
    }

    private static int consumePendingTab() {
        if (pendingTab < 0 || pendingUntil == 0L) {
            return -1;
        }
        if (SystemClock.elapsedRealtime() > pendingUntil) {
            clearPending();
            return -1;
        }
        int tab = pendingTab;
        clearPending();
        return tab;
    }

    /**
     * {@code MainTabHostFragment.init} の {@code mSelectedTab} 読み出し直前から呼ばれる。
     * ショートカット／Intent 要求が最優先。それ以外は公式通知の遷移先が無い初回表示時のみ既定タブを入れる。
     */
    public static void apply(Fragment tabHost) {
        if (tabHost == null) {
            return;
        }
        try {
            int reqTab = consumePendingTab();
            if (APPLIED.containsKey(tabHost) && reqTab < 0) {
                return;
            }
            APPLIED.put(tabHost, Boolean.TRUE);

            Class<?> cls = tabHost.getClass();
            Field selectedField = cls.getDeclaredField("mSelectedTab");
            selectedField.setAccessible(true);

            int targetTab = -1;
            if (reqTab >= TAB_HOME && reqTab <= TAB_MENU) {
                targetTab = reqTab;
            } else {
                Object existingSelected = selectedField.get(tabHost);
                Object noticeId = invokeNoArg(cls, tabHost, "getMNoticeId");
                Object surveyId = invokeNoArg(cls, tabHost, "getMSurveyId");
                if (existingSelected == null && noticeId == null && surveyId == null) {
                    int defTab = PatchPrefs.startTab;
                    if (defTab >= TAB_MEAL && defTab <= TAB_MENU) {
                        targetTab = defTab;
                    }
                }
            }
            if (targetTab >= TAB_HOME && targetTab <= TAB_MENU) {
                selectedField.set(tabHost, Integer.valueOf(targetTab));
            }
        } catch (Throwable ignored) {
            // 公式のホームタブ起動処理を壊さない。
        }
    }

    private static Object invokeNoArg(Class<?> cls, Object target, String methodName) {
        try {
            Method m = cls.getDeclaredMethod(methodName);
            m.setAccessible(true);
            return m.invoke(target);
        } catch (Throwable ignored) {
            return null;
        }
    }
}
