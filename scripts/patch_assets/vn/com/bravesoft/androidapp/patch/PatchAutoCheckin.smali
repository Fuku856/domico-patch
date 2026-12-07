.class public final Lvn/com/bravesoft/androidapp/patch/PatchAutoCheckin;
.super Ljava/lang/Object;
.source "PatchAutoCheckin.java"

# domico-patch: 自動チェックイン。
# PatchPrefs.autoCheckinEnabled が ON かつ PatchPrefs.checkinEnabled が ON のとき、
# 時間外確認ダイアログで OK した予約 ID を保持し、isCheckInTime が true になった
# 瞬間に HomeModelView.checkIn() を自動呼び出しする。
# Handler(mainLooper) で 30 秒ごとに getMenuForDay() をポーリングし、
# フラグメントが GC された / 機能が OFF になったときは自動停止する。
# run()/checkAndFire() は毎回 checkinEnabled も再チェックする(親フラグを実行時に
# OFF にした場合、保留中のジョブを即座に無効化するため)。
#
# 自動発火は CheckInDialog を開かないため画面にはなにも出ない(発火自体は公式の
# LiveData 観測者の都合でアプリ前面時のみだが、別タブ・別画面のことはある)。そこで発火時に
# PatchNotify.onAutoCheckinFired() でシステム通知を出し、その後もポーリングを続けて
# (startConfirmPolling)、checkAndFire 冒頭の PatchNotify.onMenuUpdate() が
# 「チェックイン済み」への変化を検知したら同じ通知を結果表示へ差し替える。

.implements Ljava/lang/Runnable;


# static fields
.field public static final INSTANCE:Lvn/com/bravesoft/androidapp/patch/PatchAutoCheckin;

.field static handler:Landroid/os/Handler;

.field static pendingFragment:Ljava/lang/ref/WeakReference;

.field static pendingReservationId:I


# direct methods

.method static constructor <clinit>()V
    .locals 2

    new-instance v0, Lvn/com/bravesoft/androidapp/patch/PatchAutoCheckin;

    invoke-direct {v0}, Lvn/com/bravesoft/androidapp/patch/PatchAutoCheckin;-><init>()V

    sput-object v0, Lvn/com/bravesoft/androidapp/patch/PatchAutoCheckin;->INSTANCE:Lvn/com/bravesoft/androidapp/patch/PatchAutoCheckin;

    invoke-static {}, Landroid/os/Looper;->getMainLooper()Landroid/os/Looper;

    move-result-object v1

    new-instance v0, Landroid/os/Handler;

    invoke-direct {v0, v1}, Landroid/os/Handler;-><init>(Landroid/os/Looper;)V

    sput-object v0, Lvn/com/bravesoft/androidapp/patch/PatchAutoCheckin;->handler:Landroid/os/Handler;

    # pendingReservationId の既定値は「保留なし」を表す -1(予約 ID 0 と衝突させない)
    const/4 v0, -0x1

    sput v0, Lvn/com/bravesoft/androidapp/patch/PatchAutoCheckin;->pendingReservationId:I

    return-void

.end method

.method public constructor <init>()V
    .locals 0

    invoke-direct {p0}, Ljava/lang/Object;-><init>()V

    return-void

.end method

# 自動チェックインをスケジュール。fragment = HomeFragment、id = reservationId。
.method public static setPending(Landroidx/fragment/app/Fragment;I)V
    .locals 4

    sput p1, Lvn/com/bravesoft/androidapp/patch/PatchAutoCheckin;->pendingReservationId:I

    new-instance v0, Ljava/lang/ref/WeakReference;

    invoke-direct {v0, p0}, Ljava/lang/ref/WeakReference;-><init>(Ljava/lang/Object;)V

    sput-object v0, Lvn/com/bravesoft/androidapp/patch/PatchAutoCheckin;->pendingFragment:Ljava/lang/ref/WeakReference;

    # 既存コールバックをキャンセルしてから再登録
    sget-object v0, Lvn/com/bravesoft/androidapp/patch/PatchAutoCheckin;->handler:Landroid/os/Handler;

    sget-object v1, Lvn/com/bravesoft/androidapp/patch/PatchAutoCheckin;->INSTANCE:Lvn/com/bravesoft/androidapp/patch/PatchAutoCheckin;

    invoke-virtual {v0, v1}, Landroid/os/Handler;->removeCallbacks(Ljava/lang/Runnable;)V

    sget-object v0, Lvn/com/bravesoft/androidapp/patch/PatchAutoCheckin;->handler:Landroid/os/Handler;

    sget-object v1, Lvn/com/bravesoft/androidapp/patch/PatchAutoCheckin;->INSTANCE:Lvn/com/bravesoft/androidapp/patch/PatchAutoCheckin;

    # 30 秒 = 30000ms = 0x7530
    const-wide/32 v2, 0x7530

    invoke-virtual {v0, v1, v2, v3}, Landroid/os/Handler;->postDelayed(Ljava/lang/Runnable;J)Z

    return-void

