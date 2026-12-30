# domico-patch

**Domico**（共立メンテナンス 寮生向けアプリ, `jp.co.kyoritsu.domico`）の UX を改善するパッチ。

起動して自動ログインするたびに画面下部へ約2秒表示される「ログインしました」通知トーストが、
その間ほかの操作を遮断する問題を解消する。

## 何をするか
複数のパッチを `classes4.dex` のみ差し替えで適用する。各パッチはアプリ内設定画面から個別に ON/OFF でき、既定は有効（裏機能の「時間外チェックイン」、ダークモード、「Domico Menu からチェックイン画面を開く」などは既定オフ）。

### 1. ログイントースト クリックスルー
通知バーの実体は `AlertUtils#displayToastContract` が出す **下部 `android.app.Dialog`**。
Dialog ウィンドウは既定でタッチモーダルのため表示中は画面全体のタッチを奪う。
そこでウィンドウへ `FLAG_NOT_FOCUSABLE | FLAG_NOT_TOUCHABLE` を付与し、
**通知は残したままクリックスルー化**する（下の UI をそのまま操作できる）。

### 2. ロード表示クリックスルー（選択的）
画面遷移・取得（GET）ロード中の中央スピナー（`FrameLayoutLoading` の全画面スクリム）を
クリックスルー化し操作可能にする。一方、送信系（POST/PUT/DELETE）の通信中だけは
`PatchTrafficInterceptor` が検知して入力を一時遮断し、二重送信を防ぐ。

### 3. テレメトリ送信停止 + Ad-ID 遮断
`MyApplication.onCreate` で Firebase Analytics / Crashlytics / Performance の収集を停止し、
広告同意（AD_STORAGE / AD_USER_DATA / AD_PERSONALIZATION）を DENIED にする。
FCM（プッシュ通知）と RemoteConfig は維持。動作の軽量化にも寄与。

### 4. アプリ内パッチ設定画面
メニュー画面の「パッチ設定」行、またはバージョン表示の長押しで開く。
カテゴリごとのカードに並んだスイッチと選択行で、各パッチを個別に切り替える。最下部にパッチ版と GitHub へのリンク。
配色はテーマカラーとダークモードに追従する。
新規 Activity/リソースは使わずプログラム生成 `Dialog` で実現（設定は `domico_patch` SharedPreferences）。

### 5. 時間外チェックイン（裏機能・既定オフ）
公式は受付時間外（`MenuForDayDTO.isCheckInTime()==false`）になるとホームの「チェックイン」ボタンを
グレーアウト＋無効化する。本パッチは ON のとき、未チェックインの時間外ボタンをグレー見た目のまま
**押下可能**にし、タップ時にアプリ純正の確認ダイアログ（予約食事名＝和食/洋食/夕食を明記）を表示。
OK で公式の `CheckInDialog` を開く（和食/洋食の正しい表示と実チェックインは公式ロジックを再利用）。
送信は公式と同一の `POST v1/reservations/checkin`（`reservation_id` のみ）で、独自通信は行わない。
**裏機能のため既定オフ**。サーバーが時間窓を強制していれば時間外要求は弾かれる（詳細は patch-notes）。

### 6. ダークモード（既定オフ）
設定画面で「オフ / 端末設定に従う / 常にダーク」から選ぶ。公式はライトテーマ固定でリソースも変えられないため、
Android 10+ の **Force Dark**（OS の自動ダーク）を各ウィンドウへ実行時に掛ける。再起動なしで即時反映。
隠し API を使うため LSPosed の HiddenApiBypass（Apache-2.0）を同梱。
お知らせ詳細などの WebView にも「WebView のダークモード」（既定オン、ダークモード有効時）で CSS 注入によるダーク配色を適用できる（画像・動画・SVG 等は反転しない）。

