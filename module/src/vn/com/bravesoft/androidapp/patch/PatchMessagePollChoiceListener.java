package vn.com.bravesoft.androidapp.patch;

import android.content.Context;
import android.view.View;
import android.widget.TextView;

/**
 * 設定画面の「メッセージ自動更新の間隔」行。
 * タップで 4 択ダイアログを開き、選択値（秒、0=標準 3 分）を保存する。
 */
public final class PatchMessagePollChoiceListener
        implements View.OnClickListener, PatchSettingsStyle.ChoiceCallback {

    static final String[] LABELS = {"標準（3分）", "60秒", "30秒", "15秒"};
    static final int[] VALUES = {0, 60, 30, 15};

    private final Context ctx;
    private final TextView valueView;

    PatchMessagePollChoiceListener(Context ctx, TextView valueView) {
        this.ctx = ctx;
        this.valueView = valueView;
    }

    static int currentIndex(Context ctx) {
        int val = PatchPrefs.getInt(ctx, PatchPrefs.KEY_MESSAGE_POLL_SEC, 0);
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
                ctx, "メッセージ自動更新の間隔", LABELS, currentIndex(ctx), this);
    }

    @Override
    public void onSelected(int which) {
        if (which >= 0 && which < VALUES.length) {
            PatchPrefs.setInt(ctx, PatchPrefs.KEY_MESSAGE_POLL_SEC, VALUES[which]);
            refreshLabel();
        }
    }
}
