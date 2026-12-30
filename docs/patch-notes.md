# 差分メモ（パッチ群）

すべて `scripts/patch_smali.py` がアンカー基準・冪等で適用し、対象クラスは全て classes4。
新規ヘルパは `scripts/patch_assets/vn/com/bravesoft/androidapp/patch/*.smali` を classes4 へ配置する。
各パッチは `PatchPrefs` のフラグ（既定 true）でゲートされ、設定画面から個別に切り替えられる。

## 1. ログイントースト クリックスルー
- ファイル: `vn/com/bravesoft/androidapp/utils/AlertUtils.smali`
- メソッド: `displayToastContract(Landroid/app/Activity;Ljava/lang/String;)V`

`Landroid/view/Window;->clearFlags(I)V` をアンカーにし、その直後へ `toastEnabled` ゲート付きで
`FLAG_NOT_FOCUSABLE(0x8) | FLAG_NOT_TOUCHABLE(0x10) = 0x18` を `addFlags` する。

```smali
    invoke-virtual {v1, v3}, Landroid/view/Window;->clearFlags(I)V
    # domico-patch: gated login-toast click-through
    sget-boolean v3, Lvn/com/bravesoft/androidapp/patch/PatchPrefs;->toastEnabled:Z
    if-eqz v3, :domico_toast_skip
    const/16 v3, 0x18
    invoke-virtual {v1, v3}, Landroid/view/Window;->addFlags(I)V
    :domico_toast_skip
```

- `v1` = Dialog の `Window`、`v3` = `clearFlags` 直後で不要になる一時レジスタの再利用。
- 表示と2秒後の自動 dismiss はそのまま。

## 2. ロード表示クリックスルー（選択的）
- `views/FrameLayoutLoading.smali`: 内側全画面 `relativeLayout` の `setClickable(Z)` を
  `loadingEnabled` に応じて切替（有効時はクリックスルー＝非クリッカブル）。
- `di/AppModule.smali` `provideRetrofit`: OkHttp ビルダの `build()` 直前に
  `PatchTrafficInterceptor.add(builder)` を挿入（スクラッチ register 不要の静的ヘルパ）。
- インターセプタは非GET（POST/PUT/DELETE）通信の前後で `PatchLoadingState.enter()/exit()` を呼び、
  進行中はメインスレッドで現在 Activity に透明なクリック吸収オーバーレイを乗せて二重送信を防ぐ。
- GET は素通りなので取得・遷移ロードは完全に操作可能。

## 3. テレメトリ停止 + Ad-ID 遮断
- `MyApplication.smali` `onCreate`: `invoke-super onCreate` 直後に
  `PatchInit.onAppCreate(this)` を 1 命令注入。
- `PatchInit` が prefs ロード → `PatchTelemetry.apply()`（`telemetryOff` 時に Analytics/Crashlytics/
  Performance 停止＋広告同意 DENIED、全体 try/catch で起動を壊さない）→ Activity トラッカ登録。

## 4. 設定画面の導線
- `ui/MenuFragment.smali` `init(View)`: 末尾の `return-void` 直前に
  `PatchSettingsEntry.install(binding)` を注入（`binding` は MenuFragment のフィールドから取得）。
- `PatchSettingsEntry` が `containerTop` に「パッチ設定」行を追加（タグで冪等）し、
  `versionContain` に長押しリスナを付与。どちらも `PatchSettingsOpener` → `PatchSettingsDialog.show()`。

## 5. 時間外チェックイン（裏機能・既定オフ）
- 対象: `ui/HomeFragment.smali`（`smali_classes4`）、新規ヘルパ `patch/PatchCheckIn` /
  `patch/PatchCheckInConfirm`。フラグ `PatchPrefs.checkinEnabled`（キー `checkin_outoftime`、**既定 false**）。
- 注入A（ボタン再有効化）: `showUICheckIn` 内、`isCheckInTime()` 結果を渡す
  `stateButton(Landroid/view/View;Z)V` 呼び出しの直後に
  `PatchCheckIn.enableOutOfTime(btnView, dto, isCheckInTime)` を挿入。
  ON かつ時間外（`isCheckInTime==false`）かつ未チェックイン（`getCheckIn()==0`）のときだけ
  `setEnabled(true)`（alpha 0.5 のグレー見た目は維持）。アンカーは `->isCheckInTime()Z`
  （HomeFragment 内で一意）→ 直後の `move-result`（bool reg）→ その reg を使う `stateButton`。

```smali
    invoke-direct {p0, v1, v3}, Lvn/com/bravesoft/androidapp/ui/HomeFragment;->stateButton(Landroid/view/View;Z)V
    # domico-patch: allow out-of-time check-in (gated)
    invoke-static {v1, p1, v3}, Lvn/com/bravesoft/androidapp/patch/PatchCheckIn;->enableOutOfTime(Landroid/view/View;Lvn/com/bravesoft/androidapp/model/MenuForDayDTO;Z)V
```

- 注入B（確認ゲート）: `checkInAction(MenuForDayDTO)` の `.locals` 直後に挿入。
  `PatchCheckIn.confirmOutOfTime(this, dto)` が true（＝時間外・未チェックインで確認ダイアログ表示）
  なら `return-void` で公式処理を中断。false なら公式どおり続行。

```smali
    # domico-patch: out-of-time check-in confirm gate
    invoke-static {p0, p1}, Lvn/com/bravesoft/androidapp/patch/PatchCheckIn;->confirmOutOfTime(Landroidx/fragment/app/Fragment;Lvn/com/bravesoft/androidapp/model/MenuForDayDTO;)Z
    move-result v0
    if-eqz v0, :domico_checkin_continue
    return-void
    :domico_checkin_continue
```

- 確認ダイアログは純正 `AlertUtils.showAlertDialogCancel(ctx, true, msg, null, null, title, cb)` を再利用
  （OK→`CallbackAlertDialog.actionDoneClick()`、キャンセル→dismiss のみ）。`cb` は
  `PatchCheckInConfirm` で、OK 時に `CheckInDialog.Companion.newInstance(dto).show(childFM,"CheckInDialog")`。
  食事名は `isBreakfast()`＋`isJapanFoodReserved()`/`isWesternFoodReserved()`（=公式 `CheckInDialog` と同じ判定）から
  和食/洋食/朝食/夕食 を出す。和食/洋食の正しい表示と実チェックイン（`HomeModelView.checkIn(reservationId)`）は
  公式 `CheckInDialog` がそのまま担う。
- 設定: `PatchPrefs` に `checkinEnabled` フィールド追加、`load()` で `checkin_outoftime` を既定 false で読む。
  Switch 初期値が既定オフを反映するよう `PatchPrefs.get` を 3 引数化（既定値受け取り）し、
  `PatchPrefs.defaultOf(key)`（`checkin_outoftime` のみ false）を `PatchSettingsDialog` の `addSwitch` から使う。
- サーバー影響: 送信は公式と同一（`POST v1/reservations/checkin`、ボディ `reservation_id` のみ）。
  `is_checkin_time` はサーバー提供フラグで、サーバーが checkin でも時間窓を強制していれば時間外要求は
  エラーで弾かれる（無害・無効）。成功する場合は時間外チェックインがサーバー記録に残る点に留意。
  **つまり時間外にボタンを押しても実際の POST は必ずサーバーへ送信される**（クライアント側だけで
  完結する見せかけの送信ではない）。実運用では下記バイパスが対応する `E1015` で拒否されるのが通常経路。