### 7. 強制アップデート スキップ
再署名版は公式と署名が異なるため Google Play から直接更新できない。公式サーバー（`GET v1/settings`）が
強制アップデートを有効化するとキャンセル不可ダイアログから Play ストアへ飛ばされ操作不能になるため、
既定 ON でダイアログを自動スキップし、通常どおり起動・画面遷移させる。新バージョン要求を検知したときは
1回の起動につき初回1回だけ控えめな Toast で知らせ、パッチ設定画面にも検知バージョンを表示する。

### 8. テーマカラーの自由選択（カスタムピッカー / HEX 指定）
公式の 4 色プリセットに限らず、2D カラーパレット・色相バー・HEX コード入力で**任意のテーマカラー**を設定できる。
パッチ設定画面の「テーマカラー」行と公式メニューの「カラー変更」ダイアログ（5つ目のカスタム枠）の両方が連動し、
選択した色からボタン文字のコントラスト色（濃紺/白）・画面全体の極薄パステル背景・チャット吹き出し色・パッチ設定ヘッダー色を自動算出して再起動なしで即時反映する。

### 9. 起動時間の短縮
公式の起動画面（`SplashFragment`）は更新確認（`GET v1/settings`）の応答後、さらに固定 1 秒待ってからホーム／ログイン画面へ進む。
既定 ON でこの 1 秒を 0 にし、起動を速くする。遷移の仕組み自体は公式のままなので、通知タップからの起動（通知の種類に応じた画面への振り分け）やログイン判定は従来どおり動き、待ちが 1 秒短くなるだけ。
通信待ち（更新確認・トークン更新）そのものは短縮されない。

### 10. Domico Menu からチェックイン画面・各タブを開く（既定オフ）
Domico Menu などの他のアプリから、公式のチェックイン画面・完了画面・下部各タブを直接開けるようにする。`MainActivity` を
extra `domico_patch_open` 付きで起動すると、ホームが今日の献立を取り直した後（またはタブ指定時は即座に）画面を開く。
使うにはパッチ設定の「Domico Menu からチェックイン画面を開く」をオンにする（オフの間は外部要求を無視し、通常どおり起動する。§17 のアプリアイコン長押しショートカットは独自トークンで認可するため独立して動作）。

| 値 | 動作 |
| --- | --- |
| `checkin_completed` | 予約あり・チェックイン済みなら完了画面、それ以外はトースト |
| `checkin` | 予約なしはトースト。済みは完了画面。未チェックインは時間内ならチェックイン画面、時間外は「時間外チェックイン」（§5）がオンならホームのボタンと同じ流れ、オフならトースト |
| `home` / `meal` / `message` / `overnight` / `menu` | 対応する下部タブ（ホーム / 食事予約 / メッセージ / 外泊届 / メニュー）を直接開く |

チェックインの送信には、開いた画面でのユーザー操作が必要（Intent だけでは送らない）。ただし時間外チェックインの
自動送信がオンのときは、確認ダイアログの OK で開始時刻の自動送信が予約される（ホームのボタンと同じ）。

```powershell
adb shell am start -n jp.co.kyoritsu.domico/vn.com.bravesoft.androidapp.MainActivity -f 0x10008000 --es domico_patch_open checkin_completed
```

```powershell
adb shell am start -n jp.co.kyoritsu.domico/vn.com.bravesoft.androidapp.MainActivity -f 0x10008000 --es domico_patch_open checkin
```

### 11. WebView の戻る操作
アプリ内ブラウザ（`WebViewFragment`）やお知らせ詳細の HTML 表示（`NoticeDetailFragment`）でページ内遷移をしたあと、
端末の戻る操作または画面左上の「←」ボタンで前のページへ戻れるようにする（既定 ON）。
最前面の可視 Fragment 内の WebView のみを対象とし、背後に隠れた画面への誤作動を防ぐ。
自動リダイレクトで同じ URL に押し戻されるページでは、1.5 秒以内にもう一度戻る操作をすると画面を閉じられる。