.end method

# 保留をクリアし、ポーリングを停止する。
.method public static clearPending()V
    .locals 2

    # pendingReservationId は「保留なし」を -1 で表す(予約 ID 0 との衝突を避ける)
    const/4 v0, -0x1

    sput v0, Lvn/com/bravesoft/androidapp/patch/PatchAutoCheckin;->pendingReservationId:I

    const/4 v0, 0x0

    sput-object v0, Lvn/com/bravesoft/androidapp/patch/PatchAutoCheckin;->pendingFragment:Ljava/lang/ref/WeakReference;

    sget-object v0, Lvn/com/bravesoft/androidapp/patch/PatchAutoCheckin;->handler:Landroid/os/Handler;

    if-eqz v0, :ret

    sget-object v1, Lvn/com/bravesoft/androidapp/patch/PatchAutoCheckin;->INSTANCE:Lvn/com/bravesoft/androidapp/patch/PatchAutoCheckin;

    invoke-virtual {v0, v1}, Landroid/os/Handler;->removeCallbacks(Ljava/lang/Runnable;)V

    :ret
    return-void

.end method

# 指定の Fragment を見るようにしてポーリングを (再) 開始する。
# 自動送信の直後 (直前の clearPending() が pendingFragment を null にしている) と、
# 画面が作り直されたとき (rebind) に使う。
.method static startConfirmPolling(Lvn/com/bravesoft/androidapp/ui/HomeFragment;)V
    .locals 4

    if-eqz p0, :ret

    new-instance v0, Ljava/lang/ref/WeakReference;

    invoke-direct {v0, p0}, Ljava/lang/ref/WeakReference;-><init>(Ljava/lang/Object;)V

    sput-object v0, Lvn/com/bravesoft/androidapp/patch/PatchAutoCheckin;->pendingFragment:Ljava/lang/ref/WeakReference;

    sget-object v0, Lvn/com/bravesoft/androidapp/patch/PatchAutoCheckin;->handler:Landroid/os/Handler;

    sget-object v1, Lvn/com/bravesoft/androidapp/patch/PatchAutoCheckin;->INSTANCE:Lvn/com/bravesoft/androidapp/patch/PatchAutoCheckin;

    invoke-virtual {v0, v1}, Landroid/os/Handler;->removeCallbacks(Ljava/lang/Runnable;)V

    sget-object v0, Lvn/com/bravesoft/androidapp/patch/PatchAutoCheckin;->handler:Landroid/os/Handler;

    sget-object v1, Lvn/com/bravesoft/androidapp/patch/PatchAutoCheckin;->INSTANCE:Lvn/com/bravesoft/androidapp/patch/PatchAutoCheckin;

    # 30 秒 = 30000ms = 0x7530
    const-wide/32 v2, 0x7530

    invoke-virtual {v0, v1, v2, v3}, Landroid/os/Handler;->postDelayed(Ljava/lang/Runnable;J)Z

    :ret
    return-void

.end method


# HomeFragment が作り直されていたら (Intent によるタスクの作り直しなど)、ポーリング先を
# 新しい方へ張り替える。古い方は isAdded()==false のままで取り直せず、GC されると
# ポーリング自体が止まる。同じ Fragment なら何もしない (30 秒の起点をずらさない)。
.method private static rebind(Lvn/com/bravesoft/androidapp/ui/HomeFragment;)V
    .locals 1

    sget-object v0, Lvn/com/bravesoft/androidapp/patch/PatchAutoCheckin;->pendingFragment:Ljava/lang/ref/WeakReference;

    if-eqz v0, :bind

    invoke-virtual {v0}, Ljava/lang/ref/WeakReference;->get()Ljava/lang/Object;

    move-result-object v0

    if-eq v0, p0, :ret

    :bind
    invoke-static {p0}, Lvn/com/bravesoft/androidapp/patch/PatchAutoCheckin;->startConfirmPolling(Lvn/com/bravesoft/androidapp/ui/HomeFragment;)V

    :ret
    return-void

