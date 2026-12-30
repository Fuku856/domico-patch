package vn.com.bravesoft.androidapp.patch;

import android.app.AlertDialog;
import android.content.Context;
import android.content.DialogInterface;
import android.content.res.Resources;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.util.Log;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.widget.Toast;
import androidx.fragment.app.Fragment;
import androidx.fragment.app.FragmentActivity;
import androidx.fragment.app.FragmentManager;
import java.lang.ref.WeakReference;
import java.lang.reflect.Method;
import java.text.SimpleDateFormat;
import java.util.ArrayList;
import java.util.Date;
import java.util.List;
import java.util.Locale;
import vn.com.bravesoft.androidapp.model.DensityDTO;
import vn.com.bravesoft.androidapp.model.MenuForDayDTO;

/**
 * ホーム画面（{@code HomeFragment}）の食堂混雑度 UX 改善。
 *
 * <ul>
 *   <li>バッジを {@code ラベル + XX%} ＋ 5 段階カラーへ拡張する</li>
 *   <li>カード右端に手動更新ボタン（{@code ↻}）を追加し、5 秒クールダウン付きで再取得する</li>
 *   <li>カードタップで詳細・直近推移（最大 5 件）ダイアログを開く</li>
 *   <li>任意設定で自動更新（オフ / 60 秒 / 30 秒、ホーム表示中かつ受付時間内のみ、指数バックオフ）</li>
 * </ul>
 */
public final class PatchDensity {

    static final String TAG = "domico-patch";
    static final String TAG_REFRESH_BTN = "domico_patch_density_refresh";
    static final long MIN_POLL_SEC = 30L;
    static final long MAX_BACKOFF_MS = 300_000L;
    static final long MANUAL_COOLDOWN_MS = 5_000L;
    static final long INFLIGHT_TIMEOUT_MS = 15_000L;
    static final long CACHE_FRESH_MS = 10L * 60_000L;
    static final int MAX_HISTORY = 5;

    private static final int MATCH_PARENT = ViewGroup.LayoutParams.MATCH_PARENT;
    private static final int WRAP_CONTENT = ViewGroup.LayoutParams.WRAP_CONTENT;

    static final int[] LEVEL_COLORS = {
        0xFF2E9E5B, // 0..24% 空いています（緑）
        0xFF4A90E2, // 25..49% やや空き（青）
        0xFFE09F1F, // 50..69% ふつう（アンバー）
        0xFFE86F2C, // 70..84% やや混雑（オレンジ）
        0xFFD93B3B, // 85%+ 混雑（赤）
    };
    static final String[] LEVEL_LABELS = {
        "空いています", "やや空き", "ふつう", "やや混雑", "混雑"
    };

    static final Handler MAIN = new Handler(Looper.getMainLooper());
    static WeakReference<Fragment> homeRef;
    static boolean homeStarted;
    static Integer currentReservationId;
    static boolean currentReserved;
    static boolean currentCheckInTime;
    static String currentMealTime = "";
    static String currentMealTypeLabel = "";

    static Integer lastDensity;
    static long lastUpdatedMs;
    static final List<HistoryEntry> HISTORY = new ArrayList<>();

    static boolean inFlight;
    static long lastRequestElapsedMs;
    static long lastManualElapsedMs;
    static boolean manualPending;
    static int consecutiveErrors;

    static AlertDialog activeDialog;
    static DialogHolder activeHolder;

    static final Runnable POLL_TASK = new Runnable() {
        @Override
        public void run() {
            Fragment f = homeRef != null ? homeRef.get() : null;
            if (!canAutoPoll(f, false)) {
                cancelPoll();
                return;
            }
            if (!f.isResumed() || !isTopmostVisible(f)) {
                // 一時的な未 resume 中や別画面が上に重なっている間は停止せず次周期へ先送りする（onHomeStop で確実に停止）
                rescheduleAutoPoll();
                return;
            }
            boolean requested = requestRefresh(f, false);
            if (!requested && !inFlight && consecutiveErrors < 4) {
                consecutiveErrors++;
            }
            // data == null や inFlight 競合でコールバックが来ない場合に備え、保険で再スケジュールする。
            // 正常/失敗コールバック到着時には正規間隔/バックオフ間隔へ上書きされる。
            rescheduleAutoPoll();
        }
    };