### 12. タブ切替時の更新確認間引き
公式は下部タブを切り替えるたびに `GET v1/settings` を送信する。
既定 ON で、アプリ復帰・起動時の確認（`onResume`）は維持しつつ、タブ切替による確認だけを 15 分間隔に間引き無駄な通信を減らす。

### 13. 画面操作の待機時間短縮
外泊届一覧の下端スクロール読み込み（公式 1,000ms → 50ms）と食事画面の日付スワイプ後のカレンダー同期（公式 600ms → 100ms）に入る固定待機を短縮する（既定 ON）。

### 14. お知らせ本文の選択コピー・リンク化
お知らせ詳細（通常テキスト表示）の日付・見出し・本文を選択してコピーできるようにする（既定 ON）。
既存の URL リンクを維持したままメールアドレス・電話番号もタップ可能にし、ツールバー右上に「コピー」ボタン（見出し＋本文の一括コピー）を追加する。

### 15. PDF の共有・外部アプリで開く・ダウンロード保存
お知らせ PDF（`PDFViewFragment`）および緊急 PDF（`EmergencyPDFFragment`）のツールバー右上に「共有」ボタンを追加する（既定 ON）。
タップすると「外部アプリで開く」「他のアプリへ共有」「ダウンロードに保存」から操作できる。

### 16. 起動時のタブ選択
アプリ起動時に最初に開く下部タブを「ホーム / 食事予約 / メッセージ / 外泊届 / メニュー」から選択できる（既定: ホーム）。
プッシュ通知タップやショートカット・Intent からの起動時は、指定された遷移先を優先する。

### 17. アプリアイコン長押しショートカット（Android 7.1+）
ホーム画面でアプリアイコンを長押しすると、「チェックイン」「食事予約」「メッセージ」「外泊届」へ直接ジャンプできる動的ショートカットを表示する（既定 ON）。

### 18. メッセージ下書きの自動保存
メッセージ入力欄の書きかけ文章をアカウントごとに端末内へ自動保存し、タブ切替やアプリ再起動後に復元する（既定 ON、送信完了時に自動削除）。

### 19. メッセージ自動更新の間隔調整
メッセージ画面を開いている間の自動更新間隔（公式 3 分）を「標準（3分）/ 60秒 / 30秒 / 15秒」から選択できる（既定: 標準 3 分）。

### 20. 食堂混雑度の表示改善・詳細ダイアログ・手動/自動更新
ホーム画面の混雑度バッジを「ラベル + XX%」の 5 段階カラー表示へ拡張し、カード右端の更新ボタン（`↻`）から 5 秒クールダウン付きで手動更新できるようにする（既定 ON）。
カードをタップすると、食事枠・受付状態・最終更新時刻・直近の推移（最大 5 件）を確認できる詳細ダイアログが開く。
設定から「オフ / 60秒 / 30秒」で自動更新を有効化でき（既定オフ、最小 30 秒）、ホーム画面表示中かつチェックイン受付時間内のみ動作する（通信エラー時は最大 5 分まで指数バックオフ）。

詳細:
- 調査メモ: [docs/findings.md](docs/findings.md)
- 差分メモ: [docs/patch-notes.md](docs/patch-notes.md)
- ビルド/署名/インストール: [docs/install.md](docs/install.md)
- CI セットアップ(apkeep + Secrets): [docs/ci-setup.md](docs/ci-setup.md)
- Dev プレリリース手順: [docs/dev-prerelease.md](docs/dev-prerelease.md)
- パッチバージョン仕様: [docs/patch-versioning.md](docs/patch-versioning.md)

## パッチ方式の要点
- パッチ本体は **Java で書かれた独立モジュール**（`module/src`）で、`classes5.dex` として
  APK に**追加**される。公式 dex 側に入るのはパッチを呼ぶだけの短い trampoline のみ。
- 公式側の変更は **`classes4.dex` の差し替えだけ**（resources/manifest は公式とバイト一致）。
  apktool 全体リビルドは Xiaomi/HyperOS 等が `INSTALL_FAILED_USER_RESTRICTED` で弾くため不使用。
