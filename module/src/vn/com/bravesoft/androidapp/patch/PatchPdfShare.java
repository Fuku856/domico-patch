package vn.com.bravesoft.androidapp.patch;

import android.app.AlertDialog;
import android.content.ActivityNotFoundException;
import android.content.ClipData;
import android.content.ContentResolver;
import android.content.ContentValues;
import android.content.Context;
import android.content.DialogInterface;
import android.content.Intent;
import android.content.res.Resources;
import android.graphics.Typeface;
import android.net.Uri;
import android.os.Build;
import android.os.Environment;
import android.os.Handler;
import android.os.Looper;
import android.provider.MediaStore;
import android.view.View;
import android.widget.TextView;
import android.widget.Toast;
import androidx.core.content.FileProvider;
import androidx.fragment.app.Fragment;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.util.Locale;
import java.util.concurrent.atomic.AtomicInteger;

/**
 * PDF 閲覧画面（お知らせ PDF / 緊急 PDF）のツールバーに「共有」を追加する。
 *
 * <ul>
 *   <li>外部アプリで開く（{@code ACTION_VIEW}）</li>
 *   <li>他のアプリへ共有（{@code ACTION_SEND}）</li>
 *   <li>ダウンロードフォルダに保存（API 29+: MediaStore.Downloads / API 28-: externalFilesDir）</li>
 * </ul>
 *
 * <p>公式 {@code res/xml/file_paths.xml} は {@code <external-path path="." />} のみを許可しており
 * {@code getFilesDir()} 配下をそのまま {@link FileProvider} へ渡せないため、
 * {@code getExternalCacheDir()/shared_pdf/} へ一時コピーしてから URI を発行する。
 */
public final class PatchPdfShare {

    private static final int COLOR_ACTION_BLUE = 0xFF1976D2;
    private static final int MAX_BASENAME_LEN = 60;
    private static final long CACHE_TTL_MS = 3_600_000L;
    private static final String SHARED_DIR_NAME = "shared_pdf";
    private static final String MIME_PDF = "application/pdf";
    static final Handler MAIN = new Handler(Looper.getMainLooper());
    static final AtomicInteger CACHE_SEQ = new AtomicInteger();

    private PatchPdfShare() {}

    /** PDF 読み込み完了後にツールバー右端の {@code tvRight} へ「共有」ボタンを配置する。 */
    public static void install(final Fragment fragment) {
        if (!PatchPrefs.pdfShareEnabled || fragment == null) {
            return;
        }
        try {
            if (!fragment.isAdded()) {
                return;
            }
            final Context ctx = fragment.getContext();
            View root = fragment.getView();
            if (ctx == null || root == null) {
                return;
            }
            final File pdfFile = resolvePdfFile(fragment);
            if (pdfFile == null || !pdfFile.exists() || pdfFile.length() <= 0L) {
                return;
            }
            Resources res = ctx.getResources();
            String pkg = ctx.getPackageName();
            TextView tvRight = findTextView(root, res, pkg, "tvRight");
            if (tvRight == null) {
                return;
            }
            final TextView tvCenter = findTextView(root, res, pkg, "tvCenter");
            final String displayName = buildDisplayName(tvCenter, pdfFile);

            tvRight.setText("共有");
            tvRight.setTextColor(COLOR_ACTION_BLUE);
            tvRight.setTypeface(tvRight.getTypeface(), Typeface.BOLD);
            tvRight.setVisibility(View.VISIBLE);
            tvRight.setClickable(true);
            tvRight.setOnClickListener(new View.OnClickListener() {
                @Override
                public void onClick(View v) {
                    showMenu(fragment, pdfFile, displayName);
                }
            });
        } catch (Throwable ignored) {
            // PDF 閲覧自体を壊さない。
        }
    }

    static TextView findTextView(View root, Resources res, String pkg, String name) {
        int id = res.getIdentifier(name, "id", pkg);
        if (id == 0) {
            return null;
        }
        View v = root.findViewById(id);
        return v instanceof TextView ? (TextView) v : null;
    }

    static File resolvePdfFile(Fragment fragment) {
        Class<?> cls = fragment.getClass();
        try {
            Method m = cls.getMethod("getFilePDF");
            Object res = m.invoke(fragment);
            if (res instanceof File) {
                return (File) res;
            }
        } catch (Throwable ignored) {
        }
        try {
            Field f = cls.getDeclaredField("filePDF");
            f.setAccessible(true);
            Object res = f.get(fragment);
            if (res instanceof File) {
                return (File) res;
            }
        } catch (Throwable ignored) {
        }
        return null;
    }

    static String buildDisplayName(TextView tvCenter, File src) {
        String raw = null;
        if (tvCenter != null && tvCenter.getText() != null) {
            String t = tvCenter.getText().toString().trim();
            if (!t.isEmpty()) {
                raw = t;
            }
        }
        if (raw == null || raw.isEmpty()) {
            raw = src.getName();
        }
        if (raw.toLowerCase(Locale.ROOT).endsWith(".pdf")) {
            raw = raw.substring(0, raw.length() - 4);
        }
        String sanitized = raw.replaceAll("[\\\\/:*?\"<>|\\r\\n\\t]", "_").trim();
        if (sanitized.length() > MAX_BASENAME_LEN) {
            sanitized = sanitized.substring(0, MAX_BASENAME_LEN);
        }
        sanitized = stripEdges(sanitized);
        if (sanitized.isEmpty()) {
            sanitized = "domico_document";
        }
        return sanitized + ".pdf";
    }