    private PatchDensity() {}

    static final class HistoryEntry {
        final long timeMs;
        final int pct;

        HistoryEntry(long timeMs, int pct) {
            this.timeMs = timeMs;
            this.pct = pct;
        }
    }

    static final class DialogHolder {
        final TextView badgeView;
        final View barFill;
        final View barRest;
        final TextView infoView;
        final TextView historyTitle;
        final TextView historyView;

        DialogHolder(
                TextView badgeView,
                View barFill,
                View barRest,
                TextView infoView,
                TextView historyTitle,
                TextView historyView) {
            this.badgeView = badgeView;
            this.barFill = barFill;
            this.barRest = barRest;
            this.infoView = infoView;
            this.historyTitle = historyTitle;
            this.historyView = historyView;
        }
    }

    static int levelOf(int pct) {
        if (pct < 25) {
            return 0;
        }
        if (pct < 50) {
            return 1;
        }
        if (pct < 70) {
            return 2;
        }
        if (pct < 85) {
            return 3;
        }
        return 4;
    }

    static String labelOf(int level) {
        return LEVEL_LABELS[level];
    }

    static int colorOf(int level) {
        return LEVEL_COLORS[level];
    }

    static int dp(Context ctx, int value) {
        return PatchSettingsDialog.dp(ctx, value);
    }

    static String formatTime(long timeMs) {
        return new SimpleDateFormat("HH:mm:ss", Locale.JAPAN).format(new Date(timeMs));
    }

    static String formatRelative(long timeMs) {
        long diffSec = Math.max(0L, (System.currentTimeMillis() - timeMs) / 1000L);
        if (diffSec < 60L) {
            return diffSec + "秒前";
        }
        return (diffSec / 60L) + "分前";
    }

    static void showToast(Fragment fragment, String msg) {
        try {
            Context ctx = fragment != null ? fragment.getContext() : null;
            if (ctx != null) {
                Toast.makeText(ctx, msg, Toast.LENGTH_SHORT).show();
            }
        } catch (Throwable ignored) {
        }
    }

    static void recordHistory(long nowMs, int pct) {
        if (!HISTORY.isEmpty()) {
            HistoryEntry head = HISTORY.get(0);
            if (head.pct == pct && Math.abs(nowMs - head.timeMs) < 1000L) {
                HISTORY.set(0, new HistoryEntry(nowMs, pct));
                return;
            }
        }
        HISTORY.add(0, new HistoryEntry(nowMs, pct));
        while (HISTORY.size() > MAX_HISTORY) {
            HISTORY.remove(HISTORY.size() - 1);
        }
    }

    static boolean equalsObj(Object a, Object b) {
        return a == b || (a != null && a.equals(b));
    }

    /** {@code HomeFragment.setupHomeData} から呼ばれる。 */
    public static void onMenuUpdated(Fragment fragment, MenuForDayDTO menu) {
        if (fragment == null) {
            return;
        }
        try {
            homeRef = new WeakReference<>(fragment);
            Integer newResId = menu != null ? menu.getReservationId() : null;
            boolean changed = !equalsObj(currentReservationId, newResId);
            currentReservationId = newResId;
            currentReserved = menu != null && menu.isReserved();
            currentCheckInTime = menu != null && menu.isCheckInTime();
            currentMealTime = (menu != null && menu.getTime() != null) ? menu.getTime() : "";
            if (menu != null && menu.isBreakfast()) {
                currentMealTypeLabel = "朝食";
            } else if (menu != null && menu.isDinner()) {
                currentMealTypeLabel = "夕食";
            } else {
                currentMealTypeLabel = "";
            }
            if (changed || newResId == null) {
                lastDensity = null;
                lastUpdatedMs = 0L;
                HISTORY.clear();
                consecutiveErrors = 0;
                inFlight = false;
                manualPending = false;
            }
            setupCardUi(fragment);
            updateActiveDialog();
            rescheduleAutoPoll();
        } catch (Throwable t) {
            Log.w(TAG, "density: onMenuUpdated failed", t);
        }
    }

