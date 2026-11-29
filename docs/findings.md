# 調査メモ: 起動時ログイン通知バーの正体

対象: 公式 Domico（appId `jp.co.kyoritsu.domico` / 実コードパッケージ `vn.com.bravesoft.androidapp`）v1.5.4（versionCode 53）

## パッケージ構成
- 分割APK（App Bundle）。`base` + `config.arm64_v8a`（native）+ `config.<locale>` + `config.<density>`。
- minSdk 26 / targetSdk 35。
- ネイティブ Kotlin（View + DataBinding + Dagger + OkHttp + Firebase）。実質非難読化のため、クラス名・メソッド名が版を跨いで安定し、アンカーにできる。

## 通知バーの正体
- 実装: `vn.com.bravesoft.androidapp.utils.AlertUtils#displayToastContract(Activity, String)`
- 中身は `android.app.Dialog`。主な設定:
  - `gravity = Gravity.BOTTOM`（画面最下部に配置）
  - `clearFlags(FLAG_DIM_BEHIND)` + 透明背景、`setCancelable(false)`
  - `setContentView(R.layout.custom_toast_layout)`（単一 `TextView`）
  - `show()` 後、`Handler.postDelayed(dismiss, 2000ms)` で約2秒後に自動 dismiss

## 表示トリガー
- `vn.com.bravesoft.androidapp.ui.MainTabHostFragment#displayToastContractInfo()`
  - `UserCtrl.getUser()` の施設名・部屋番号で `R.string.msg_active_contract_success` をフォーマットして表示。
  - base の既定値は英語（`"「%1$s %2$s」logged in!"`）。
- `ManagerContractFragment` からも同じ `displayToastContract` を呼ぶ。クリックスルーパッチは Dialog 生成箇所を直すため、表示元を問わず効く。

## なぜタッチ遮断が起きるか
`android.app.Dialog` のウィンドウは既定でタッチモーダル（`FLAG_NOT_TOUCH_MODAL` なし）。そのため表示中の約2秒間、バーの外側を含む画面全体のタッチが Dialog に吸われ、下の Activity を操作できなくなる。

## 結論
**クリックスルー化（タッチ遮断のみ解除）** を採用。表示は残し、Dialog ウィンドウへ `FLAG_NOT_FOCUSABLE(0x8) | FLAG_NOT_TOUCHABLE(0x10) = 0x18` を `addFlags` する。詳細は [patch-notes.md](patch-notes.md)。

## 追加パッチの調査（v0.2）
- **テレメトリ**: Firebase Analytics(AppMeasurement)/Crashlytics/Performance/Ad-ID/Install Referrer を同梱。FCM はプッシュ通知の本来機能。`MyApplication`(classes4) から classes2 の Firebase API を呼んで収集停止できる。
- **ロード表示**: `vn...views/FrameLayoutLoading`（各 Fragment ルート）の内側全画面 `relativeLayout` が `setClickable(true)` で全タッチを奪う。GET 35 / 更新系(POST/PUT/DELETE) 50。HTTP メソッドが見えるのは OkHttp の `AppModule.provideRetrofit` のクライアントのみ。
- **二重送信**: 既存 `OnSingleClickListener` は 400ms のクリックデバウンス（速い二度押しのみ抑止）。送信中の意図的な再タップは別途遮断が必要 → `PatchTrafficInterceptor` + `PatchLoadingState` の入力ガードで対応。
- **設定画面**: 新規 Activity はマニフェスト登録が要るため不可。プログラム生成 `Dialog` で実現。導線は `MenuFragment.init`（`MenuLayoutBinding` の `containerTop` / `versionContain`）に注入。
- **対象クラスは全て classes4**: AlertUtils / MyApplication / FrameLayoutLoading / AppModule / MenuFragment。新規 `patch/*` も classes4 に同梱するため、現行の単一 dex 差し替え方式のままで完結する。

