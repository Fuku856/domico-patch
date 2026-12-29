package vn.com.bravesoft.androidapp.patch;

import android.app.AlertDialog;
import android.content.Context;
import android.content.DialogInterface;
import android.view.View;
import android.widget.TextView;

/**
 * 設定画面の「起動時のタブ」行。行タップで 5 択ダイアログを開き、
 * 選択値を {@link PatchPrefs#KEY_START_TAB} に保存する。
 */
public final class PatchStartTabChoiceListener
        implements View.OnClickListener, DialogInterface.OnClickListener {

    static final String[] LABELS = {"ホーム", "食事予約", "メッセージ", "外泊届", "メニュー"};

    private final Context ctx;
    private final TextView valueView;

    PatchStartTabChoiceListener(Context ctx, TextView valueView) {
        this.ctx = ctx;
        this.valueView = valueView;
    }

    static int currentTab(Context ctx) {
        int tab = PatchPrefs.getInt(ctx, PatchPrefs.KEY_START_TAB, 0);
        return (tab >= 0 && tab < LABELS.length) ? tab : 0;
    }

    void refreshLabel() {
        valueView.setText(LABELS[currentTab(ctx)]);
    }

    @Override
    public void onClick(View v) {
        new AlertDialog.Builder(ctx)
                .setTitle("起動時のタブ")
                .setSingleChoiceItems(LABELS, currentTab(ctx), this)
                .setNegativeButton("キャンセル", null)
                .show();
    }

    @Override
    public void onClick(DialogInterface dialog, int which) {
        if (which >= 0 && which < LABELS.length) {
            PatchPrefs.setInt(ctx, PatchPrefs.KEY_START_TAB, which);
            refreshLabel();
        }
        dialog.dismiss();
    }
}