    static String stripEdges(String s) {
        int start = 0;
        int end = s.length();
        while (start < end) {
            char c = s.charAt(start);
            if (c == '.' || Character.isWhitespace(c)) {
                start++;
            } else {
                break;
            }
        }
        while (end > start) {
            char c = s.charAt(end - 1);
            if (c == '.' || Character.isWhitespace(c)) {
                end--;
            } else {
                break;
            }
        }
        return s.substring(start, end);
    }

    static void showMenu(final Fragment fragment, final File pdfFile, final String displayName) {
        if (!fragment.isAdded()) {
            return;
        }
        final Context ctx = fragment.getContext();
        if (ctx == null) {
            return;
        }
        String[] items = new String[]{
                "外部アプリで開く",
                "他のアプリへ共有",
                "ダウンロードに保存"
        };
        new AlertDialog.Builder(ctx)
                .setTitle("PDF")
                .setItems(items, new DialogInterface.OnClickListener() {
                    @Override
                    public void onClick(DialogInterface dialog, int which) {
                        if (which == 0) {
                            launchWithCacheCopy(fragment, pdfFile, displayName, false);
                        } else if (which == 1) {
                            launchWithCacheCopy(fragment, pdfFile, displayName, true);
                        } else if (which == 2) {
                            saveToDownloads(fragment, pdfFile, displayName);
                        }
                    }
                })
                .show();
    }

    static void launchWithCacheCopy(
            final Fragment fragment,
            final File pdfFile,
            final String displayName,
            final boolean isShare) {
        final Context ctx = fragment.getContext();
        if (ctx == null) {
            return;
        }
        final Context appCtx = ctx.getApplicationContext();
        runInBackground(new Runnable() {
            @Override
            public void run() {
                if (!pdfFile.exists() || pdfFile.length() <= 0L) {
                    toast(appCtx, "PDF ファイルが見つかりません");
                    return;
                }
                final Uri uri;
                try {
                    File dst = copyToSharedCache(appCtx, pdfFile, displayName);
                    uri = FileProvider.getUriForFile(
                            appCtx, appCtx.getPackageName() + ".provider", dst);
                } catch (Throwable e) {
                    toast(appCtx, "PDF の準備に失敗しました");
                    return;
                }
                MAIN.post(new Runnable() {
                    @Override
                    public void run() {
                        Context uiCtx = fragment.isAdded() ? fragment.getContext() : null;
                        if (uiCtx == null) {
                            return;
                        }
                        if (isShare) {
                            Intent send = new Intent(Intent.ACTION_SEND);
                            send.setType(MIME_PDF);
                            send.putExtra(Intent.EXTRA_STREAM, uri);
                            send.putExtra(Intent.EXTRA_SUBJECT, displayName);
                            send.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
                            send.setClipData(ClipData.newRawUri(displayName, uri));
                            try {
                                Intent chooser = Intent.createChooser(send, "PDF を共有");
                                chooser.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
                                uiCtx.startActivity(chooser);
                            } catch (Throwable e) {
                                Toast.makeText(uiCtx, "共有に失敗しました", Toast.LENGTH_SHORT).show();
                            }
                        } else {
                            Intent view = new Intent(Intent.ACTION_VIEW);
                            view.setDataAndType(uri, MIME_PDF);
                            view.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
                            try {
                                uiCtx.startActivity(view);
                            } catch (ActivityNotFoundException e) {
                                Toast.makeText(
                                        uiCtx,
                                        "PDF を開けるアプリが見つかりません",
                                        Toast.LENGTH_SHORT).show();
                            } catch (Throwable e) {
                                Toast.makeText(uiCtx, "外部アプリで開けませんでした", Toast.LENGTH_SHORT).show();
                            }
                        }
                    }
                });
            }
        });
    }

    static File copyToSharedCache(Context appCtx, File src, String displayName) throws IOException {
        File cacheRoot = appCtx.getExternalCacheDir();
        if (cacheRoot == null) {
            throw new IOException("external cache unavailable");
        }
        File root = new File(cacheRoot, SHARED_DIR_NAME);
        if (!root.exists() && !root.mkdirs()) {
            throw new IOException("failed to create shared_pdf dir");
        }
        pruneOldFiles(root);
        // 外部 PDF アプリが閲覧中のファイルを truncate しないよう、呼び出しごとにサブディレクトリを分離する。
        String sub = System.currentTimeMillis() + "_" + CACHE_SEQ.incrementAndGet();
        File dir = new File(root, sub);
        if (!dir.exists() && !dir.mkdirs()) {
            throw new IOException("failed to create shared_pdf session dir");
        }
        File dst = new File(dir, displayName);
        copyFile(src, dst);
        return dst;
    }

