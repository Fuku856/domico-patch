#!/usr/bin/env python3
"""
Domico 非公式パッチ群の smali 適用スクリプト。

適用する内容:
  1. 未移行の共通基盤クラス(scripts/patch_assets 配下の patch/*.smali)を
     classes4 へ配置。Java へ移行済みのクラスは module/src 側にあり、
     build_module.py が別 dex にまとめるのでここには現れない。
  2. ログイントースト クリックスルー(AlertUtils): 通知ダイアログを
     PatchPrefs.toastEnabled のときだけクリックスルー化(既存パッチをフラグ化)。
  3. テレメトリ停止 + Activity トラッカ + prefs ロード(MyApplication.onCreate)。
  4. ロード表示クリックスルー(FrameLayoutLoading): initView 内の全 setClickable
     (外枠 + 内側スクリム)を PatchPrefs.loadingEnabled に応じて切替。
  5. 送信系の選択的遮断(AppModule.provideRetrofit): 送信(mutation)通信中だけ
     入力を遮断する PatchTrafficInterceptor を OkHttp クライアントへ追加。
     遮断対象は HTTP メソッドではなく URL パス(安定セグメントの部分一致)で
     判定する。取得/検証系の POST(*/check-*, */validate, menus/* 等)は通す。
  6. 設定画面導線(MenuFragment.init): メニューリストに「パッチ設定」行を追加
     (タップで設定ダイアログ)。
  7. 下部ナビ長押し導線(MainTabHostFragment.init): 「メニュー」タブ長押しで
     設定ダイアログを開く(PatchSettingsEntry.installNav)。
  8. 時間外チェックイン(HomeFragment.showUICheckIn): 時間外のボタンを
     PatchCheckIn.enableOutOfTime で押下可能にし、タップ時に confirmOutOfTime で
     確認ダイアログを出す(既定オフ)。
  9. 時間外チェックインの応答差し替え(AppModule.provideRetrofit): OkHttp クライアントへ
     PatchCheckInBypass のインターセプタを追加する。時間外チェックインが ON のとき、
     サーバーが E1015 で拒否した送信を端末側で成功応答に差し替えて表示する
     (サーバーにチェックインは記録されない)。
  10. 開始時間での自動チェックイン(HomeFragment): 時間外チェックインの子機能(既定オフ)。
  11. Push ペイロード保存(MyFirebaseMessagingService.onMessageReceived):
     PatchPushDump.dump を差し込む(push_debug_log が true のときだけ記録)。
  12. 強制アップデート スキップ(MainActivity.observeViewModel の ForceUpdateDTO 観測ラムダ)。
  13. テーマカラーの自由選択(ThemeUtils): テーマ色の取得を PatchThemeColor 経由にし、
     カスタム色に対応させる。
  14. 同上(ChangeColorDialog): カスタム色の枠を追加し、選択をフックする。
  15. 同上(NoticeFragment): タブ色を PatchThemeColor.applyNoticeTabs で合わせる。
  16. 起動時間の短縮(SplashFragment): 更新確認後の handler.postDelayed(runnable, 1000L)
     の遅延値を PatchSplash.delay で差し替え、PatchPrefs.splashNoWait のとき 0 にする。
  17. チェックイン画面を直接開く(MainActivity.onNewIntent / HomeFragment の
     献立応答の観測ラムダ): PatchOpenCheckin を呼び、Intent の extra で要求されて
     いるとき、サーバー応答に応じて公式の完了画面を開くか、ホームの
     checkInAction (反射で呼ぶので、存在をここで確かめる) を呼ぶ。
  18. WebView ダークモード(NoticeDetailFragment.displayWebViewContent /
     WebViewFragment.setupWebView): setWebViewClient 直前で
     PatchWebViewDark.wrap を呼び、CSS + 計算スタイル JS 注入でダーク化する。
  19. WebView 戻る操作(MainActivity$setUpBackPress$1.handleOnBackPressed):
     deniedBackPress 判定直後に PatchWebViewBack.handleBack を挿入する。
  20. タブ切替時の更新確認間引き(MainActivity の ForceUpdateDTO 観測メソッド / onForceUpdateEvent):
     通過確定パス 2 箇所で時刻記録し、onForceUpdateEvent を 15 分間引く。
  21. 画面操作の固定待機短縮(OvernightReportFragment / MealAppFragment):
     Handler.postDelayed の遅延値を PatchDelay で短縮する。
  22. お知らせ本文の選択コピー・リンク化(NoticeDetailFragment.displayContentNormal):
     setAutoLinkOnClickListener 直後で PatchNoticeText.enhance を呼ぶ。
  23. PDF 共有・外部アプリで開く・保存(PDFViewFragment$init$2 / EmergencyPDFFragment):
     読み込み完了後に PatchPdfShare.install を呼ぶ。
  24. 既定の起動タブ・Intent タブ指定(MainTabHostFragment.init):
     mSelectedTab 読み出し直前で PatchStartTab.apply を呼ぶ。
  25. メッセージ下書き自動保存・ポーリング間隔調整(MessageDetailFragment):
     initViews 内の addTextChangedListener 直後で PatchMessageUx.installDraft を呼び、
     fetchDataMessage の postDelayed 遅延値を PatchMessageUx.pollDelayMs で調整する。
  26. 食堂混雑度の表示改善・詳細表示・手動/自動更新(HomeFragment / HomeModelView$getDensityReservation$1):
     setupHomeData / displayDensity / onStart / onStop / onDestroyView と onFailure に
     PatchDensity フックを注入する。

番号は本ファイル内の節番号("# ---- patch N")で、README / docs/patch-notes.md の
見出し番号とは独立している(各文書は機能の並びで番号を振る)。

設計方針(公式更新で再適用しやすくする):
  - 行番号ではなく「クラス + メソッド + 命令パターン」をアンカーにする。
  - 冪等: 既にマーカーがあるパッチはスキップ。
  - アンカーが見つからなければ非0で終了し、CI で版変更を検知できるようにする。

使い方:
  python scripts/patch_smali.py [--check] <decoded_base_dir>
    例) python scripts/patch_smali.py work/base
"""

import argparse
import os
import re
import shutil
import sys

# Windows コンソール(cp932)でも安全に出力できるよう UTF-8 に固定
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSET_DIR = os.path.join(ROOT, "scripts", "patch_assets")
PATCH_PKG = "Lvn/com/bravesoft/androidapp/patch/"

# 各クラスの相対 smali パス(smali*/ 配下)
REL_ALERTUTILS = os.path.join("vn", "com", "bravesoft", "androidapp", "utils", "AlertUtils.smali")
REL_MYAPP = os.path.join("vn", "com", "bravesoft", "androidapp", "MyApplication.smali")
REL_LOADING = os.path.join("vn", "com", "bravesoft", "androidapp", "views", "FrameLayoutLoading.smali")
REL_APPMODULE = os.path.join("vn", "com", "bravesoft", "androidapp", "di", "AppModule.smali")
REL_MENU = os.path.join("vn", "com", "bravesoft", "androidapp", "ui", "MenuFragment.smali")
REL_TABHOST = os.path.join("vn", "com", "bravesoft", "androidapp", "ui", "MainTabHostFragment.smali")
REL_HOME = os.path.join("vn", "com", "bravesoft", "androidapp", "ui", "HomeFragment.smali")
REL_FCM = os.path.join("vn", "com", "bravesoft", "androidapp", "service", "MyFirebaseMessagingService.smali")
REL_MAINACTIVITY = os.path.join("vn", "com", "bravesoft", "androidapp", "MainActivity.smali")
REL_THEMEUTILS = os.path.join("vn", "com", "bravesoft", "androidapp", "utils", "ThemeUtils.smali")
REL_CHANGECOLORDIALOG = os.path.join("vn", "com", "bravesoft", "androidapp", "ui", "ChangeColorDialog.smali")
REL_NOTICE = os.path.join("vn", "com", "bravesoft", "androidapp", "ui", "NoticeFragment.smali")
REL_SPLASH = os.path.join("vn", "com", "bravesoft", "androidapp", "ui", "SplashFragment.smali")
REL_NOTICE_DETAIL = os.path.join("vn", "com", "bravesoft", "androidapp", "ui", "NoticeDetailFragment.smali")
REL_WEBVIEW_FRAG = os.path.join("vn", "com", "bravesoft", "androidapp", "ui", "WebViewFragment.smali")
REL_BACKPRESS = os.path.join("vn", "com", "bravesoft", "androidapp", "MainActivity$setUpBackPress$1.smali")
REL_OVERNIGHT_SCROLL = os.path.join(
    "vn", "com", "bravesoft", "androidapp", "ui", "OvernightReportFragment$iniRecyclerView$1$2.smali"
)
REL_MEAL_PAGE = os.path.join(
    "vn", "com", "bravesoft", "androidapp", "ui", "MealAppFragment$callBackPageChange$1.smali"
)
REL_PDF_DOWNLOAD = os.path.join(
    "vn", "com", "bravesoft", "androidapp", "ui", "PDFViewFragment$init$2.smali"
)
REL_EMERGENCY_PDF = os.path.join(
    "vn", "com", "bravesoft", "androidapp", "ui", "EmergencyPDFFragment.smali"
)
REL_MESSAGE_DETAIL = os.path.join(
    "vn", "com", "bravesoft", "androidapp", "ui", "MessageDetailFragment.smali"
)
REL_DENSITY_CONSUMER = os.path.join(
    "vn", "com", "bravesoft", "androidapp", "modelview", "HomeModelView$getDensityReservation$1.smali"
)

# マーカー(冪等判定)
M_TOAST = "# domico-patch: gated login-toast click-through"
M_INIT = "# domico-patch: init privacy/loading patches"
M_LOADING = "# domico-patch: gated loading-overlay click-through"
M_INTERCEPTOR = "# domico-patch: register mutating-request input guard"
M_MENU = "# domico-patch: settings entry (menu row)"
M_NAV = "# domico-patch: settings entry (bottom-nav menu long-press)"
M_CHECKIN_ENABLE = "# domico-patch: allow out-of-time check-in (gated)"
M_CHECKIN_CONFIRM = "# domico-patch: out-of-time check-in confirm gate"
M_CHECKIN_BYPASS = "# domico-patch: E1015 bypass interceptor"
M_AUTOCHECKIN_FIRE = "# domico-patch: auto check-in fire on showUICheckIn"
M_PUSHLOG = "# domico-patch: dump push payload to on-device file (gated)"
M_FORCEUPDATE = "# domico-patch: skip force-update dialog (gated)"
M_THEMEUTILS = "# domico-patch: custom theme color"
M_CHANGEDIALOG = "# domico-patch: custom color swatch & hook in ChangeColorDialog"
M_THEMENOTICE = "# domico-patch: custom theme color on notice tabs"
M_SPLASH = "# domico-patch: splash fixed-wait skip (gated)"
M_OPENCHECKIN_INTENT = "# domico-patch: open check-in screen (new intent)"
M_OPENCHECKIN_MENU = "# domico-patch: open check-in screen (menu response)"
M_WEBVIEW_DARK = "# domico-patch: webview-dark-client"
M_WEBVIEW_BACK = "# domico-patch: webview-back"
M_FORCEUPDATE_MARK = "# domico-patch: mark force-update checked on pass"
M_FORCEUPDATE_THROTTLE = "# domico-patch: throttle tab force-update event (gated)"
M_DELAY_OVERNIGHT = "# domico-patch: shorten overnight infinite-scroll delay (gated)"
M_DELAY_MEAL = "# domico-patch: shorten meal page-change delay (gated)"
M_NOTICE_TEXT = "# domico-patch: notice text select/copy & linkify (gated)"
M_PDF_SHARE_NOTICE = "# domico-patch: pdf share toolbar button (notice PDF, gated)"
M_PDF_SHARE_EMERGENCY = "# domico-patch: pdf share toolbar button (emergency PDF, gated)"
M_PDF_SHARE_EMERGENCY_CACHED = "# domico-patch: pdf share toolbar button (emergency PDF cached, gated)"
M_START_TAB = "# domico-patch: apply default start tab or shortcut tab"
M_MESSAGE_DRAFT = "# domico-patch: message draft auto-save (gated)"
M_MESSAGE_POLL = "# domico-patch: message polling interval (gated)"
M_DENSITY_HOME = "# domico-patch: dining density ux (home)"
M_DENSITY_FAILURE = "# domico-patch: dining density ux (failure)"


def log(m):
    print(f"[patch_smali] {m}", flush=True)


# ---- smali helper utilities ------------------------------------------------

def find_smali_dir(base_dir, rel_path):
    """smali, smali_classes2.. を横断して rel_path を含む smali ルートを返す。"""
    for entry in sorted(os.listdir(base_dir)):
        if entry == "smali" or entry.startswith("smali_classes"):
            cand = os.path.join(base_dir, entry, rel_path)
            if os.path.isfile(cand):
                return os.path.join(base_dir, entry), cand
    return None, None


def read_lines(path):
    with open(path, "r", encoding="utf-8") as f:
        return f.readlines()


def write_lines(path, lines):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.writelines(lines)


def smali_string(s):
    """文字列を smali の文字列リテラル(両端の " 含む)に安全に変換する。

    バックスラッシュ・二重引用符・制御文字をエスケープし、想定外の値
    (versionName 等に特殊文字が混入)でも壊れた .field 行を生まないようにする。
    """
    out = (
        s.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\n", "\\n")
        .replace("\r", "\\r")
        .replace("\t", "\\t")
    )
    return f'"{out}"'


def method_bounds(lines, sig_prefix):
    start = None
    for i, ln in enumerate(lines):
        if ln.startswith(sig_prefix):
            start = i
            break
    if start is None:
        return None, None
    for j in range(start + 1, len(lines)):
        if lines[j].startswith(".end method"):
            return start, j
    return start, None


# ---- patch 1: assets -------------------------------------------------------

