package vn.com.bravesoft.androidapp.patch;

import android.content.Context;
import android.view.View;
import android.widget.TextView;

/**
 * 設定画面の「食堂混雑度の自動更新」行。
 * タップで 3 択ダイアログを開き、選択値（秒、0=オフ）を保存してタイマーへ反映する。
 */
public final class PatchDensityPollChoiceListener
        implements View.OnClickListener, PatchSettingsStyle.ChoiceCallback {

    static final String[] LABELS = {"オフ（既定）", "60秒", "30秒"};
    static final int[] VALUES = {0, 60, 30};

    private final Context ctx;
    private final TextView valueView;

    PatchDensityPollChoiceListener(Context ctx, TextView valueView) {
        this.ctx = ctx;
        this.valueView = valueView;
    }

    static int currentIndex(Context ctx) {
        int val = PatchPrefs.getInt(ctx, PatchPrefs.KEY_DENSITY_POLL_SEC, 0);
        for (int i = 0; i < VALUES.length; i++) {
            if (VALUES[i] == val) {
                return i;
            }
        }
        return 0;
    }

    void refreshLabel() {
        valueView.setText(LABELS[currentIndex(ctx)]);
    }

    @Override
    public void onClick(View v) {
        PatchSettingsStyle.showChoiceDialog(
                ctx, "食堂混雑度の自動更新", LABELS, currentIndex(ctx), this);
    }

    @Override
    public void onSelected(int which) {
        if (which >= 0 && which < VALUES.length) {
            PatchPrefs.setInt(ctx, PatchPrefs.KEY_DENSITY_POLL_SEC, VALUES[which]);
            refreshLabel();
            PatchDensity.onSettingsChanged();
        }
    }
}