    static void pruneOldFiles(File dir) {
        File[] files = dir.listFiles();
        if (files == null) {
            return;
        }
        long cutoff = System.currentTimeMillis() - CACHE_TTL_MS;
        for (File f : files) {
            if (f.lastModified() < cutoff) {
                deleteRecursively(f);
            }
        }
    }

    static void deleteRecursively(File target) {
        if (target == null) {
            return;
        }
        if (target.isDirectory()) {
            File[] children = target.listFiles();
            if (children != null) {
                for (File child : children) {
                    deleteRecursively(child);
                }
            }
        }
        //noinspection ResultOfMethodCallIgnored
        target.delete();
    }

    static void saveToDownloads(
            final Fragment fragment,
            final File pdfFile,
            final String displayName) {
        final Context ctx = fragment.getContext();
        if (ctx == null) {
            return;
        }
        final Context appCtx = ctx.getApplicationContext();
        runInBackground(new Runnable() {
            @Override
            public void run() {
                if (!pdfFile.exists() || pdfFile.length() <= 0L) {
                    toast(appCtx, "PDF ファイルが見つかりません");
                    return;
                }
                try {
                    if (Build.VERSION.SDK_INT >= 29) {
                        saveWithMediaStore(appCtx, pdfFile, displayName);
                        toast(appCtx, "ダウンロードに保存しました");
                    } else {
                        File saved = saveLegacy(appCtx, pdfFile, displayName);
                        toast(appCtx, "アプリ領域の Download に保存しました: " + saved.getName());
                    }
                } catch (Throwable e) {
                    toast(appCtx, "保存に失敗しました");
                }
            }
        });
    }

    static void saveWithMediaStore(Context appCtx, File src, String displayName) throws IOException {
        ContentResolver resolver = appCtx.getContentResolver();
        ContentValues values = new ContentValues();
        values.put(MediaStore.MediaColumns.DISPLAY_NAME, displayName);
        values.put(MediaStore.MediaColumns.MIME_TYPE, MIME_PDF);
        values.put(MediaStore.MediaColumns.RELATIVE_PATH, Environment.DIRECTORY_DOWNLOADS);
        values.put(MediaStore.MediaColumns.IS_PENDING, 1);

        Uri uri = resolver.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, values);
        if (uri == null) {
            throw new IOException("MediaStore insert returned null");
        }
        try {
            OutputStream out = resolver.openOutputStream(uri);
            if (out == null) {
                throw new IOException("openOutputStream returned null");
            }
            try (InputStream in = new FileInputStream(src); OutputStream os = out) {
                copyStream(in, os);
            }
            ContentValues done = new ContentValues();
            done.put(MediaStore.MediaColumns.IS_PENDING, 0);
            resolver.update(uri, done, null, null);
        } catch (Throwable e) {
            try {
                resolver.delete(uri, null, null);
            } catch (Throwable ignored) {
            }
            if (e instanceof IOException) {
                throw (IOException) e;
            }
            throw new IOException(e);
        }
    }

    static File saveLegacy(Context appCtx, File src, String displayName) throws IOException {
        File dir = appCtx.getExternalFilesDir(Environment.DIRECTORY_DOWNLOADS);
        if (dir == null) {
            throw new IOException("external downloads dir unavailable");
        }
        if (!dir.exists() && !dir.mkdirs()) {
            throw new IOException("failed to create downloads dir");
        }
        File dst = uniqueFile(dir, displayName);
        copyFile(src, dst);
        return dst;
    }

    static File uniqueFile(File dir, String displayName) {
        File candidate = new File(dir, displayName);
        if (!candidate.exists()) {
            return candidate;
        }
        String base = displayName;
        String ext = "";
        int dot = displayName.lastIndexOf('.');
        if (dot > 0) {
            base = displayName.substring(0, dot);
            ext = displayName.substring(dot);
        }
        for (int i = 1; i < 1000; i++) {
            File next = new File(dir, base + " (" + i + ")" + ext);
            if (!next.exists()) {
                return next;
            }
        }
        return new File(dir, base + "_" + System.currentTimeMillis() + ext);
    }

    static void copyFile(File src, File dst) throws IOException {
        try (InputStream in = new FileInputStream(src);
                OutputStream out = new FileOutputStream(dst)) {
            copyStream(in, out);
        }
    }

    static void copyStream(InputStream in, OutputStream out) throws IOException {
        byte[] buf = new byte[8192];
        int n;
        while ((n = in.read(buf)) != -1) {
            out.write(buf, 0, n);
        }
        out.flush();
    }

    static void runInBackground(Runnable task) {
        Thread t = new Thread(task, "domico-pdf-share");
        t.setDaemon(true);
        t.start();
    }

    static void toast(final Context appCtx, final String msg) {
        MAIN.post(new Runnable() {
            @Override
            public void run() {
                try {
                    Toast.makeText(appCtx, msg, Toast.LENGTH_SHORT).show();
                } catch (Throwable ignored) {
                }
            }
        });
    }
}