    /** {@code HomeFragment.displayDensity} 呼び出し直後に呼ばれる。 */
    public static void onDensityDisplayed(Fragment fragment, DensityDTO dto) {
        if (fragment == null) {
            return;
        }
        try {
            homeRef = new WeakReference<>(fragment);
            inFlight = false;
            consecutiveErrors = 0;
            Integer raw = dto != null ? dto.getDensity() : null;
            if (raw != null) {
                int pct = Math.max(0, raw.intValue());
                long now = System.currentTimeMillis();
                lastDensity = Integer.valueOf(pct);
                lastUpdatedMs = now;
                recordHistory(now, pct);
                if (PatchPrefs.densityEnhanceEnabled) {
                    applyEnhancedBadge(fragment, pct);
                    setupCardUi(fragment);
                    updateActiveDialog();
                    if (manualPending) {
                        manualPending = false;
                        showToast(fragment, "混雑状況を更新しました（" + pct + "%）");
                    }
                } else {
                    manualPending = false;
                }
            } else {
                manualPending = false;
            }
            rescheduleAutoPoll();
        } catch (Throwable t) {
            Log.w(TAG, "density: onDensityDisplayed failed", t);
        }
    }

    /** {@code HomeModelView$getDensityReservation$1.onFailure} から呼ばれる。 */
    public static void onDensityFailure(Throwable error) {
        MAIN.post(new Runnable() {
            @Override
            public void run() {
                try {
                    inFlight = false;
                    if (consecutiveErrors < 4) {
                        consecutiveErrors++;
                    }
                    boolean wasManual = manualPending;
                    manualPending = false;
                    if (wasManual && PatchPrefs.densityEnhanceEnabled) {
                        Fragment f = homeRef != null ? homeRef.get() : null;
                        showToast(f, "混雑状況の更新に失敗しました");
                    }
                    updateActiveDialog();
                    rescheduleAutoPoll();
                } catch (Throwable t) {
                    Log.w(TAG, "density: onDensityFailure failed", t);
                }
            }
        });
    }

    /** {@code HomeFragment.onStart} から呼ばれる。 */
    public static void onHomeStart(Fragment fragment) {
        if (fragment == null) {
            return;
        }
        try {
            homeRef = new WeakReference<>(fragment);
            homeStarted = true;
            setupCardUi(fragment);
            if (PatchPrefs.densityEnhanceEnabled
                    && lastDensity != null
                    && lastUpdatedMs > 0L
                    && (System.currentTimeMillis() - lastUpdatedMs) < CACHE_FRESH_MS) {
                applyEnhancedBadge(fragment, lastDensity.intValue());
            }
            rescheduleAutoPoll();
        } catch (Throwable t) {
            Log.w(TAG, "density: onHomeStart failed", t);
        }
    }

    /** {@code HomeFragment.onStop} から呼ばれる。 */
    public static void onHomeStop(Fragment fragment) {
        Fragment cur = homeRef != null ? homeRef.get() : null;
        if (cur == null || cur == fragment) {
            homeStarted = false;
            cancelPoll();
        }
    }

    /** {@code HomeFragment.onDestroyView} から呼ばれる。 */
    public static void onHomeDestroyView(Fragment fragment) {
        Fragment cur = homeRef != null ? homeRef.get() : null;
        if (cur == null || cur == fragment) {
            homeStarted = false;
            cancelPoll();
            dismissActiveDialog();
            homeRef = null;
        }
    }

    /** 設定画面のトグル／更新間隔変更時に呼ばれる。 */
    static void onSettingsChanged() {
        MAIN.post(new Runnable() {
            @Override
            public void run() {
                Fragment f = homeRef != null ? homeRef.get() : null;
                if (f != null) {
                    try {
                        setupCardUi(f);
                        if (PatchPrefs.densityEnhanceEnabled && lastDensity != null) {
                            applyEnhancedBadge(f, lastDensity.intValue());
                        } else if (!PatchPrefs.densityEnhanceEnabled) {
                            restoreOfficialBadge(f);
                        }
                    } catch (Throwable t) {
                        Log.w(TAG, "density: onSettingsChanged failed", t);
                    }
                }
                if (!PatchPrefs.densityEnhanceEnabled) {
                    dismissActiveDialog();
                } else {
                    updateActiveDialog();
                }
                rescheduleAutoPoll();
            }
        });
    }