.end method


# virtual methods

# Handler が 30 秒ごとに呼び出すポーリング。getMenuForDay() を叩いてデータを更新する。
# showUICheckIn が呼ばれると checkAndFire が isCheckInTime を確認して実チェックインを送信。
.method public run()V
    .locals 6

    sget-boolean v0, Lvn/com/bravesoft/androidapp/patch/PatchPrefs;->autoCheckinEnabled:Z

    if-eqz v0, :done

    # 親フラグ(時間外チェックイン本体)が OFF になっていたら保留ごと破棄して停止
    sget-boolean v0, Lvn/com/bravesoft/androidapp/patch/PatchPrefs;->checkinEnabled:Z

    if-nez v0, :parent_ok

    invoke-static {}, Lvn/com/bravesoft/androidapp/patch/PatchAutoCheckin;->clearPending()V

    goto :done

    :parent_ok
    sget v0, Lvn/com/bravesoft/androidapp/patch/PatchAutoCheckin;->pendingReservationId:I

    const/4 v1, -0x1

    if-ne v0, v1, :have_pending

    # 保留は無いが、自動送信後の結果確認待ちなら getMenuForDay のポーリングを続ける
    invoke-static {}, Lvn/com/bravesoft/androidapp/patch/PatchNotify;->isAwaiting()Z

    move-result v0

    if-eqz v0, :done

    :have_pending
    sget-object v1, Lvn/com/bravesoft/androidapp/patch/PatchAutoCheckin;->pendingFragment:Ljava/lang/ref/WeakReference;

    if-eqz v1, :done

    invoke-virtual {v1}, Ljava/lang/ref/WeakReference;->get()Ljava/lang/Object;

    move-result-object v1

    if-eqz v1, :done

    check-cast v1, Lvn/com/bravesoft/androidapp/ui/HomeFragment;

    invoke-virtual {v1}, Landroidx/fragment/app/Fragment;->isAdded()Z

    move-result v2

    if-eqz v2, :reschedule

    invoke-static {v1}, Lvn/com/bravesoft/androidapp/ui/HomeFragment;->access$getViewModel(Lvn/com/bravesoft/androidapp/ui/HomeFragment;)Lvn/com/bravesoft/androidapp/modelview/HomeModelView;

    move-result-object v2

    if-eqz v2, :reschedule

    invoke-virtual {v2}, Lvn/com/bravesoft/androidapp/modelview/HomeModelView;->getMenuForDay()V

    :reschedule
    sget-object v2, Lvn/com/bravesoft/androidapp/patch/PatchAutoCheckin;->handler:Landroid/os/Handler;

    sget-object v3, Lvn/com/bravesoft/androidapp/patch/PatchAutoCheckin;->INSTANCE:Lvn/com/bravesoft/androidapp/patch/PatchAutoCheckin;

    const-wide/32 v4, 0x7530

    invoke-virtual {v2, v3, v4, v5}, Landroid/os/Handler;->postDelayed(Ljava/lang/Runnable;J)Z

    :done
    return-void

.end method