## 時間外チェックインの調査（裏機能）
- **グレーアウトの実体**: `ui/HomeFragment` `showUICheckIn` が
  `ViewOrderFoodCheckInBinding.btnCheckIn` に対し `stateButton(btn, dto.isCheckInTime())` を呼ぶ。
  `stateButton`(private final) は引数 false で `setEnabled(false)`＋`setAlpha(0.5f)`＝無効＋半透明。
- **時間判定はサーバー側**: `MenuForDayDTO` の `isCheckInTime` / `isBeforeCheckIn` は JSON
  (`is_checkin_time` / `before_check_in`) でサーバーが返すフラグ。クライアントは計算せず受け取るだけ。
- **クリック導線**: btnCheckIn → `reactiveClick` → `checkInAction(MenuForDayDTO)`。
  `getCheckIn()==0`（未チェックイン）で `CheckInDialog`、`==1`（済）で `CheckInCompletedDialog` を開く。
- **CheckInDialog が表示と実行を両方持つ**: `setUpData` が `isBreakfast()` /
  `isJapanFoodReserved()`(和食) / `isWesternFoodReserved()`(洋食) で食事種別アイコン・画像を出し、
  `btnCheckIn` で `HomeModelView.checkIn(reservationId)` を実行（時間ゲートなし）。
  → 「予約食事を正しく表示」要件はこのダイアログ再利用で満たせる。
- **チェックイン API**: `ApiStores.checkIn` = `POST v1/reservations/checkin`、
  ボディ `CheckInRequest { reservation_id:int }` のみ。クライアント時刻・時間窓は送らない。
- **純正確認ダイアログ**: `AlertUtils.showAlertDialogCancel(Context, Z, message, ok?, cancel?, title, CallbackAlertDialog)`。
  OK(-1)→`actionDoneClick()`、キャンセル(-2)→dismiss。`CallbackAlertDialog` はデフォルト実装ありの
  Kotlin インタフェース（`actionDoneClick`/`actionCancelClick`）。
- **方針**: 時間外＋未チェックイン時のみボタンを再有効化（見た目はグレー維持）し、タップで純正確認
  ダイアログ→OK で公式 `CheckInDialog` を開く。表示・通信ロジックは新規に書かず公式を再利用。既定オフ。

## メッセージ通知への本文プレビュー調査（**実現不可**・2026-09-22）
「受信メッセージの通知に本文が出ない」を改善しようとしたが、**dex-only パッチでは実現できない**と結論。
再挑戦する前に本節を読むこと。

- **通知の「メッセージが届きました」は公式仕様＝サーバが送る `notification.body`**。
  `MyFirebaseMessagingService.sendNotification` は本文を `notification.getBody()` からしか取らず、
  data から本文を読むコードは無い（data で読むのは `type` / `id` / `dormitory_code` のみ）。
  固定文言が表示される＝**通知メッセージ型 push** である証拠。
- **本文は push に載っていない**。body は汎用文言固定で、実際のメッセージ内容は認証付き
  API (`v1/messages`) の奥にある。
- **背面では `onMessageReceived` が呼ばれない**。通知メッセージ型は、アプリが背面/kill のとき
  Android/FCM が直接通知を表示し、アプリのコードを一切通さない（FCM の仕様）。
  → **パッチが割り込める場所が存在しない**。
- **決定的証拠: その通知を出したのはアプリではなく FCM SDK**（端末ログ 2026-09-22 20:02 / LogFox）。
  通知キーが `0|jp.co.kyoritsu.domico|0|FCM-Notification:322915822|10410`
  （形式は `userId|pkg|通知ID|タグ|uid`）＝ **タグ `FCM-Notification:<uptime>` + 通知ID `0`**。
  これは Firebase Messaging SDK が通知メッセージを自動表示するときの固有形式。公式の
  `sendNotification` は `notify(int id, Notification)` を**タグ無し**・id=`currentTimeMillis()/1000`
  で呼ぶため、この形には決してならない。
  さらにタップ時の起動が `START ... act=android.intent.action.MAIN cat=[LAUNCHER] ... (has extras)`
  ＝ FCM SDK の既定動作（アプリ自身の経路なら `new Intent(this, MainActivity.class)` の明示 Intent に
  `type`/`id` を putExtra したものになる）。
  → **アプリのコードを一度も通さずに通知が表示されている**ことが直接確認できた。
