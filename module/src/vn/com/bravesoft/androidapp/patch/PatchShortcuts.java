package vn.com.bravesoft.androidapp.patch;

import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.ShortcutInfo;
import android.content.pm.ShortcutManager;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.RectF;
import android.graphics.drawable.Icon;
import android.os.Build;
import java.util.Arrays;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.UUID;

/**
 * アプリアイコン長押しの動的ショートカット（Android 7.1 / API 25+）を管理する。
 *
 * <p>各ショートカットの Intent にインストール固有ランダムトークンを埋め込み、
 * 外部アプリからの偽装を防止しつつ、{@code open_checkin_intent} がオフでも
 * 自身のランチャーショートカットは動作するようにする。
 */
public final class PatchShortcuts {

    static final String EXTRA_SHORTCUT_TOKEN = "domico_patch_shortcut_token";
    static final List<String> SHORTCUT_IDS = Arrays.asList(
            "sc_checkin", "sc_meal", "sc_message", "sc_overnight");

    private static final int SCHEMA_VERSION = 1;
    private static final String KEY_SHORTCUT_VER = "shortcut_schema_ver";
    private static final String MAIN_ACTIVITY = "vn.com.bravesoft.androidapp.MainActivity";
    private static final int ICON_SIZE_PX = 108;

    private static final int KIND_CHECKIN = 0;
    private static final int KIND_MEAL = 1;
    private static final int KIND_MESSAGE = 2;
    private static final int KIND_OVERNIGHT = 3;

    private PatchShortcuts() {}

    static synchronized String getOrCreateToken(Context ctx) {
        SharedPreferences sp = ctx.getSharedPreferences(PatchPrefs.FILE, 0);
        String token = sp.getString(PatchPrefs.KEY_SHORTCUT_TOKEN, null);
        if (token == null || token.isEmpty()) {
            token = UUID.randomUUID().toString();
            sp.edit().putString(PatchPrefs.KEY_SHORTCUT_TOKEN, token).commit();
        }
        return token;
    }

    static boolean isValidShortcutIntent(Context ctx, Intent intent) {
        if (!PatchPrefs.shortcutsEnabled || ctx == null || intent == null) {
            return false;
        }
        String supplied = intent.getStringExtra(EXTRA_SHORTCUT_TOKEN);
        if (supplied == null || supplied.isEmpty()) {
            return false;
        }
        String expected = ctx.getSharedPreferences(PatchPrefs.FILE, 0)
                .getString(PatchPrefs.KEY_SHORTCUT_TOKEN, null);
        return expected != null && !expected.isEmpty() && expected.equals(supplied);
    }

    /** 現在の設定に合わせて動的ショートカットをバックグラウンドで同期する。 */
    public static void sync(Context ctx) {
        if (ctx == null || Build.VERSION.SDK_INT < 25) {
            return;
        }
        final Context appCtx = ctx.getApplicationContext();
        if (appCtx == null) {
            return;
        }
        Thread t = new Thread(new Runnable() {
            @Override
            public void run() {
                syncInternal(appCtx);
            }
        }, "domico-shortcuts");
        t.setDaemon(true);
        t.start();
    }

    static synchronized void syncInternal(Context appCtx) {
        try {
            ShortcutManager sm = appCtx.getSystemService(ShortcutManager.class);
            if (sm == null) {
                return;
            }
            SharedPreferences sp = appCtx.getSharedPreferences(PatchPrefs.FILE, 0);
            if (!PatchPrefs.shortcutsEnabled) {
                // レート制限中でも削除・無効化は制限対象外のため先に実行する。
                sm.removeAllDynamicShortcuts();
                sm.disableShortcuts(SHORTCUT_IDS, "パッチ設定でショートカットが無効になっています");
                sp.edit().remove(KEY_SHORTCUT_VER).apply();
                return;
            }
            String token = getOrCreateToken(appCtx);
            if (isAlreadySynced(sp, sm, token)) {
                return;
            }
            if (sm.isRateLimitingActive()) {
                return;
            }
            sm.enableShortcuts(SHORTCUT_IDS);
            List<ShortcutInfo> shortcuts = Arrays.asList(
                    buildShortcut(appCtx, token, "sc_checkin", "チェックイン", "食堂チェックイン",
                            "checkin", 0xFF2E7D32, KIND_CHECKIN, 0),
                    buildShortcut(appCtx, token, "sc_meal", "食事予約", "食事予約を開く",
                            "meal", 0xFFEF6C00, KIND_MEAL, 1),
                    buildShortcut(appCtx, token, "sc_message", "メッセージ", "メッセージを開く",
                            "message", 0xFF1565C0, KIND_MESSAGE, 2),
                    buildShortcut(appCtx, token, "sc_overnight", "外泊届", "外泊届を開く",
                            "overnight", 0xFF6A1B9A, KIND_OVERNIGHT, 3));
            sm.setDynamicShortcuts(shortcuts);
            sp.edit().putInt(KEY_SHORTCUT_VER, SCHEMA_VERSION).apply();
        } catch (Throwable ignored) {
            // 起動・設定操作を壊さない。
        }
    }