# showUICheckIn から毎回呼ばれる。isCheckInTime が true になった瞬間に checkIn() を発火。
.method public static checkAndFire(Lvn/com/bravesoft/androidapp/ui/HomeFragment;Lvn/com/bravesoft/androidapp/model/MenuForDayDTO;)V
    .locals 3

    if-eqz p0, :ret

    if-eqz p1, :ret

    # 結果確認: 自動送信した予約がチェックイン済みに変わったかを PatchNotify へ伝える。
    # 途中でフラグが OFF になっても通知が決着するよう、早期 return より前に置く。
    # 用が無いときは DTO を触らずに抜ける(showUICheckIn は毎回通るため)。
    # run() のポーリング継続判断 (isAwaiting) とは別で、タイムアウト後の訂正待ちも含む。
    invoke-static {}, Lvn/com/bravesoft/androidapp/patch/PatchNotify;->wantsMenuUpdate()Z

    move-result v0

    if-eqz v0, :no_update

    invoke-virtual {p1}, Lvn/com/bravesoft/androidapp/model/MenuForDayDTO;->getReservationId()Ljava/lang/Integer;

    move-result-object v0

    if-eqz v0, :no_update

    invoke-virtual {v0}, Ljava/lang/Integer;->intValue()I

    move-result v0

    # v1 = checkedIn。getCheckIn() が null / 0 なら未チェックイン。
    const/4 v1, 0x0

    invoke-virtual {p1}, Lvn/com/bravesoft/androidapp/model/MenuForDayDTO;->getCheckIn()Ljava/lang/Integer;

    move-result-object v2

    if-eqz v2, :update_call

    invoke-virtual {v2}, Ljava/lang/Integer;->intValue()I

    move-result v2

    if-eqz v2, :update_call

    const/4 v1, 0x1

    :update_call
    invoke-static {v0, v1}, Lvn/com/bravesoft/androidapp/patch/PatchNotify;->onMenuUpdate(IZ)V

    :no_update
    sget-boolean v0, Lvn/com/bravesoft/androidapp/patch/PatchPrefs;->autoCheckinEnabled:Z

    if-eqz v0, :ret

    # 親フラグ(時間外チェックイン本体)が OFF になっていたら保留ごと破棄して停止
    sget-boolean v0, Lvn/com/bravesoft/androidapp/patch/PatchPrefs;->checkinEnabled:Z

    if-nez v0, :parent_ok

    invoke-static {}, Lvn/com/bravesoft/androidapp/patch/PatchAutoCheckin;->clearPending()V

    goto :ret

    :parent_ok
    sget v0, Lvn/com/bravesoft/androidapp/patch/PatchAutoCheckin;->pendingReservationId:I

    const/4 v2, -0x1

    if-ne v0, v2, :have_pending

    # 保留は無くても、自動送信の結果確認待ちならポーリング先は要る
    invoke-static {}, Lvn/com/bravesoft/androidapp/patch/PatchNotify;->isAwaiting()Z

    move-result v1

    if-eqz v1, :ret

    invoke-static {p0}, Lvn/com/bravesoft/androidapp/patch/PatchAutoCheckin;->rebind(Lvn/com/bravesoft/androidapp/ui/HomeFragment;)V

    goto :ret

    :have_pending
    invoke-static {p0}, Lvn/com/bravesoft/androidapp/patch/PatchAutoCheckin;->rebind(Lvn/com/bravesoft/androidapp/ui/HomeFragment;)V

    # v0 = pending reservation id

    invoke-virtual {p1}, Lvn/com/bravesoft/androidapp/model/MenuForDayDTO;->isCheckInTime()Z

    move-result v1

    if-eqz v1, :ret

    # 既チェックイン済みなら保留をクリアして終了
    invoke-virtual {p1}, Lvn/com/bravesoft/androidapp/model/MenuForDayDTO;->getCheckIn()Ljava/lang/Integer;

    move-result-object v1

    if-eqz v1, :check_res

    invoke-virtual {v1}, Ljava/lang/Integer;->intValue()I

    move-result v1

    if-nez v1, :clear_done

    :check_res
    # 予約 ID が一致するか
    invoke-virtual {p1}, Lvn/com/bravesoft/androidapp/model/MenuForDayDTO;->getReservationId()Ljava/lang/Integer;

    move-result-object v1

    if-eqz v1, :ret

    invoke-virtual {v1}, Ljava/lang/Integer;->intValue()I

    move-result v1

    if-ne v1, v0, :ret

    # 発火: clearPending → checkIn(reservationId)
    invoke-static {}, Lvn/com/bravesoft/androidapp/patch/PatchAutoCheckin;->clearPending()V

    invoke-static {p0}, Lvn/com/bravesoft/androidapp/ui/HomeFragment;->access$getViewModel(Lvn/com/bravesoft/androidapp/ui/HomeFragment;)Lvn/com/bravesoft/androidapp/modelview/HomeModelView;

    move-result-object v2

    if-eqz v2, :ret

    invoke-virtual {v2, v1}, Lvn/com/bravesoft/androidapp/modelview/HomeModelView;->checkIn(I)V

    # 送信した旨を通知し、結果を確認するためポーリングを再開する
    invoke-static {v1}, Lvn/com/bravesoft/androidapp/patch/PatchNotify;->onAutoCheckinFired(I)V

    invoke-static {p0}, Lvn/com/bravesoft/androidapp/patch/PatchAutoCheckin;->startConfirmPolling(Lvn/com/bravesoft/androidapp/ui/HomeFragment;)V

    goto :ret

    :clear_done
    invoke-static {}, Lvn/com/bravesoft/androidapp/patch/PatchAutoCheckin;->clearPending()V

    :ret
    return-void

.end method
