package vn.com.bravesoft.androidapp.patch;

import android.app.Dialog;
import android.content.Context;
import android.content.res.ColorStateList;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.ColorDrawable;
import android.graphics.drawable.GradientDrawable;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.view.Window;
import android.widget.LinearLayout;
import android.widget.RadioButton;
import android.widget.ScrollView;
import android.widget.TextView;

/**
 * パッチ設定画面と選択ダイアログの配色・寸法。
 *
 * <p>ダークモード中は Force Dark の色反転に任せず、専用の配色で描く
 * ({@link #excludeFromForceDark} で反転の対象から外す)。開いた時点の設定で決まるので、
 * ダークモードやテーマカラーが変わったら作り直すこと。
 */
final class PatchSettingsStyle {

    static final Typeface MEDIUM = Typeface.create("sans-serif-medium", Typeface.NORMAL);

    private static final int MATCH_PARENT = ViewGroup.LayoutParams.MATCH_PARENT;
    private static final int WRAP_CONTENT = ViewGroup.LayoutParams.WRAP_CONTENT;

    interface ChoiceCallback {
        void onSelected(int index);
    }

    final boolean dark;
    final float density;
    /** 画面の地。 */
    final int background;
    /** 設定行を載せるカード。 */
    final int surface;
    /** 画面の上に重ねるダイアログ。 */
    final int dialogSurface;
    final int text;
    final int textSecondary;
    final int divider;
    final int warning;
    /** スイッチがオフのときの塗りと、枠線・つまみ。 */
    final int trackOff;
    final int outline;
    /** テーマカラー。塗りに使う。 */
    final int accent;
    /** {@link #accent} の上に載せる色。 */
    final int onAccent;
    /** テーマカラーを文字として読める明るさに寄せた色 (既定の黄色は白地で読めないため)。 */
    final int accentText;

    PatchSettingsStyle(Context ctx) {
        dark = isDark();
        density = ctx.getResources().getDisplayMetrics().density;
        if (dark) {
            background = 0xFF000000;
            surface = 0xFF1C1C1E;
            dialogSurface = 0xFF2C2C2E;
            text = 0xFFF2F2F7;
            textSecondary = 0xFF9E9EA6;
            divider = 0x1FFFFFFF;
            warning = 0xFFFF8A80;
            trackOff = 0xFF39393D;
        } else {
            background = 0xFFF2F2F7;
            surface = 0xFFFFFFFF;
            dialogSurface = 0xFFFFFFFF;
            text = 0xFF1C1C1E;
            textSecondary = 0xFF6C6C72;
            divider = 0x1F000000;
            warning = 0xFFC62828;
            trackOff = 0xFFE5E5EA;
        }
        outline = 0xFF8E8E93;

        int theme = 0xFF000000 | PatchThemeColor.resolveEffectiveColor(ctx);
        double themeL = PatchDarkTint.toLab(theme)[0];
        // ほぼ白・ほぼ黒のテーマカラーだけ、カードに埋もれないよう明るさを寄せる
        accent = (dark ? themeL < 25.0 : themeL > 90.0)
                ? PatchThemeColor.bottomBarColor(ctx, theme) : theme;
        onAccent = PatchThemeColor.onPrimaryColor(accent);
        double[] lab = PatchDarkTint.toLab(accent);
        double lightness = dark ? Math.max(lab[0], 70.0) : Math.min(lab[0], 42.0);
        accentText = lightness == lab[0]
                ? accent : PatchDarkTint.fromLab(lightness, lab[1], lab[2], 0xFF);
    }

    /** アプリが今、暗く描かれているか。準備に失敗してライトのままの場合は false。 */
    static boolean isDark() {
        return PatchDarkMode.sPrepared && PatchDarkMode.shouldDark();
    }

    static int dialogTheme(boolean dark) {
        return dark ? android.R.style.Theme_Material_NoActionBar
                : android.R.style.Theme_Material_Light_NoActionBar;
    }

    static void excludeFromForceDark(View root) {
        PatchColorPickerView.disableForceDark(root);
    }

    int dp(float value) {
        return (int) (value * density + 0.5f);
    }

    GradientDrawable rounded(int color, float radiusDp) {
        GradientDrawable shape = new GradientDrawable();
        shape.setColor(color);
        shape.setCornerRadius(radiusDp * density);
        return shape;
    }