    static boolean isAlreadySynced(SharedPreferences sp, ShortcutManager sm, String token) {
        if (sp.getInt(KEY_SHORTCUT_VER, 0) != SCHEMA_VERSION) {
            return false;
        }
        List<ShortcutInfo> current = sm.getDynamicShortcuts();
        if (current == null || current.size() != SHORTCUT_IDS.size()) {
            return false;
        }
        Set<String> expectedIds = new HashSet<>(SHORTCUT_IDS);
        for (ShortcutInfo info : current) {
            if (info == null || !expectedIds.remove(info.getId()) || !info.isEnabled()) {
                return false;
            }
            Intent intent = info.getIntent();
            if (intent == null || !token.equals(intent.getStringExtra(EXTRA_SHORTCUT_TOKEN))) {
                return false;
            }
        }
        return expectedIds.isEmpty();
    }

    private static ShortcutInfo buildShortcut(
            Context ctx,
            String token,
            String id,
            String shortLabel,
            String longLabel,
            String openValue,
            int bgColor,
            int iconKind,
            int rank) {
        Intent intent = new Intent(Intent.ACTION_VIEW)
                .setClassName(ctx.getPackageName(), MAIN_ACTIVITY)
                .putExtra(PatchOpenCheckin.EXTRA_OPEN, openValue)
                .putExtra(EXTRA_SHORTCUT_TOKEN, token);
        return new ShortcutInfo.Builder(ctx, id)
                .setShortLabel(shortLabel)
                .setLongLabel(longLabel)
                .setRank(rank)
                .setIcon(createIcon(bgColor, iconKind))
                .setIntent(intent)
                .build();
    }

    private static Icon createIcon(int bgColor, int kind) {
        Bitmap bmp = Bitmap.createBitmap(ICON_SIZE_PX, ICON_SIZE_PX, Bitmap.Config.ARGB_8888);
        Canvas c = new Canvas(bmp);
        c.drawColor(bgColor);

        Paint p = new Paint(Paint.ANTI_ALIAS_FLAG);
        p.setColor(0xFFFFFFFF);
        p.setStyle(Paint.Style.STROKE);
        p.setStrokeCap(Paint.Cap.ROUND);
        p.setStrokeJoin(Paint.Join.ROUND);

        switch (kind) {
            case KIND_CHECKIN: {
                p.setStrokeWidth(9f);
                Path check = new Path();
                check.moveTo(31f, 56f);
                check.lineTo(47f, 71f);
                check.lineTo(78f, 38f);
                c.drawPath(check, p);
                break;
            }
            case KIND_MEAL: {
                // フォーク（左）
                p.setStrokeWidth(5f);
                c.drawLine(40f, 32f, 40f, 76f, p);
                c.drawLine(34f, 32f, 34f, 46f, p);
                c.drawLine(46f, 32f, 46f, 46f, p);
                p.setStyle(Paint.Style.STROKE);
                c.drawArc(new RectF(34f, 40f, 46f, 52f), 0f, 180f, false, p);
                // スプーン（右）
                c.drawLine(67f, 52f, 67f, 76f, p);
                p.setStyle(Paint.Style.FILL);
                c.drawOval(new RectF(58f, 30f, 76f, 53f), p);
                break;
            }
            case KIND_MESSAGE: {
                p.setStyle(Paint.Style.FILL);
                c.drawRoundRect(new RectF(28f, 34f, 80f, 67f), 10f, 10f, p);
                Path tail = new Path();
                tail.moveTo(40f, 65f);
                tail.lineTo(36f, 78f);
                tail.lineTo(54f, 65f);
                tail.close();
                c.drawPath(tail, p);
                break;
            }
            case KIND_OVERNIGHT: {
                p.setStyle(Paint.Style.FILL);
                c.drawCircle(54f, 54f, 24f, p);
                p.setColor(bgColor);
                c.drawCircle(64f, 47f, 19f, p);
                break;
            }
            default:
                break;
        }
        return Build.VERSION.SDK_INT >= 26
                ? Icon.createWithAdaptiveBitmap(bmp)
                : Icon.createWithBitmap(bmp);
    }
}
