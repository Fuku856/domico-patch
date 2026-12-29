package vn.com.bravesoft.androidapp.patch;

import android.graphics.Bitmap;
import android.net.http.SslError;
import android.os.Build;
import android.os.Looper;
import android.util.Log;
import android.webkit.SslErrorHandler;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebView;
import android.webkit.WebViewClient;

import java.util.ArrayList;
import java.util.List;
import java.util.WeakHashMap;

/**
 * WebView（お知らせ詳細の HTML 表示・アプリ内ブラウザ）向けのダークモード対応。
 *
 * <p>HWUI Force Dark は WebView の描画コンテンツを暗くできないため、公式の
 * {@link WebViewClient} を透過ラップしてページ読込時に {@code <style>} を注入する。
 * また HWUI Force Dark との二重反転を避けるため、登録時に
 * {@link WebView#setForceDarkAllowed(boolean)} を {@code false} に設定する。
 *
 * <p>すべてのパッチ処理は例外を握りつぶしてログに留め、公式のページ表示や
 * リンク遷移を壊さない。
 */
public final class PatchWebViewDark {

    private static final String TAG = "domico-patch";

    static final int COLOR_DARK_BG = 0xFF121212;
    static final int COLOR_LIGHT_BG = 0xFFFFFFFF;

    private static final String STYLE_ID = "domico-patch-dark";

    /**
     * 注入する CSS。img / video / picture / canvas / svg は反転しない。
     * お知らせ詳細などの白背景・黒文字ページを自然に暗転させる。
     */
    private static final String DARK_CSS =
            ":root{color-scheme:dark!important;}"
                    + "html,body{background-color:#121212!important;color:#e6e6e6!important;}"
                    + "body *{color:inherit;border-color:#333333!important;}"
                    + "div,section,article,main,header,footer,nav,aside,ul,ol,li,dl,dt,dd,"
                    + "table,thead,tbody,tfoot,tr,th,td,p,h1,h2,h3,h4,h5,h6,pre,code,blockquote{"
                    + "background-color:transparent!important;border-color:#333333!important;}"
                    + "table,th,td{border-color:#3a3a3a!important;}"
                    + "th{background-color:#1f1f1f!important;}"
                    + "pre,code{background-color:#1e1e1e!important;}"
                    + "a,a *{color:#8ab4f8!important;}"
                    + "a:visited,a:visited *{color:#c58af9!important;}"
                    + "input,textarea,select,button{"
                    + "background-color:#1e1e1e!important;color:#e6e6e6!important;"
                    + "border-color:#444444!important;}"
                    + "hr{border-color:#333333!important;background-color:#333333!important;}"
                    + "img,video,picture,canvas,svg{background-color:transparent!important;filter:none!important;}";

    private static final String JS_INJECT_DARK =
            "(function(){try{"
                    + "var id='" + STYLE_ID + "';"
                    + "var css=" + jsStringLiteral(DARK_CSS) + ";"
                    + "var s=document.getElementById(id);"
                    + "if(!s){s=document.createElement('style');s.id=id;s.type='text/css';"
                    + "var p=document.head||document.documentElement;if(!p)return;p.appendChild(s);}"
                    + "if(s.textContent!==css)s.textContent=css;"
                    + "}catch(e){}})();";

    private static final String JS_REMOVE_DARK =
            "(function(){try{"
                    + "var s=document.getElementById('" + STYLE_ID + "');"
                    + "if(s&&s.parentNode)s.parentNode.removeChild(s);"
                    + "}catch(e){}})();";

    /** 生成済み WebView の弱参照セット。設定変更時に即時反映する。 */
    private static final WeakHashMap<WebView, Boolean> sWebViews = new WeakHashMap<>();

    private PatchWebViewDark() {
    }