- **傍証**: デバッグ用ダンプ `PatchPushDump`（`push_debug_log` トグル）入りビルドを入れ、トグル ON で
  メッセージを受信しても `Android/data/jp.co.kyoritsu.domico/files` が作られない
  ＝ `getExternalFilesDir` が一度も呼ばれない＝ハンドラ未実行。
  インストール済み APK を `adb pull` して dex 内に `PatchPushDump` / `push_debug_log` が
  含まれることは確認済みなので、「ビルドに入っていなかった」説は否定済み。
  push 接続自体は正常（`GmsGcmMcsSvc` のハートビート疎通あり）。
- **代替案もいずれも不可**:
  - `NotificationListenerService` で横取り → 新規サービスの**マニフェスト登録が必須**。本プロジェクトは
    dex-only（マニフェスト再エンコードは `INSTALL_FAILED_USER_RESTRICTED` を誘発。下記「実地知見」参照）。
  - バックグラウンド API ポーリング → 背面/kill でプロセスが動かず（通知メッセージは起こさない）、
    ColorOS 等は積極的に kill する。
  - 別コンパニオンアプリ → 本文取得に Domico のログインセッションが必要で root 無しでは取得不可。
- **唯一の未確定点**は「前面受信時の data payload の中身」。ただし**前面限定のプレビューは実用価値が
  ほぼ無い**（アプリを開いているなら本文は読める）ため、確認しても結論は変わらない。
- **残置物**: `PatchPushDump`（module/src の Java・`Download/domico-patch/` へ保存）と
  `push_debug_log` トグルは**既定オフ**で dev に残してある。将来 push の中身を覗きたくなったら使える。

## 強制アップデートの調査（v1.5.6）
- **通信と判定箇所**: `ApiStores.forceUpdateApp()` = `@GET("v1/settings")` → `ForceUpdateResponse.data`
  （`ForceUpdateDTO`: `force_update`, `android_version`, `android_update_link`, `update_popup_title`,
  `update_popup_message`）。HTTP リクエストヘッダ（`AppModule.provideApplicationInterceptor`）は
  `language` / `Authorization` / `platform: 2` のみでクライアント版数は送っておらず、判定は 100% クライアント側。
- **発火経路は 2 系統**:
  1. `MainActivity.onResume()` が毎回直接 `AppModelView.forceUpdate()` を呼ぶ（起動直後のスプラッシュ中＋復帰時）。
  2. `MainActivity.onForceUpdateEvent(ForceUpdateEvent)`（`MainTabHostFragment.onResume()` および
     **下部ナビのタブ切替 `postEventTabSelected(int)` のたび**に EventBus 投稿）も `forceUpdate()` を呼ぶ。
  → `onForceUpdateEvent` の入口だけを早期 return しても `onResume()` 経路は防げない。
- **`forceUpdate()` 自体を止めるとスプラッシュ画面で永久停止する**:
  `SplashFragment` は自前でタイマーを開始せず、`MainActivity` が `v1/settings` 応答後に EventBus へ投げる
  `CheckUpdateEvent(true)`（初回）または `PassUpdateEvent(true)`（2 回目以降、`MealAppFragment` の初回
  チュートリアルも購読）を受けて初めて `processUI()`（トークン更新→ホーム/ログイン遷移）をスケジュールする。
- **ロックアウトの実体**: `MainActivity.observeViewModel$lambda$4` が `isForceUpdate()==true` かつ
  `toVersionApp(androidVersion) > toVersionApp("1.5.6")` のとき、`AlertUtils.showAlert`（`isCancelable=false`）
  を出して `CheckUpdateEvent` を投げずに `return` する。唯一のボタンを押すと `openAppOnPlayStore` が
  Play ストアを開いて `MainActivity.finish()` するため、再署名版では更新も設定変更もできず詰む。