    static void applyEnhancedBadge(Fragment fragment, int pct) {
        if (!fragment.isAdded()) {
            return;
        }
        Context ctx = fragment.getContext();
        View root = fragment.getView();
        if (ctx == null || root == null) {
            return;
        }
        Resources res = ctx.getResources();
        String pkg = ctx.getPackageName();
        int containId = res.getIdentifier("containDensity", "id", pkg);
        int tvId = res.getIdentifier("tvDensity", "id", pkg);
        if (containId == 0 || tvId == 0) {
            return;
        }
        View contain = root.findViewById(containId);
        View tvView = root.findViewById(tvId);
        int level = levelOf(pct);
        if (contain != null) {
            GradientDrawable bg = new GradientDrawable();
            bg.setShape(GradientDrawable.RECTANGLE);
            bg.setCornerRadius(dp(ctx, 4));
            bg.setColor(colorOf(level));
            contain.setBackground(bg);
            PatchColorPickerView.disableForceDark(contain);
        }
        if (tvView instanceof TextView) {
            TextView tv = (TextView) tvView;
            ViewGroup.LayoutParams lp = tv.getLayoutParams();
            if (lp instanceof LinearLayout.LayoutParams) {
                LinearLayout.LayoutParams llp = (LinearLayout.LayoutParams) lp;
                llp.width = WRAP_CONTENT;
                llp.weight = 0.0f;
                tv.setLayoutParams(llp);
            }
            tv.setSingleLine(true);
            tv.setTextColor(0xFFFFFFFF);
            tv.setText(labelOf(level) + " " + pct + "%");
        }
    }

    static void restoreOfficialBadge(Fragment fragment) {
        if (fragment == null || !fragment.isAdded()) {
            return;
        }
        Context ctx = fragment.getContext();
        View root = fragment.getView();
        if (ctx == null || root == null) {
            return;
        }
        int tvId = ctx.getResources().getIdentifier("tvDensity", "id", ctx.getPackageName());
        if (tvId != 0) {
            View tvView = root.findViewById(tvId);
            if (tvView instanceof TextView) {
                ViewGroup.LayoutParams lp = tvView.getLayoutParams();
                if (lp instanceof LinearLayout.LayoutParams) {
                    LinearLayout.LayoutParams llp = (LinearLayout.LayoutParams) lp;
                    llp.width = 0;
                    llp.weight = 1.0f;
                    tvView.setLayoutParams(llp);
                }
            }
        }
        if (lastDensity != null) {
            try {
                Method m = fragment.getClass().getDeclaredMethod(
                        "displayDensity", DensityDTO.class);
                m.setAccessible(true);
                m.invoke(fragment, new DensityDTO(lastDensity));
            } catch (Throwable t) {
                Log.w(TAG, "density: restoreOfficialBadge failed", t);
            }
        }
    }