- ネットワーク差し替え（`patch/PatchCheckInBypass`, OkHttp Interceptor・`checkinEnabled` ゲート）:
  - 送信: `POST */checkin` が 4xx かつボディに `E1015` を含む場合のみ HTTP 200 + 空 `BaseResponse`
    （`{"code":"","message":""}`）に差し替え、アプリを成功扱いにして `CheckInDialog` の
    `callbackCheckIn`→`PatchCheckInCallback.onCheckInSuccess()` を発火させる。
  - 受け取り情報: `CheckInCompletedDialog` は表示時に自前で `GET v1/reservations/{id}/checkin` を叩く。
    時間外は当該予約が「すでにキャンセル」扱いでこの GET も 4xx になり、本来サーバーが返す
    アバター/氏名/部屋番号/食事種別が来ず画面が空になる。そこで `PatchCheckInCallback` がダイアログ
    表示直前に `PatchCheckInInfo.prepare(homeFragment, dto)` を呼び、端末内の `UserCtrl.getUser()`
    （アバター/氏名/部屋番号）と `MenuForDayDTO`（朝食/夕食・和食/洋食）から `CheckInInformationResponse`
    相当の JSON を合成・保持する。`PatchCheckInBypass` が上記 GET の 4xx を受けたとき
    `PatchCheckInInfo.consume()` で取り出し、HTTP 200 + その JSON に差し替えて受け取り画面を再現する。
  - 食事種別マッピング（`CheckInCompletedDialog.setUpData` の判定に一致）:
    `type_of_meal==1`→朝食（`type_of_food==1` 和食 / それ以外 洋食）、`type_of_meal!=1`→夕食。
    `MenuForDayDTO.isBreakfast()`→朝食=1/夕食=2、`isJapanFoodReserved()`→和食=1/洋食=2。
  - 既知の制限: 合成 `date` は端末現在日付（`yyyy-MM-dd`）。日付跨ぎ（深夜の前日夕食チェックイン等）では
    表示日がずれ得る。受け取り画面はすべて端末側合成でサーバーにチェックイン記録は残らない。
  - **注意（「再現」ではなく「偽装」）**: GET リクエスト自体は本物のサーバー通信で、サーバーは正規に
    4xx を返している（サーバー側で本当に失敗している）。表示されるアバター/氏名/部屋番号/食事種別は
    サーバーが返した値ではなく、端末内に既にあるデータから作った JSON を、通信結果の中身だけ差し替えて
    アプリに「200 OK で本物のサーバー応答が来た」と誤認させているもの。データを正しく再現しているのでは
    なく、応答そのものを偽装している点を区別すること。

## 6. 時間外チェックイン: 開始時間で自動送信（既定オフ・親フラグ依存）
- 対象: 新規ヘルパ `patch/PatchAutoCheckin`。`PatchCheckInConfirm.actionDoneClick()`（時間外確認
  ダイアログの OK コールバック）を分岐。フラグ `PatchPrefs.autoCheckinEnabled`（既定 false）。
  親フラグ `checkinEnabled`（時間外チェックイン本体）が OFF の場合は設定画面でグレーアウトし機能しない。
- **OK 押下直後の分岐**: `autoCheckinEnabled` ON かつ `isCheckInTime()==false` のときは、公式
  `CheckInDialog`（食事内容・和洋食を表示する確認画面）を**開かない**。代わりに
  `PatchAutoCheckin.setPending(homeFragment, reservationId)` で予約IDを保持し、
  Toast「チェックイン時間になったら自動送信します」を表示して終了する。
  → **仕様どおりの動作**: 自動送信 ON で時間外に押した場合、食事画面が出ないのはバグではなく、
  この時点ではまだチェックインを送信しない（送信は開始時刻到達後）ための意図的な分岐。
  **なぜ開かないか**: 公式 `CheckInDialog` は「表示」と「送信実行」が一体（内部 `btnCheckIn` タップで
  即 `checkIn()` が呼ばれる）で、公式には「後で自動送信」する仕組みが無い。OK 直後に開くと
  (a) ユーザーがそのまま押せば時間外送信（＝E1015 バイパス経由）になり自動送信の意味がなくなる、
  (b) 開始時刻まで（数時間）ダイアログを開きっぱなしにするとその間他の操作ができない、
  (c) `CheckInDialog` 内部に遅延実行ロジックを組み込むのはより侵襲的な改変になる、という問題がある。
  そのため OK 時点ではダイアログを出さず保留のみ行い、実送信は UI を介さないバックグラウンド発火にした。
- **`autoCheckinEnabled` が OFF の場合**（既定）: 上記分岐に入らず常に `:normal_path` を通る。時間外
  かどうかに関わらず即座に公式 `CheckInDialog`（食事画面）が開き、ユーザーが手動でボタンを押して送信する
  ＝自動送信を追加する前の「5. 時間外チェックイン」単体の挙動そのまま。
- **ポーリングと自動発火**: `Handler(mainLooper)` が 30 秒ごとに `run()` を実行し
  `HomeModelView.getMenuForDay()` で最新データを取得し直す。その結果 `showUICheckIn` が再実行される
  たびに `PatchAutoCheckin.checkAndFire(homeFragment, dto)` が呼ばれ、`isCheckInTime()==true` に
  変わった瞬間（かつ保留中の予約IDと一致・未チェックイン）に `clearPending()` →
  `HomeModelView.checkIn(reservationId)` を直接呼び出す。**この自動発火経路も `CheckInDialog` を
  開かない**（食事確認画面なしでバックグラウンド送信される）。
- **サーバーへの送信**: 自動発火は `isCheckInTime()==true`（時間内）になってから送るため、通常は
  `E1015` を返さず、`PatchCheckInBypass` のフェイク差し替えを経由しない公式そのままの成功応答になる
  （＝サーバーに正規のチェックインとして記録される）。
- **停止条件**（`clearPending()` が呼ばれ以後ポーリング打ち切り）: (a) 対象予約が既にチェックイン済み
  (`getCheckIn()!=0`)、(b) 保留中の予約IDと一致しない、(c) `autoCheckinEnabled` が OFF になった、
  (d) 親フラグ `checkinEnabled`（時間外チェックイン本体）が OFF になった。(d) は `run()`/
  `checkAndFire()` 双方が毎回再チェックし、検知した時点で即座に `clearPending()` を呼んで保留を破棄する
  （親を OFF にした後も保留中ジョブがバックグラウンドで生き続け、次の時間内到達時に無断でチェックインが
  発火することを防ぐ）。((a) と (b) は `isCheckInTime()==true` の応答でだけ判定する。)
- **画面が作り直された場合**: `HomeFragment` が破棄されても保留（予約ID）は static に残る。
  `pendingFragment` は `WeakReference` で、古い Fragment は `isAdded()==false` のため取り直せず、
  GC されるとポーリングが止まる。そこで `checkAndFire()` は、渡された Fragment が `pendingFragment`
  と違えば張り替えてポーリングを再開する（送信後の結果確認待ちも同じ）。§11 の Intent で開くと
  タスクを作り直すので、これがないと自動送信が走らないことがある。新しいホームが対象の予約の
  チェックイン欄を一度も表示しない場合と、プロセスが終了した場合は、保留は引き継がれない。
