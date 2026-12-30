package vn.com.bravesoft.androidapp.patch;

import android.content.Context;
import android.content.SharedPreferences;
import android.content.res.Resources;
import android.os.Handler;
import android.os.Looper;
import android.text.Editable;
import android.text.TextWatcher;
import android.view.View;
import android.widget.EditText;
import androidx.fragment.app.Fragment;
import java.lang.reflect.Method;
import java.util.WeakHashMap;

/**
 * メッセージ詳細画面（{@code MessageDetailFragment}）の UX 改善。
 *
 * <ul>
 *   <li>入力中の下書きをユーザー ID 単位で自動保存・復元し、送信完了時に自動削除する</li>
 *   <li>画面表示中の自動ポーリング間隔（公式 3 分）を設定値へ短縮する（最小 15 秒）</li>
 * </ul>
 */
public final class PatchMessageUx {

    static final Handler MAIN = new Handler(Looper.getMainLooper());
    static final WeakHashMap<EditText, Boolean> INSTALLED = new WeakHashMap<>();
    static final int MAX_DRAFT_LEN = 10_000;
    static final long DEBOUNCE_MS = 300L;
    private static final long MIN_POLL_SEC = 15L;

    private PatchMessageUx() {}

    /** {@code Handler.postDelayed(fetchDataMessage, origMs)} の遅延値を返す。 */
    public static long pollDelayMs(long origMs) {
        int sec = PatchPrefs.messagePollSec;
        if (sec <= 0) {
            return Math.max(0L, origMs);
        }
        long target = Math.max(MIN_POLL_SEC, sec) * 1000L;
        return origMs > 0L ? Math.min(origMs, target) : target;
    }

    /** {@code MessageDetailFragment.initViews} から呼ばれる下書き機能の入口。 */
    public static void installDraft(Fragment fragment) {
        if (!PatchPrefs.messageDraftEnabled || fragment == null) {
            return;
        }
        try {
            if (!fragment.isAdded()) {
                return;
            }
            Context ctx = fragment.getContext();
            View root = fragment.getView();
            if (ctx == null || root == null) {
                return;
            }
            Resources res = ctx.getResources();
            int id = res.getIdentifier("editTextMessage", "id", ctx.getPackageName());
            if (id == 0) {
                return;
            }
            View v = root.findViewById(id);
            if (!(v instanceof EditText)) {
                return;
            }
            EditText editText = (EditText) v;
            if (INSTALLED.containsKey(editText)) {
                return;
            }
            INSTALLED.put(editText, Boolean.TRUE);

            String draftKey = resolveDraftKey(fragment);
            Context appCtx = ctx.getApplicationContext();

            CharSequence cur = editText.getText();
            if (cur == null || cur.length() == 0) {
                String saved = loadDraft(appCtx, draftKey);
                if (saved != null && !saved.trim().isEmpty()) {
                    // 公式の TextWatcher は本呼び出しより先に登録済みのため送信ボタンも連動して有効化される。
                    editText.setText(saved);
                    editText.setSelection(saved.length());
                }
            }

            DraftWatcher watcher = new DraftWatcher(appCtx, draftKey);
            editText.addTextChangedListener(watcher);
            editText.addOnAttachStateChangeListener(watcher);
        } catch (Throwable ignored) {
            // メッセージ画面自体の表示を壊さない。
        }
    }

    static String resolveDraftKey(Fragment fragment) {
        try {
            Method getUserCtrl = fragment.getClass().getMethod("getUserCtrl");
            Object userCtrl = getUserCtrl.invoke(fragment);
            if (userCtrl != null) {
                Method getUser = userCtrl.getClass().getMethod("getUser");
                Object user = getUser.invoke(userCtrl);
                if (user != null) {
                    Method getId = user.getClass().getMethod("getId");
                    Object id = getId.invoke(user);
                    if (id instanceof Number && ((Number) id).intValue() > 0) {
                        int userId = ((Number) id).intValue();
                        String dormCode = null;
                        try {
                            Method getDorm = user.getClass().getMethod("getDormitoryCode");
                            Object dc = getDorm.invoke(user);
                            if (dc instanceof String) {
                                String trimmed = ((String) dc).trim();
                                if (!trimmed.isEmpty()) {
                                    dormCode = trimmed;
                                }
                            }
                        } catch (Throwable ignored) {
                        }
                        return dormCode != null
                                ? "msg_draft_" + userId + "_" + dormCode
                                : "msg_draft_" + userId;
                    }
                }
            }
        } catch (Throwable ignored) {
        }
        return "msg_draft_default";
    }

    static String loadDraft(Context appCtx, String key) {
        SharedPreferences sp = appCtx.getSharedPreferences(PatchPrefs.FILE, 0);
        return sp.getString(key, "");
    }

    static String truncateSafe(String text) {
        if (text.length() <= MAX_DRAFT_LEN) {
            return text;
        }
        int end = MAX_DRAFT_LEN;
        if (end > 0 && Character.isHighSurrogate(text.charAt(end - 1))) {
            end--;
        }
        return text.substring(0, end);
    }

    static void saveDraft(Context appCtx, String key, String text) {
        try {
            SharedPreferences.Editor ed = appCtx.getSharedPreferences(PatchPrefs.FILE, 0).edit();
            if (text == null || text.trim().isEmpty()) {
                ed.remove(key);
            } else {
                ed.putString(key, truncateSafe(text));
            }
            ed.apply();
        } catch (Throwable ignored) {
        }
    }

    static final class DraftWatcher implements TextWatcher, View.OnAttachStateChangeListener {
        final Context appCtx;
        final String draftKey;
        Runnable pendingSave;
        String pendingText;

        DraftWatcher(Context appCtx, String draftKey) {
            this.appCtx = appCtx;
            this.draftKey = draftKey;
        }

        @Override
        public void beforeTextChanged(CharSequence s, int start, int count, int after) {}

        @Override
        public void onTextChanged(CharSequence s, int start, int before, int count) {}

        @Override
        public void afterTextChanged(Editable s) {
            String text = (s == null) ? "" : s.toString();
            // 機能 OFF 中に送信等で入力欄が空になった場合でも、以前保存済みの下書きは確実に消す。
            if (text.trim().isEmpty()) {
                cancelPending();
                saveDraft(appCtx, draftKey, "");
                return;
            }
            if (!PatchPrefs.messageDraftEnabled) {
                cancelPending();
                return;
            }
            final String snapshot = truncateSafe(text);
            cancelPending();
            pendingText = snapshot;
            pendingSave = new Runnable() {
                @Override
                public void run() {
                    pendingSave = null;
                    pendingText = null;
                    saveDraft(appCtx, draftKey, snapshot);
                }
            };
            MAIN.postDelayed(pendingSave, DEBOUNCE_MS);
        }

        @Override
        public void onViewAttachedToWindow(View v) {}

        @Override
        public void onViewDetachedFromWindow(View v) {
            flushPending();
        }

        void cancelPending() {
            if (pendingSave != null) {
                MAIN.removeCallbacks(pendingSave);
                pendingSave = null;
                pendingText = null;
            }
        }

        void flushPending() {
            if (pendingSave != null) {
                String text = pendingText;
                cancelPending();
                if (PatchPrefs.messageDraftEnabled && text != null) {
                    saveDraft(appCtx, draftKey, text);
                }
            }
        }
    }
}
