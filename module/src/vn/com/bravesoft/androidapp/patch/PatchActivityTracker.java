package vn.com.bravesoft.androidapp.patch;

import android.app.Activity;
import android.app.Application;
import android.os.Bundle;

/**
 * 現在表示中の Activity を {@link PatchLoadingState} と {@link PatchDarkMode} に伝えるトラッカ。
 * 送信中の入力ガードを正しいウィンドウへ貼るため、またダークモードを復帰時に
 * 再適用するために必要。
 */
public final class PatchActivityTracker implements Application.ActivityLifecycleCallbacks {

    @Override
    public void onActivityCreated(Activity activity, Bundle savedInstanceState) {
        PatchOpenCheckin.onActivityCreated(activity, savedInstanceState);
    }

    @Override
    public void onActivityStarted(Activity activity) {
    }

    @Override
    public void onActivityResumed(Activity activity) {
        PatchLoadingState.setActivity(activity);
        PatchDarkMode.onActivityResumed(activity);
        PatchThemeColor.setTopActivity(activity);
    }

    @Override
    public void onActivityPaused(Activity activity) {
    }

    @Override
    public void onActivityStopped(Activity activity) {
    }

    @Override
    public void onActivitySaveInstanceState(Activity activity, Bundle outState) {
    }

    @Override
    public void onActivityDestroyed(Activity activity) {
    }
}