- 日本語は `config.ja` **スプリット**または**apkeep**による取得が必要（base には無し）。ローカルは端末 pull、CI は apkeepでGoogle Play(ja) から取得。

## 構成
```
module/
  src/              # パッチ本体（Java）。javac→d8 で独立した classes5.dex になる
  stubs/            # コンパイル専用スタブ（dex には入らない／実行時は公式クラスを解決）
  libs/             # 同梱ライブラリ jar（パッチ dex に一緒に入る。例: HiddenApiBypass）
scripts/
  build_module.py   # module/ を単一 dex にビルド（版文字列も埋め込む）
  patch_smali.py    # 全パッチの smali 適用（冪等・アンカー基準・版ズレで失敗）
  patch_assets/     # 未移行の patch/*.smali（順次 module/src へ移行中）
  patch_apk.py      # classes4.dex を差し替え＋パッチ dex を追加（リソース据置）
  build.py          # 入力(xapk/フォルダ)→dexパッチ→zipalign→全split署名→個別apk出力
  rename_package.py # デバッグ用: manifest の文字列プールだけ書き換えてパッケージ名を変更
  pull-splits.{ps1,sh}   # 端末の公式版から全スプリット(config.ja含む)を吸い出す
  setup-signing.{ps1,sh} # 署名鍵作成 + GitHub Secrets 登録（ワンショット）
  gen-keystore.{sh,ps1}  # 署名鍵生成のみ
.github/workflows/
  patch.yml          # 公式更新検知→Google Play(ja)取得→dexパッチ→再署名→Release v{公式版}-{N}(.apk添付)
  release.yml        # main push 時にパッチ版確定→CHANGELOG→patch-v* タグ→Release v{公式版}-{N}(.apk添付)
  dev-prerelease.yml # 手動実行・プレリリース作成（dev テスト用）
  test.yml           # dev/main 向け PR と push で scripts/test_*.py（単体テスト）を実行
docs/               # 調査/差分/手順
```

## クイックスタート（ローカル・日本語入り）
```powershell
# 署名鍵+Secrets 用意（初回）
powershell -ExecutionPolicy Bypass -File scripts/setup-signing.ps1
# 端末の公式版から全スプリット(config.ja含む)を取得
powershell -ExecutionPolicy Bypass -File scripts/pull-splits.ps1
# dex差し替えパッチ＋再署名
python scripts/build.py --input work/device_splits --keystore work/domico.keystore --ks-pass <pass> --alias domico
# 出力: work/out/domico-patch.apk → adb install -r work\out\domico-patch.apk
```

**デバッグ版（別パッケージ）**: `--package jp.co.kyoritsu.domico.debug` を付けると、パッケージ名・provider authority・独自 permission を差し替え、アプリ名を「Domico (debug)」にした別アプリとしてビルドする。公式版・通常パッチ版と並べて入れられるため、署名鍵も Android のデバッグ鍵で足りる。
```powershell
python scripts/build.py --input work/device_splits --out work/out-debugpkg --app-version 1.5.6 --channel dev --package jp.co.kyoritsu.domico.debug --keystore "$env:USERPROFILE\.android\debug.keystore" --ks-pass android --alias androiddebugkey
```
- 別パッケージ扱いのため、ログイン状態・端末内設定は通常版と共有されない（初回ログインが必要）。
- Firebase(FCM) はパッケージ名に紐づくため、デバッグ版ではプッシュ通知が届かないことがある。
詳細は [docs/install.md](docs/install.md)。

## 注意
- 再署名版は公式と署名が異なるため、初回は公式版のアンインストールが必要（データはサーバ側）。
- Play 自動更新の対象外。更新は GitHub Release から取得（[Obtainium](docs/install.md#obtainium-で更新を追う) で自動検知できる）。
- 私的・学習目的の UX 改善パッチ。サーバ通信・本来機能は変更なし。ミラー取得は配布元 ToS 上グレーで自己責任。