- **方針**: `observeViewModel$lambda$*` のバージョン比較 `if-le` 直後で `PatchForceUpdate.shouldSkip` を呼び、
  ON 時はそのまま公式の通常通過ラベル（`CheckUpdateEvent` / `PassUpdateEvent` 投稿パス）へジャンプさせる。

## 起動画面の固定待機（v1.5.6・issue #47）
- `SplashFragment` の `@Subscribe onPassCheckUpdateEvent` / `onPassUpdateEvent` がそれぞれ
  `handler.postDelayed(runnable, 1000L)`（`const-wide/16 vX, 0x3e8`）で `processUI()` を予約する。
  つまり起動時間は「`v1/settings` の応答待ち」＋「固定 1 秒」＋「（ログイン済みなら）`refreshToken` 応答待ち」。
- 固定 1 秒には機能上の意味がない（アニメーション等の完了待ちではない）。遅延値だけ 0 にすれば、
  `onStop` の `removeCallbacks(runnable)` や `PassUpdateEvent` での再予約はそのまま動く。
- 実測（2026-11-30, OPPO CPH2797, Wi-Fi, ログイン済みコールドスタート各 10 回）:
  プロセス起動 → ホームのタブ構築（`PatchSettingsEntry.installNav` ログ）まで、
  パッチ無し **約 1.44 秒**（1422–1520ms）→ 本パッチ ON **約 0.42 秒**（411–509ms）。
  内訳（通信時間を一時ログで計測）: `GET v1/settings` 約 200ms（`v1.6/users/dormitory-settings` と並行）、
  その応答直後に `GET v1/users/refresh-token` 開始・約 100ms。待機 0 では両者の間はほぼ 0ms。
- 同じ端末での動作確認: 通知タップ相当の起動（`am start` に通知と同じ extra）でも待ち 0ms で進み、
  公式の `checkPushMessage` どおりに振り分けられる（`type=4` → 食事予約タブ、`type=1`（2〜5 以外）→ メッセージタブ）。
  `dormitory_code` を付けた本物のメッセージ通知そのものでは試していない。設定を OFF にすると約 1.45 秒（パッチ無しと同じ）に戻る。
- よって settings と refreshToken を並列化しても縮むのは最大で refreshToken 分の約 100ms。
  強制更新判定より先に遷移しうること・トークンのローテーション（`token_used`）と競合することに見合わないため見送り。

## 実地知見（Xiaomi POCO F7 Pro / HyperOS）
- **apktool 全体リビルドは不可**: `resources.arsc` / `AndroidManifest` を再エンコードした base は `INSTALL_FAILED_USER_RESTRICTED: Invalid apk` で弾かれた。無改変で再署名しただけのセットは入るため、原因は再署名でも端末ポリシーでもなく apktool のリソース再構築と判明。→ `classes4.dex` のみ差し替える方式（[patch_apk.py](../scripts/patch_apk.py)）で解決。
- **日本語**: 文言は base になく `config.ja` スプリット側にある。base の既定は英語。
- **密度**: POCO F7 Pro は `xxxhdpi`。base に複数密度のフォールバックがあるため致命的ではないが、端末から pull するのが最も正確。
- **インストール**: `adb install-multiple --no-incremental -r <全apk>` で成功。SAI は `.apks` 拡張子を弾くため、使うなら個別 apk。Shizuku 対応インストーラでも可。
- **配布形式を単一 `.apk` に変更**: Obtainium が `.apks` を拾わないため、Release 添付物は APKEditor で
  全スプリットをマージした単一 `.apk` にした（[build.py](../scripts/build.py)）。
  - 追記: 現在の Obtainium（main ブランチのソース）は `.apks` もインストール対象にする。
    公式ミラーを拾わせないため、添付名は `.apks.zip` にしている。