- **結果のシステム通知**: 自動送信が発火しても `CheckInDialog`/`CheckInCompletedDialog` は一切開かれない。
  発火自体はアプリ前面時にしか起きない（`HomeFragment.setupObserveModelView` が **Fragment 自身**を
  `LifecycleOwner` にして observe しているため、STARTED 未満では `showUICheckIn` が呼ばれない）が、
  ユーザーが別タブ・別画面にいることはあるし、Toast は数秒で消えて履歴も残らない。さらに成否が分かるのは
  送信から数十秒後で、その頃にはアプリを離れていることも多い。そこで `patch/PatchNotify`
  （`module/src` の Java）が**固定 ID の通知 1 件を更新していく**形で結果を伝える。
  1. 発火直後（`HomeModelView.checkIn()` の直後）に `onAutoCheckinFired()` →
     「チェックインを送信しました。結果を確認しています…」を通知し、確認待ちに入る。
  2. `startConfirmPolling()` が `pendingFragment` を張り直して 30 秒ポーリングを再開する
     （発火直前の `clearPending()` で止まっているため）。`run()` は保留が無くても
     `PatchNotify.isAwaiting()` が true の間はポーリングを続ける。
  3. ポーリングで更新された DTO は `checkAndFire()` 冒頭の `PatchNotify.onMenuUpdate()` に渡され、
     対象予約が `getCheckIn()!=0`（チェックイン済み）に変われば**同じ通知 ID** を
     「チェックインが完了しました。」へ差し替える。
  4. 3 分で決着しなければ `PatchNotify` 自前の Handler タイムアウトが
     「送信しましたが完了を確認できませんでした。…」へ差し替える（ポーリングが途中で
     止まっても通知が確認中のまま残らないようにするため）。
  5. 送信直後にアプリを背面へ回すと 3. が届かず必ず 4. になってしまうため、打ち切った予約 ID を
     `unconfirmedReservationId` に覚えておき、復帰後の更新でチェックイン済みと分かったら
     「完了しました」へ**訂正**する。訂正待ちのためにポーリングは続けない
     （`checkAndFire` の入口ガードは `wantsMenuUpdate()`、`run()` の継続判断は `isAwaiting()` と別物）。
  通知チャンネルは自前の `domico_patch_checkin`（公式チャンネルは使わない）。小アイコンは
  リソースを追加できないので `getIdentifier()` で実行時に解決し、無ければアプリアイコンで代用。
  `POST_NOTIFICATIONS` は公式 manifest に宣言済み・実行時要求も公式が行うため manifest は触らない。
  通知が無効化されている場合は前面 Activity があれば Toast にフォールバックする。
- **成否判定に公式 LiveData を使わない理由**: `HomeModelView.getOnCheckInSuccess()` は単一消費の
  `SingleLiveEvent` で、観測しているのは `CheckInDialog` だけ（自動発火経路ではそもそも開かれない）。
  ここに自前 Observer を挿すと手動チェックイン経路とイベントの取り合いになり、完了ダイアログが
  出なくなり得る。そのため公式 LiveData には触らず、既存ポーリングが返す `getCheckIn()` の
  変化だけで判定する（`checkAndFire` が既に「済み」判定に使っているのと同じ値）。
- **既知の制限**: 通知は「サーバーがチェックイン済みとして返してきたか」を見ているだけで、
  失敗の理由（通信エラー / サーバー拒否）は区別できない。3 分以内に反映されなければ一律
  「確認できませんでした」になる。

## 7. ダークモード（既定オフ・3択）
- 対象: 新規 `module/src/.../patch/PatchDarkMode.java`。公式 smali への新規 trampoline は無し
  （既存の `PatchInit.onAppCreate` と `PatchActivityTracker.onActivityResumed` から呼ぶだけ）。
  設定は `PatchPrefs.darkMode`（int, キー `dark_mode`）: 0=オフ / 1=端末設定に従う / 2=常にダーク。
- **方式**: 公式テーマは `Theme.AppCompat.Light` 系で `android:forceDarkAllowed` が無く、
  resources は公式とバイト一致に保つ方針なのでテーマは変えられない。そこで
  `ViewRootImpl#updateForceDarkMode()` が最後に行う
  `mAttachInfo.mThreadedRenderer.setForceDark(...)` を各ウィンドウへ直接呼び、HWUI の
  Force Dark（Android 10+ の自動ダーク）を掛ける。写真などのビットマップは反転されない。
  - `HardwareRenderer#setForceDark` は API 29–34 が `(Z)Z`、API 35+ が `(I)Z`（`ForceDarkType.FORCE_DARK=1`）。実行時にどちらかを探す。
  - android.jar の framework スタイルに `forceDarkAllowed=true` を持つものは無く、`Theme.applyStyle` で
    テーマ属性だけ足す手は使えないことを確認済み。
- **隠し API**: `setForceDark` と `View$AttachInfo#mThreadedRenderer` は `@UnsupportedAppUsage` の無い
  blocklist 側。LSPosed の HiddenApiBypass 6.1（`module/libs/hiddenapibypass-6.1.jar`, Apache-2.0）で
  `Landroid/view/` と `Landroid/graphics/HardwareRenderer;` だけを除外する。モードがオフの間は回避処理自体を走らせない。
- **全ウィンドウの捕捉**: `WindowManagerGlobal#mRoots` を add() 監視付き `ArrayList` に差し替え、
  追加された `ViewRootImpl` へメインスレッドで post して適用する（add 時点では renderer がまだ無いため）。
  Activity・公式 Dialog（ログイントースト等）・PopupWindow・パッチ設定画面がまとめて対象になる。
- **再適用**: `ViewRootImpl#updateConfiguration` は設定変更のたびに自前の判定で上書きする（Dialog・
  ボトムシートは表示直後の構成変更で戻され、白いまま／しばらくして暗くなる症状が出た）。そこで
  `mRoots.add()` の時点で `View$AttachInfo#mTreeObserver` に描画前リスナーを付け、毎フレーム
  `setForceDark` を掛け直す（戻り値が「変化あり」のときだけ全 View を invalidate）。最初の描画より前に
  付くので、ウィンドウは1フレーム目から暗い。`onConfigurationChanged` / `onActivityResumed` でも再適用する。
  オフに戻すときは `updateForceDarkMode()` を呼んで公式の判定へ戻す（開発者オプションの強制ダークも尊重される）。
- **配色の補正**（`PatchDarkTint`）: Force Dark は背景を Lab 明度 `L -> 110-L` で反転するだけで、白と
  薄いグレーが潰れて境目が消えたり、面ごとに違うグレーが混ざったりする。描画前に反転「前」の色を差し替える。
  - 無彩色の明るい面は **黒 `#000000` / グレー `#1B1B1B` の2色** に揃える。画面の地は黒、ポップアップの地はグレー、
    親と色の違う面（カード・行・ボタン）は親と逆の色、親と同色や画面の大半を覆う面は親と同じ色。
    グレーは Force Dark が白を変換した色と同じなので、補正できない白い部品とも揃う。
  - 有彩色の明るい面（薄いオレンジの見出し等）は Force Dark 任せ。Lab 彩度 35 以上の鮮やかな背景
    （テーマ色ボタン・色見本）は `setForceDarkAllowed(false)` で元の色のまま。
  - `GradientDrawable` の明るい枠線は明度 60 で頭打ちにし、反転後に中間グレーで見えるようにする
    （`mGradientState` の枠線フィールドを読むため `Landroid/graphics/drawable/` も隠し API の除外対象）。
  - 色の判定は色ごとに1回だけ計算してキャッシュ。実機（120Hz）で1フレームあたり平均 0.18ms・最大 0.85ms（View 112個）。
    デバッグ版（パッケージ名 `.debug`）だけ約10秒ごとに `PatchDarkTint stats:` を Warn で出す。
  - 書き換えた Drawable は元の値を覚えておき、ダークをやめたら戻す。
- **ロゴ画像**: ホームの `ic_domico_home`・起動画面の `ic_splash` は黄色を保って黒文字だけ明るくする色行列、
  `ic_logo_kyoritsu_splash` は黒文字→明るいグレー・青→明るい青・桃色はそのままの色行列を掛ける。
  Activity ごとに Resources（画像キャッシュ）が別なので、その View 自身の Resources で読んだ画像と比べて判定する。
- **ライト固定の画面**: 食堂で係の人に見せる `CheckInCompletedDialog` は、ダーク中も公式どおりライトで描く
  （`FragmentManager.findFragment` でウィンドウ中身の DialogFragment を判定）。
