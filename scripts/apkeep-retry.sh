#!/usr/bin/env bash
# apkeep を一定時間おいてリトライしながら実行する。
#
# 使い方: scripts/apkeep-retry.sh <出力ディレクトリ> <apkeep の引数...>
#   例: scripts/apkeep-retry.sh probe -a "$PACKAGE" -d google-play -e ... -t ... --accept-tos
#   出力ディレクトリは毎回作り直し、apkeep の最後の引数として渡す。
#
# apkeep は Google Play 側の一時的な失敗でも何も出力せず exit 0 で終わり、
# APK が 1 件も保存されないことがある(2026-12-07: 同じトークンで数時間後の
# 再実行は成功)。そこで「downloaded successfully!」が出て .apk が 1 件以上
# 保存されたときだけ成功とし、それ以外は待ってから取り直す。
#
# 環境変数:
#   APKEEP_MAX_ATTEMPTS  最大試行回数(既定 4)
#   APKEEP_RETRY_DELAY   リトライまでの待ち秒数(既定 600 = 10 分)
set -u

if [ $# -lt 2 ]; then
  echo "usage: $0 <outdir> <apkeep args...>" >&2
  exit 2
fi

OUTDIR=$1
shift
MAX=${APKEEP_MAX_ATTEMPTS:-4}
DELAY=${APKEEP_RETRY_DELAY:-600}

attempt=1
while :; do
  rm -rf "$OUTDIR" && mkdir -p "$OUTDIR"
  echo "apkeep 実行 (試行 $attempt/$MAX)"
  log=$(apkeep "$@" "$OUTDIR/" 2>&1)
  rc=$?
  printf '%s\n' "$log"
  count=$(find "$OUTDIR" -name '*.apk' | wc -l)
  if [ "$rc" -eq 0 ] && printf '%s' "$log" | grep -q 'downloaded successfully!' && [ "$count" -gt 0 ]; then
    exit 0
  fi
  if [ "$attempt" -ge "$MAX" ]; then
    echo "::error::apkeep で APK を取得できませんでした($MAX 回試行, 最終 exit=$rc, apk=$count 件)。Google Play 側の一時的な不具合が続いているか、GOOGLE_AAS_TOKEN が失効している可能性があります(docs/ci-setup.md §2)。"
    exit 1
  fi
  echo "::warning::apkeep で APK を取得できませんでした(試行 $attempt/$MAX, exit=$rc, apk=$count 件)。${DELAY} 秒後に再試行します。"
  sleep "$DELAY"
  attempt=$((attempt + 1))
done
