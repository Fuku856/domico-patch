package vn.com.bravesoft.androidapp.patch;

import android.app.Activity;
import android.os.SystemClock;
import android.util.Log;
import android.view.View;
import android.view.ViewGroup;
import android.view.Window;
import android.webkit.WebView;

import androidx.fragment.app.Fragment;
import androidx.fragment.app.FragmentActivity;
import androidx.fragment.app.FragmentManager;

import java.lang.ref.WeakReference;
import java.util.ArrayList;
import java.util.List;

/**
 * アプリ内ブラウザ（{@code WebViewFragment}）やお知らせ詳細の HTML 表示
 * （{@code NoticeDetailFragment}）で、ページ履歴がある間は戻る操作（端末の戻るキー／
 * 画面左上の「←」ボタン）で前のページへ戻るようにする。
 *
 * <p>公式 {@code FragmentAggregator} は {@code addFragmentAnimation} で既存画面の上へ
 * 新画面を重ねるため、{@code DecorView} 全体を走査すると背後に隠れた WebView に誤爆する。
 * そこで {@link FragmentActivity} では最前面の可視 Fragment の View 配下だけを対象とする。
 * また自動リダイレクトで同じ URL へ押し戻されるページから抜けられるよう、直前の
 * {@code goBack()} から短時間に同一 URL のままなら画面を閉じる側へ譲る。
 */
public final class PatchWebViewBack {

    private static final String TAG = "domico-patch";
    /** 直前の goBack() からこの時間内に同一 URL が残っていればリダイレクトループとみなす。 */
    private static final long REDIRECT_ESCAPE_MS = 1_500L;

    private static WeakReference<WebView> sLastWebView;
    private static String sLastUrl;
    private static long sLastBackMs;

    private PatchWebViewBack() {
    }

    /**
     * 最前面画面の表示中 {@link WebView} に戻れる履歴があれば {@link WebView#goBack()} を実行し
     * {@code true} を返す。対象が無い・設定 OFF・ループ脱出・失敗時は {@code false}。
     */
    public static boolean handleBack(Activity activity) {
        if (!PatchPrefs.webViewBackEnabled || activity == null) {
            return false;
        }
        try {
            View scope = resolveSearchScope(activity);
            if (scope == null) {
                return false;
            }
            List<WebView> visible = new ArrayList<>();
            collectVisibleWebViews(scope, visible);
            // 複数見つかる場合はツリー後方（手前側）を優先する。
            for (int i = visible.size() - 1; i >= 0; i--) {
                WebView wv = visible.get(i);
                if (!wv.canGoBack()) {
                    continue;
                }
                String url = wv.getUrl();
                long now = SystemClock.elapsedRealtime();
                WebView prev = sLastWebView == null ? null : sLastWebView.get();
                if (prev == wv
                        && now - sLastBackMs <= REDIRECT_ESCAPE_MS
                        && url != null
                        && url.equals(sLastUrl)) {
                    clearLast();
                    return false;
                }
                sLastWebView = new WeakReference<>(wv);
                sLastUrl = url;
                sLastBackMs = now;
                wv.goBack();
                return true;
            }
        } catch (Throwable t) {
            Log.w(TAG, "PatchWebViewBack.handleBack failed", t);
        }
        return false;
    }

    private static void clearLast() {
        sLastWebView = null;
        sLastUrl = null;
        sLastBackMs = 0L;
    }

    /**
     * FragmentActivity では最前面の可視 Fragment の View を返す（背後の add 済み画面を除外）。
     * 取得できない場合のみ DecorView を返す。
     */
    private static View resolveSearchScope(Activity activity) {
        if (activity instanceof FragmentActivity) {
            Fragment top = findTopVisibleFragment(
                    ((FragmentActivity) activity).getSupportFragmentManager());
            return top == null ? null : top.getView();
        }
        Window window = activity.getWindow();
        return window == null ? null : window.peekDecorView();
    }

    private static Fragment findTopVisibleFragment(FragmentManager fm) {
        if (fm == null) {
            return null;
        }
        List<Fragment> fragments = fm.getFragments();
        if (fragments == null || fragments.isEmpty()) {
            return null;
        }
        for (int i = fragments.size() - 1; i >= 0; i--) {
            Fragment f = fragments.get(i);
            if (f == null || !f.isAdded() || !f.isVisible() || f.getView() == null) {
                continue;
            }
            Fragment child = findTopVisibleFragment(f.getChildFragmentManager());
            return child != null ? child : f;
        }
        return null;
    }

    private static void collectVisibleWebViews(View view, List<WebView> out) {
        if (view == null || view.getVisibility() != View.VISIBLE) {
            return;
        }
        if (view instanceof WebView) {
            if (view.isShown()) {
                out.add((WebView) view);
            }
            return;
        }
        if (view instanceof ViewGroup) {
            ViewGroup group = (ViewGroup) view;
            for (int i = 0; i < group.getChildCount(); i++) {
                collectVisibleWebViews(group.getChildAt(i), out);
            }
        }
    }
}