- **起動直後の画面**: OS が出すスプラッシュはアプリのコードより先に manifest のテーマ（白地）で描かれる。
  Android 13+ の `SplashScreen#setSplashScreenTheme` で、次回起動からフレームワーク標準の
  `Theme.Black.NoTitleBar` を使うよう切り替える（ダークをやめたら既定へ戻す）。
- **システムバー**: Force Dark はバーのアイコン色を変えないため、ダーク中は前面 Activity の
  `APPEARANCE_LIGHT_STATUS_BARS / _NAVIGATION_BARS` を外し、オフ時に元の値へ戻す（API 30+）。
  アプリが後から黒アイコン指定をし直すので、これも毎フレーム確認して外す。
- **クラッシュガード**: 回避処理の準備中は `dark_mode_guard=true` を同期保存し、終わったら false に戻す。
  準備中にプロセスが落ちて true が残っていたら、次回起動時にモードをオフへ戻して起動ループを防ぐ。
- **既知の制約**: Android 9 以下は非対応（何もしない）。暗い単色 PNG アイコンが暗背景に沈む場合は個別に
  `View#setForceDarkAllowed(false)` で除外する。WebView の中身（お知らせ詳細 HTML・アプリ内ブラウザ）は
  下記 §12 の CSS 注入で対応（既定 ON、ダークモード有効時に連動）。
- 実装前の見た目確認: 開発者向けオプション「フォースダークをオーバーライド」+ OS ダークテーマで、
  ほぼ同じ見た目をコード無しで確認できる（公式テーマが `forceDarkAllowed` を明示していないため）。

## 8. 強制アップデート スキップ（既定 ON）
- 対象: `MainActivity.smali`（`smali_classes4`）、新規 `module/src/.../patch/PatchForceUpdate.java`、
  コンパイル用スタブ `module/stubs/.../model/ForceUpdateDTO.java`。
  設定は `PatchPrefs.forceUpdateSkip`（キー `force_update_skip`、**既定 true**）。
- **注入箇所**: `MainActivity` 内の `(MainActivity, ForceUpdateDTO)V` シグネチャかつ
  `ForceUpdateDTO.isForceUpdate()` を呼ぶ `private static final` 観測メソッドにおいて、
  `toVersionApp(String)I` 比較の `if-le <reg_ver>, <reg_cur>, <pass_label>` 直後に挿入する
  （ラムダ連番 `$lambda$4` 等には依存しない）。

```smali
    if-le v0, v2, :cond_8b
    # domico-patch: skip force-update dialog (gated)
    invoke-static/range {p0 .. p1}, Lvn/com/bravesoft/androidapp/patch/PatchForceUpdate;->shouldSkip(Landroid/app/Activity;Lvn/com/bravesoft/androidapp/model/ForceUpdateDTO;)Z
    move-result v0
    if-nez v0, :cond_8b
```

- **注入前の安全チェック**（どれか外れたら FAIL させ、壊れた APK を作らない）:
  - アンカーは `isForceUpdate()` 以降で最初の 2 回の `toVersionApp` 呼び出し直後の `if-le` に限り、
    そのオペランドが 2 回の呼び出しの `move-result` レジスタ（要求版・自版）と一致することを確かめる。
  - メソッド先頭からアンカーまでに `p0` / `p1` へ書き込む命令が無いことを確かめる
    （R8 がスクラッチに再利用していると型不一致で `VerifyError` になり起動不能になるため）。
  - 呼び出しは `/range` 形式にし、`.locals` が増えて `p0`/`p1` が v16 以上になっても組めるようにする。
- **なぜここでジャンプするか**:
  - `MainActivity.onResume()` と `MainActivity.onForceUpdateEvent`（タブ切替のたび）の両経路が
    最終的にこの観測メソッドへ合流するため、1 箇所のゲートで全経路を漏れなくカバーできる。
  - `:cond_8b`（公式の「更新不要」分岐）へ合流させることで、`isSendEventUpdate` フラグ管理と
    `CheckUpdateEvent(true)` / `PassUpdateEvent(true)` の EventBus 投稿が公式そのまま走り、
    `SplashFragment` の画面遷移や `MealAppFragment` の初回チュートリアルを壊さない。
  - レジスタ `v1`（`= 0x1`）が後続の `sget-object v1, AlertUtils` で上書きされるより手前で
    ジャンプするため、ジャンプ先 `:cond_8b` が期待する `v1 = 1` もそのまま保たれる。
- **控えめな通知と設定画面表示**:
  - 強制更新条件（`isForceUpdate==true` かつ `remoteVer > localVer`）に該当したときだけ
    `PatchForceUpdate.shouldSkip` が呼ばれる。`dto.getAndroidVersion()` をメモリに記録し、
    パッチ ON 時はプロセス内で初回 1 回だけ `Toast.LENGTH_SHORT` で新バージョン公開を通知する
    （タブ切替や復帰のたびに再通知しない）。
  - パッチ設定画面（`PatchSettingsDialog`）を開いた際、検知済みバージョンがあれば
    「強制アップデートをスキップ」行の説明文末尾に検知中の旨を追記する。

## 9. テーマカラーの自由選択（カスタムピッカー / HEX 指定）
- 対象: `utils/ThemeUtils.smali`・`ui/ChangeColorDialog.smali`・`ui/NoticeFragment.smali`（すべて `smali_classes4`）、
  新規 `module/src/.../patch/PatchThemeColor.java` / `PatchColorPickerView.java` / `PatchColorPickerDialog.java` / `PatchChangeColorHook.java`。
  設定は `PatchPrefs.customThemeEnabled`（boolean, 既定 false）と `PatchPrefs.customThemeColor`（int, `0xFFRRGGBB`）。
  プリセットへ戻した際もカスタム色値は保持し、再選択時にすぐ呼び出せる。
- **カラー解決（`PatchThemeColor`）**:
  - `ThemeUtils` の単一 `Context` メソッド群の先頭で `customThemeEnabled` を検査し、有効時は `PatchThemeColor` から派生色を返す:
    - プライマリ色 (`getColor` / `buttonBgColor` / `calendarTodayColor`): 指定カスタム色 `0xFFRRGGBB`。
    - ボタン文字・アイコン色 (`buttonTextColor` / `buttonIconColor` / `drawableTint*`): WCAG 相対輝度 `Y > 0.42` なら濃紺 `#232A37`、それ以下なら白 `#FFFFFF`（公式4色の挙動とも完全一致）。
    - 下部ナビ選択色 (`getColorBottomBar`): ライト表示での極高明度色 (`L* > 86`) は `L*=78` へ抑え、ダーク表示での極暗色 (`L* < 25`) は `L*=38` へ持ち上げて視認性を確保。
    - 画面全体の淡い背景色 (`getBackgroundColor`): 明度フロア補正のうえ白 `#FFFFFF` に 7% ブレンドした極薄パステル色を生成。
    - チャット吹き出し (`getBgMessageChat` / `getColorMessageChat`): 白と 38% ブレンドした吹き出し色と輝度に応じた黒/白文字。
    - キャンセルボタン (`buttonCancel` / `buttonCancelLabelColor`): 選んだ色によらず赤枠 (`bg_button_red`) ＋赤文字 `#FC3232` で固定。公式 Pink/Blue のようなグレー化は行わない。
    - PNG アイコン系 (`buttonFavoriteBg` / `getIconEditTemplate` / `getIconRemoveTemplate`): CIE Lab 色差が最小の公式プリセット ID (`0..3`) へリマップ。
  - お知らせタブ (`NoticeFragment.init`): カスタム有効時に `StateListDrawable`（選択時＝カスタム色、非選択時＝白）とタブ文字色を適用。
