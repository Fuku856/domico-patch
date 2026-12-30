package vn.com.bravesoft.androidapp.patch;

import android.graphics.Canvas;
import android.graphics.ColorFilter;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.PixelFormat;
import android.graphics.Rect;
import android.graphics.drawable.Drawable;

import java.util.ArrayList;
import java.util.List;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * パッチ設定画面のアイコン。リソースを足せないのでコードで描く (24 x 24 グリッド)。
 *
 * <p>GitHub マークのパスは Simple Icons (CC0-1.0)。
 */
final class PatchSettingsIcons extends Drawable {

    /** 戻る矢印。 */
    static final int BACK = 0;
    static final int GITHUB = 1;

    private static final float GRID = 24f;

    private static final String GITHUB_PATH = "M12 .297c-6.63 0-12 5.373-12 12 0 5.303 3.438 9.8 "
            + "8.205 11.385.6.113.82-.258.82-.577 0-.285-.01-1.04-.015-2.04-3.338.724-4.042-1.61"
            + "-4.042-1.61C4.422 18.07 3.633 17.7 3.633 17.7c-1.087-.744.084-.729.084-.729 1.205"
            + ".084 1.838 1.236 1.838 1.236 1.07 1.835 2.809 1.305 3.495.998.108-.776.417-1.305"
            + ".76-1.605-2.665-.3-5.466-1.332-5.466-5.93 0-1.31.465-2.38 1.235-3.22-.135-.303"
            + "-.54-1.523.105-3.176 0 0 1.005-.322 3.3 1.23.96-.267 1.98-.399 3-.405 1.02.006 "
            + "2.04.138 3 .405 2.28-1.552 3.285-1.23 3.285-1.23.645 1.653.24 2.873.12 3.176.765"
            + ".84 1.23 1.91 1.23 3.22 0 4.61-2.805 5.625-5.475 5.92.42.36.81 1.096.81 2.22 0 "
            + "1.606-.015 2.896-.015 3.286 0 .315.21.69.825.57C20.565 22.092 24 17.592 24 12.297"
            + "c0-6.627-5.373-12-12-12";

    private static final Pattern TOKEN =
            Pattern.compile("[A-Za-z]|[-+]?(?:\\d*\\.\\d+|\\d+\\.?)");

    private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Path path;
    private final int size;

    PatchSettingsIcons(int type, int color, int sizePx) {
        size = sizePx;
        paint.setColor(color);
        if (type == GITHUB) {
            path = parse(GITHUB_PATH);
        } else {
            path = new Path();
            paint.setStyle(Paint.Style.STROKE);
            paint.setStrokeCap(Paint.Cap.ROUND);
            paint.setStrokeJoin(Paint.Join.ROUND);
            paint.setStrokeWidth(2f);
            path.moveTo(20f, 12f);
            path.lineTo(4.5f, 12f);
            path.moveTo(11f, 5f);
            path.lineTo(4f, 12f);
            path.lineTo(11f, 19f);
        }
        setBounds(0, 0, sizePx, sizePx);
    }

    @Override
    public void draw(Canvas canvas) {
        Rect bounds = getBounds();
        int save = canvas.save();
        canvas.translate(bounds.left, bounds.top);
        canvas.scale(bounds.width() / GRID, bounds.height() / GRID);
        canvas.drawPath(path, paint);
        canvas.restoreToCount(save);
    }

    @Override
    public int getIntrinsicWidth() {
        return size;
    }

    @Override
    public int getIntrinsicHeight() {
        return size;
    }

    @Override
    public void setAlpha(int alpha) {
        paint.setAlpha(alpha);
        invalidateSelf();
    }

    @Override
    public void setColorFilter(ColorFilter filter) {
        paint.setColorFilter(filter);
        invalidateSelf();
    }

    @SuppressWarnings("deprecation")
    @Override
    public int getOpacity() {
        return PixelFormat.TRANSLUCENT;
    }

    /** {@link #GITHUB_PATH} に出てくる命令 (M / C / S と相対版) だけを読む SVG パスパーサ。 */
    private static Path parse(String data) {
        List<String> tokens = new ArrayList<>();
        Matcher m = TOKEN.matcher(data);
        while (m.find()) {
            tokens.add(m.group());
        }
        Path p = new Path();
        float x = 0;
        float y = 0;
        float ctrlX = 0;
        float ctrlY = 0;
        char cmd = 'M';
        int i = 0;
        while (i < tokens.size()) {
            if (Character.isLetter(tokens.get(i).charAt(0))) {
                cmd = tokens.get(i++).charAt(0);
            }
            boolean rel = Character.isLowerCase(cmd);
            float ox = rel ? x : 0;
            float oy = rel ? y : 0;
            char op = Character.toUpperCase(cmd);
            if (op == 'M') {
                x = ox + num(tokens, i++);
                y = oy + num(tokens, i++);
                p.moveTo(x, y);
            } else if (op == 'C' || op == 'S') {
                float x1;
                float y1;
                if (op == 'C') {
                    x1 = ox + num(tokens, i++);
                    y1 = oy + num(tokens, i++);
                } else {
                    // S の前は必ず C か S なので、直前の制御点を折り返す
                    x1 = 2 * x - ctrlX;
                    y1 = 2 * y - ctrlY;
                }
                ctrlX = ox + num(tokens, i++);
                ctrlY = oy + num(tokens, i++);
                x = ox + num(tokens, i++);
                y = oy + num(tokens, i++);
                p.cubicTo(x1, y1, ctrlX, ctrlY, x, y);
            } else {
                return p;
            }
        }
        p.close();
        return p;
    }

    private static float num(List<String> tokens, int index) {
        return Float.parseFloat(tokens.get(index));
    }
}
