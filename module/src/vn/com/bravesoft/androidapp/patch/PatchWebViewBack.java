package vn.com.bravesoft.androidapp.patch;

import android.app.Activity;
import android.util.Log;
import android.view.View;
import android.view.ViewGroup;
import android.view.Window;
import android.webkit.WebView;

import java.util.ArrayList;
import java.util.List;

/**
 * アプリ内ブラウザ（{@code WebViewFragment}）やお知らせ詳細の HTML 表示
 * （{@code NoticeDetailFragment}）で、ページ履歴がある間は端末の「戻る」操作で
 * 前のページへ戻るようにする。
 *
 * <p>{@link View#isShown()} で実際に表示中の {@link WebView} のみを対象とするため、
 * お知らせ詳細が通常テキスト表示中のときは {@code webViewContainer} が {@code GONE}
 * となり誤作動しない。
 */
public final class PatchWebViewBack {

    private static final String TAG = "domico-patch";

    private PatchWebViewBack() {
    }

    /**
     * 表示中の {@link WebView} に戻れる履歴があれば {@link WebView#goBack()} を実行し
     * {@code true} を返す。対象が無い・設定 OFF・失敗時は {@code false}。
     */
    public static boolean handleBack(Activity activity) {
        if (!PatchPrefs.webViewBackEnabled || activity == null) {
            return false;
        }
        try {
            Window window = activity.getWindow();
            View decor = window == null ? null : window.peekDecorView();
            if (decor == null) {
                return false;
            }
            List<WebView> visible = new ArrayList<>();
            collectVisibleWebViews(decor, visible);
            // 複数見つかる場合はツリー後方（手前側）を優先する。
            for (int i = visible.size() - 1; i >= 0; i--) {
                WebView wv = visible.get(i);
                if (wv.canGoBack()) {
                    wv.goBack();
                    return true;
                }
            }
        } catch (Throwable t) {
            Log.w(TAG, "PatchWebViewBack.handleBack failed", t);
        }
        return false;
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