    static void setupCardUi(final Fragment fragment) {
        if (!fragment.isAdded()) {
            return;
        }
        Context ctx = fragment.getContext();
        View root = fragment.getView();
        if (ctx == null || root == null) {
            return;
        }
        Resources res = ctx.getResources();
        String pkg = ctx.getPackageName();
        int sectionId = res.getIdentifier("sectionTimeDensity", "id", pkg);
        if (sectionId == 0) {
            return;
        }
        View section = root.findViewById(sectionId);
        if (!(section instanceof LinearLayout)) {
            return;
        }
        LinearLayout card = (LinearLayout) section;
        View existingBtn = card.findViewWithTag(TAG_REFRESH_BTN);
        LinearLayout row = null;
        for (int i = 0; i < card.getChildCount(); i++) {
            View child = card.getChildAt(i);
            if (child instanceof LinearLayout) {
                row = (LinearLayout) child;
                break;
            }
        }
        int timeId = res.getIdentifier("tvTimeCheckIn", "id", pkg);
        View timeView = (timeId != 0 && row != null) ? row.findViewById(timeId) : null;

        if (!PatchPrefs.densityEnhanceEnabled) {
            card.setOnClickListener(null);
            card.setClickable(false);
            if (existingBtn != null) {
                existingBtn.setVisibility(View.GONE);
            }
            if (row != null) {
                ViewGroup.LayoutParams rlp = row.getLayoutParams();
                if (rlp != null) {
                    rlp.width = WRAP_CONTENT;
                    row.setLayoutParams(rlp);
                }
            }
            if (timeView != null) {
                ViewGroup.LayoutParams tlp = timeView.getLayoutParams();
                if (tlp instanceof LinearLayout.LayoutParams) {
                    LinearLayout.LayoutParams llp = (LinearLayout.LayoutParams) tlp;
                    llp.width = WRAP_CONTENT;
                    llp.weight = 0.0f;
                    timeView.setLayoutParams(llp);
                }
            }
            return;
        }

        card.setClickable(true);
        card.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                showDetailDialog(fragment);
            }
        });

        if (row == null) {
            return;
        }
        // 狭幅端末・大文字設定でもバッジと ↻ ボタンが押し潰されないよう幅配分を調整する
        if (timeView != null) {
            ViewGroup.LayoutParams rlp = row.getLayoutParams();
            if (rlp != null) {
                rlp.width = MATCH_PARENT;
                row.setLayoutParams(rlp);
            }
            row.setGravity(Gravity.CENTER);
            ViewGroup.LayoutParams tlp = timeView.getLayoutParams();
            if (tlp instanceof LinearLayout.LayoutParams) {
                LinearLayout.LayoutParams llp = (LinearLayout.LayoutParams) tlp;
                llp.width = 0;
                llp.weight = 1.0f;
                llp.gravity = Gravity.CENTER_VERTICAL;
                timeView.setLayoutParams(llp);
            }
            if (timeView instanceof TextView) {
                ((TextView) timeView).setGravity(Gravity.CENTER);
            }
        }
        if (existingBtn != null) {
            existingBtn.setVisibility(View.VISIBLE);
            existingBtn.setOnClickListener(new View.OnClickListener() {
                @Override
                public void onClick(View v) {
                    requestRefresh(fragment, true);
                }
            });
            return;
        }

        TextView refreshBtn = new TextView(ctx);
        refreshBtn.setTag(TAG_REFRESH_BTN);
        refreshBtn.setText("↻");
        refreshBtn.setSingleLine(true);
        refreshBtn.setMinWidth(dp(ctx, 28));
        refreshBtn.setTextSize(TypedValue.COMPLEX_UNIT_SP, 15.0f);
        refreshBtn.setTypeface(null, Typeface.BOLD);
        refreshBtn.setTextColor(0xFF232A37);
        refreshBtn.setGravity(Gravity.CENTER);
        refreshBtn.setContentDescription("混雑状況を更新");
        int padH = dp(ctx, 8);
        int padV = dp(ctx, 2);
        refreshBtn.setPadding(padH, padV, padH, padV);
        GradientDrawable btnBg = new GradientDrawable();
        btnBg.setShape(GradientDrawable.RECTANGLE);
        btnBg.setCornerRadius(dp(ctx, 12));
        btnBg.setColor(0x18000000);
        refreshBtn.setBackground(btnBg);
        refreshBtn.setClickable(true);
        refreshBtn.setFocusable(true);
        refreshBtn.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                requestRefresh(fragment, true);
            }
        });
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(WRAP_CONTENT, WRAP_CONTENT);
        lp.gravity = Gravity.CENTER_VERTICAL;
        lp.leftMargin = dp(ctx, 6);
        row.addView(refreshBtn, lp);
    }

    static boolean requestRefresh(Fragment fragment, boolean manual) {
        if (fragment == null || !fragment.isAdded()) {
            return false;
        }
        Integer resId = currentReservationId;
        if (!currentReserved || resId == null) {
            if (manual) {
                showToast(fragment, "予約中の食事がありません");
            }
            return false;
        }
        long now = SystemClock.elapsedRealtime();
        if (inFlight && now - lastRequestElapsedMs < INFLIGHT_TIMEOUT_MS) {
            return false;
        }
        if (manual && now - lastManualElapsedMs < MANUAL_COOLDOWN_MS) {
            showToast(fragment, "少し待ってから更新してください");
            return false;
        }
        if (manual) {
            lastManualElapsedMs = now;
            manualPending = true;
            consecutiveErrors = 0;
        }
        inFlight = true;
        lastRequestElapsedMs = now;
        try {
            Method m = fragment.getClass().getDeclaredMethod(
                    "getDensityReservation", Integer.class);
            m.setAccessible(true);
            m.invoke(fragment, resId);
            return true;
        } catch (Throwable t) {
            inFlight = false;
            manualPending = false;
            Log.w(TAG, "density: getDensityReservation invoke failed", t);
            if (manual) {
                showToast(fragment, "混雑状況の更新に失敗しました");
            }
            return false;
        }
    }

    static boolean canAutoPoll(Fragment fragment, boolean requireResumed) {
        if (!(PatchPrefs.densityEnhanceEnabled
                && PatchPrefs.densityPollSec >= MIN_POLL_SEC
                && homeStarted
                && currentReserved
                && currentCheckInTime
                && currentReservationId != null
                && fragment != null
                && fragment.isAdded()
                && fragment.getView() != null)) {
            return false;
        }
        return !requireResumed || (fragment.isResumed() && isTopmostVisible(fragment));
    }

    static boolean isTopmostVisible(Fragment target) {
        if (target == null || !target.isAdded() || !target.isVisible() || target.getView() == null) {
            return false;
        }
        try {
            FragmentActivity act = target.getActivity();
            if (act == null) {
                return false;
            }
            Fragment top = findLastVisibleFragment(act.getSupportFragmentManager());
            if (top == null) {
                return true;
            }
            return isInVisibleBranch(top, target);
        } catch (Throwable ignored) {
            return true;
        }
    }

    private static Fragment findLastVisibleFragment(FragmentManager fm) {
        if (fm == null) {
            return null;
        }
        List<Fragment> fragments = fm.getFragments();
        if (fragments == null || fragments.isEmpty()) {
            return null;
        }
        for (int i = fragments.size() - 1; i >= 0; i--) {
            Fragment f = fragments.get(i);
            if (f != null && f.isAdded() && f.isVisible() && f.getView() != null) {
                return f;
            }
        }
        return null;
    }

    private static boolean isInVisibleBranch(Fragment current, Fragment target) {
        if (current == target) {
            return true;
        }
        Fragment child = findLastVisibleFragment(current.getChildFragmentManager());
        return child != null && isInVisibleBranch(child, target);
    }

    static long computePollDelayMs() {
        long baseMs = Math.max(MIN_POLL_SEC, PatchPrefs.densityPollSec) * 1000L;
        int shift = Math.min(Math.max(0, consecutiveErrors), 4);
        return Math.min(baseMs << shift, MAX_BACKOFF_MS);
    }

    static void cancelPoll() {
        MAIN.removeCallbacks(POLL_TASK);
    }

    static void rescheduleAutoPoll() {
        cancelPoll();
        Fragment f = homeRef != null ? homeRef.get() : null;
        // onStart() 時点では isResumed() が false のため、スケジュール時は requireResumed=false にする
        if (!canAutoPoll(f, false)) {
            return;
        }
        MAIN.postDelayed(POLL_TASK, computePollDelayMs());
    }

    static void dismissActiveDialog() {
        AlertDialog d = activeDialog;
        activeDialog = null;
        activeHolder = null;
        if (d != null) {
            try {
                if (d.isShowing()) {
                    d.dismiss();
                }
            } catch (Throwable ignored) {
            }
        }
    }

    static void showDetailDialog(final Fragment fragment) {
        if (fragment == null || !fragment.isAdded()) {
            return;
        }
        Context ctx = fragment.getContext();
        if (ctx == null) {
            return;
        }
        dismissActiveDialog();

        int pad = dp(ctx, 20);
        LinearLayout body = new LinearLayout(ctx);
        body.setOrientation(LinearLayout.VERTICAL);
        body.setPadding(pad, dp(ctx, 12), pad, dp(ctx, 8));

        TextView badge = new TextView(ctx);
        badge.setTextColor(0xFFFFFFFF);
        badge.setTextSize(TypedValue.COMPLEX_UNIT_SP, 16.0f);
        badge.setTypeface(null, Typeface.BOLD);
        badge.setGravity(Gravity.CENTER);
        badge.setPadding(dp(ctx, 14), dp(ctx, 8), dp(ctx, 14), dp(ctx, 8));
        PatchColorPickerView.disableForceDark(badge);
        LinearLayout.LayoutParams badgeLp = new LinearLayout.LayoutParams(WRAP_CONTENT, WRAP_CONTENT);
        badgeLp.gravity = Gravity.CENTER_HORIZONTAL;
        body.addView(badge, badgeLp);

        LinearLayout barTrack = new LinearLayout(ctx);
        barTrack.setOrientation(LinearLayout.HORIZONTAL);
        barTrack.setWeightSum(100.0f);
        GradientDrawable trackBg = new GradientDrawable();
        trackBg.setShape(GradientDrawable.RECTANGLE);
        trackBg.setCornerRadius(dp(ctx, 5));
        trackBg.setColor(0xFFE5E7EB);
        barTrack.setBackground(trackBg);
        PatchColorPickerView.disableForceDark(barTrack);
        LinearLayout.LayoutParams trackLp = new LinearLayout.LayoutParams(MATCH_PARENT, dp(ctx, 10));
        trackLp.topMargin = dp(ctx, 12);
        trackLp.bottomMargin = dp(ctx, 14);
        body.addView(barTrack, trackLp);

        View barFill = new View(ctx);
        PatchColorPickerView.disableForceDark(barFill);
        barTrack.addView(barFill, new LinearLayout.LayoutParams(0, MATCH_PARENT, 0.0f));
        View barRest = new View(ctx);
        barTrack.addView(barRest, new LinearLayout.LayoutParams(0, MATCH_PARENT, 100.0f));

        TextView info = new TextView(ctx);
        info.setTextColor(0xFF232A37);
        info.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13.0f);
        info.setLineSpacing(dp(ctx, 3), 1.0f);
        body.addView(info, new LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT));

        TextView historyTitle = new TextView(ctx);
        historyTitle.setText("直近の推移（最大5件）");
        historyTitle.setTextColor(0xFF232A37);
        historyTitle.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13.0f);
        historyTitle.setTypeface(null, Typeface.BOLD);
        LinearLayout.LayoutParams htLp = new LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT);
        htLp.topMargin = dp(ctx, 12);
        htLp.bottomMargin = dp(ctx, 4);
        body.addView(historyTitle, htLp);

        TextView historyView = new TextView(ctx);
        historyView.setTextColor(0xFF555555);
        historyView.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12.0f);
        historyView.setTypeface(Typeface.MONOSPACE, Typeface.NORMAL);
        historyView.setLineSpacing(dp(ctx, 2), 1.0f);
        body.addView(historyView, new LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT));

        final AlertDialog dialog = new AlertDialog.Builder(ctx)
                .setTitle("食堂の混雑状況")
                .setView(body)
                .setPositiveButton("今すぐ更新", null)
                .setNegativeButton("閉じる", null)
                .create();
        dialog.setOnDismissListener(new DialogInterface.OnDismissListener() {
            @Override
            public void onDismiss(DialogInterface d) {
                if (activeDialog == dialog) {
                    activeDialog = null;
                    activeHolder = null;
                }
            }
        });

        activeDialog = dialog;
        activeHolder = new DialogHolder(badge, barFill, barRest, info, historyTitle, historyView);
        populateDialog(ctx, activeHolder);

        dialog.show();
        View positive = dialog.getButton(DialogInterface.BUTTON_POSITIVE);
        if (positive != null) {
            positive.setOnClickListener(new View.OnClickListener() {
                @Override
                public void onClick(View v) {
                    // ダイアログを閉じずに再取得し、応答到着時にリアルタイム更新する
                    requestRefresh(fragment, true);
                }
            });
        }
    }

    static void updateActiveDialog() {
        AlertDialog dialog = activeDialog;
        DialogHolder h = activeHolder;
        if (dialog == null || h == null || !dialog.isShowing()) {
            return;
        }
        populateDialog(dialog.getContext(), h);
    }

    static void populateDialog(Context ctx, DialogHolder h) {
        if (lastDensity != null) {
            int pct = lastDensity.intValue();
            int level = levelOf(pct);
            int color = colorOf(level);
            h.badgeView.setText(pct + "%  " + labelOf(level));
            GradientDrawable badgeBg = new GradientDrawable();
            badgeBg.setShape(GradientDrawable.RECTANGLE);
            badgeBg.setCornerRadius(dp(ctx, 16));
            badgeBg.setColor(color);
            h.badgeView.setBackground(badgeBg);

            int clamped = Math.max(0, Math.min(100, pct));
            GradientDrawable fillBg = new GradientDrawable();
            fillBg.setShape(GradientDrawable.RECTANGLE);
            fillBg.setCornerRadius(dp(ctx, 5));
            fillBg.setColor(color);
            h.barFill.setBackground(fillBg);
            h.barFill.setLayoutParams(new LinearLayout.LayoutParams(0, MATCH_PARENT, clamped));
            h.barRest.setLayoutParams(new LinearLayout.LayoutParams(0, MATCH_PARENT, 100 - clamped));
        } else {
            h.badgeView.setText("取得中...");
            GradientDrawable badgeBg = new GradientDrawable();
            badgeBg.setShape(GradientDrawable.RECTANGLE);
            badgeBg.setCornerRadius(dp(ctx, 16));
            badgeBg.setColor(0xFF9CA3AF);
            h.badgeView.setBackground(badgeBg);
            h.barFill.setLayoutParams(new LinearLayout.LayoutParams(0, MATCH_PARENT, 0.0f));
            h.barRest.setLayoutParams(new LinearLayout.LayoutParams(0, MATCH_PARENT, 100.0f));
        }

        StringBuilder sb = new StringBuilder();
        String meal = currentMealTypeLabel;
        if (!currentMealTime.isEmpty()) {
            meal = meal.isEmpty() ? currentMealTime : meal + " " + currentMealTime;
        }
        sb.append("食事枠: ").append(meal.isEmpty() ? "-" : meal).append('\n');
        sb.append("受付状態: ")
                .append(currentCheckInTime ? "チェックイン受付中" : "チェックイン時間外")
                .append('\n');
        sb.append("最終更新: ");
        if (lastUpdatedMs > 0L) {
            sb.append(formatTime(lastUpdatedMs))
                    .append("（")
                    .append(formatRelative(lastUpdatedMs))
                    .append("）");
        } else {
            sb.append("未取得");
        }
        sb.append('\n');
        sb.append("自動更新: ");
        if (PatchPrefs.densityPollSec <= 0) {
            sb.append("オフ");
        } else if (!currentCheckInTime) {
            sb.append(PatchPrefs.densityPollSec).append("秒設定（受付時間外のため停止中）");
        } else if (consecutiveErrors > 0) {
            sb.append("バックオフ中（次回 ").append(computePollDelayMs() / 1000L).append("秒後）");
        } else {
            sb.append(PatchPrefs.densityPollSec).append("秒ごと（ホーム表示中のみ）");
        }
        h.infoView.setText(sb.toString());

        if (HISTORY.isEmpty()) {
            h.historyTitle.setVisibility(View.GONE);
            h.historyView.setVisibility(View.GONE);
        } else {
            h.historyTitle.setVisibility(View.VISIBLE);
            h.historyView.setVisibility(View.VISIBLE);
            StringBuilder hb = new StringBuilder();
            for (int i = 0; i < HISTORY.size(); i++) {
                HistoryEntry e = HISTORY.get(i);
                if (i > 0) {
                    hb.append('\n');
                }
                hb.append(formatTime(e.timeMs))
                        .append("   ")
                        .append(e.pct)
                        .append("%（")
                        .append(labelOf(levelOf(e.pct)))
                        .append("）");
            }
            h.historyView.setText(hb.toString());
        }
    }
}