- **カラーピッカー UI (`PatchColorPickerDialog` / `PatchColorPickerView`)**:
  - リソース追加なしの純 Java `Canvas` 描画で 2D 彩度×明度パレット・色相スライダー・クイックスウォッチ 10 色・双方向同期 HEX 入力（`#` 付きペーストや 3 桁短縮対応、コピー機能付き）を提供。
  - 上部に実際の極薄パステル背景とプライマリボタン・自動文字色のリアルタイムプレビューと変更前後比較チップを配置。`setForceDarkAllowed(false)` によりダークモード中も正確な色味で選択可能。
- **2つの導線の双方向統合**:
  - `PatchSettingsDialog`: ヘッダーバー色・文字色を現在の実効テーマカラーに連動させ、スウォッチ付きの「テーマカラー」行を追加。
  - `ChangeColorDialog` (`PatchChangeColorHook`): 公式の 4 色スウォッチの隣に 5 つ目のカスタムスウォッチ（未設定時は色相環＋`+`、設定時はカスタム色＋公式チェックマーク）を追加。`THEME_ID_CUSTOM (-100)` で保存ボタンのプレビューも連動し、公式プリセット選択保存時はカスタム設定を自動解除する。
- **即時反映とダークモード保護**:
  - 変更時は `EventBus` の `ChangeColorEvent` 送出に加え、前面 Activity の可視 Fragment ツリーにある `onChangeColorEvent()`（`HomeFragment` 等）も呼び出して全画面を再起動なしで更新。
  - `PatchDarkTint` はカスタムプライマリ色・チャット吹き出し色を `K_ACCENT` として保護し、低彩度やパステル色でも黒潰れ・反転を防ぐ。

## 10. 起動時間の短縮（既定 ON）
- 対象: `ui/SplashFragment.smali`（`smali_classes4`）、新規 `module/src/.../patch/PatchSplash.java`。
  設定は `PatchPrefs.splashNoWait`（キー `splash_no_wait`、**既定 true**）。
- **公式の挙動**: `SplashFragment` は `onStart` で EventBus に登録し、`MainActivity` が更新確認の応答後に投げる
  `CheckUpdateEvent` / `PassUpdateEvent` を `onPassCheckUpdateEvent` / `onPassUpdateEvent` で受けると、
  `handler.postDelayed(runnable, 1000L)` で `processUI()`（ログイン済みならトークン更新→`checkPushMessage`→ホーム、
  未ログインならログイン/イントロ）を予約する。`onStop` では `removeCallbacks(runnable)` で取り消す。
- **注入箇所**: `SplashFragment` 内の `Handler.postDelayed(Runnable, J)` 呼び出しのうち、Runnable 引数が
  `->runnable:Ljava/lang/Runnable;` の `iget-object` から来ているもの（現行 2 か所）の直前で遅延値だけを差し替える。
  元の呼び出しが使っていた wide レジスタ対をそのまま使う（range 形式の呼び出しなら `/range` で組む）。

```smali
    const-wide/16 v1, 0x3e8
    # domico-patch: splash fixed-wait skip (gated)
    invoke-static {v1, v2}, Lvn/com/bravesoft/androidapp/patch/PatchSplash;->delay(J)J
    move-result-wide v1
    invoke-virtual {p1, v0, v1, v2}, Landroid/os/Handler;->postDelayed(Ljava/lang/Runnable;J)Z
```

- **なぜ遅延値だけか**: イベント受信 → `postDelayed` という遷移トリガーを残すことで、`onStop` の取り消し、
  復帰時の `PassUpdateEvent` 経路、`checkPushMessage` による通知起動がすべて公式のまま動く。
  `PatchSplash.delay` は公式値を引数で受け、OFF 時はそのまま返すので公式が値を変えても追従する。
- アンカーがちょうど 2 件でなければ FAIL（片方だけ当たる状態で通すと、公式更新で片側に 1 秒待ちが残っても CI が気づけないため）。
  Runnable 引数の出どころは後ろ向きの直線走査で判定し、`SplashFragment` 自身の `runnable` フィールド
  （宣言クラスまで一致）を `iget-object` したものだけを対象にする。途中にラベルがある・wide 書き込みで上書きされている場合は対象外。
  p レジスタは `v(locals+N)` の別名なので、`.locals` / `.registers` と引数から絶対番号に直して比べる
  （最後のローカルへの wide 書き込みが `p0` を壊す形も検出する）。レジスタ数が読めないメソッドは対象外。
- range 形式の呼び出しで遅延値のレジスタが v255 を超える場合も FAIL（注入する `move-result-wide` は v0〜v255 しか指せないため）。

## 11. Domico Menu からチェックイン画面を開く（既定 OFF）
- 対象: `MainActivity.smali` / `ui/HomeFragment.smali`（`smali_classes4`）、新規
  `module/src/.../patch/PatchOpenCheckin.java` と判定だけの `PatchOpenCheckinRule.java`。
  設定は `PatchPrefs.openCheckinEnabled`（キー `open_checkin_intent`、**既定 false**）で、
  下の 2 つの値をまとめて切り替える。オフの間は要求を無視し、通常どおり起動する。
  設定を一度も切り替えていない端末は、既定が true だった版から更新するとオフになる。
- **呼び出し方**: 明示コンポーネント `vn.com.bravesoft.androidapp.MainActivity` に
  String extra `domico_patch_open` = `checkin_completed` または `checkin` を付けて起動する。
  `FLAG_ACTIVITY_NEW_TASK | FLAG_ACTIVITY_CLEAR_TASK` を付けるのを推奨（起動中の状態に左右されない）。

```kotlin
val intent = Intent()
    .setClassName("jp.co.kyoritsu.domico", "vn.com.bravesoft.androidapp.MainActivity")
    .putExtra("domico_patch_open", "checkin_completed")
    .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TASK)
```

- **受け取り**: `PatchActivityTracker.onActivityCreated` が要求を取り込む（再生成と履歴からの起動は無視）。
  フラグなしで起動中のアプリに届いた場合は `onNewIntent` の trampoline がタスクを作り直し、同じ経路を通す。
- **表示**: `onGetMenuForDaySuccess` の観測ラムダで `setupHomeData` の直後に判定する。
  `showUIDefault` が渡すキャッシュ値は使わず、サーバー応答だけを見る。要求は 30 秒で失効する。
- **`checkin_completed`**: `isReserved()`、`getCheckIn() == 1`、`getReservationId() != null` のときに
  公式の `CheckInCompletedDialog.newInstance(reservationId)` を開く。それ以外はトーストだけ。
- **`checkin`**（上から順に判定）:
  1. `!isReserved()` か `getReservationId() == null`: トースト「この食事は予約されていません」。
  2. `getCheckIn() == 1`: `checkin_completed` と同じ完了画面。
  3. `getCheckIn()` が 0 でも 1 でもない: 公式のボタンも何もしないので、トーストだけ。
  4. この予約を自動送信（§6）して結果を確認中: トーストだけ。自動送信は同じ献立応答の処理中に
     走るので `getCheckIn()` はまだ 0 で、ここで開くと二度送らせてしまう。
  5. `isCheckInTime()` か `PatchPrefs.checkinEnabled`: ホームのボタンと同じ
     `HomeFragment.checkInAction(dto)` を呼ぶ。呼び出しに失敗したら
     トースト「チェックイン画面を開けませんでした」。
  6. それ以外（時間外で時間外チェックインがオフ）: トースト「時間外チェックインがオフになっています」。
     `checkInAction` 自体は時間を見ないので、呼ぶ前にここで止める。
- **`checkInAction` を呼ぶ理由**: `CheckInDialog.newInstance(dto)` を直接開くだけだと成功時の
  コールバックが付かず、送信後に完了画面へ進まず、ホームも取り直さない。`checkInAction` を通せば、
  時間内は公式のコールバック付きの `CheckInDialog`、時間外は §5 の確認ゲート（自動送信がオンなら
  §6 の分岐）になり、ボタンを押したときと同じになる。private なので反射で呼び、メソッドがない版は
  `patch_smali.py` が FAIL させる。
