package vn.com.bravesoft.androidapp.patch;

import android.animation.ValueAnimator;
import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.RectF;
import android.view.animation.DecelerateInterpolator;
import android.widget.CompoundButton;
import android.widget.Switch;

/**
 * パッチ設定画面のスイッチ (Material 3 風)。
 *
 * <p>公式テーマの Switch は OS や端末ごとに見た目が変わり、テーマカラーも反映されないので
 * 自前で描く。オフは枠線と小さいつまみ、オンはテーマカラーの塗りとチェック入りのつまみ。
 */
final class PatchSettingsSwitch extends CompoundButton {

    private final PatchSettingsStyle style;
    private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final RectF track = new RectF();
    private final Path check = new Path();
    /** 0 = オフ、1 = オン。切替時はこの間をアニメーションする。 */
    private float position;
    private ValueAnimator animator;

    PatchSettingsSwitch(Context context, PatchSettingsStyle style) {
        super(context, null, 0);
        this.style = style;
        setButtonDrawable(null);
        setBackground(null);
    }

    @Override
    public void setChecked(boolean checked) {
        super.setChecked(checked);
        if (style == null) {
            return; // 親のコンストラクタからの呼び出し
        }
        float target = isChecked() ? 1f : 0f;
        if (animator != null) {
            animator.cancel();
        }
        if (position == target) {
            return;
        }
        if (!isAttachedToWindow() || !isLaidOut()) {
            position = target;
            invalidate();
            return;
        }
        animator = ValueAnimator.ofFloat(position, target);
        animator.setDuration(180);
        animator.setInterpolator(new DecelerateInterpolator());
        animator.addUpdateListener(new ValueAnimator.AnimatorUpdateListener() {
            @Override
            public void onAnimationUpdate(ValueAnimator a) {
                position = (float) a.getAnimatedValue();
                invalidate();
            }
        });
        animator.start();
    }

    @Override
    protected void onMeasure(int widthMeasureSpec, int heightMeasureSpec) {
        setMeasuredDimension(style.dp(48), style.dp(28));
    }

    @Override
    protected void onDraw(Canvas canvas) {
        float unit = style.density;
        float width = getWidth();
        float height = getHeight();
        float radius = height / 2f;
        float p = position;

        track.set(0f, 0f, width, height);
        paint.setStyle(Paint.Style.FILL);
        paint.setColor(PatchThemeColor.blendRgb(style.trackOff, style.accent, p));
        canvas.drawRoundRect(track, radius, radius, paint);
        if (p < 1f) {
            float line = 2f * unit;
            paint.setStyle(Paint.Style.STROKE);
            paint.setStrokeWidth(line);
            paint.setColor((style.outline & 0x00FFFFFF) | (Math.round(255 * (1f - p)) << 24));
            track.inset(line / 2f, line / 2f);
            canvas.drawRoundRect(track, radius - line / 2f, radius - line / 2f, paint);
        }

        float cx = radius + (width - 2f * radius) * p;
        float cy = height / 2f;
        paint.setStyle(Paint.Style.FILL);
        paint.setColor(PatchThemeColor.blendRgb(style.outline, style.onAccent, p));
        canvas.drawCircle(cx, cy, (7f + 3.5f * p) * unit, paint);

        if (p > 0.5f) {
            float s = 6f * unit * (p - 0.5f) * 2f;
            check.reset();
            check.moveTo(cx - s * 0.75f, cy + s * 0.05f);
            check.lineTo(cx - s * 0.2f, cy + s * 0.55f);
            check.lineTo(cx + s * 0.8f, cy - s * 0.5f);
            paint.setStyle(Paint.Style.STROKE);
            paint.setStrokeWidth(2f * unit);
            paint.setStrokeCap(Paint.Cap.ROUND);
            paint.setStrokeJoin(Paint.Join.ROUND);
            paint.setColor(style.accent);
            canvas.drawPath(check, paint);
        }
    }

    @Override
    public CharSequence getAccessibilityClassName() {
        return Switch.class.getName();
    }

    @Override
    protected void onDetachedFromWindow() {
        if (animator != null) {
            animator.end();
        }
        super.onDetachedFromWindow();
    }
}