def patch_assets(base_dir, check_only):
    if not os.path.isdir(ASSET_DIR):
        return False, False, f"asset dir missing: {ASSET_DIR}"
    # AlertUtils と同じ dex シャードにヘルパーを配置する。
    # AlertUtils が別シャードへ移動しても ART はクロス dex 参照を解決できるが、
    # 予期せぬシャードへの配置はログで可視化する。
    smali_root, _ = find_smali_dir(base_dir, REL_ALERTUTILS)
    if not smali_root:
        return False, False, "classes4 smali root (AlertUtils) not found for asset placement"
    shard_name = os.path.basename(smali_root)
    if shard_name not in ("smali", "smali_classes4"):
        log(f"WARNING: placing patch assets into {shard_name} (expected smali_classes4); AlertUtils may have moved dex shards")
    if check_only:
        n = sum(1 for _r, _d, fs in os.walk(ASSET_DIR) for f in fs if f.endswith(".smali"))
        return True, False, f"would place {n} helper class(es) into {os.path.basename(smali_root)} [dry-run]"

    count = 0
    for r, _d, files in os.walk(ASSET_DIR):
        for f in files:
            if not f.endswith(".smali"):
                continue
            src = os.path.join(r, f)
            rel = os.path.relpath(src, ASSET_DIR)
            dst = os.path.join(smali_root, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copyfile(src, dst)
            count += 1
    return True, True, f"placed {count} helper class(es) into {os.path.basename(smali_root)}"


# ---- patch 2: AlertUtils gated toast --------------------------------------

CLEARFLAGS_RE = re.compile(
    r"^(\s*)invoke-virtual\s*\{(v\d+),\s*(v\d+)\}\,\s*Landroid/view/Window;->clearFlags\(I\)V\s*$"
)


def patch_alertutils(base_dir, check_only):
    _root, path = find_smali_dir(base_dir, REL_ALERTUTILS)
    if not path:
        return False, False, "AlertUtils.smali not found"
    lines = read_lines(path)
    start, end = method_bounds(lines, ".method public final displayToastContract(")
    if start is None or end is None:
        return False, False, "displayToastContract(...) not found"
    seg = lines[start : end + 1]
    if M_TOAST in "".join(seg):
        return True, False, "already patched - skipped"
    anchor = None
    indent = win = scratch = None
    for j, ln in enumerate(seg):
        m = CLEARFLAGS_RE.match(ln)
        if m:
            anchor, indent, win, scratch = j, m.group(1), m.group(2), m.group(3)
            break
    if anchor is None:
        return False, False, "anchor Window->clearFlags(I)V not found in displayToastContract"
    if check_only:
        return True, False, f"would gate toast (window={win}, scratch={scratch}) [dry-run]"
    inj = [
        f"{indent}{M_TOAST}\n",
        f"{indent}sget-boolean {scratch}, Lvn/com/bravesoft/androidapp/patch/PatchPrefs;->toastEnabled:Z\n",
        f"{indent}if-eqz {scratch}, :domico_toast_skip\n",
        f"{indent}const/16 {scratch}, 0x18\n",
        f"{indent}invoke-virtual {{{win}, {scratch}}}, Landroid/view/Window;->addFlags(I)V\n",
        f"{indent}:domico_toast_skip\n",
    ]
    seg[anchor + 1 : anchor + 1] = inj
    lines[start : end + 1] = seg
    write_lines(path, lines)
    return True, True, f"gated toast click-through (window={win}, scratch={scratch})"


# ---- patch 3: MyApplication init ------------------------------------------

SUPER_ONCREATE_RE = re.compile(
    r"^(\s*)invoke-super\s*\{p0\}\,\s*Landroid/app/Application;->onCreate\(\)V\s*$"
)


def patch_myapplication(base_dir, check_only):
    _root, path = find_smali_dir(base_dir, REL_MYAPP)
    if not path:
        return False, False, "MyApplication.smali not found"
    lines = read_lines(path)
    start, end = method_bounds(lines, ".method public onCreate()V")
    if start is None or end is None:
        return False, False, "MyApplication.onCreate() not found"
    seg = lines[start : end + 1]
    if M_INIT in "".join(seg):
        return True, False, "already patched - skipped"
    anchor = indent = None
    for j, ln in enumerate(seg):
        m = SUPER_ONCREATE_RE.match(ln)
        if m:
            anchor, indent = j, m.group(1)
            break
    if anchor is None:
        return False, False, "anchor invoke-super onCreate not found"
    if check_only:
        return True, False, "would inject PatchInit.onAppCreate [dry-run]"
    inj = [
        f"{indent}{M_INIT}\n",
        f"{indent}invoke-static {{p0}}, Lvn/com/bravesoft/androidapp/patch/PatchInit;->onAppCreate(Landroid/app/Application;)V\n",
    ]
    seg[anchor + 1 : anchor + 1] = inj
    lines[start : end + 1] = seg
    write_lines(path, lines)
    return True, True, "injected PatchInit.onAppCreate"


# ---- patch 4: FrameLayoutLoading click-through ----------------------------

# initView 内の setClickable(Z)V を受け側クラスを問わず拾う。
# 外枠 FrameLayoutLoading 自身と内側 scrim(RelativeLayout 等)の両方が対象。
SETCLICKABLE_RE = re.compile(
    r"^(\s*)invoke-virtual\s*\{(v\d+|p\d+),\s*(v\d+)\}\,\s*L[^;]+;->setClickable\(Z\)V\s*$"
)


def patch_frameloading(base_dir, check_only):
    _root, path = find_smali_dir(base_dir, REL_LOADING)
    if not path:
        return False, False, "FrameLayoutLoading.smali not found"
    lines = read_lines(path)
    if M_LOADING in "".join(lines):
        return True, False, "already patched - skipped"
    # 最初に setClickable を含むメソッド(initView)を特定し、その中の
    # 全 setClickable(Z)V を gating する。外枠 FrameLayoutLoading 自身が
    # clickable=true のままだと、内側 scrim だけ通しても親がタッチを総取り
    # するため、両方を loadingEnabled で切り替える必要がある。
    ms = me = None
    i = 0
    while i < len(lines):
        if lines[i].startswith(".method"):
            s, e = i, None
            for j in range(s + 1, len(lines)):
                if lines[j].startswith(".end method"):
                    e = j
                    break
            if e is not None and any(
                SETCLICKABLE_RE.match(lines[k]) for k in range(s, e + 1)
            ):
                ms, me = s, e
                break
            i = (e + 1) if e is not None else (i + 1)
            continue
        i += 1
    if ms is None:
        return False, False, "anchor setClickable(Z)V not found in any method"
    anchors = [k for k in range(ms, me + 1) if SETCLICKABLE_RE.match(lines[k])]
    vals = [SETCLICKABLE_RE.match(lines[k]).group(3) for k in anchors]
    if check_only:
        return True, False, (
            f"would gate {len(anchors)} loading setClickable call(s) "
            f"(values={vals}) [dry-run]"
        )
    # 各呼び出しの直前で、その呼び出しが使う値レジスタを loadingEnabled から
    # 計算し直す(loadingEnabled=true→clickable=false でタッチを通す)。
    # 末尾側から挿入してインデックスを保つ。ラベルは呼び出しごとに一意化。
    for idx in range(len(anchors) - 1, -1, -1):
        k = anchors[idx]
        m = SETCLICKABLE_RE.match(lines[k])
        indent, val = m.group(1), m.group(3)
        # 冪等判定用マーカー M_LOADING は最初の呼び出し(idx==0)に必ず付与する。
        marker = M_LOADING if idx == 0 else f"{M_LOADING} ({idx})"
        inj = [
            f"{indent}{marker}\n",
            f"{indent}sget-boolean {val}, Lvn/com/bravesoft/androidapp/patch/PatchPrefs;->loadingEnabled:Z\n",
            f"{indent}if-nez {val}, :domico_ct_on_{idx}\n",
            f"{indent}const/4 {val}, 0x1\n",
            f"{indent}goto :domico_ct_done_{idx}\n",
            f"{indent}:domico_ct_on_{idx}\n",
            f"{indent}const/4 {val}, 0x0\n",
            f"{indent}:domico_ct_done_{idx}\n",
        ]
        lines[k:k] = inj
    write_lines(path, lines)
    return True, True, (
        f"gated {len(anchors)} loading-overlay setClickable call(s) (values={vals})"
    )


# ---- patch 5: AppModule traffic interceptor -------------------------------

OKHTTP_BUILD_RE = re.compile(
    r"^(\s*)invoke-virtual\s*\{(v\d+|p\d+)\}\,\s*Lokhttp3/OkHttpClient\$Builder;->build\(\)Lokhttp3/OkHttpClient;\s*$"
)


def patch_appmodule(base_dir, check_only):
    _root, path = find_smali_dir(base_dir, REL_APPMODULE)
    if not path:
        return False, False, "AppModule.smali not found"
    lines = read_lines(path)
    start, end = method_bounds(lines, ".method public final provideRetrofit(")
    if start is None or end is None:
        return False, False, "provideRetrofit(...) not found"
    if M_INTERCEPTOR in "".join(lines[start : end + 1]):
        return True, False, "already patched - skipped"
    anchor = indent = builder = None
    for j in range(start, end + 1):
        m = OKHTTP_BUILD_RE.match(lines[j])
        if m:
            anchor, indent, builder = j, m.group(1), m.group(2)
            break
    if anchor is None:
        return False, False, "anchor OkHttpClient$Builder->build() not found in provideRetrofit"
    if check_only:
        return True, False, f"would add traffic interceptor (builder={builder}) [dry-run]"
    # スクラッチ register 不要(静的ヘルパが内部で生成)。builder のみ再利用。
    inj = [
        f"{indent}{M_INTERCEPTOR}\n",
        f"{indent}invoke-static {{{builder}}}, Lvn/com/bravesoft/androidapp/patch/PatchTrafficInterceptor;->add(Lokhttp3/OkHttpClient$Builder;)Lokhttp3/OkHttpClient$Builder;\n",
        f"{indent}move-result-object {builder}\n",
    ]
    lines[anchor:anchor] = inj
    write_lines(path, lines)
    return True, True, f"added mutating-request interceptor (builder={builder})"


# ---- patch 9: AppModule E1015 bypass interceptor --------------------------

# interceptor パッチと同じ OkHttpClient$Builder->build() をアンカーにする。
# M_INTERCEPTOR マーカーへの依存を排除することで、フレッシュな smali
# (パッチ未適用) に対する --check でも FAIL にならない。


def patch_checkin_bypass(base_dir, check_only):
    _root, path = find_smali_dir(base_dir, REL_APPMODULE)
    if not path:
        return False, False, "AppModule.smali not found"
    lines = read_lines(path)
    start, end = method_bounds(lines, ".method public final provideRetrofit(")
    if start is None or end is None:
        return False, False, "provideRetrofit(...) not found"
    if M_CHECKIN_BYPASS in "".join(lines[start : end + 1]):
        return True, False, "already patched - skipped"
    anchor = indent = builder = None
    for j in range(start, end + 1):
        m = OKHTTP_BUILD_RE.match(lines[j])
        if m:
            anchor, indent, builder = j, m.group(1), m.group(2)
            break
    if anchor is None:
        return False, False, "anchor OkHttpClient$Builder->build() not found in provideRetrofit"
    if check_only:
        return True, False, f"would add E1015 bypass interceptor (builder={builder}) [dry-run]"
    inj = [
        f"{indent}{M_CHECKIN_BYPASS}\n",
        f"{indent}invoke-static {{{builder}}}, Lvn/com/bravesoft/androidapp/patch/PatchCheckInBypass;->add(Lokhttp3/OkHttpClient$Builder;)Lokhttp3/OkHttpClient$Builder;\n",
        f"{indent}move-result-object {builder}\n",
    ]
    lines[anchor:anchor] = inj
    write_lines(path, lines)
    return True, True, f"added E1015 bypass interceptor (builder={builder})"


# ---- patch 6: MenuFragment settings entry ---------------------------------

def patch_menufragment(base_dir, check_only):
    _root, path = find_smali_dir(base_dir, REL_MENU)
    if not path:
        return False, False, "MenuFragment.smali not found"
    lines = read_lines(path)
    start, end = method_bounds(lines, ".method protected init(Landroid/view/View;)V")
    if start is None or end is None:
        return False, False, "MenuFragment.init(View) not found"
    if M_MENU in "".join(lines[start : end + 1]):
        return True, False, "already patched - skipped"
    # init 内の最後の return-void を探す
    ret_idx = None
    indent = "    "
    for j in range(end, start, -1):
        m = re.match(r"^(\s*)return-void\s*$", lines[j])
        if m:
            ret_idx, indent = j, m.group(1)
            break
    if ret_idx is None:
        return False, False, "return-void not found in MenuFragment.init"
    if check_only:
        return True, False, "would inject settings entry into MenuFragment.init [dry-run]"
    # v0 が有効なレジスタであることを保証: .locals が 0 なら 1 に引き上げる。
    for j in range(start, end + 1):
        lm = re.match(r"^(\s*)\.locals\s+(\d+)\s*$", lines[j])
        if lm:
            if int(lm.group(2)) < 1:
                lines[j] = f"{lm.group(1)}.locals 1\n"
            break
    inj = [
        f"{indent}{M_MENU}\n",
        f"{indent}iget-object v0, p0, Lvn/com/bravesoft/androidapp/ui/MenuFragment;->binding:Lvn/com/bravesoft/androidapp/databinding/MenuLayoutBinding;\n",
        f"{indent}invoke-static {{v0}}, Lvn/com/bravesoft/androidapp/patch/PatchSettingsEntry;->install(Lvn/com/bravesoft/androidapp/databinding/MenuLayoutBinding;)V\n",
    ]
    lines[ret_idx:ret_idx] = inj
    write_lines(path, lines)
    return True, True, "injected settings entry (menu row)"


# ---- patch 7: MainTabHostFragment bottom-nav long-press -------------------

def patch_maintabhost(base_dir, check_only):
    _root, path = find_smali_dir(base_dir, REL_TABHOST)
    if not path:
        return False, False, "MainTabHostFragment.smali not found"
    lines = read_lines(path)
    start, end = method_bounds(lines, ".method protected init(Landroid/view/View;)V")
    if start is None or end is None:
        return False, False, "MainTabHostFragment.init(View) not found"
    if M_NAV in "".join(lines[start : end + 1]):
        return True, False, "already patched - skipped"
    # init 内の最後の return-void を探す
    ret_idx = None
    indent = "    "
    for j in range(end, start, -1):
        m = re.match(r"^(\s*)return-void\s*$", lines[j])
        if m:
            ret_idx, indent = j, m.group(1)
            break
    if ret_idx is None:
        return False, False, "return-void not found in MainTabHostFragment.init"
    if check_only:
        return True, False, "would wire bottom-nav menu long-press [dry-run]"
    # v0 が有効なレジスタであることを保証: .locals が 0 なら 1 に引き上げる。
    for j in range(start, end + 1):
        lm = re.match(r"^(\s*)\.locals\s+(\d+)\s*$", lines[j])
        if lm:
            if int(lm.group(2)) < 1:
                lines[j] = f"{lm.group(1)}.locals 1\n"
            break
    inj = [
        f"{indent}{M_NAV}\n",
        f"{indent}iget-object v0, p0, Lvn/com/bravesoft/androidapp/ui/MainTabHostFragment;->binding:Lvn/com/bravesoft/androidapp/databinding/MainTabHostLayoutBinding;\n",
        f"{indent}invoke-static {{v0}}, Lvn/com/bravesoft/androidapp/patch/PatchSettingsEntry;->installNav(Lvn/com/bravesoft/androidapp/databinding/MainTabHostLayoutBinding;)V\n",
    ]
    lines[ret_idx:ret_idx] = inj
    write_lines(path, lines)
    return True, True, "wired bottom-nav menu long-press to settings"


# ---- patch 8: HomeFragment out-of-time check-in ---------------------------

# showUICheckIn 内で isCheckInTime() の結果を stateButton へ渡す箇所をアンカーにする。
# isCheckInTime()Z は HomeFragment 内で 1 箇所のみ(チェックインボタンの時間ゲート)。
ISCHECKINTIME_RE = re.compile(r"->isCheckInTime\(\)Z\s*$")
MOVERESULT_BOOL_RE = re.compile(r"^(\s*)move-result\s+(v\d+)\s*$")
STATEBUTTON_RE = re.compile(
    r"^(\s*)invoke-direct\s*\{(p\d+),\s*(v\d+),\s*(v\d+)\}\,\s*"
    r"L[^;]+;->stateButton\(Landroid/view/View;Z\)V\s*$"
)
# apktool は `.locals`、baksmali は `.registers` を出す。実ビルド(patch_apk)は baksmali 経由
# なので両方を受ける。`.registers` は params を含む総数(params は上位レジスタ)。
REGDIRECTIVE_RE = re.compile(r"^(\s*)\.(locals|registers)\s+(\d+)\s*$")
PKG_CHECKIN = "Lvn/com/bravesoft/androidapp/patch/PatchCheckIn;"
DTO_DESC = "Lvn/com/bravesoft/androidapp/model/MenuForDayDTO;"


def patch_homefragment_checkin(base_dir, check_only):
    _root, path = find_smali_dir(base_dir, REL_HOME)
    if not path:
        return False, False, "HomeFragment.smali not found"
    lines = read_lines(path)
    joined = "".join(lines)
    have_enable = M_CHECKIN_ENABLE in joined
    have_confirm = M_CHECKIN_CONFIRM in joined
    if have_enable and have_confirm:
        return True, False, "already patched - skipped"

    msgs = []
    changed = False

    # --- 注入A: グレーアウト時にボタンを再有効化 -----------------------------
    if not have_enable:
        # isCheckInTime() -> move-result <bool> -> stateButton(p0, <view>, <bool>)
        ict_idx = next(
            (i for i, ln in enumerate(lines) if ISCHECKINTIME_RE.search(ln)), None
        )
        if ict_idx is None:
            return False, False, "anchor isCheckInTime()Z not found in HomeFragment"
        bool_reg = bm_idx = None
        for j in range(ict_idx + 1, min(ict_idx + 6, len(lines))):
            m = MOVERESULT_BOOL_RE.match(lines[j])
            if m:
                bm_idx, bool_reg = j, m.group(2)
                break
        if bool_reg is None:
            return False, False, "move-result after isCheckInTime() not found"
        anchor = indent = view_reg = None
        for k in range(bm_idx + 1, min(bm_idx + 20, len(lines))):
            m = STATEBUTTON_RE.match(lines[k])
            if m and m.group(4) == bool_reg:
                anchor, indent, view_reg = k, m.group(1), m.group(3)
                break
        if anchor is None:
            return False, False, "stateButton(isCheckInTime) anchor not found"
        if check_only:
            msgs.append(
                f"would re-enable check-in btn (view={view_reg}, time={bool_reg}) [dry-run]"
            )
        else:
            inj = [
                f"{indent}{M_CHECKIN_ENABLE}\n",
                f"{indent}invoke-static {{{view_reg}, p1, {bool_reg}}}, "
                f"{PKG_CHECKIN}->enableOutOfTime(Landroid/view/View;{DTO_DESC}Z)V\n",
            ]
            lines[anchor + 1 : anchor + 1] = inj
            changed = True
            msgs.append(f"re-enabled check-in btn (view={view_reg}, time={bool_reg})")

    # --- 注入B: checkInAction 冒頭の確認ゲート --------------------------------
    if not have_confirm:
        sig = ".method private final checkInAction(" + DTO_DESC + ")V"
        start, end = method_bounds(lines, sig)
        if start is None or end is None:
            return False, False, "checkInAction(MenuForDayDTO) not found"
        # checkInAction(MenuForDayDTO)V は非 static + 1 引数 = param レジスタ 2 個。
        # スクラッチ v0 を確保するため: .locals は >=1、.registers は >=3 (= 2 params + v0)。
        loc_idx = indent = None
        for j in range(start, end + 1):
            m = REGDIRECTIVE_RE.match(lines[j])
            if m:
                loc_idx, indent = j, m.group(1)
                kind, n = m.group(2), int(m.group(3))
                if kind == "locals" and n < 1:
                    lines[j] = f"{indent}.locals 1\n"
                elif kind == "registers" and n < 3:
                    lines[j] = f"{indent}.registers 3\n"
                break
        if loc_idx is None:
            return False, False, ".locals/.registers not found in checkInAction"
        if check_only:
            msgs.append("would inject confirm gate into checkInAction [dry-run]")
        else:
            inj = [
                f"{indent}{M_CHECKIN_CONFIRM}\n",
                f"{indent}invoke-static {{p0, p1}}, "
                f"{PKG_CHECKIN}->confirmOutOfTime(Landroidx/fragment/app/Fragment;{DTO_DESC})Z\n",
                f"{indent}move-result v0\n",
                f"{indent}if-eqz v0, :domico_checkin_continue\n",
                f"{indent}return-void\n",
                f"{indent}:domico_checkin_continue\n",
            ]
            lines[loc_idx + 1 : loc_idx + 1] = inj
            changed = True
            msgs.append("injected confirm gate into checkInAction")

    if changed:
        write_lines(path, lines)
    return True, changed, "; ".join(msgs) if msgs else "no-op"


# ---- patch 10: HomeFragment auto check-in fire ----------------------------

def patch_homefragment_autocheckin(base_dir, check_only):
    _root, path = find_smali_dir(base_dir, REL_HOME)
    if not path:
        return False, False, "HomeFragment.smali not found"
    lines = read_lines(path)
    if M_AUTOCHECKIN_FIRE in "".join(lines):
        return True, False, "already patched - skipped"

    sig = ".method private final showUICheckIn(" + DTO_DESC + ")V"
    start, end = method_bounds(lines, sig)
    if start is None or end is None:
        return False, False, "showUICheckIn(MenuForDayDTO) not found"

    # 最後の return-void に注入してすべての終了パスをカバーする
    ret_idx = indent = None
    for j in range(end, start, -1):
        m = re.match(r"^(\s*)return-void\s*$", lines[j])
        if m:
            ret_idx, indent = j, m.group(1)
            break
    if ret_idx is None:
        return False, False, "return-void not found in showUICheckIn"

    if check_only:
        return True, False, "would inject checkAndFire into showUICheckIn [dry-run]"

    PKG_AUTO = "Lvn/com/bravesoft/androidapp/patch/PatchAutoCheckin;"
    HOME_DESC = "Lvn/com/bravesoft/androidapp/ui/HomeFragment;"
    inj = [
        f"{indent}{M_AUTOCHECKIN_FIRE}\n",
        f"{indent}invoke-static {{p0, p1}}, {PKG_AUTO}->checkAndFire({HOME_DESC}{DTO_DESC})V\n",
    ]
    lines[ret_idx:ret_idx] = inj
    write_lines(path, lines)
    return True, True, "injected checkAndFire into showUICheckIn"


# ---- patch 11: MyFirebaseMessagingService push payload dump ----------------

# onMessageReceived の invoke-super 直後に PatchPushDump.dump(this, remoteMessage)
# を差し込む。この位置なら p1(RemoteMessage)は未破壊。dump は "push_debug_log"
# プレフが true のときだけ端末内ファイルへ追記する(既定オフ)。
SUPER_ONMSG_RE = re.compile(
    r"^(\s*)invoke-super\s*\{p0,\s*p1\}\,\s*"
    r"Lcom/google/firebase/messaging/FirebaseMessagingService;->"
    r"onMessageReceived\(Lcom/google/firebase/messaging/RemoteMessage;\)V\s*$"
)


def patch_pushlog(base_dir, check_only):
    _root, path = find_smali_dir(base_dir, REL_FCM)
    if not path:
        return False, False, "MyFirebaseMessagingService.smali not found"
    lines = read_lines(path)
    start, end = method_bounds(lines, ".method public onMessageReceived(")
    if start is None or end is None:
        return False, False, "onMessageReceived(RemoteMessage) not found"
    seg = lines[start : end + 1]
    if M_PUSHLOG in "".join(seg):
        return True, False, "already patched - skipped"
    anchor = indent = None
    for j, ln in enumerate(seg):
        m = SUPER_ONMSG_RE.match(ln)
        if m:
            anchor, indent = j, m.group(1)
            break
    if anchor is None:
        return False, False, "anchor invoke-super onMessageReceived not found"
    if check_only:
        return True, False, "would inject PatchPushDump.dump into onMessageReceived [dry-run]"
    inj = [
        f"{indent}{M_PUSHLOG}\n",
        f"{indent}invoke-static {{p0, p1}}, "
        f"Lvn/com/bravesoft/androidapp/patch/PatchPushDump;->"
        f"dump(Landroid/content/Context;Lcom/google/firebase/messaging/RemoteMessage;)V\n",
    ]
    seg[anchor + 1 : anchor + 1] = inj
    lines[start : end + 1] = seg
    write_lines(path, lines)
    return True, True, "injected PatchPushDump.dump into onMessageReceived"


# ---- patch 12: MainActivity force-update dialog skip -----------------------

# MainActivity.observeViewModel 内の onForceUpdateApp 観測ラムダを対象にする。
# ラムダ連番($lambda$4 等)は版更新でずれ得るため、引数シグネチャ
# (MainActivity, ForceUpdateDTO)V かつ本体に ForceUpdateDTO.isForceUpdate() を
# 含む private static final メソッドを走査して一意に特定する。
FORCEUPDATE_METHOD_RE = re.compile(
    r"^\.method\s+private\s+static\s+final\s+\S+\("
    r"Lvn/com/bravesoft/androidapp/MainActivity;"
    r"Lvn/com/bravesoft/androidapp/model/ForceUpdateDTO;\)V\s*$"
)
ISFORCEUPDATE_CALL = (
    "Lvn/com/bravesoft/androidapp/model/ForceUpdateDTO;"
    "->isForceUpdate()Ljava/lang/Boolean;"
)
TOVERSIONAPP_CALL = (
    "Lvn/com/bravesoft/androidapp/ext/StringExtensionKt;"
    "->toVersionApp(Ljava/lang/String;)I"
)
IFLE_RE = re.compile(r"^(\s*)if-le\s+(v\d+),\s*(v\d+),\s*(:\S+)\s*$")
FORCEUPDATE_DTO_DESC = "Lvn/com/bravesoft/androidapp/model/ForceUpdateDTO;"
MOVE_RESULT_RE = re.compile(r"^\s*move-result\s+([vp]\d+)\s*$")
INSN_RE = re.compile(r"^\s*([a-z][a-z0-9/-]*)\s+([vp]\d+)\b")
# 第 1 オペランドが書き込み先にならない命令(これ以外は第 1 オペランドへ書く)。
NON_DEST_OPCODE_PREFIXES = (
    "invoke-", "if-", "iput", "sput", "aput", "return", "throw", "monitor-",
    "goto", "packed-switch", "sparse-switch", "fill-array-data", "filled-new-array",
)


def _move_result_reg(seg, start, end):
    """seg[start+1:end] で最初に現れる `move-result` の戻りレジスタを返す(無ければ None)。"""
    for idx in range(start + 1, end):
        m = MOVE_RESULT_RE.match(seg[idx])
        if m:
            return m.group(1)
    return None


def _first_param_write(seg, regs):
    """seg 内で regs のいずれかへ書き込む最初の命令のレジスタ名を返す(無ければ None)。"""
    for ln in seg:
        m = INSN_RE.match(ln)
        if not m:
            continue
        opcode, reg = m.group(1), m.group(2)
        if reg in regs and not opcode.startswith(NON_DEST_OPCODE_PREFIXES):
            return reg
    return None


def patch_forceupdate(base_dir, check_only):
    _root, path = find_smali_dir(base_dir, REL_MAINACTIVITY)
    if not path:
        return False, False, "MainActivity.smali not found"
    lines = read_lines(path)
    if M_FORCEUPDATE in "".join(lines):
        return True, False, "already patched - skipped"

    candidates = []
    i = 0
    while i < len(lines):
        if FORCEUPDATE_METHOD_RE.match(lines[i]):
            s, e = i, None
            for j in range(s + 1, len(lines)):
                if lines[j].startswith(".end method"):
                    e = j
                    break
            if e is not None and any(ISFORCEUPDATE_CALL in lines[k] for k in range(s, e + 1)):
                candidates.append((s, e))
            i = (e + 1) if e is not None else (i + 1)
            continue
        i += 1

    if len(candidates) != 1:
        return (
            False,
            False,
            f"expected 1 ForceUpdateDTO observer method in MainActivity, found {len(candidates)}",
        )

    ms, me = candidates[0]
    seg = lines[ms : me + 1]
    ifu_idx = next(idx for idx, ln in enumerate(seg) if ISFORCEUPDATE_CALL in ln)
    tv_indices = [idx for idx in range(ifu_idx + 1, len(seg)) if TOVERSIONAPP_CALL in seg[idx]]
    if len(tv_indices) < 2:
        return False, False, "anchor toVersionApp(String)I pair not found in ForceUpdateDTO observer"

    # 比較は「公式要求版 toVersionApp → 自版 toVersionApp → if-le」の並び。
    # 後続の分岐に toVersionApp が増えても誤爆しないよう先頭 2 回だけを使い、
    # if-le のオペランドがその 2 つの戻り値であることまで確かめる。
    tv_remote, tv_self = tv_indices[0], tv_indices[1]
    reg_remote = _move_result_reg(seg, tv_remote, tv_self)
    reg_self = _move_result_reg(seg, tv_self, min(tv_self + 6, len(seg)))
    anchor = indent = reg_ver = reg_cmp = pass_label = None
    for idx in range(tv_self + 1, min(tv_self + 10, len(seg))):
        m = IFLE_RE.match(seg[idx])
        if m:
            anchor, indent, reg_ver, reg_cmp, pass_label = (
                idx, m.group(1), m.group(2), m.group(3), m.group(4)
            )
            break
    if anchor is None:
        return False, False, "anchor if-le after toVersionApp not found in ForceUpdateDTO observer"
    if (reg_ver, reg_cmp) != (reg_remote, reg_self):
        return (
            False,
            False,
            f"if-le operands {reg_ver},{reg_cmp} do not match toVersionApp results "
            f"{reg_remote},{reg_self} in ForceUpdateDTO observer",
        )

    if not any(ln.strip() == pass_label for ln in seg[anchor + 1 :]):
        return False, False, f"target pass label {pass_label} not found in ForceUpdateDTO observer"

    # ゲートには p0 (MainActivity) / p1 (ForceUpdateDTO) をそのまま渡す。R8 が
    # アンカーより前で p0/p1 をスクラッチに再利用していると型不一致で
    # VerifyError になり MainActivity ごと起動不能になるため、確実に FAIL させる。
    clobbered = _first_param_write(seg[1:anchor], ("p0", "p1"))
    if clobbered:
        return (
            False,
            False,
            f"{clobbered} is overwritten before the if-le anchor in ForceUpdateDTO observer",
        )

    if check_only:
        return (
            True,
            False,
            f"would gate force-update dialog (scratch={reg_ver}, pass={pass_label}) [dry-run]",
        )

    inj = [
        f"{indent}{M_FORCEUPDATE}\n",
        # p0/p1 は .locals 数次第で v16 以上になり得る(非 range 形式は v15 まで)。
        # 連番の 2 引数なので /range 形式にして常に組めるようにする。
        f"{indent}invoke-static/range {{p0 .. p1}}, "
        f"Lvn/com/bravesoft/androidapp/patch/PatchForceUpdate;->"
        f"shouldSkip(Landroid/app/Activity;{FORCEUPDATE_DTO_DESC})Z\n",
        f"{indent}move-result {reg_ver}\n",
        f"{indent}if-nez {reg_ver}, {pass_label}\n",
    ]
    seg[anchor + 1 : anchor + 1] = inj
    lines[ms : me + 1] = seg
    write_lines(path, lines)
    return True, True, f"gated force-update dialog (scratch={reg_ver}, pass={pass_label})"


# ---- patch 13: ThemeUtils custom theme color -------------------------------

CHECK_CTX_RE = re.compile(
    r"^(\s*)invoke-static\s*\{p1,\s*(v\d+)\}\,\s*"
    r"Lkotlin/jvm/internal/Intrinsics;->checkNotNullParameter"
    r"\(Ljava/lang/Object;Ljava/lang/String;\)V\s*$"
)
GET_THEMEID_RE = re.compile(
    r"^(\s*)invoke-virtual\s*\{[vp]\d+\}\,\s*"
    r"Lvn/com/bravesoft/androidapp/helper/UserCtrl;->getThemeId\(\)I\s*$"
)
PKG_THEME = "Lvn/com/bravesoft/androidapp/patch/PatchThemeColor;"
CSL_DESC = "Landroid/content/res/ColorStateList;"

# (method_name, return_desc, fallback_if_zero)
THEME_CTX_METHODS = [
    ("getColor", "I", False),
    ("getColorBottomBar", "I", False),
    ("getBackgroundColor", "I", False),
    ("buttonBgColor", CSL_DESC, False),
    ("buttonTextColor", "I", False),
    ("buttonIconColor", "I", False),
    ("buttonCancel", "I", True),
    ("buttonCancelLabelColor", "I", True),
    ("getBgMessageChat", CSL_DESC, False),
    ("getColorMessageChat", "I", False),
]

# (method_name, preview_helper_name)
THEME_PREVIEW_METHODS = [
    ("getBtnBackground", "getPreviewColor"),
    ("buttonTextColorV2", "getPreviewTextColor"),
]

THEME_REMAP_METHODS = [
    "buttonFavoriteBg",
    "getIconEditTemplate",
    "getIconRemoveTemplate",
]


def patch_themeutils(base_dir, check_only):
    _root, path = find_smali_dir(base_dir, REL_THEMEUTILS)
    if not path:
        return False, False, "ThemeUtils.smali not found"
    lines = read_lines(path)
    if M_THEMEUTILS in "".join(lines):
        return True, False, "already patched - skipped"

    hooked = 0

    # 1) 単一 Context 引数メソッドの先頭ガード
    for mname, ret_desc, fallback_zero in THEME_CTX_METHODS:
        sig = f".method public final {mname}(Landroid/content/Context;){ret_desc}"
        start, end = method_bounds(lines, sig)
        if start is None or end is None:
            return False, False, f"ThemeUtils.{mname} not found"
        seg = lines[start : end + 1]
        anchor = indent = scratch = None
        for j, ln in enumerate(seg):
            m = CHECK_CTX_RE.match(ln)
            if m:
                anchor, indent, scratch = j, m.group(1), m.group(2)
                break
        if anchor is None:
            return False, False, f"checkNotNullParameter anchor not found in ThemeUtils.{mname}"
        is_obj = ret_desc.startswith("L")
        mv_op = "move-result-object" if is_obj else "move-result"
        ret_op = "return-object" if is_obj else "return"
        lbl = f":domico_theme_orig_{mname}"
        marker = M_THEMEUTILS if hooked == 0 else f"{M_THEMEUTILS} ({mname})"
        inj = [
            f"{indent}{marker}\n",
            f"{indent}sget-boolean {scratch}, Lvn/com/bravesoft/androidapp/patch/PatchPrefs;->customThemeEnabled:Z\n",
            f"{indent}if-eqz {scratch}, {lbl}\n",
            f"{indent}invoke-static {{p1}}, {PKG_THEME}->{mname}(Landroid/content/Context;){ret_desc}\n",
            f"{indent}{mv_op} {scratch}\n",
        ]
        if fallback_zero:
            inj.append(f"{indent}if-eqz {scratch}, {lbl}\n")
        inj += [
            f"{indent}{ret_op} {scratch}\n",
            f"{indent}{lbl}\n",
        ]
        if not check_only:
            seg[anchor + 1 : anchor + 1] = inj
            lines[start : end + 1] = seg
        hooked += 1

    # 2) ChangeColorDialog プレビュー用の (Context, int) -> int メソッド
    for mname, helper in THEME_PREVIEW_METHODS:
        sig = f".method public final {mname}(Landroid/content/Context;I)I"
        start, end = method_bounds(lines, sig)
        if start is None or end is None:
            return False, False, f"ThemeUtils.{mname}(Context, I) not found"
        seg = lines[start : end + 1]
        anchor = indent = scratch = None
        for j, ln in enumerate(seg):
            m = CHECK_CTX_RE.match(ln)
            if m:
                anchor, indent, scratch = j, m.group(1), m.group(2)
                break
        if anchor is None:
            return False, False, f"checkNotNullParameter anchor not found in ThemeUtils.{mname}"
        lbl = f":domico_theme_orig_{mname}"
        inj = [
            f"{indent}{M_THEMEUTILS} ({mname})\n",
            f"{indent}const/16 {scratch}, -0x64\n",
            f"{indent}if-ne p2, {scratch}, {lbl}\n",
            f"{indent}invoke-static {{}}, {PKG_THEME}->{helper}()I\n",
            f"{indent}move-result {scratch}\n",
            f"{indent}return {scratch}\n",
            f"{indent}{lbl}\n",
        ]
        if not check_only:
            seg[anchor + 1 : anchor + 1] = inj
            lines[start : end + 1] = seg
        hooked += 1

    # 3) プリセット別 PNG セレクタ等を返すメソッドの themeId リマップ
    for mname in THEME_REMAP_METHODS:
        sig = f".method public final {mname}(Landroid/content/Context;)I"
        start, end = method_bounds(lines, sig)
        if start is None or end is None:
            return False, False, f"ThemeUtils.{mname} not found"
        seg = lines[start : end + 1]
        gt_idx = indent = res_reg = None
        for j, ln in enumerate(seg):
            m = GET_THEMEID_RE.match(ln)
            if m:
                indent = m.group(1)
                for k in range(j + 1, min(j + 6, len(seg))):
                    mr = re.match(r"^\s*move-result\s+([vp]\d+)\s*$", seg[k])
                    if mr:
                        gt_idx, res_reg = k, mr.group(1)
                        break
                break
        if gt_idx is None:
            return False, False, f"UserCtrl->getThemeId() move-result not found in ThemeUtils.{mname}"
        inj = [
            f"{indent}{M_THEMEUTILS} ({mname})\n",
            f"{indent}invoke-static {{{res_reg}}}, {PKG_THEME}->remapPresetThemeId(I)I\n",
            f"{indent}move-result {res_reg}\n",
        ]
        if not check_only:
            seg[gt_idx + 1 : gt_idx + 1] = inj
            lines[start : end + 1] = seg
        hooked += 1

    if check_only:
        return True, False, f"would hook {hooked} ThemeUtils method(s) [dry-run]"
    write_lines(path, lines)
    return True, True, f"hooked {hooked} ThemeUtils method(s) for custom theme color"


# ---- patch 14: ChangeColorDialog custom swatch & hook ----------------------

def patch_changecolordialog(base_dir, check_only):
    _root, path = find_smali_dir(base_dir, REL_CHANGECOLORDIALOG)
    if not path:
        return False, False, "ChangeColorDialog.smali not found"
    lines = read_lines(path)
    start, end = method_bounds(
        lines, ".method public onViewCreated(Landroid/view/View;Landroid/os/Bundle;)V"
    )
    if start is None or end is None:
        return False, False, "ChangeColorDialog.onViewCreated not found"
    if M_CHANGEDIALOG in "".join(lines[start : end + 1]):
        return True, False, "already patched - skipped"
    ret_idx = None
    indent = "    "
    for j in range(end, start, -1):
        m = re.match(r"^(\s*)return-void\s*$", lines[j])
        if m:
            ret_idx, indent = j, m.group(1)
            break
    if ret_idx is None:
        return False, False, "return-void not found in ChangeColorDialog.onViewCreated"
    if check_only:
        return True, False, "would inject PatchChangeColorHook.install [dry-run]"
    # 非 static + 2 引数 = 3 param regs。スクラッチ v0 のため locals>=1 / registers>=4 を保証。
    for j in range(start, end + 1):
        m = REGDIRECTIVE_RE.match(lines[j])
        if m:
            kind, n = m.group(2), int(m.group(3))
            if kind == "locals" and n < 1:
                lines[j] = f"{m.group(1)}.locals 1\n"
            elif kind == "registers" and n < 4:
                lines[j] = f"{m.group(1)}.registers 4\n"
            break
    inj = [
        f"{indent}{M_CHANGEDIALOG}\n",
        f"{indent}iget-object v0, p0, Lvn/com/bravesoft/androidapp/ui/ChangeColorDialog;->binding:Lvn/com/bravesoft/androidapp/databinding/DialogChangeThemeColorBinding;\n",
        f"{indent}invoke-static {{p0, v0}}, Lvn/com/bravesoft/androidapp/patch/PatchChangeColorHook;->install(Lvn/com/bravesoft/androidapp/ui/ChangeColorDialog;Lvn/com/bravesoft/androidapp/databinding/DialogChangeThemeColorBinding;)V\n",
    ]
    lines[ret_idx:ret_idx] = inj
    write_lines(path, lines)
    return True, True, "injected PatchChangeColorHook.install into ChangeColorDialog"


# ---- patch 15: NoticeFragment custom tab colors ----------------------------

def patch_noticefragment_theme(base_dir, check_only):
    _root, path = find_smali_dir(base_dir, REL_NOTICE)
    if not path:
        return False, False, "NoticeFragment.smali not found"
    lines = read_lines(path)
    start, end = method_bounds(lines, ".method protected init(Landroid/view/View;)V")
    if start is None or end is None:
        return False, False, "NoticeFragment.init(View) not found"
    if M_THEMENOTICE in "".join(lines[start : end + 1]):
        return True, False, "already patched - skipped"
    ret_idx = None
    indent = "    "
    for j in range(end, start, -1):
        m = re.match(r"^(\s*)return-void\s*$", lines[j])
        if m:
            ret_idx, indent = j, m.group(1)
            break
    if ret_idx is None:
        return False, False, "return-void not found in NoticeFragment.init"
    if check_only:
        return True, False, "would inject PatchThemeColor.applyNoticeTabs [dry-run]"
    for j in range(start, end + 1):
        m = REGDIRECTIVE_RE.match(lines[j])
        if m:
            kind, n = m.group(2), int(m.group(3))
            if kind == "locals" and n < 1:
                lines[j] = f"{m.group(1)}.locals 1\n"
            elif kind == "registers" and n < 3:
                lines[j] = f"{m.group(1)}.registers 3\n"
            break
    inj = [
        f"{indent}{M_THEMENOTICE}\n",
        f"{indent}iget-object v0, p0, Lvn/com/bravesoft/androidapp/ui/NoticeFragment;->binding:Lvn/com/bravesoft/androidapp/databinding/NoticePagerLayoutBinding;\n",
        f"{indent}invoke-static {{v0}}, {PKG_THEME}->applyNoticeTabs(Lvn/com/bravesoft/androidapp/databinding/NoticePagerLayoutBinding;)V\n",
    ]
    lines[ret_idx:ret_idx] = inj
    write_lines(path, lines)
    return True, True, "injected PatchThemeColor.applyNoticeTabs into NoticeFragment"


# ---- patch 16: SplashFragment fixed-wait skip ------------------------------

# SplashFragment の更新確認イベント購読メソッド(onPassCheckUpdateEvent /
# onPassUpdateEvent)は handler.postDelayed(runnable, 1000L) で processUI を
# 予約する。遷移トリガーは残したまま、遅延値だけを PatchSplash.delay(J)J で
# 差し替える。J 引数は 2 レジスタを占めるので、非 range 形式では
# {handler, runnable, lo, hi}、range 形式では {vA .. vA+3} の 4 本になる。
POSTDELAYED_SIG = "Landroid/os/Handler;->postDelayed(Ljava/lang/Runnable;J)Z"
POSTDELAYED_RE = re.compile(
    r"^(\s*)invoke-virtual\s*\{([vp]\d+),\s*([vp]\d+),\s*([vp]\d+),\s*([vp]\d+)\}\,\s*"
    + re.escape(POSTDELAYED_SIG)
    + r"\s*$"
)
POSTDELAYED_RANGE_RE = re.compile(
    r"^(\s*)invoke-virtual/range\s*\{([vp])(\d+)\s*\.\.\s*([vp])(\d+)\}\,\s*"
    + re.escape(POSTDELAYED_SIG)
    + r"\s*$"
)
# 他クラスの同名フィールドに当たらないよう、宣言クラスまで含めて照合する。
SPLASH_RUNNABLE_FIELD = "Lvn/com/bravesoft/androidapp/ui/SplashFragment;->runnable:Ljava/lang/Runnable;"
METHOD_PARAMS_RE = re.compile(r"\(([^)]*)\)")
REG_COUNT_RE = re.compile(r"^\s*\.(locals|registers)\s+(\d+)\s*$")
PKG_SPLASH = "Lvn/com/bravesoft/androidapp/patch/PatchSplash;"
SPLASH_EXPECTED_ANCHORS = 2
MOVE_RESULT_WIDE_MAX_REG = 255  # move-result-wide vAA は 8bit


def _parse_postdelayed(line):
    """postDelayed 呼び出し行なら (indent, runnable_reg, lo, hi, is_range) を返す。"""
    m = POSTDELAYED_RE.match(line)
    if m:
        return m.group(1), m.group(3), m.group(4), m.group(5), False
    m = POSTDELAYED_RANGE_RE.match(line)
    if m:
        kind, first, kind_end, last = m.group(2), int(m.group(3)), m.group(4), int(m.group(5))
        if kind != kind_end or last - first != 3:
            return None
        return m.group(1), f"{kind}{first + 1}", f"{kind}{first + 2}", f"{kind}{first + 3}", True
    return None


def _writes_wide(opcode):
    """書き込み先が wide (vN と vN+1 の 2 本) になる命令か。"""
    if opcode.startswith(("cmp-", "cmpl-", "cmpg-")):
        return False  # long/double の比較結果は int
    if "-to-" in opcode:
        return opcode.endswith(("-to-long", "-to-double"))
    return "-wide" in opcode or "-long" in opcode or "-double" in opcode


def _param_words(method_line):
    """.method 行の引数が占めるレジスタ数 (非 static なら this を含む)。J/D は 2 本。"""
    m = METHOD_PARAMS_RE.search(method_line)
    if not m:
        return None
    desc, i, words = m.group(1), 0, 0
    while i < len(desc):
        c = desc[i]
        if c == "[":
            while desc[i] == "[":
                i += 1
            if desc[i] == "L":
                i = desc.index(";", i)
            words += 1  # 配列は参照 1 本
        elif c == "L":
            i = desc.index(";", i)
            words += 1
        else:
            words += 2 if c in "JD" else 1
        i += 1
    head = method_line.split("(", 1)[0].split()
    return words + (0 if "static" in head else 1)


def _method_locals(lines, method_start):
    """メソッドのローカルレジスタ数。pN は v(locals+N) と同じレジスタを指す。"""
    for k in range(method_start + 1, len(lines)):
        m = REG_COUNT_RE.match(lines[k])
        if m:
            n = int(m.group(2))
            if m.group(1) == "locals":
                return n
            params = _param_words(lines[method_start])
            return None if params is None else n - params
        if INSN_RE.match(lines[k]) or lines[k].startswith(".end method"):
            return None
    return None


def _abs_reg(reg, locals_count):
    """vN / pN を絶対番号へ直す。"""
    num = int(reg[1:])
    return num if reg[0] == "v" else locals_count + num


def _runnable_source_is_field(lines, method_start, anchor, reg, field_sig=None):
    """anchor より前で reg へ最後に書き込む命令が field_sig の iget-object か。

    直線的に後ろ向きへ走査する。ラベルに当たったら別経路から合流しうるので、
    安全側に倒して対象外とする。wide 書き込み (vN-1 と vN の対) による上書きも見る。
    p レジスタは v(locals+N) の別名なので、番号は絶対値に直して比べる
    (例: 最後のローカル vK への wide 書き込みは p0 も壊す)。
    レジスタ数が読めないメソッドは判定できないので対象外とする。
    """
    if field_sig is None:
        field_sig = SPLASH_RUNNABLE_FIELD
    locals_count = _method_locals(lines, method_start)
    if locals_count is None:
        return False
    target = _abs_reg(reg, locals_count)
    for k in range(anchor - 1, method_start, -1):
        if lines[k].lstrip().startswith(":"):
            return False
        m = INSN_RE.match(lines[k])
        if not m:
            continue
        opcode, dest = m.group(1), m.group(2)
        if opcode.startswith(NON_DEST_OPCODE_PREFIXES):
            continue
        written = _abs_reg(dest, locals_count)
        if written == target:
            return opcode == "iget-object" and field_sig in lines[k]
        if written + 1 == target and _writes_wide(opcode):
            return False
    return False


def patch_splash(base_dir, check_only):
    _root, path = find_smali_dir(base_dir, REL_SPLASH)
    if not path:
        return False, False, "SplashFragment.smali not found"
    lines = read_lines(path)
    if M_SPLASH in "".join(lines):
        return True, False, "already patched - skipped"

    anchors = []  # (line_idx, indent, lo, hi, is_range, lo_abs)
    method_start = None
    for k, ln in enumerate(lines):
        if ln.startswith(".method"):
            method_start = k
            continue
        if ln.startswith(".end method"):
            method_start = None
            continue
        if method_start is None:
            continue
        parsed = _parse_postdelayed(ln)
        if not parsed:
            continue
        indent, runnable_reg, lo, hi, is_range = parsed
        if _runnable_source_is_field(lines, method_start, k, runnable_reg):
            # 判定済みなのでレジスタ数は読める。挿入時の上限チェック用に絶対番号を持つ。
            lo_abs = _abs_reg(lo, _method_locals(lines, method_start))
            anchors.append((k, indent, lo, hi, is_range, lo_abs))

    if not anchors:
        return False, False, "anchor handler.postDelayed(runnable, J) not found in SplashFragment"
    # 購読メソッドは onPassCheckUpdateEvent / onPassUpdateEvent の 2 つ。片方だけ当たる
    # 状態で通すと、公式更新で片側に 1 秒待ちが残っても CI が気づけないので FAIL にする。
    if len(anchors) != SPLASH_EXPECTED_ANCHORS:
        return False, False, (
            f"expected {SPLASH_EXPECTED_ANCHORS} handler.postDelayed(runnable, J) "
            f"in SplashFragment, found {len(anchors)}"
        )
    # 注入する move-result-wide は v0〜v255 しか指せない。range 形式の呼び出しは
    # それより上のレジスタも使えるので、組めない形はここで FAIL にする
    # (通すと smali のアセンブル時に分かりにくいエラーになる)。
    for k, _indent, lo, _hi, _is_range, lo_abs in anchors:
        if lo_abs > MOVE_RESULT_WIDE_MAX_REG:
            return False, False, (
                f"splash postDelayed delay register {lo} is beyond "
                f"v{MOVE_RESULT_WIDE_MAX_REG} (move-result-wide limit) at line {k + 1}"
            )
    if check_only:
        return True, False, f"would gate {len(anchors)} splash postDelayed call(s) [dry-run]"

    # 末尾側から挿入してインデックスを保つ。冪等判定用マーカーは最初の呼び出しに付ける。
    for idx in range(len(anchors) - 1, -1, -1):
        k, indent, lo, hi, is_range, _lo_abs = anchors[idx]
        marker = M_SPLASH if idx == 0 else f"{M_SPLASH} ({idx})"
        # 元の呼び出しが使っていたレジスタ対をそのまま使う。非 range 形式の
        # 元呼び出しが組めている以上 v15 以下なので、同じ形式で必ず組める。
        args = f"{{{lo} .. {hi}}}" if is_range else f"{{{lo}, {hi}}}"
        op = "invoke-static/range" if is_range else "invoke-static"
        lines[k:k] = [
            f"{indent}{marker}\n",
            f"{indent}{op} {args}, {PKG_SPLASH}->delay(J)J\n",
            f"{indent}move-result-wide {lo}\n",
        ]
    write_lines(path, lines)
    return True, True, f"gated {len(anchors)} splash postDelayed call(s)"


# ---- patch 17: open the check-in screens from an intent ---------------------

PKG_OPENCHECKIN = "Lvn/com/bravesoft/androidapp/patch/PatchOpenCheckin;"
SUPER_ONNEWINTENT_RE = re.compile(
    r"^(\s*)invoke-super\s*\{p0,\s*p1\}\,\s*"
    r"L[^;]+;->onNewIntent\(Landroid/content/Intent;\)V\s*$"
)
# サーバー応答の観測ラムダ。ラムダ連番は版更新でずれ得るので、名前の形と
# 引数シグネチャで探し、setupHomeData を呼ぶものが 1 つだけであることを確かめる。
MENU_OBSERVER_RE = re.compile(
    r"^\.method\s+private\s+static\s+final\s+setupObserveModelView\$lambda\$\d+\("
    r"Lvn/com/bravesoft/androidapp/ui/HomeFragment;"
    r"Lvn/com/bravesoft/androidapp/model/MenuForDayDTO;\)Lkotlin/Unit;\s*$"
)
SETUPHOMEDATA_RE = re.compile(
    r"^(\s*)invoke-direct\s*\{p0,\s*p1\}\,\s*"
    r"Lvn/com/bravesoft/androidapp/ui/HomeFragment;->setupHomeData\("
    r"Lvn/com/bravesoft/androidapp/model/MenuForDayDTO;\)V\s*$"
)


def patch_opencheckin_intent(base_dir, check_only):
    _root, path = find_smali_dir(base_dir, REL_MAINACTIVITY)
    if not path:
        return False, False, "MainActivity.smali not found"
    lines = read_lines(path)
    if M_OPENCHECKIN_INTENT in "".join(lines):
        return True, False, "already patched - skipped"
    start, end = method_bounds(lines, ".method protected onNewIntent(Landroid/content/Intent;)V")
    if start is None or end is None:
        return False, False, "MainActivity.onNewIntent(Intent) not found"
    for k in range(start + 1, end):
        m = SUPER_ONNEWINTENT_RE.match(lines[k])
        if not m:
            continue
        if check_only:
            return True, False, "would hook MainActivity.onNewIntent [dry-run]"
        indent = m.group(1)
        lines[k + 1 : k + 1] = [
            f"{indent}{M_OPENCHECKIN_INTENT}\n",
            f"{indent}invoke-static {{p0, p1}}, {PKG_OPENCHECKIN}->"
            f"onNewIntent(Landroid/app/Activity;Landroid/content/Intent;)V\n",
        ]
        write_lines(path, lines)
        return True, True, "hooked MainActivity.onNewIntent"
    return False, False, "anchor invoke-super onNewIntent not found"


def patch_opencheckin_menu(base_dir, check_only):
    _root, path = find_smali_dir(base_dir, REL_HOME)
    if not path:
        return False, False, "HomeFragment.smali not found"
    lines = read_lines(path)
    if M_OPENCHECKIN_MENU in "".join(lines):
        return True, False, "already patched - skipped"
    # PatchOpenCheckin が反射で呼ぶ。名前や引数が変わると実行時まで気付けないので落とす
    sig = ".method private final checkInAction(" + DTO_DESC + ")V"
    if method_bounds(lines, sig)[0] is None:
        return False, False, "checkInAction(MenuForDayDTO) not found"

    anchors = []  # (line_idx, indent)
    in_observer = False
    for k, ln in enumerate(lines):
        if ln.startswith(".method"):
            in_observer = bool(MENU_OBSERVER_RE.match(ln))
        elif ln.startswith(".end method"):
            in_observer = False
        elif in_observer:
            m = SETUPHOMEDATA_RE.match(ln)
            if m:
                anchors.append((k, m.group(1)))
    if len(anchors) != 1:
        return False, False, (
            f"expected 1 MenuForDayDTO observer calling setupHomeData, found {len(anchors)}"
        )
    if check_only:
        return True, False, "would hook the menu-for-day observer [dry-run]"
    k, indent = anchors[0]
    lines[k + 1 : k + 1] = [
        f"{indent}{M_OPENCHECKIN_MENU}\n",
        f"{indent}invoke-static {{p0, p1}}, {PKG_OPENCHECKIN}->"
        f"onMenuForDay(Landroidx/fragment/app/Fragment;{DTO_DESC})V\n",
    ]
    write_lines(path, lines)
    return True, True, "hooked the menu-for-day observer"


# ---- patch 18: WebView dark mode (NoticeDetail / WebViewFragment) ----------

PKG_WEBVIEW_DARK = PATCH_PKG + "PatchWebViewDark;"
SET_WEBVIEW_CLIENT_RE = re.compile(
    r"^(\s*)invoke-virtual\s*\{([vp]\d+),\s*([vp]\d+)\},\s*"
    r"Landroid/webkit/WebView;->setWebViewClient\(Landroid/webkit/WebViewClient;\)V\s*$"
)
INVOKE_STATIC_MAX_REG = 15
CHECK_CAST_WV_CLIENT_RE = re.compile(
    r"^\s*check-cast\s+([vp]\d+),\s*Landroid/webkit/WebViewClient;\s*$"
)


def _prev_meaningful_line(lines, start, idx):
    for j in range(idx - 1, start, -1):
        s = lines[j].strip()
        if not s or s.startswith(".line ") or s.startswith("#"):
            continue
        return s
    return None


def _patch_webview_dark(base_dir, rel, method_sig, label, check_only):
    _root, path = find_smali_dir(base_dir, rel)
    if not path:
        return False, False, f"{os.path.basename(rel)} not found"
    lines = read_lines(path)
    if M_WEBVIEW_DARK in "".join(lines):
        return True, False, "already patched - skipped"
    start, end = method_bounds(lines, method_sig)
    if start is None or end is None:
        return False, False, f"{label} method not found"
    locals_count = _method_locals(lines, start)
    if locals_count is None:
        return False, False, f"{label} register declaration not found"

    hits = []
    for k in range(start + 1, end):
        m = SET_WEBVIEW_CLIENT_RE.match(lines[k])
        if m:
            hits.append((k, m.group(1), m.group(2), m.group(3)))
    if len(hits) != 1:
        return False, False, (
            f"expected 1 setWebViewClient call in {label}, found {len(hits)}"
        )
    k, indent, wv_reg, client_reg = hits[0]
    if wv_reg == client_reg:
        return False, False, (
            f"setWebViewClient uses identical registers in {label}: {wv_reg}"
        )
    wv_abs = _abs_reg(wv_reg, locals_count)
    client_abs = _abs_reg(client_reg, locals_count)
    if wv_abs > INVOKE_STATIC_MAX_REG or client_abs > INVOKE_STATIC_MAX_REG:
        return False, False, (
            f"setWebViewClient register out of 4-bit range in {label}: "
            f"{wv_reg}(v{wv_abs}), {client_reg}(v{client_abs})"
        )
    # 直前が check-cast <client_reg>, WebViewClient であることを確認し、
    # move-result-object でサブクラス型を潰して VerifyError になる事態を防ぐ。
    prev = _prev_meaningful_line(lines, start, k)
    cm = CHECK_CAST_WV_CLIENT_RE.match(prev) if prev else None
    if not cm or cm.group(1) != client_reg:
        return False, False, (
            f"expected check-cast {client_reg}, Landroid/webkit/WebViewClient; "
            f"immediately before setWebViewClient in {label}"
        )
    if check_only:
        return True, False, f"would wrap setWebViewClient in {label} [dry-run]"
    lines[k:k] = [
        f"{indent}{M_WEBVIEW_DARK}\n",
        f"{indent}invoke-static {{{wv_reg}, {client_reg}}}, {PKG_WEBVIEW_DARK}->"
        f"wrap(Landroid/webkit/WebView;Landroid/webkit/WebViewClient;)Landroid/webkit/WebViewClient;\n",
        f"{indent}move-result-object {client_reg}\n",
    ]
    write_lines(path, lines)
    return True, True, f"wrapped setWebViewClient in {label}"


def patch_webview_dark_notice(base_dir, check_only):
    return _patch_webview_dark(
        base_dir,
        REL_NOTICE_DETAIL,
        ".method private final displayWebViewContent(Lvn/com/bravesoft/androidapp/model/NoticeDTO;)V",
        "NoticeDetailFragment.displayWebViewContent",
        check_only,
    )


def patch_webview_dark_frag(base_dir, check_only):
    return _patch_webview_dark(
        base_dir,
        REL_WEBVIEW_FRAG,
        ".method private final setupWebView()V",
        "WebViewFragment.setupWebView",
        check_only,
    )


# ---- patch 19: WebView back navigation (MainActivity$setUpBackPress$1) -----

PKG_WEBVIEW_BACK = PATCH_PKG + "PatchWebViewBack;"
DENIED_BACK_CALL_RE = re.compile(
    r"^\s*invoke-static\s*\{[vp]\d+\},\s*"
    r"Lvn/com/bravesoft/androidapp/MainActivity;->access\$deniedBackPress\("
    r"Lvn/com/bravesoft/androidapp/MainActivity;\)Z\s*$"
)
IF_EQZ_RE = re.compile(r"^(\s*)if-eqz\s+([vp]\d+),\s*(:[A-Za-z0-9_]+)\s*$")


def patch_webview_back(base_dir, check_only):
    _root, path = find_smali_dir(base_dir, REL_BACKPRESS)
    if not path:
        return False, False, "MainActivity$setUpBackPress$1.smali not found"
    lines = read_lines(path)
    if M_WEBVIEW_BACK in "".join(lines):
        return True, False, "already patched - skipped"
    start, end = method_bounds(lines, ".method public handleOnBackPressed()V")
    if start is None or end is None:
        return False, False, "handleOnBackPressed()V not found"
    locals_count = _method_locals(lines, start)
    if locals_count is None or locals_count < 1:
        return False, False, "handleOnBackPressed()V needs at least 1 local register"

    denied_idx = None
    for k in range(start + 1, end):
        if DENIED_BACK_CALL_RE.match(lines[k]):
            denied_idx = k
            break
    if denied_idx is None:
        return False, False, "anchor access$deniedBackPress not found"

    # move-result -> if-eqz <reg>, :<continue_label> を辿る
    res_reg = None
    cont_label = None
    for k in range(denied_idx + 1, end):
        s = lines[k].strip()
        if not s or s.startswith("."):
            continue
        if res_reg is None:
            m = MOVE_RESULT_RE.match(lines[k])
            if not m:
                return False, False, "move-result after access$deniedBackPress not found"
            res_reg = m.group(1)
            continue
        m = IF_EQZ_RE.match(lines[k])
        if not m or m.group(2) != res_reg:
            return False, False, "if-eqz branch after access$deniedBackPress not found"
        cont_label = m.group(3)
        branch_idx = k
        break
    if cont_label is None:
        return False, False, "continuation label after access$deniedBackPress not found"

    label_hits = [k for k in range(branch_idx + 1, end) if lines[k].strip() == cont_label]
    if len(label_hits) != 1:
        return False, False, f"expected 1 label {cont_label}, found {len(label_hits)}"
    # res_reg は :<cont_label> 到達時点で必ず 0 の未使用 boolean なので再利用が安全。
    res_abs = _abs_reg(res_reg, locals_count)
    p0_abs = _abs_reg("p0", locals_count)
    if res_abs > INVOKE_STATIC_MAX_REG or p0_abs > INVOKE_STATIC_MAX_REG:
        return False, False, (
            f"handleOnBackPressed register out of 4-bit range: "
            f"{res_reg}(v{res_abs}), p0(v{p0_abs})"
        )
    insert_at = label_hits[0] + 1
    indent = "    "
    if check_only:
        return True, False, "would hook handleOnBackPressed for WebView back [dry-run]"
    lines[insert_at:insert_at] = [
        f"{indent}{M_WEBVIEW_BACK}\n",
        f"{indent}iget-object {res_reg}, p0, "
        f"Lvn/com/bravesoft/androidapp/MainActivity$setUpBackPress$1;->this$0:"
        f"Lvn/com/bravesoft/androidapp/MainActivity;\n",
        f"{indent}invoke-static {{{res_reg}}}, {PKG_WEBVIEW_BACK}->"
        f"handleBack(Landroid/app/Activity;)Z\n",
        f"{indent}move-result {res_reg}\n",
        f"{indent}if-eqz {res_reg}, :domico_wv_back_skip\n",
        f"{indent}return-void\n",
        f"{indent}:domico_wv_back_skip\n",
    ]
    write_lines(path, lines)
    return True, True, f"hooked handleOnBackPressed for WebView back (scratch={res_reg})"


# ---- patch 20: throttle ForceUpdateEvent on tab switches -------------------

PKG_FORCEUPDATE = PATCH_PKG + "PatchForceUpdate;"
FORCE_UPDATE_CALL_RE = re.compile(
    r"^(\s*)invoke-virtual\s*\{[vp]\d+\},\s*"
    r"Lvn/com/bravesoft/androidapp/modelview/AppModelView;->forceUpdate\(\)V\s*$"
)
IS_SEND_EVENT_UPDATE_RE = re.compile(
    r"^(\s*)iget-boolean\s+[vp]\d+,\s*p0,\s*"
    r"Lvn/com/bravesoft/androidapp/MainActivity;->isSendEventUpdate:Z\s*$"
)
CHECK_NOT_NULL_PARAM_RE = re.compile(
    r"^(\s*)invoke-static\s*\{[vp]\d+,\s*([vp]\d+)\},\s*"
    r"Lkotlin/jvm/internal/Intrinsics;->checkNotNullParameter\("
    r"Ljava/lang/Object;Ljava/lang/String;\)V\s*$"
)
FORCEUPDATE_PASS_EXPECTED = 2


def patch_forceupdate_throttle(base_dir, check_only):
    _root, path = find_smali_dir(base_dir, REL_MAINACTIVITY)
    if not path:
        return False, False, "MainActivity.smali not found"
    lines = read_lines(path)
    joined = "".join(lines)
    has_mark = M_FORCEUPDATE_MARK in joined
    has_throttle = M_FORCEUPDATE_THROTTLE in joined
    if has_mark and has_throttle:
        return True, False, "already patched - skipped"
    if has_mark != has_throttle:
        return False, False, (
            f"inconsistent throttle patch state (mark={has_mark}, throttle={has_throttle})"
        )

    # A: ForceUpdateDTO 観測メソッドの通過確定パス (isSendEventUpdate 参照直前) 2 箇所で時刻記録
    candidates = []
    i = 0
    while i < len(lines):
        if FORCEUPDATE_METHOD_RE.match(lines[i]):
            s, e = i, None
            for j in range(s + 1, len(lines)):
                if lines[j].startswith(".end method"):
                    e = j
                    break
            if e is not None and any(ISFORCEUPDATE_CALL in lines[k] for k in range(s, e + 1)):
                candidates.append((s, e))
            i = (e + 1) if e is not None else (i + 1)
            continue
        i += 1
    if len(candidates) != 1:
        return False, False, (
            f"expected 1 ForceUpdateDTO observer method in MainActivity, found {len(candidates)}"
        )
    ms, me = candidates[0]
    pass_hits = [
        (k, m.group(1))
        for k in range(ms + 1, me)
        if (m := IS_SEND_EVENT_UPDATE_RE.match(lines[k]))
    ]
    if len(pass_hits) != FORCEUPDATE_PASS_EXPECTED:
        return False, False, (
            f"expected {FORCEUPDATE_PASS_EXPECTED} isSendEventUpdate reads in "
            f"ForceUpdateDTO observer, found {len(pass_hits)}"
        )

    # B: MainActivity.onForceUpdateEvent() の checkNotNullParameter 直後で間引き判定
    e_start, e_end = method_bounds(
        lines,
        ".method public final onForceUpdateEvent(Lvn/com/bravesoft/androidapp/event/ForceUpdateEvent;)V",
    )
    if e_start is None or e_end is None:
        return False, False, "MainActivity.onForceUpdateEvent not found"
    locals_count = _method_locals(lines, e_start)
    if locals_count is None or locals_count < 1:
        return False, False, "onForceUpdateEvent needs at least 1 local register"
    if not any(FORCE_UPDATE_CALL_RE.match(lines[k]) for k in range(e_start + 1, e_end)):
        return False, False, "AppModelView.forceUpdate() not found in onForceUpdateEvent"
    null_hits = [
        (k, m.group(1), m.group(2))
        for k in range(e_start + 1, e_end)
        if (m := CHECK_NOT_NULL_PARAM_RE.match(lines[k]))
    ]
    if len(null_hits) != 1:
        return False, False, (
            f"expected 1 checkNotNullParameter in onForceUpdateEvent, found {len(null_hits)}"
        )
    e_idx, e_indent, scratch = null_hits[0]
    if _abs_reg(scratch, locals_count) > INVOKE_STATIC_MAX_REG:
        return False, False, (
            f"onForceUpdateEvent scratch register {scratch} is out of 4-bit range"
        )

    if check_only:
        return True, False, (
            f"would mark {len(pass_hits)} pass path(s) and throttle "
            f"onForceUpdateEvent (scratch={scratch}) [dry-run]"
        )

    # 後ろの行から挿入してインデックスズレを防ぐ
    inserts = []
    for n, (p_idx, p_indent) in enumerate(pass_hits):
        marker = M_FORCEUPDATE_MARK if n == 0 else f"{M_FORCEUPDATE_MARK} ({n})"
        inserts.append((
            p_idx,
            [
                f"{p_indent}{marker}\n",
                f"{p_indent}invoke-static {{}}, {PKG_FORCEUPDATE}->markChecked()V\n",
            ],
        ))
    inserts.append((
        e_idx + 1,
        [
            f"{e_indent}{M_FORCEUPDATE_THROTTLE}\n",
            f"{e_indent}invoke-static {{}}, {PKG_FORCEUPDATE}->shouldThrottleEvent()Z\n",
            f"{e_indent}move-result {scratch}\n",
            f"{e_indent}if-eqz {scratch}, :domico_fu_throttle_pass\n",
            f"{e_indent}return-void\n",
            f"{e_indent}:domico_fu_throttle_pass\n",
        ],
    ))
    for pos, block in sorted(inserts, key=lambda item: item[0], reverse=True):
        lines[pos:pos] = block
    write_lines(path, lines)
    return True, True, (
        f"marked {len(pass_hits)} pass path(s) and throttled "
        f"onForceUpdateEvent (scratch={scratch})"
    )


# ---- patch 21: shorten fixed postDelayed waits (Overnight / Meal) ----------

PKG_DELAY = PATCH_PKG + "PatchDelay;"
OVERNIGHT_SCROLL_METHOD_RE = re.compile(r"^\.method public onInfiniteScroll\(\)V\s*$")
MEAL_PAGE_METHOD_RE = re.compile(
    r"^\.method private static final onPageSelected\$lambda\$\d+\("
    r"Lvn/com/bravesoft/androidapp/ui/MealAppFragment;I\)V\s*$"
)


def _patch_single_postdelayed(base_dir, rel, method_re, marker, hook_method, label, check_only):
    _root, path = find_smali_dir(base_dir, rel)
    if not path:
        return False, False, f"{os.path.basename(rel)} not found"
    lines = read_lines(path)
    if marker in "".join(lines):
        return True, False, "already patched - skipped"

    methods = []
    cur = None
    for i, ln in enumerate(lines):
        if ln.startswith(".method"):
            cur = i if method_re.match(ln) else None
        elif ln.startswith(".end method") and cur is not None:
            methods.append((cur, i))
            cur = None
    if len(methods) != 1:
        return False, False, f"expected 1 target method in {label}, found {len(methods)}"

    m_start, m_end = methods[0]
    locals_count = _method_locals(lines, m_start)
    if locals_count is None:
        return False, False, f"register declaration not found in {label}"

    hits = []
    for k in range(m_start + 1, m_end):
        parsed = _parse_postdelayed(lines[k])
        if parsed:
            hits.append((k, *parsed))
    if len(hits) != 1:
        return False, False, f"expected 1 handler.postDelayed in {label}, found {len(hits)}"

    k, indent, _runnable_reg, lo, hi, is_range = hits[0]
    lo_abs = _abs_reg(lo, locals_count)
    hi_abs = _abs_reg(hi, locals_count)
    if lo_abs > MOVE_RESULT_WIDE_MAX_REG:
        return False, False, (
            f"delay register {lo}(v{lo_abs}) exceeds move-result-wide limit "
            f"v{MOVE_RESULT_WIDE_MAX_REG} in {label}"
        )
    if not is_range and (lo_abs > INVOKE_STATIC_MAX_REG or hi_abs > INVOKE_STATIC_MAX_REG):
        return False, False, (
            f"delay register pair {lo}(v{lo_abs}), {hi}(v{hi_abs}) out of 4-bit range in {label}"
        )

    if check_only:
        return True, False, f"would shorten postDelayed in {label} [dry-run]"
    args = f"{{{lo} .. {hi}}}" if is_range else f"{{{lo}, {hi}}}"
    op = "invoke-static/range" if is_range else "invoke-static"
    lines[k:k] = [
        f"{indent}{marker}\n",
        f"{indent}{op} {args}, {PKG_DELAY}->{hook_method}(J)J\n",
        f"{indent}move-result-wide {lo}\n",
    ]
    write_lines(path, lines)
    return True, True, f"shortened postDelayed in {label} (delay={lo},{hi})"


def patch_delay_overnight(base_dir, check_only):
    return _patch_single_postdelayed(
        base_dir,
        REL_OVERNIGHT_SCROLL,
        OVERNIGHT_SCROLL_METHOD_RE,
        M_DELAY_OVERNIGHT,
        "overnightScrollDelay",
        "OvernightReportFragment.onInfiniteScroll",
        check_only,
    )


def patch_delay_meal(base_dir, check_only):
    return _patch_single_postdelayed(
        base_dir,
        REL_MEAL_PAGE,
        MEAL_PAGE_METHOD_RE,
        M_DELAY_MEAL,
        "mealPageDelay",
        "MealAppFragment.onPageSelected",
        check_only,
    )


def _first_param_clobber(lines, method_start, end_idx, regs):
    """method_start+1..end_idx で regs のいずれかを破壊（直接または wide スピル）する要因を返す。

    問題が無ければ None を返す。レジスタ宣言が読めない場合も安全側で文字列を返す。
    """
    locals_count = _method_locals(lines, method_start)
    if locals_count is None:
        return "register declaration missing"
    targets = {_abs_reg(r, locals_count): r for r in regs}
    for k in range(method_start + 1, end_idx):
        m = INSN_RE.match(lines[k])
        if not m:
            continue
        opcode, dest = m.group(1), m.group(2)
        if opcode.startswith(NON_DEST_OPCODE_PREFIXES):
            continue
        written = _abs_reg(dest, locals_count)
        if written in targets:
            return f"{targets[written]} (direct)"
        if (written + 1) in targets and _writes_wide(opcode):
            return f"{targets[written + 1]} (wide spill from {dest})"
    return None


# ---- patch 22: notice detail text select/copy & linkify --------------------

PKG_NOTICE_TEXT = PATCH_PKG + "PatchNoticeText;"
SET_AUTOLINK_LISTENER_RE = re.compile(
    r"^(\s*)invoke-virtual\s*\{[vp]\d+,\s*[vp]\d+\},\s*"
    r"Lvn/com/bravesoft/androidapp/views/textviewlink/CustomTextViewLink;->"
    r"setAutoLinkOnClickListener\("
    r"Lvn/com/bravesoft/androidapp/views/textviewlink/CustomTextViewLink\$AutoLinkOnClickListener;\)V\s*$"
)


def patch_notice_text(base_dir, check_only):
    _root, path = find_smali_dir(base_dir, REL_NOTICE_DETAIL)
    if not path:
        return False, False, "NoticeDetailFragment.smali not found"
    lines = read_lines(path)
    if M_NOTICE_TEXT in "".join(lines):
        return True, False, "already patched - skipped"
    start, end = method_bounds(
        lines,
        ".method private final displayContentNormal(Lvn/com/bravesoft/androidapp/model/NoticeDTO;)V",
    )
    if start is None or end is None:
        return False, False, "displayContentNormal(NoticeDTO) not found"

    hits = [
        (k, m.group(1))
        for k in range(start + 1, end)
        if (m := SET_AUTOLINK_LISTENER_RE.match(lines[k]))
    ]
    if len(hits) != 1:
        return False, False, (
            f"expected 1 setAutoLinkOnClickListener call in displayContentNormal, found {len(hits)}"
        )
    anchor, indent = hits[0]
    clobbered = _first_param_clobber(lines, start, anchor, {"p0"})
    if clobbered is not None:
        return False, False, (
            f"parameter {clobbered} before setAutoLinkOnClickListener "
            f"in displayContentNormal"
        )
    if check_only:
        return True, False, "would enhance notice text in displayContentNormal [dry-run]"
    lines[anchor + 1 : anchor + 1] = [
        f"{indent}{M_NOTICE_TEXT}\n",
        f"{indent}invoke-static/range {{p0 .. p0}}, {PKG_NOTICE_TEXT}->"
        f"enhance(Landroidx/fragment/app/Fragment;)V\n",
    ]
    write_lines(path, lines)
    return True, True, "enhanced notice text in displayContentNormal"


# ---- patch 23: PDF share / external open / save to Downloads ---------------

PKG_PDF_SHARE = PATCH_PKG + "PatchPdfShare;"
PDF_HIDE_LOADING_RE = re.compile(
    r"^(\s*)invoke-virtual\s*\{([vp]\d+)\},\s*"
    r"Lvn/com/bravesoft/androidapp/ui/PDFViewFragment;->hideLoading\(\)V\s*$"
)
PDF_CONFIG_LOAD_CALL = "Lcom/github/barteksc/pdfviewer/PDFView$Configurator;->load()V"
PDF_CONFIG_LOAD_RE = re.compile(
    r"^(\s*)invoke-virtual\s*\{[vp]\d+\},\s*"
    r"Lcom/github/barteksc/pdfviewer/PDFView\$Configurator;->load\(\)V\s*$"
)
RETURN_VOID_RE = re.compile(r"^(\s*)return-void\s*$")


def patch_pdf_share_notice(base_dir, check_only):
    _root, path = find_smali_dir(base_dir, REL_PDF_DOWNLOAD)
    if not path:
        return False, False, "PDFViewFragment$init$2.smali not found"
    lines = read_lines(path)
    if M_PDF_SHARE_NOTICE in "".join(lines):
        return True, False, "already patched - skipped"
    start, end = method_bounds(lines, ".method public onDownloadComplete()V")
    if start is None or end is None:
        return False, False, "PDFViewFragment$init$2.onDownloadComplete() not found"

    hits = [
        (k, m.group(1), m.group(2))
        for k in range(start + 1, end)
        if (m := PDF_HIDE_LOADING_RE.match(lines[k]))
    ]
    if len(hits) != 1:
        return False, False, (
            f"expected 1 PDFViewFragment->hideLoading() in onDownloadComplete, found {len(hits)}"
        )
    anchor, indent, frag_reg = hits[0]
    if check_only:
        return True, False, (
            f"would install PDF share button in onDownloadComplete (frag={frag_reg}) [dry-run]"
        )
    lines[anchor + 1 : anchor + 1] = [
        f"{indent}{M_PDF_SHARE_NOTICE}\n",
        f"{indent}invoke-static/range {{{frag_reg} .. {frag_reg}}}, {PKG_PDF_SHARE}->"
        f"install(Landroidx/fragment/app/Fragment;)V\n",
    ]
    write_lines(path, lines)
    return True, True, f"installed PDF share button in onDownloadComplete (frag={frag_reg})"


def patch_pdf_share_emergency(base_dir, check_only):
    _root, path = find_smali_dir(base_dir, REL_EMERGENCY_PDF)
    if not path:
        return False, False, "EmergencyPDFFragment.smali not found"
    lines = read_lines(path)
    joined = "".join(lines)
    has_disp = M_PDF_SHARE_EMERGENCY in joined
    has_cached = M_PDF_SHARE_EMERGENCY_CACHED in joined
    if has_disp and has_cached:
        return True, False, "already patched - skipped"
    if has_disp != has_cached:
        return False, False, (
            f"inconsistent emergency PDF share patch state "
            f"(display={has_disp}, cached={has_cached})"
        )

    # A: displayPDFWithPath()V（新規ダウンロード完了経路）
    d_start, d_end = method_bounds(lines, ".method private final displayPDFWithPath()V")
    if d_start is None or d_end is None:
        return False, False, "EmergencyPDFFragment.displayPDFWithPath() not found"
    if not any(PDF_CONFIG_LOAD_CALL in lines[k] for k in range(d_start + 1, d_end)):
        return False, False, "PDFView$Configurator->load() not found in displayPDFWithPath"
    ret_hits = [
        (k, m.group(1))
        for k in range(d_start + 1, d_end)
        if (m := RETURN_VOID_RE.match(lines[k]))
    ]
    if len(ret_hits) != 1:
        return False, False, (
            f"expected 1 return-void in displayPDFWithPath, found {len(ret_hits)}"
        )
    ret_idx, d_indent = ret_hits[0]
    d_clob = _first_param_clobber(lines, d_start, ret_idx, {"p0"})
    if d_clob is not None:
        return False, False, f"parameter {d_clob} before return-void in displayPDFWithPath"

    # B: init(View)V（既存キャッシュ表示経路）
    i_start, i_end = method_bounds(lines, ".method protected init(Landroid/view/View;)V")
    if i_start is None or i_end is None:
        return False, False, "EmergencyPDFFragment.init(View) not found"
    load_hits = [
        (k, m.group(1))
        for k in range(i_start + 1, i_end)
        if (m := PDF_CONFIG_LOAD_RE.match(lines[k]))
    ]
    if len(load_hits) != 1:
        return False, False, (
            f"expected 1 PDFView$Configurator->load() in init, found {len(load_hits)}"
        )
    load_idx, i_indent = load_hits[0]
    i_clob = _first_param_clobber(lines, i_start, load_idx, {"p0"})
    if i_clob is not None:
        return False, False, f"parameter {i_clob} before load() in EmergencyPDFFragment.init"

    if check_only:
        return True, False, (
            "would install PDF share button in displayPDFWithPath and init(cached) [dry-run]"
        )
    inserts = [
        (
            ret_idx,
            [
                f"{d_indent}{M_PDF_SHARE_EMERGENCY}\n",
                f"{d_indent}invoke-static/range {{p0 .. p0}}, {PKG_PDF_SHARE}->"
                f"install(Landroidx/fragment/app/Fragment;)V\n",
            ],
        ),
        (
            load_idx + 1,
            [
                f"{i_indent}{M_PDF_SHARE_EMERGENCY_CACHED}\n",
                f"{i_indent}invoke-static/range {{p0 .. p0}}, {PKG_PDF_SHARE}->"
                f"install(Landroidx/fragment/app/Fragment;)V\n",
            ],
        ),
    ]
    for pos, block in sorted(inserts, key=lambda item: item[0], reverse=True):
        lines[pos:pos] = block
    write_lines(path, lines)
    return True, True, "installed PDF share button in displayPDFWithPath and init(cached)"


# ---- patch 24: default start tab / Intent / shortcut tab selection ---------

PKG_START_TAB = PATCH_PKG + "PatchStartTab;"
M_SELECTED_TAB_FIELD = ".field private mSelectedTab:Ljava/lang/Integer;"
GET_M_NOTICE_ID_SIG = ".method private final getMNoticeId()Ljava/lang/Integer;"
GET_M_SURVEY_ID_SIG = ".method private final getMSurveyId()Ljava/lang/Integer;"
M_SELECTED_TAB_READ_RE = re.compile(
    r"^(\s*)iget-object\s+[vp]\d+,\s*p0,\s*"
    r"Lvn/com/bravesoft/androidapp/ui/MainTabHostFragment;->mSelectedTab:Ljava/lang/Integer;\s*$"
)


def patch_start_tab(base_dir, check_only):
    _root, path = find_smali_dir(base_dir, REL_TABHOST)
    if not path:
        return False, False, "MainTabHostFragment.smali not found"
    lines = read_lines(path)
    joined = "".join(lines)
    if M_START_TAB in joined:
        return True, False, "already patched - skipped"
    # PatchStartTab が反射で読み書きするメンバの存在をビルド時に保証する
    if not any(ln.strip() == M_SELECTED_TAB_FIELD for ln in lines):
        return False, False, "field mSelectedTab:Ljava/lang/Integer; not found in MainTabHostFragment"
    if method_bounds(lines, GET_M_NOTICE_ID_SIG)[0] is None:
        return False, False, "method getMNoticeId() not found in MainTabHostFragment"
    if method_bounds(lines, GET_M_SURVEY_ID_SIG)[0] is None:
        return False, False, "method getMSurveyId() not found in MainTabHostFragment"

    start, end = method_bounds(lines, ".method protected init(Landroid/view/View;)V")
    if start is None or end is None:
        return False, False, "MainTabHostFragment.init(View) not found"

    hits = [
        (k, m.group(1))
        for k in range(start + 1, end)
        if (m := M_SELECTED_TAB_READ_RE.match(lines[k]))
    ]
    if len(hits) != 1:
        return False, False, (
            f"expected 1 mSelectedTab read in MainTabHostFragment.init, found {len(hits)}"
        )
    anchor, indent = hits[0]
    clobbered = _first_param_clobber(lines, start, anchor, {"p0"})
    if clobbered is not None:
        return False, False, (
            f"parameter {clobbered} before mSelectedTab read in MainTabHostFragment.init"
        )
    if check_only:
        return True, False, "would inject PatchStartTab.apply in MainTabHostFragment.init [dry-run]"
    lines[anchor:anchor] = [
        f"{indent}{M_START_TAB}\n",
        f"{indent}invoke-static/range {{p0 .. p0}}, {PKG_START_TAB}->"
        f"apply(Landroidx/fragment/app/Fragment;)V\n",
    ]
    write_lines(path, lines)
    return True, True, "injected PatchStartTab.apply in MainTabHostFragment.init"


# ---- patch 25: message draft auto-save & polling interval ------------------

PKG_MESSAGE_UX = PATCH_PKG + "PatchMessageUx;"
GET_USER_CTRL_SIG = ".method public final getUserCtrl()Lvn/com/bravesoft/androidapp/helper/UserCtrl;"
ADD_TEXT_WATCHER_RE = re.compile(
    r"^(\s*)invoke-virtual\s*\{[vp]\d+,\s*[vp]\d+\},\s*"
    r"Landroid/widget/EditText;->addTextChangedListener\(Landroid/text/TextWatcher;\)V\s*$"
)
MESSAGE_FETCH_RUNNABLE_FIELD = (
    "Lvn/com/bravesoft/androidapp/ui/MessageDetailFragment;->fetchDataMessage:Ljava/lang/Runnable;"
)
MESSAGE_POLL_EXPECTED = 2


def patch_message_draft(base_dir, check_only):
    _root, path = find_smali_dir(base_dir, REL_MESSAGE_DETAIL)
    if not path:
        return False, False, "MessageDetailFragment.smali not found"
    lines = read_lines(path)
    if M_MESSAGE_DRAFT in "".join(lines):
        return True, False, "already patched - skipped"
    if method_bounds(lines, GET_USER_CTRL_SIG)[0] is None:
        return False, False, "method getUserCtrl() not found in MessageDetailFragment"
    start, end = method_bounds(lines, ".method private final initViews()V")
    if start is None or end is None:
        return False, False, "MessageDetailFragment.initViews() not found"
    hits = [
        (k, m.group(1))
        for k in range(start + 1, end)
        if (m := ADD_TEXT_WATCHER_RE.match(lines[k]))
    ]
    if len(hits) != 1:
        return False, False, (
            f"expected 1 EditText.addTextChangedListener in initViews, found {len(hits)}"
        )
    anchor, indent = hits[0]
    clobbered = _first_param_clobber(lines, start, anchor, {"p0"})
    if clobbered is not None:
        return False, False, (
            f"parameter {clobbered} before addTextChangedListener in MessageDetailFragment.initViews"
        )
    if check_only:
        return True, False, "would inject PatchMessageUx.installDraft in initViews [dry-run]"
    lines[anchor + 1 : anchor + 1] = [
        f"{indent}{M_MESSAGE_DRAFT}\n",
        f"{indent}invoke-static/range {{p0 .. p0}}, {PKG_MESSAGE_UX}->"
        f"installDraft(Landroidx/fragment/app/Fragment;)V\n",
    ]
    write_lines(path, lines)
    return True, True, "injected PatchMessageUx.installDraft in initViews"


def patch_message_poll(base_dir, check_only):
    _root, path = find_smali_dir(base_dir, REL_MESSAGE_DETAIL)
    if not path:
        return False, False, "MessageDetailFragment.smali not found"
    lines = read_lines(path)
    if M_MESSAGE_POLL in "".join(lines):
        return True, False, "already patched - skipped"

    hits = []
    cur_start = None
    for k, ln in enumerate(lines):
        if ln.startswith(".method"):
            cur_start = k
        elif ln.startswith(".end method"):
            cur_start = None
        elif cur_start is not None:
            parsed = _parse_postdelayed(ln)
            if not parsed:
                continue
            indent, runnable_reg, lo, hi, is_range = parsed
            if _runnable_source_is_field(
                lines, cur_start, k, runnable_reg, MESSAGE_FETCH_RUNNABLE_FIELD
            ):
                locals_count = _method_locals(lines, cur_start)
                if locals_count is None:
                    continue
                hits.append((k, indent, lo, hi, is_range, locals_count))

    if len(hits) != MESSAGE_POLL_EXPECTED:
        return False, False, (
            f"expected {MESSAGE_POLL_EXPECTED} fetchDataMessage postDelayed call(s), "
            f"found {len(hits)}"
        )

    for _k, _indent, lo, hi, _is_range, locals_count in hits:
        lo_abs = _abs_reg(lo, locals_count)
        hi_abs = _abs_reg(hi, locals_count)
        if lo_abs > MOVE_RESULT_WIDE_MAX_REG:
            return False, False, (
                f"delay register {lo}(v{lo_abs}) exceeds move-result-wide limit "
                f"v{MOVE_RESULT_WIDE_MAX_REG}"
            )
        if hi_abs != lo_abs + 1:
            return False, False, (
                f"non-contiguous delay register pair {lo}(v{lo_abs}), {hi}(v{hi_abs})"
            )

    if check_only:
        return True, False, (
            f"would adjust {len(hits)} message polling postDelayed call(s) [dry-run]"
        )

    for idx in range(len(hits) - 1, -1, -1):
        k, indent, lo, hi, is_range, locals_count = hits[idx]
        lo_abs = _abs_reg(lo, locals_count)
        hi_abs = _abs_reg(hi, locals_count)
        use_range = is_range or lo_abs > INVOKE_STATIC_MAX_REG or hi_abs > INVOKE_STATIC_MAX_REG
        op = "invoke-static/range" if use_range else "invoke-static"
        args = f"{{{lo} .. {hi}}}" if use_range else f"{{{lo}, {hi}}}"
        marker = M_MESSAGE_POLL if idx == 0 else f"{M_MESSAGE_POLL} ({idx})"
        lines[k:k] = [
            f"{indent}{marker}\n",
            f"{indent}{op} {args}, {PKG_MESSAGE_UX}->pollDelayMs(J)J\n",
            f"{indent}move-result-wide {lo}\n",
        ]
    write_lines(path, lines)
    return True, True, f"adjusted {len(hits)} message polling postDelayed call(s)"


# ---- patch 26: dining density UX (HomeFragment / DensityConsumer) ----------

PKG_DENSITY = PATCH_PKG + "PatchDensity;"
DENSITY_DTO_DESC = "Lvn/com/bravesoft/androidapp/model/DensityDTO;"

GET_DENSITY_SIG = ".method private final getDensityReservation(Ljava/lang/Integer;)V"
SETUP_HOME_DATA_SIG = f".method private final setupHomeData({DTO_DESC})V"
GET_DENSITY_CALL_RE = re.compile(
    r"^(\s*)invoke-direct(?:/range)?\s*\{p0(?:,\s*|\s*\.\.\s*)[vp]\d+\},\s*"
    r"Lvn/com/bravesoft/androidapp/ui/HomeFragment;->getDensityReservation\(Ljava/lang/Integer;\)V\s*$"
)
DISPLAY_DENSITY_CALL_RE = re.compile(
    r"^(\s*)invoke-direct(?:/range)?\s*\{([vp]\d+)(?:,\s*|\s*\.\.\s*)([vp]\d+)\},\s*"
    r"Lvn/com/bravesoft/androidapp/ui/HomeFragment;->displayDensity\("
    + re.escape(DENSITY_DTO_DESC)
    + r"\)V\s*$"
)
HOME_ONSTART_SUPER_RE = re.compile(
    r"^(\s*)invoke-super(?:/range)?\s*\{p0(?:\s*\.\.\s*p0)?\},\s*L[^\s;]+;->onStart\(\)V\s*$"
)
HOME_ONSTOP_SUPER_RE = re.compile(
    r"^(\s*)invoke-super(?:/range)?\s*\{p0(?:\s*\.\.\s*p0)?\},\s*L[^\s;]+;->onStop\(\)V\s*$"
)
HOME_ONDESTROYVIEW_SUPER_RE = re.compile(
    r"^(\s*)invoke-super(?:/range)?\s*\{p0(?:\s*\.\.\s*p0)?\},\s*L[^\s;]+;->onDestroyView\(\)V\s*$"
)
DENSITY_RETURN_VOID_RE = re.compile(r"^(\s*)return-void\s*$")


def _single_home_super(lines, method_sig, super_re, label):
    start, end = method_bounds(lines, method_sig)
    if start is None or end is None:
        return None, f"{label} method not found"
    hits = [
        (k, m.group(1))
        for k in range(start + 1, end)
        if (m := super_re.match(lines[k]))
    ]
    if len(hits) != 1:
        return None, f"expected 1 invoke-super in {label}, found {len(hits)}"
    idx, indent = hits[0]
    clobbered = _first_param_clobber(lines, start, idx, {"p0"})
    if clobbered is not None:
        return None, f"parameter {clobbered} before invoke-super in {label}"
    return (idx, indent), None


def patch_density_home(base_dir, check_only):
    _root, path = find_smali_dir(base_dir, REL_HOME)
    if not path:
        return False, False, "HomeFragment.smali not found"
    lines = read_lines(path)
    if M_DENSITY_HOME in "".join(lines):
        return True, False, "already patched - skipped"
    if method_bounds(lines, GET_DENSITY_SIG)[0] is None:
        return False, False, "method getDensityReservation(Integer) not found in HomeFragment"

    # アンカー 1: setupHomeData 内の getDensityReservation 呼び出し直後
    sh_start, sh_end = method_bounds(lines, SETUP_HOME_DATA_SIG)
    if sh_start is None or sh_end is None:
        return False, False, "HomeFragment.setupHomeData(MenuForDayDTO) not found"
    sh_hits = [
        (k, m.group(1))
        for k in range(sh_start + 1, sh_end)
        if (m := GET_DENSITY_CALL_RE.match(lines[k]))
    ]
    if len(sh_hits) != 1:
        return False, False, (
            f"expected 1 getDensityReservation call in setupHomeData, found {len(sh_hits)}"
        )
    sh_idx, sh_indent = sh_hits[0]
    clobbered = _first_param_clobber(lines, sh_start, sh_idx, {"p0", "p1"})
    if clobbered is not None:
        return False, False, (
            f"parameter {clobbered} before getDensityReservation in HomeFragment.setupHomeData"
        )

    # アンカー 2: HomeFragment 全体で単一の displayDensity 呼び出し直後
    dd_hits = []
    cur_start = None
    for k, ln in enumerate(lines):
        if ln.startswith(".method"):
            cur_start = k
        elif ln.startswith(".end method"):
            cur_start = None
        elif cur_start is not None:
            m = DISPLAY_DENSITY_CALL_RE.match(ln)
            if m:
                locals_count = _method_locals(lines, cur_start)
                if locals_count is None:
                    return False, False, "register declaration missing in displayDensity caller"
                dd_hits.append((k, m.group(1), m.group(2), m.group(3), locals_count))
    if len(dd_hits) != 1:
        return False, False, (
            f"expected 1 displayDensity call in HomeFragment, found {len(dd_hits)}"
        )
    dd_idx, dd_indent, frag_reg, dto_reg, dd_locals = dd_hits[0]
    frag_abs = _abs_reg(frag_reg, dd_locals)
    dto_abs = _abs_reg(dto_reg, dd_locals)
    if frag_abs > INVOKE_STATIC_MAX_REG or dto_abs > INVOKE_STATIC_MAX_REG:
        if dto_abs != frag_abs + 1:
            return False, False, (
                f"non-contiguous displayDensity registers {frag_reg}(v{frag_abs}), "
                f"{dto_reg}(v{dto_abs})"
            )
        dd_invoke = (
            f"invoke-static/range {{{frag_reg} .. {dto_reg}}}, {PKG_DENSITY}->"
            f"onDensityDisplayed(Landroidx/fragment/app/Fragment;{DENSITY_DTO_DESC})V"
        )
    else:
        dd_invoke = (
            f"invoke-static {{{frag_reg}, {dto_reg}}}, {PKG_DENSITY}->"
            f"onDensityDisplayed(Landroidx/fragment/app/Fragment;{DENSITY_DTO_DESC})V"
        )

    # アンカー 3〜5: ライフサイクル（onStart / onStop / onDestroyView）
    onstart_pos, err = _single_home_super(
        lines, ".method public onStart()V", HOME_ONSTART_SUPER_RE, "HomeFragment.onStart"
    )
    if err:
        return False, False, err
    onstop_pos, err = _single_home_super(
        lines, ".method public onStop()V", HOME_ONSTOP_SUPER_RE, "HomeFragment.onStop"
    )
    if err:
        return False, False, err
    ondestroy_pos, err = _single_home_super(
        lines,
        ".method public onDestroyView()V",
        HOME_ONDESTROYVIEW_SUPER_RE,
        "HomeFragment.onDestroyView",
    )
    if err:
        return False, False, err

    if check_only:
        return True, False, "would inject PatchDensity hooks (5 sites) in HomeFragment [dry-run]"

    edits = [
        (
            sh_idx + 1,
            [
                f"{sh_indent}{M_DENSITY_HOME}\n",
                f"{sh_indent}invoke-static/range {{p0 .. p1}}, {PKG_DENSITY}->"
                f"onMenuUpdated(Landroidx/fragment/app/Fragment;{DTO_DESC})V\n",
            ],
        ),
        (
            dd_idx + 1,
            [
                f"{dd_indent}{M_DENSITY_HOME} (display)\n",
                f"{dd_indent}{dd_invoke}\n",
            ],
        ),
        (
            onstart_pos[0] + 1,
            [
                f"{onstart_pos[1]}{M_DENSITY_HOME} (onStart)\n",
                f"{onstart_pos[1]}invoke-static/range {{p0 .. p0}}, {PKG_DENSITY}->"
                f"onHomeStart(Landroidx/fragment/app/Fragment;)V\n",
            ],
        ),
        (
            onstop_pos[0] + 1,
            [
                f"{onstop_pos[1]}{M_DENSITY_HOME} (onStop)\n",
                f"{onstop_pos[1]}invoke-static/range {{p0 .. p0}}, {PKG_DENSITY}->"
                f"onHomeStop(Landroidx/fragment/app/Fragment;)V\n",
            ],
        ),
        (
            ondestroy_pos[0],
            [
                f"{ondestroy_pos[1]}{M_DENSITY_HOME} (onDestroyView)\n",
                f"{ondestroy_pos[1]}invoke-static/range {{p0 .. p0}}, {PKG_DENSITY}->"
                f"onHomeDestroyView(Landroidx/fragment/app/Fragment;)V\n",
            ],
        ),
    ]
    for insert_at, snippet in sorted(edits, key=lambda x: x[0], reverse=True):
        lines[insert_at:insert_at] = snippet

    write_lines(path, lines)
    return True, True, "injected PatchDensity hooks (5 sites) in HomeFragment"


def patch_density_failure(base_dir, check_only):
    _root, path = find_smali_dir(base_dir, REL_DENSITY_CONSUMER)
    if not path:
        return False, False, "HomeModelView$getDensityReservation$1.smali not found"
    lines = read_lines(path)
    if M_DENSITY_FAILURE in "".join(lines):
        return True, False, "already patched - skipped"
    start, end = method_bounds(lines, ".method public onFailure(Ljava/lang/Throwable;)V")
    if start is None or end is None:
        return False, False, "onFailure(Throwable) not found in density consumer"
    rets = [
        (k, m.group(1))
        for k in range(start + 1, end)
        if (m := DENSITY_RETURN_VOID_RE.match(lines[k]))
    ]
    if len(rets) != 1:
        return False, False, f"expected 1 return-void in onFailure, found {len(rets)}"
    ret_idx, indent = rets[0]
    clobbered = _first_param_clobber(lines, start, ret_idx, {"p1"})
    if clobbered is not None:
        return False, False, f"parameter {clobbered} before return-void in density onFailure"
    if check_only:
        return True, False, "would inject PatchDensity.onDensityFailure [dry-run]"
    lines[ret_idx:ret_idx] = [
        f"{indent}{M_DENSITY_FAILURE}\n",
        f"{indent}invoke-static/range {{p1 .. p1}}, {PKG_DENSITY}->"
        f"onDensityFailure(Ljava/lang/Throwable;)V\n",
    ]
    write_lines(path, lines)
    return True, True, "injected PatchDensity.onDensityFailure"


# ---- driver ----------------------------------------------------------------

# (名前, 関数, 対象クラスの相対 smali パス)。
# 3 要素目は「変更された shard を特定する」ために使う: パッチ適用後に
# find_smali_dir で解決した shard 名が、再アセンブルすべき dex を示す。
# assets はヘルパーを AlertUtils と同じ shard に置くため REL_ALERTUTILS を使う。
PATCHES = [
    ("assets", patch_assets, REL_ALERTUTILS),
    ("toast", patch_alertutils, REL_ALERTUTILS),
    ("init", patch_myapplication, REL_MYAPP),
    ("loading", patch_frameloading, REL_LOADING),
    ("interceptor", patch_appmodule, REL_APPMODULE),
    ("checkin-bypass", patch_checkin_bypass, REL_APPMODULE),
    ("menu", patch_menufragment, REL_MENU),
    ("nav", patch_maintabhost, REL_TABHOST),
    ("checkin", patch_homefragment_checkin, REL_HOME),
    ("checkin-auto", patch_homefragment_autocheckin, REL_HOME),
    ("pushlog", patch_pushlog, REL_FCM),
    ("force-update", patch_forceupdate, REL_MAINACTIVITY),
    ("theme-utils", patch_themeutils, REL_THEMEUTILS),
    ("theme-dialog", patch_changecolordialog, REL_CHANGECOLORDIALOG),
    ("theme-notice", patch_noticefragment_theme, REL_NOTICE),
    ("splash", patch_splash, REL_SPLASH),
    ("open-checkin-intent", patch_opencheckin_intent, REL_MAINACTIVITY),
    ("open-checkin-menu", patch_opencheckin_menu, REL_HOME),
    ("webview-dark-notice", patch_webview_dark_notice, REL_NOTICE_DETAIL),
    ("webview-dark-frag", patch_webview_dark_frag, REL_WEBVIEW_FRAG),
    ("webview-back", patch_webview_back, REL_BACKPRESS),
    ("force-update-throttle", patch_forceupdate_throttle, REL_MAINACTIVITY),
    ("delay-overnight", patch_delay_overnight, REL_OVERNIGHT_SCROLL),
    ("delay-meal", patch_delay_meal, REL_MEAL_PAGE),
    ("notice-text", patch_notice_text, REL_NOTICE_DETAIL),
    ("pdf-share-notice", patch_pdf_share_notice, REL_PDF_DOWNLOAD),
    ("pdf-share-emergency", patch_pdf_share_emergency, REL_EMERGENCY_PDF),
    ("start-tab", patch_start_tab, REL_TABHOST),
    ("message-draft", patch_message_draft, REL_MESSAGE_DETAIL),
    ("message-poll", patch_message_poll, REL_MESSAGE_DETAIL),
    ("density-home", patch_density_home, REL_HOME),
    ("density-failure", patch_density_failure, REL_DENSITY_CONSUMER),
]


def main():
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument("base_dir", help="baksmali 展開済みディレクトリ")
    ap.add_argument(
        "--check",
        action="store_true",
        help="dry-run: パッチ可否のみ判定、ファイルを書かない",
    )
    ap.add_argument(
        "--changed-out",
        help="実際に変更した shard 名(改行区切り)を書き出すファイル。"
        "patch_apk が再アセンブル対象 dex を絞るために使う。",
    )
    args = ap.parse_args()
    check_only = args.check
    base_dir = args.base_dir
    mode = "CHECK" if check_only else "PATCH"
    if not os.path.isdir(base_dir):
        ap.error(f"not a directory: {base_dir}")

    failed = False
    changed_shards = set()
    for name, fn, rel in PATCHES:
        try:
            ok, changed, msg = fn(base_dir, check_only)
        except Exception as e:  # noqa: BLE001
            ok, changed, msg = False, False, f"exception: {e}"
        tag = "OK " if ok else "FAIL"
        stream = sys.stdout if ok else sys.stderr
        print(f"{tag} [{mode}] [{name}] {msg}", file=stream)
        if not ok:
            failed = True
            continue
        # 実際にファイルを書き換えたパッチの shard を再アセンブル対象に記録する。
        if changed and not check_only:
            root, _ = find_smali_dir(base_dir, rel)
            if root:
                changed_shards.add(os.path.basename(root))

    if args.changed_out and not check_only:
        with open(args.changed_out, "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(sorted(changed_shards)))

    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