- **時間外に `checkin` で開いた画面は見本ではない**: 中のボタンを押すと §5 のとおり実際の POST が送られ、
  `E1015` なら端末側だけの完了画面（サーバーに記録なし）になる。自動送信がオンで確認ダイアログを OK すると、
  開始時刻に本物のチェックインが送られる。
- **Intent から予約 ID や状態は受け取らない**: 完了画面は食堂で係の人に見せる証明なので、
  呼び出し側の指定で未チェックインの画面を出せる形にしない。時間外チェックインの E1015 差し替えで
  端末側だけ成功扱いになった場合も、サーバーは未チェックインを返すため、この入口から完了画面は開き直せない。
  `MainActivity` は exported なのでどのアプリからでも要求できるが、Intent だけでは送信されない
  （ユーザーが予約済みの自動送信は、ホームの取り直しをきっかけに走ることがある）。
- ラムダ連番は版でずれ得るので、`setupObserveModelView$lambda$N(HomeFragment, MenuForDayDTO)` の形で
  `setupHomeData` を呼ぶものがちょうど 1 つでなければ FAIL。
- **タブ指定拡張とショートカット認可**: `domico_patch_open` に `home` / `meal` / `message` / `overnight` / `menu` を渡すと
  `PatchStartTab.requestTab(tabIndex)` で対応タブを直接開く（`checkin` / `checkin_completed` 時も `TAB_HOME` を強制選択する）。
  認可条件は `PatchPrefs.openCheckinEnabled || PatchShortcuts.isValidShortcutIntent(ctx, intent)` とし、
  外部アプリからの偽装を防ぎつつ §19 のランチャーショートカットは独立して動作する。

## 12. WebView のダークモード対応（既定 ON・ダークモード連動）
- 対象: `ui/NoticeDetailFragment.smali`（`displayWebViewContent`）・`ui/WebViewFragment.smali`（`setupWebView`）、
  新規 `module/src/.../patch/PatchWebViewDark.java`。設定は `PatchPrefs.webViewDarkEnabled`（キー `webview_dark`、既定 true）。
- **注入箇所**: それぞれの `WebView.setWebViewClient(WebViewClient)` 直前で
  `PatchWebViewDark.wrap(webView, client)` を呼び、戻り値を渡す
  （`invoke-static` の 4-bit 範囲・レジスタ重複・直前 `check-cast WebViewClient` を検証）。
- **動作**:
  - Android 10+（`PatchDarkMode` 本体と同条件）で有効化。二重反転防止のため `setForceDarkAllowed(false)` を呼び、
    `PatchDarkTint.walk()` 側でも `WebView` を対象外にして白背景（OFF 時）の上書き競合を防ぐ。
  - 公式 `WebViewClient` を透過ラップして全主要コールバックを委譲し、`loadUrl()` 先行の
    `NoticeDetailFragment` 向けに取り逃し防止の `webView.post()` 適用と再アタッチ時リスナーを備える。
  - ハイブリッド方式: 静的 `<style id="domico-patch-dark">` は最小限（`:root`, `html, body`, `a`, フォーム部品,
    `img`/`video`/`svg`/`canvas` 保護）に留め、JS 側で計算スタイル（`getComputedStyle`）を判定して
    「明るい無彩色背景だけ非透明の暗色 `#121212` / 固定ヘッダー・枠付き要素は `#1e1e1e`」
    「暗い無彩色文字だけ `#e6e6e6`（赤・青などの有彩色は維持）」へ置換する（最大 2,500 要素、
    `MutationObserver` で動的要素へ追従、OFF 時は `data-dp-bg`/`data-dp-fg` から元の値を復元）。
  - 設定変更時は `PatchDarkMode.reapplyAll()` 先頭から 1 回だけ呼び出し、ウィンドウへアタッチ中の `WebView` に即時再適用する。
- **既知の制限**: 特殊なインライン背景画像・外部 iframe（別オリジン）内の描画は完全には暗転しないことがある。

## 13. WebView の戻る操作（既定 ON）
- 対象: `MainActivity$setUpBackPress$1.smali`（`handleOnBackPressed`）、
  新規 `module/src/.../patch/PatchWebViewBack.java`。設定は `PatchPrefs.webViewBackEnabled`（キー `webview_back`、既定 true）。
- **注入箇所**: `access$deniedBackPress` の `if-eqz` 分岐先ラベル直後に `PatchWebViewBack.handleBack(this$0)` を差し込み、`true` なら `return-void`
  （スクラッチには `access$deniedBackPress` の戻りレジスタ `res_reg` を再利用し、`res_reg` / `p0` の 4-bit 範囲を検証）。
- **動作**:
  - `FragmentActivity` では最前面の可視 Fragment（子 Fragment 含む）の View 配下だけを対象にし、
    `FragmentAggregator.addFragmentAnimation` で背後に残った WebView への誤作動を防ぐ。
  - 通常テキスト表示中のお知らせ詳細では `webViewContainer` が `GONE` のため誤作動しない。
  - 左上の「←」ボタン（`BaseFragment.showBackButton`）も `OnBackPressedDispatcher` を通るため同様に履歴を戻る。
  - 自動リダイレクトで同じ URL に押し戻されるページから抜けられるよう、直前の `goBack()` から 1.5 秒以内に同一 URL のままなら `false` を返して画面を閉じる。

## 14. タブ切替時の更新確認間引き（既定 ON）
- 対象: `MainActivity.smali`（`ForceUpdateDTO` 観測メソッド / `onForceUpdateEvent`）、`module/src/.../patch/PatchForceUpdate.java`（拡張）、
  コンパイル用スタブ `module/stubs/.../event/PassUpdateEvent.java`。設定は `PatchPrefs.throttleTabUpdateCheck`（キー `throttle_tab_update`、既定 true）。
- **注入箇所**:
  - `MainActivity` の `ForceUpdateDTO` 観測メソッド内、通過確定パス 2 箇所（`isSendEventUpdate` 参照直前）に `PatchForceUpdate.markChecked()` を挿入。
    通信開始前ではなく応答成功かつ通常通過確定時に記録することで、オフライン失敗時や強制更新ブロック時に誤って間引き状態になるのを防ぐ。
  - `MainActivity.onForceUpdateEvent(ForceUpdateEvent)` の `checkNotNullParameter` 直後に `shouldThrottleEvent()` ゲートを挿入し、`true` なら `return-void`
    （スクラッチには `checkNotNullParameter` 第 2 引数レジスタを動的抽出し、4-bit 範囲を検証）。
- **設計理由**: `MainActivity.onResume()` 自体は `SplashFragment` の遷移トリガー（`CheckUpdateEvent`）に必須なため一切触らない。
  `ForceUpdateEvent` 側だけを 15 分（`THROTTLE_WINDOW_MS`）間引き、スキップ時は `PassUpdateEvent(true)` を次フレームへ遅延投稿して
  `MealAppFragment`（`openTab()` の `commit()` → `onStart()` 完了後）等の購読側互換性を保つ。

## 15. 画面操作の固定待機短縮（既定 ON）
- 対象: `ui/OvernightReportFragment$iniRecyclerView$1$2.smali`（`onInfiniteScroll`）・
  `ui/MealAppFragment$callBackPageChange$1.smali`（`onPageSelected$lambda$*`）、
  新規 `module/src/.../patch/PatchDelay.java`。設定は `PatchPrefs.uiDelaySkip`（キー `ui_delay_skip`、既定 true）。
- **動作**: `Handler.postDelayed(Runnable, J)` の遅延 wide レジスタ対を `PatchDelay.overnightScrollDelay`（公式 1000ms → 50ms、直前 `smoothScrollToPosition` のレイアウト反映待ち）
  および `PatchDelay.mealPageDelay`（公式 600ms → 100ms、アニメーション競合回避の最小猶予）で置換。
  `Math.max(0L, Math.min(...))` により負値および公式が短くしたときに逆に遅くなる事態を防ぐ。

