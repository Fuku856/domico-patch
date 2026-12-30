package vn.com.bravesoft.androidapp.patch;

import android.graphics.Bitmap;
import android.net.http.SslError;
import android.os.Build;
import android.os.Looper;
import android.util.Log;
import android.view.View;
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
 * {@link WebViewClient} を透過ラップして最小限の静的 CSS と計算スタイル判定 JS を注入する。
 * また HWUI Force Dark との二重反転を避けるため {@link WebView#setForceDarkAllowed(boolean)} を
 * {@code false} に設定し、{@link PatchDarkTint} 側でも {@link WebView} を除外している。
 *
 * <p>JS は明るい無彩色背景だけを非透明の暗色（通常 {@code #121212}、固定ヘッダーや枠付きカードは
 * {@code #1e1e1e}）へ置き換え、暗い無彩色文字だけを {@code #e6e6e6} へ置き換える。
 * 有彩色の強調文字（赤・青など）や画像・動画・SVG はそのまま保つ。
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
     * 静的 CSS は最小限に留め、コンテナ背景やインライン黒文字の扱いは
     * 計算スタイル判定 JS に委ねて固定ヘッダーの透けや赤字の消失を防ぐ。
     */
    private static final String DARK_CSS =
            ":root{color-scheme:dark!important;}"
                    + "html,body{background-color:#121212!important;color:#e6e6e6!important;}"
                    + "a{color:#8ab4f8!important;}"
                    + "a:visited{color:#c58af9!important;}"
                    + "input,textarea,select,button{"
                    + "background-color:#1e1e1e!important;color:#e6e6e6!important;"
                    + "border-color:#444444!important;}"
                    + "hr{border-color:#333333!important;}"
                    + "img,video,picture,canvas,svg{filter:none!important;}";

    private static final String JS_INJECT_DARK =
            "(function(){try{"
                    + "var id='" + STYLE_ID + "';"
                    + "var css=" + jsStringLiteral(DARK_CSS) + ";"
                    + "var root=document.head||document.documentElement;"
                    + "if(!root)return;"
                    + "var s=document.getElementById(id);"
                    + "if(!s){s=document.createElement('style');s.id=id;s.type='text/css';root.appendChild(s);}"
                    + "if(s.textContent!==css)s.textContent=css;"
                    + "function parseRgba(c){"
                    + "if(!c)return null;"
                    + "var m=c.match(/rgba?\\((\\d+),\\s*(\\d+),\\s*(\\d+)(?:,\\s*([\\d.]+))?\\)/);"
                    + "if(!m)return null;"
                    + "return [parseInt(m[1],10),parseInt(m[2],10),parseInt(m[3],10),"
                    + "m[4]===undefined?1:parseFloat(m[4])];"
                    + "}"
                    + "function lum(rgb){return 0.2126*rgb[0]+0.7152*rgb[1]+0.0722*rgb[2];}"
                    + "function chroma(rgb){return Math.max(rgb[0],rgb[1],rgb[2])-Math.min(rgb[0],rgb[1],rgb[2]);}"
                    + "function save(el,attr,prop){"
                    + "if(!el.hasAttribute(attr)){"
                    + "el.setAttribute(attr,el.style.getPropertyValue(prop)||'');"
                    + "el.setAttribute(attr+'-imp',el.style.getPropertyPriority(prop)||'');"
                    + "}"
                    + "}"
                    + "function isElevated(cs){"
                    + "var pos=cs.position;"
                    + "if(pos==='fixed'||pos==='sticky')return true;"
                    + "if(cs.zIndex&&cs.zIndex!=='auto')return true;"
                    + "var bt=parseFloat(cs.borderTopWidth)||0,br=parseFloat(cs.borderRightWidth)||0,"
                    + "bb=parseFloat(cs.borderBottomWidth)||0,bl=parseFloat(cs.borderLeftWidth)||0;"
                    + "return bt>0||br>0||bb>0||bl>0;"
                    + "}"
                    + "var skipTags={IMG:1,VIDEO:1,PICTURE:1,CANVAS:1,SVG:1,PATH:1,STYLE:1,SCRIPT:1,IFRAME:1};"
                    + "function applyDarkDom(){"
                    + "var body=document.body;if(!body)return;"
                    + "var els=body.getElementsByTagName('*');"
                    + "var n=Math.min(els.length,2500);"
                    + "for(var i=0;i<n;i++){"
                    + "var el=els[i];"
                    + "if(skipTags[el.tagName])continue;"
                    + "var cs=window.getComputedStyle(el);if(!cs)continue;"
                    + "var bg=parseRgba(cs.backgroundColor);"
                    + "if(bg&&bg[3]>0.2&&chroma(bg)<=28&&lum(bg)>=175){"
                    + "save(el,'data-dp-bg','background-color');"
                    + "var target=isElevated(cs)?'#1e1e1e':'#121212';"
                    + "el.style.setProperty('background-color',target,'important');"
                    + "}"
                    + "if(el.tagName!=='A'){"
                    + "var fg=parseRgba(cs.color);"
                    + "if(fg&&fg[3]>0.2&&chroma(fg)<=32&&lum(fg)<=110){"
                    + "save(el,'data-dp-fg','color');"
                    + "el.style.setProperty('color','#e6e6e6','important');"
                    + "}"
                    + "}"
                    + "}"
                    + "}"
                    + "applyDarkDom();"
                    + "if(!window.__dpDarkObs&&window.MutationObserver&&document.body){"
                    + "var timer=null;"
                    + "var obs=new MutationObserver(function(){"
                    + "if(!document.getElementById(id))return;"
                    + "if(timer)clearTimeout(timer);"
                    + "timer=setTimeout(function(){try{applyDarkDom();}catch(e){}},120);"
                    + "});"
                    + "obs.observe(document.body,{childList:true,subtree:true});"
                    + "window.__dpDarkObs=obs;"
                    + "}"
                    + "}catch(e){}})();";

    private static final String JS_REMOVE_DARK =
            "(function(){try{"
                    + "if(window.__dpDarkObs){window.__dpDarkObs.disconnect();window.__dpDarkObs=null;}"
                    + "var restore=function(attr,prop){"
                    + "var list=document.querySelectorAll('['+attr+']');"
                    + "for(var i=0;i<list.length;i++){"
                    + "var el=list[i];var orig=el.getAttribute(attr);var prio=el.getAttribute(attr+'-imp')||'';"
                    + "if(orig)el.style.setProperty(prop,orig,prio);else el.style.removeProperty(prop);"
                    + "el.removeAttribute(attr);el.removeAttribute(attr+'-imp');"
                    + "}"
                    + "};"
                    + "restore('data-dp-bg','background-color');"
                    + "restore('data-dp-fg','color');"
                    + "var s=document.getElementById('" + STYLE_ID + "');"
                    + "if(s&&s.parentNode)s.parentNode.removeChild(s);"
                    + "}catch(e){}})();";

    /** 生成済み WebView の弱参照マップ（値: ダークモード適用済みフラグ）。設定変更時に即時反映する。 */
    private static final WeakHashMap<WebView, Boolean> sWebViews = new WeakHashMap<>();

    private PatchWebViewDark() {
    }

    private static boolean isApplied(WebView webView) {
        synchronized (sWebViews) {
            return Boolean.TRUE.equals(sWebViews.get(webView));
        }
    }

    private static void markApplied(WebView webView, boolean applied) {
        synchronized (sWebViews) {
            sWebViews.put(webView, applied ? Boolean.TRUE : Boolean.FALSE);
        }
    }

    /**
     * 公式が {@code WebView.setWebViewClient(delegate)} を呼ぶ直前に割り込み、
     * 登録・二重反転防止・初期背景色設定・attach 監視のうえでラップしたクライアントを返す。
     */
    public static WebViewClient wrap(WebView webView, WebViewClient delegate) {
        if (webView == null) {
            return delegate;
        }
        try {
            boolean newlyRegistered;
            boolean previouslyApplied;
            synchronized (sWebViews) {
                Boolean prev = sWebViews.get(webView);
                newlyRegistered = (prev == null);
                previouslyApplied = Boolean.TRUE.equals(prev);
                if (newlyRegistered) {
                    sWebViews.put(webView, Boolean.FALSE);
                }
            }
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
                webView.setForceDarkAllowed(false);
            }
            if (newlyRegistered) {
                webView.addOnAttachStateChangeListener(new View.OnAttachStateChangeListener() {
                    @Override
                    public void onViewAttachedToWindow(View v) {
                        if (v instanceof WebView) {
                            applyTo((WebView) v);
                        }
                    }

                    @Override
                    public void onViewDetachedFromWindow(View v) {
                    }
                });
            }
            boolean dark = isActive();
            if (dark) {
                markApplied(webView, true);
                webView.setBackgroundColor(COLOR_DARK_BG);
                // NoticeDetailFragment は loadUrl() が setWebViewClient() より先に呼ばれるため、
                // onPageStarted を取り逃がしても適用できるよう 1 回 post しておく。
                webView.post(() -> applyTo(webView));
            } else if (previouslyApplied) {
                applyTo(webView, false);
            }
        } catch (Throwable t) {
            Log.w(TAG, "PatchWebViewDark.wrap failed", t);
        }
        if (delegate instanceof DarkWebViewClient) {
            return delegate;
        }
        return new DarkWebViewClient(delegate);
    }

    /** 現在の設定と OS バージョンで WebView をダーク表示にすべきか。 */
    static boolean isActive() {
        return Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q
                && PatchPrefs.darkMode != PatchDarkMode.MODE_OFF
                && PatchPrefs.webViewDarkEnabled
                && PatchDarkMode.shouldDark();
    }

    /** 登録済みかつ表示ウィンドウへアタッチ中の全 WebView へ現在の設定を再適用する。 */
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
            if (wv != null && wv.isAttachedToWindow()) {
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
        if (!dark && !isApplied(webView)) {
            return;
        }
        try {
            if (dark) {
                markApplied(webView, true);
                webView.setBackgroundColor(COLOR_DARK_BG);
                webView.evaluateJavascript(JS_INJECT_DARK, null);
            } else {
                webView.setBackgroundColor(COLOR_LIGHT_BG);
                webView.evaluateJavascript(JS_REMOVE_DARK, null);
                markApplied(webView, false);
            }
        } catch (Throwable t) {
            Log.w(TAG, "PatchWebViewDark.applyTo failed", t);
        }
    }

    private static String jsStringLiteral(String s) {
        return "'" + s.replace("\\", "\\\\").replace("'", "\\'")
                .replace("\n", "\\n").replace("\r", "") + "'";
    }

    /** 公式 WebViewClient の全主要コールバックを委譲しつつ CSS/JS を注入するラッパ。 */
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