    /**
     * 公式が {@code WebView.setWebViewClient(delegate)} を呼ぶ直前に割り込み、
     * 登録・二重反転防止・初期背景色設定のうえでラップしたクライアントを返す。
     */
    public static WebViewClient wrap(WebView webView, WebViewClient delegate) {
        if (webView == null) {
            return delegate;
        }
        try {
            synchronized (sWebViews) {
                sWebViews.put(webView, Boolean.TRUE);
            }
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
                webView.setForceDarkAllowed(false);
            }
            webView.setBackgroundColor(isActive() ? COLOR_DARK_BG : COLOR_LIGHT_BG);
        } catch (Throwable t) {
            Log.w(TAG, "PatchWebViewDark.wrap failed", t);
        }
        if (delegate instanceof DarkWebViewClient) {
            return delegate;
        }
        return new DarkWebViewClient(delegate);
    }

    /** 現在の設定で WebView をダーク表示にすべきか。 */
    static boolean isActive() {
        return PatchPrefs.darkMode != PatchDarkMode.MODE_OFF
                && PatchPrefs.webViewDarkEnabled
                && PatchDarkMode.shouldDark();
    }

    /** 登録済みの全 WebView へ現在の設定を再適用する。 */
    public static void reapplyAll() {
        if (Looper.myLooper() != Looper.getMainLooper()) {
            PatchDarkMode.MAIN.post(PatchWebViewDark::reapplyAll);
            return;
        }
        List<WebView> targets;
        synchronized (sWebViews) {
            targets = new ArrayList<>(sWebViews.keySet());
        }
        boolean dark = isActive();
        for (WebView wv : targets) {
            if (wv != null) {
                applyTo(wv, dark);
            }
        }
    }

    static void applyTo(WebView webView) {
        applyTo(webView, isActive());
    }

    static void applyTo(WebView webView, boolean dark) {
        if (webView == null) {
            return;
        }
        try {
            webView.setBackgroundColor(dark ? COLOR_DARK_BG : COLOR_LIGHT_BG);
            webView.evaluateJavascript(dark ? JS_INJECT_DARK : JS_REMOVE_DARK, null);
        } catch (Throwable t) {
            Log.w(TAG, "PatchWebViewDark.applyTo failed", t);
        }
    }

    private static String jsStringLiteral(String s) {
        return "'" + s.replace("\\", "\\\\").replace("'", "\\'")
                .replace("\n", "\\n").replace("\r", "") + "'";
    }

    /** 公式 WebViewClient の全主要コールバックを委譲しつつ CSS を注入するラッパ。 */
    static final class DarkWebViewClient extends WebViewClient {

        private final WebViewClient delegate;

        DarkWebViewClient(WebViewClient delegate) {
            this.delegate = delegate;
        }

        @Override
        public void onPageStarted(WebView view, String url, Bitmap favicon) {
            if (delegate != null) {
                delegate.onPageStarted(view, url, favicon);
            } else {
                super.onPageStarted(view, url, favicon);
            }
            applyTo(view);
        }

        @Override
        public void onPageCommitVisible(WebView view, String url) {
            if (delegate != null) {
                delegate.onPageCommitVisible(view, url);
            } else {
                super.onPageCommitVisible(view, url);
            }
            applyTo(view);
        }

        @Override
        public void onPageFinished(WebView view, String url) {
            if (delegate != null) {
                delegate.onPageFinished(view, url);
            } else {
                super.onPageFinished(view, url);
            }
            applyTo(view);
        }

        @Override
        public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
            if (delegate != null) {
                return delegate.shouldOverrideUrlLoading(view, request);
            }
            return super.shouldOverrideUrlLoading(view, request);
        }

        @Override
        @SuppressWarnings("deprecation")
        public boolean shouldOverrideUrlLoading(WebView view, String url) {
            if (delegate != null) {
                return delegate.shouldOverrideUrlLoading(view, url);
            }
            return super.shouldOverrideUrlLoading(view, url);
        }

        @Override
        public void onReceivedError(
                WebView view, WebResourceRequest request, WebResourceError error) {
            if (delegate != null) {
                delegate.onReceivedError(view, request, error);
            } else {
                super.onReceivedError(view, request, error);
            }
        }

        @Override
        @SuppressWarnings("deprecation")
        public void onReceivedError(
                WebView view, int errorCode, String description, String failingUrl) {
            if (delegate != null) {
                delegate.onReceivedError(view, errorCode, description, failingUrl);
            } else {
                super.onReceivedError(view, errorCode, description, failingUrl);
            }
        }

        @Override
        public void onReceivedHttpError(
                WebView view, WebResourceRequest request, WebResourceResponse errorResponse) {
            if (delegate != null) {
                delegate.onReceivedHttpError(view, request, errorResponse);
            } else {
                super.onReceivedHttpError(view, request, errorResponse);
            }
        }

        @Override
        public void onReceivedSslError(WebView view, SslErrorHandler handler, SslError error) {
            if (delegate != null) {
                delegate.onReceivedSslError(view, handler, error);
            } else {
                super.onReceivedSslError(view, handler, error);
            }
        }

        @Override
        public WebResourceResponse shouldInterceptRequest(
                WebView view, WebResourceRequest request) {
            if (delegate != null) {
                return delegate.shouldInterceptRequest(view, request);
            }
            return super.shouldInterceptRequest(view, request);
        }

        @Override
        public void doUpdateVisitedHistory(WebView view, String url, boolean isReload) {
            if (delegate != null) {
                delegate.doUpdateVisitedHistory(view, url, isReload);
            } else {
                super.doUpdateVisitedHistory(view, url, isReload);
            }
        }

        @Override
        public void onLoadResource(WebView view, String url) {
            if (delegate != null) {
                delegate.onLoadResource(view, url);
            } else {
                super.onLoadResource(view, url);
            }
        }
    }
}