## 16. お知らせ本文の選択コピー・リンク化（既定 ON）
- 対象: `ui/NoticeDetailFragment.smali`（`displayContentNormal`）、
  新規 `module/src/.../patch/PatchNoticeText.java`。設定は `PatchPrefs.noticeCopyEnabled`（キー `notice_copy`、既定 true）。
- **注入箇所**: `CustomTextViewLink.setAutoLinkOnClickListener` 直後に
  `PatchNoticeText.enhance(Fragment)` を `invoke-static/range {p0 .. p0}` で挿入（`p0` の直接上書き・wide スピルが無いことを事前検証）。
- **設計上の要点**:
  - 公式レイアウトの見出し ID は誤字のまま `tvTitile` であるため、`getIdentifier("tvTitile", "id", pkg)` で解決する。
  - `Linkify.addLinks()` は既存スパンを消してしまうため、既存の `TouchableSpan`（URL）を残したまま `Patterns.EMAIL_ADDRESS` と電話番号正規表現（改行をまたがない区切り文字・全角ハイフン類対応、国内番号は `0[1-9]` 始まり 10〜11 桁、国際 `+` 付きは 9〜15 桁）に一致する非重複範囲へ `URLSpan`（`mailto:` / `tel:`）を直接追加する。
  - 公式 `AppTheme.Base` の `colorAccent` が黄色（`#FFBD00`）で標準 `URLSpan` が白背景上で読みにくくなるため、`tvContent.setLinkTextColor(0xFF1976D2)` を明示する。
  - `setTextIsSelectable(true)` は `MovementMethod` を `ArrowKeyMovementMethod` で上書きするため、その後で `SelectableLinkMovementMethod extends ArrowKeyMovementMethod` を設定する。`ACTION_UP` では先に `hadSelection` を保存して `super.onTouchEvent` で `DragState` を解放し、未選択・短タップ・移動量 `touchSlop` 未満のときだけ `ClickableSpan.onClick` を発火させる。
  - `findClickableSpan` は `getPrimaryHorizontal(off)` で文字境界を補正し、実際の文字インデックスを含むスパンのみヒットさせる。
  - ツールバー右端の未使用 `tvRight` に「コピー」を配置し、見出し＋本文を `ClipboardManager` へコピーする。
- **既知の制限**: 公式 `CustomTextViewLink.setHighlightColor(int)` は常に `0`（透明）を渡す仕様のため、本文の選択範囲ハイライトは透明になる（ハンドル・コピー操作は正常に動作）。

## 17. PDF の共有・外部アプリで開く・ダウンロード保存（既定 ON）
- 対象: `ui/PDFViewFragment$init$2.smali`（`onDownloadComplete`）・`ui/EmergencyPDFFragment.smali`（`displayPDFWithPath` および `init` キャッシュ経路）、
  新規 `module/src/.../patch/PatchPdfShare.java`、コンパイル用スタブ `module/stubs/androidx/core/content/FileProvider.java`。
  設定は `PatchPrefs.pdfShareEnabled`（キー `pdf_share`、既定 true）。
- **注入箇所**:
  - `PDFViewFragment$init$2.onDownloadComplete`: `PDFViewFragment.hideLoading()` 直後に `PatchPdfShare.install(frag_reg)` を `/range` 形式で挿入。
  - `EmergencyPDFFragment.displayPDFWithPath`: `PDFView$Configurator.load()` の存在を確認し、単一の `return-void` 直前に `PatchPdfShare.install(p0)` を `/range` 形式で挿入（`p0` 非破壊を検証）。
  - `EmergencyPDFFragment.init`: キャッシュ表示用の単一 `PDFView$Configurator.load()` 直後に `PatchPdfShare.install(p0)` を `/range` 形式で挿入（`p0` 非破壊を検証）。
- **FileProvider の制約回避**: 公式 `res/xml/file_paths.xml` は `<external-path name="kyoritsu_photo" path="." />` のみを許可しており、`getFilesDir()` 配下の PDF をそのまま `FileProvider.getUriForFile` に渡せない。そのため、共有・外部起動時はバックグラウンドスレッドで `getExternalCacheDir()/shared_pdf/<timestamp>_<seq>/<sanitized>.pdf` へ分離コピーして閲覧中ファイルとの上書き競合を防ぎ、1 時間超の古いファイル・サブディレクトリを掃除したうえで `ctx.getPackageName() + ".provider"` の authority から URI を発行する（`--package` デバッグビルドにも対応）。`Intent.createChooser` にも `FLAG_GRANT_READ_URI_PERMISSION` を付与する。
- **ファイル名サニタイズ**: 最大長で切り詰めた後に先頭・末尾のドットと空白を除去し、空なら `domico_document.pdf` にフォールバックする。
- **ダウンロード保存**: API 29+ は `MediaStore.Downloads.EXTERNAL_CONTENT_URI`（`IS_PENDING=1` → 書き込み → `IS_PENDING=0`、例外時は `delete`）、API 28 以下は `getExternalFilesDir(Environment.DIRECTORY_DOWNLOADS)` へ連番で重複回避して保存し、トーストで保存先を案内する。

## 18. 既定の起動タブ・Intent タブ指定
- 対象: `ui/MainTabHostFragment.smali`（`init`）、
  新規 `module/src/.../patch/PatchStartTab.java`・`PatchStartTabChoiceListener.java`。
  設定は `PatchPrefs.startTab`（int, キー `start_tab`、0..4、既定 0=ホーム）。
- **注入箇所**: `MainTabHostFragment.init(View)` 内の単一 `iget-object ..., p0, mSelectedTab` の直前に
  `PatchStartTab.apply(p0)` を `/range` 形式で挿入（`mSelectedTab` / `getMNoticeId` / `getMSurveyId` の存在および `p0` 非破壊を検証）。
- **優先順位と誤上書き防止**:
  - `WeakHashMap<Fragment, Boolean>` で初回適用済みを記録し、別画面から戻って `init` が再実行されたときにユーザーが選んだタブを上書きしない。
  - `PatchStartTab.requestTab` によるペンディング要求（ショートカット／Intent、TTL 30 秒）が最優先。
  - ペンディング要求が無い場合、`mSelectedTab` / `getMNoticeId()` / `getMSurveyId()` がすべて `null` の初回表示時だけ既定タブを設定する（公式プッシュ通知の遷移先を壊さない）。

## 19. アプリアイコン長押しショートカット（既定 ON、Android 7.1+）
- 対象: 新規 `module/src/.../patch/PatchShortcuts.java`、`PatchInit.java`、`PatchSettingsDialog.java`。
  設定は `PatchPrefs.shortcutsEnabled`（キー `shortcuts_enabled`、既定 true）およびインストール固有ランダムトークン `shortcut_token`（UUID）。
- **動作**: `PatchInit.onAppCreate` と設定トグル変更時にデーモンスレッドで `ShortcutManager` を同期し、
  「チェックイン（`checkin`）」「食事予約（`meal`）」「メッセージ（`message`）」「外泊届（`overnight`）」の 4 件を登録する（`getApplicationContext()` のみ保持）。
  スキーマ版とトークンが既存の動的ショートカット 4 件と一致していれば登録をスキップして起動負荷と背景レート制限消費を抑える。
  OFF 時は `isRateLimitingActive()` より前に `removeAllDynamicShortcuts()` と `disableShortcuts()` を実行し、ピン留め済みショートカットも無効化する。