    TextView label(Context ctx, CharSequence value, float sp, int color) {
        TextView view = new TextView(ctx);
        view.setText(value);
        view.setTextSize(TypedValue.COMPLEX_UNIT_SP, sp);
        view.setTextColor(color);
        return view;
    }

    static void setRipple(View view, int attribute) {
        TypedValue value = new TypedValue();
        if (view.getContext().getTheme().resolveAttribute(attribute, value, true)
                && value.resourceId != 0) {
            view.setBackgroundResource(value.resourceId);
        }
    }

    /** 単一選択のダイアログ。選ぶとすぐ閉じて {@code callback} を呼ぶ。 */
    static void showChoiceDialog(
            Context ctx, String title, String[] labels, int selected,
            final ChoiceCallback callback) {
        PatchSettingsStyle s = new PatchSettingsStyle(ctx);
        final Dialog dialog = new Dialog(ctx, s.dark
                ? android.R.style.Theme_Material_Dialog_NoActionBar
                : android.R.style.Theme_Material_Light_Dialog_NoActionBar);
        Context ui = dialog.getContext();

        LinearLayout card = new LinearLayout(ui);
        card.setOrientation(LinearLayout.VERTICAL);
        card.setPadding(0, s.dp(24), 0, s.dp(12));
        card.setBackground(s.rounded(s.dialogSurface, 28));
        card.setClipToOutline(true);
        excludeFromForceDark(card);

        TextView heading = s.label(ui, title, 20, s.text);
        heading.setPadding(s.dp(24), 0, s.dp(24), s.dp(12));
        card.addView(heading);

        LinearLayout options = new LinearLayout(ui);
        options.setOrientation(LinearLayout.VERTICAL);
        ColorStateList tint = new ColorStateList(
                new int[][] {{android.R.attr.state_checked}, {}},
                new int[] {s.accentText, s.outline});
        for (int i = 0; i < labels.length; i++) {
            final int index = i;
            RadioButton option = new RadioButton(ui);
            option.setText(labels[i]);
            option.setTextSize(TypedValue.COMPLEX_UNIT_SP, 16);
            option.setTextColor(s.text);
            option.setButtonTintList(tint);
            option.setChecked(i == selected);
            option.setMinHeight(s.dp(52));
            option.setGravity(Gravity.CENTER_VERTICAL);
            setRipple(option, android.R.attr.selectableItemBackground);
            // 左の余白は LayoutParams ではなく中に取り、リップルを端まで広げる
            option.setPadding(s.dp(12), 0, s.dp(24), 0);
            option.setOnClickListener(new View.OnClickListener() {
                @Override
                public void onClick(View v) {
                    dialog.dismiss();
                    callback.onSelected(index);
                }
            });
            LinearLayout.LayoutParams lp =
                    new LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT);
            lp.setMarginStart(s.dp(16));
            options.addView(option, lp);
        }
        ScrollView scroll = new ScrollView(ui);
        scroll.addView(options);
        // 横向きなどで高さが足りないときも「キャンセル」が隠れないよう、一覧だけ縮める
        card.addView(scroll, new LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT, 1f));

        TextView cancel = s.label(ui, "キャンセル", 14, s.accentText);
        cancel.setTypeface(MEDIUM);
        cancel.setGravity(Gravity.CENTER);
        cancel.setMinHeight(s.dp(48));
        cancel.setPadding(s.dp(16), 0, s.dp(16), 0);
        setRipple(cancel, android.R.attr.selectableItemBackgroundBorderless);
        cancel.setOnClickListener(new PatchDialogBackListener(dialog));
        LinearLayout.LayoutParams cancelLp =
                new LinearLayout.LayoutParams(WRAP_CONTENT, WRAP_CONTENT);
        cancelLp.gravity = Gravity.END;
        cancelLp.setMarginEnd(s.dp(12));
        cancelLp.topMargin = s.dp(4);
        card.addView(cancel, cancelLp);

        dialog.setContentView(card);
        dialog.setCanceledOnTouchOutside(true);
        dialog.show();
        Window window = dialog.getWindow();
        if (window != null) {
            window.setBackgroundDrawable(new ColorDrawable(Color.TRANSPARENT));
            int screen = ctx.getResources().getDisplayMetrics().widthPixels;
            window.setLayout(Math.min(screen - s.dp(48), s.dp(400)), WRAP_CONTENT);
        }
    }
}
