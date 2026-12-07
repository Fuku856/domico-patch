package vn.com.bravesoft.androidapp.patch;

/**
 * {@link PatchOpenCheckin} の判定だけを切り出したもの。引数はサーバー応答の値と端末の設定。
 *
 * <p>Android に依存させない。単体テスト (scripts/test_patch_opencheckin.py) がこのファイルだけを
 * javac でコンパイルして実行する。
 */
final class PatchOpenCheckinRule {

    /** 予約がない (checkin の要求)。 */
    static final int NOT_RESERVED = 1;
    /** 完了画面を開く。 */
    static final int SHOW_COMPLETED = 2;
    /** チェックインが終わっていない (checkin_completed の要求)。 */
    static final int NOT_COMPLETED = 3;
    /** ホームのチェックインボタンと同じ処理を呼ぶ。 */
    static final int PRESS_BUTTON = 4;
    /** 時間外で、時間外チェックインがオフ。 */
    static final int OUT_OF_TIME_OFF = 5;
    /** 予約はあるが、公式のボタンも何もしない状態。 */
    static final int UNAVAILABLE = 6;
    /** 自動チェックインを送信したばかりで、結果を確認中。 */
    static final int AUTO_SENT = 7;

    private PatchOpenCheckinRule() {
    }

    /**
     * @param wantScreen true は {@code checkin}、false は {@code checkin_completed}
     * @param outOfTimeEnabled 設定の「時間外チェックイン」
     * @param autoSent この予約を自動チェックインが送信し、結果を確認中
     */
    static int decide(boolean wantScreen, boolean reserved, Integer reservationId, Integer checkIn,
            boolean checkInTime, boolean outOfTimeEnabled, boolean autoSent) {
        boolean hasReservation = reserved && reservationId != null;
        boolean checkedIn = checkIn != null && checkIn.intValue() == 1;
        if (!wantScreen) {
            return hasReservation && checkedIn ? SHOW_COMPLETED : NOT_COMPLETED;
        }
        if (!hasReservation) {
            return NOT_RESERVED;
        }
        if (checkedIn) {
            return SHOW_COMPLETED;
        }
        // 公式の checkInAction も、チェックイン画面を開くのは checkIn が 0 のときだけ
        if (checkIn == null || checkIn.intValue() != 0) {
            return UNAVAILABLE;
        }
        // 自動送信はこの献立応答の処理中に走る (showUICheckIn) ので、checkIn はまだ 0。
        // ここで開くと同じ予約をもう一度送らせてしまう
        if (autoSent) {
            return AUTO_SENT;
        }
        // 公式の checkInAction は時間を見ない (時間外はボタンの無効化で塞いでいる) ので、
        // ここで止めないと設定がオフでもチェックイン画面が開く
        return checkInTime || outOfTimeEnabled ? PRESS_BUTTON : OUT_OF_TIME_OFF;
    }
}