- **アイコン生成**: スプリット依存や `StateListDrawable` 非対応を避けるため、`Canvas` で 108×108px ビットマップを描画し、API 26+ は `Icon.createWithAdaptiveBitmap`、API 25 は `Icon.createWithBitmap` で登録する。
- **なりすまし防止**: 各 Intent へ `domico_patch_shortcut_token`（`shortcut_token`）を埋め込み、一致する場合のみ `open_checkin_intent` OFF でも受け付ける（`getOrCreateToken` は `synchronized`、献立応答時にも認可元の設定を再検証）。

## 20. メッセージ下書き自動保存・ポーリング間隔調整
- 対象: `ui/MessageDetailFragment.smali`（`initViews` / `fetchData` / `init`）、
  新規 `module/src/.../patch/PatchMessageUx.java`・`PatchMessagePollChoiceListener.java`。
  設定は `PatchPrefs.messageDraftEnabled`（キー `message_draft`、既定 true）および `PatchPrefs.messagePollSec`（キー `message_poll_sec`、0/60/30/15 秒、既定 0）。
- **下書き自動保存（`message-draft`）**:
  - `initViews()` の単一 `EditText.addTextChangedListener` 直後に `PatchMessageUx.installDraft(p0)` を `/range` 形式で挿入（`getUserCtrl()` の存在と `p0` 非破壊を検証）。
  - 公式 `TextWatcher` 登録後に復元することで送信ボタンの有効状態も自動連動する。
  - キーは `msg_draft_<userId>`（`getDormitoryCode()` が非空なら `msg_draft_<userId>_<dormCode>`、`id <= 0` や取得失敗時は `msg_draft_default`）。入力時は 300ms デバウンス＋`onViewDetachedFromWindow` フラッシュ（最大 10,000 文字、UTF-16 サロゲートペアを分断しない）、空白・改行のみは空扱いとして即座に削除する（機能 OFF 中に送信等で空になった場合も既存下書きを削除）。
  - デバウンス（300ms）中にホームボタン等でバックグラウンドへ遷移した場合は `onViewDetachedFromWindow` が呼ばれないため、直近 300ms 以内の入力は保存されない前提。
- **ポーリング間隔調整（`message-poll`）**:
  - `MessageDetailFragment` 全メソッドから `fetchDataMessage` フィールド由来の `Handler.postDelayed(Runnable, J)` を抽出（ちょうど 2 件: `fetchData()` / `init(View)`）。200ms の UI スクロール待機等は対象外。
  - `PatchMessageUx.pollDelayMs(long)` が `0` 時は公式値そのまま、`15/30/60` 秒時は最小 15 秒を保証しつつ `Math.min(origMs, target)` を返す（`v16+` レジスタは自動で `/range` 化）。

## 21. 食堂混雑度の表示改善・詳細表示・手動/自動更新（Issue #48）
- 対象: `ui/HomeFragment.smali`（`setupHomeData` / `displayDensity` 呼び出し箇所 / `onStart` / `onStop` / `onDestroyView`）・
  `modelview/HomeModelView$getDensityReservation$1.smali`（`onFailure`）、
  新規 `module/src/.../patch/PatchDensity.java`・`PatchDensityPollChoiceListener.java`、
  スタブ `module/stubs/.../model/DensityDTO.java`（および `MenuForDayDTO.java` に `getTime` / `isBreakfast` / `isDinner` 追加）。
  設定は `PatchPrefs.densityEnhanceEnabled`（キー `density_enhance`、既定 true）および `PatchPrefs.densityPollSec`（キー `density_poll_sec`、0/60/30 秒、既定 0）。
- **注入箇所（`density-home` / `density-failure`）**:
  - `setupHomeData(MenuForDayDTO)`: `getDensityReservation` 直後に `PatchDensity.onMenuUpdated(p0, p1)` を注入。
  - `displayDensity(DensityDTO)` 呼び出し（単一箇所）: 直後に `PatchDensity.onDensityDisplayed(frag, dto)` を注入（高レジスタ時は連続検証＋`/range`）。
  - `onStart` / `onStop` は `invoke-super` 直後、`onDestroyView` は `invoke-super` 直前にそれぞれライフサイクル通知を注入。
  - `HomeModelView$getDensityReservation$1.onFailure(Throwable)`: 単一 `return-void` 直前に `PatchDensity.onDensityFailure(p1)` を注入（メインスレッドへ `post` して処理）。
- **5 段階カラー＆詳細ダイアログ**:
  - `0..24%` 空いています（`#2E9E5B`）／`25..49%` やや空き（`#4A90E2`）／`50..69%` ふつう（`#E09F1F`）／`70..84%` やや混雑（`#E86F2C`）／`85%+` 混雑（`#D93B3B`）。
  - `tvDensity` は `WRAP_CONTENT` / `weight=0`・`singleLine` にして見切れを防ぎ、カード背景・ダイアログバーへ `disableForceDark` を適用。
  - カードタップで詳細ダイアログ（食事枠・受付状態・最終更新時刻・自動更新状態・直近 5 件推移）を開き、「今すぐ更新」ボタンはダイアログを閉じずに再取得してリアルタイム更新する。
- **手動・自動更新の安全制御**:
  - 手動更新は反射で `HomeFragment.getDensityReservation(Integer)` を呼び、5 秒クールダウン＋`inFlight` 重複防止（15 秒タイムアウトで自動解除）。
  - 自動更新は `density_enhance` ON・`density_poll_sec >= 30`・ホーム表示中（`onStart`〜`onStop` でスケジュールし発火時に `isResumed` および最前面表示を確認）・予約あり・チェックイン受付時間内のみ実行する。発火時は `data == null` や `inFlight` 競合による停止を防ぐため保険で再スケジュールし、応答到着時に正規間隔へ上書きする。
  - 通信エラー時は `consecutiveErrors` に応じて指数バックオフ（最大 5 分）し、成功時または手動更新時にリセットする。
  - 設定 OFF 変更時は `displayDensity` を反射で呼んで通信なしで公式 3 段階表示へ即復帰させ、`onHomeStart` のキャッシュ再適用は直近 10 分以内に限定する。

## ビルド方式: dex 差し替え（apktool 全体リビルドは使わない）
apktool で `resources.arsc` / `AndroidManifest.xml` を再エンコードすると、一部端末（Xiaomi/HyperOS 等）が `INSTALL_FAILED_USER_RESTRICTED: Invalid apk` で弾く。そこで **外科的 dex 差し替え** に変更した。

- [`scripts/patch_apk.py`](../scripts/patch_apk.py) が `AlertUtils` を含む `classes4.dex` のみを baksmali → patch → smali で作り直し、他エントリ（resources / manifest / 他 dex）はそのまま再パッケージする。
- 検証: 元 base と比べ `classes4.dex` だけが変化し、他エントリの内容は一致。Xiaomi POCO F7 Pro（HyperOS）で `adb install-multiple` 成功。

## 自動適用（公式更新への追従）
smali 編集は [`scripts/patch_smali.py`](../scripts/patch_smali.py) が行う。版ズレに強くするため:

- 行番号ではなく **クラス + メソッド + 命令パターン** をアンカーにする。
- `clearFlags(I)V` 呼び出しからウィンドウ用・一時レジスタを動的に取得して挿入（レジスタ名・個数の変化に耐性）。
- **冪等**: 既にマーカーがあればスキップ。
- アンカーが見つからなければ非0終了し、CI が版変更を検知して失敗する（要手動確認）。

## 言語（日本語）
日本語文言は base になく `config.ja` スプリット側にある。ローカルは端末から pull、CI は Google Play（`locale=ja_JP`）で取得して同梱する。詳細は [install.md](install.md)。

## トースト: 非表示化（不採用）
通知の表示自体を消す案（`displayToastContractInfo()` を早期 return、または `displayToastContract` 先頭で `return-void`）もあるが、通知は残したいというユーザ方針によりクリックスルー化を採用。

## 関連
- 調査の詳細: [findings.md](findings.md)
- ビルド・署名・配布手順: [install.md](install.md)
