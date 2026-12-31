#!/bin/sh
# 在网站的服务器上每分钟跑一次：后台留了条子，就换上新网站或退回上一版。没有条子就只记下现在是哪一版。
# 用法：asked.sh 后台放条子的文件夹 写结果的文件夹 网站的文件夹 换版本的命令
# 换版本的命令要认得 up（从标准输入收 tar.gz）和 back，网站的文件夹里 now 指着正在用的那一版。
# 条子由后台写，不能信：只认固定的写法，用文件夹主人的身份去读，读不到别的文件。
set -eu
MOST=300000000
out=$1 status=$2 site=$3 switch=$4
umask 022
exec 9> "$status/.lock"
flock -n 9 || exit 0

tell() { cat > "$status/$1.part" && mv -f "$status/$1.part" "$status/$1"; }
place() { now=$(readlink "$site/now" || true); [ "$now" = "$(cat "$status/now" 2>/dev/null || true)" ] || echo "$now" | tell now; }

place
[ -f "$out/ask" ] || exit 0
who=$(stat -c %u "$out") group=$(stat -c %g "$out")
[ "$who" != 0 ] || { echo "$out 的所有者不能是 root，应为后台使用的账号" >&2; exit 1; }
as() { if [ "$(id -u)" = 0 ]; then timeout 120 setpriv --reuid="$who" --regid="$group" --clear-groups "$@"; else timeout 120 "$@"; fi; }
# 改名拿走，拿到了才做。后台等太久会把条子收回去，那样这里就拿不到，不会一边说没成一边又换了
as mv -T "$out/ask" "$out/taken" 2>/dev/null || exit 0
ask=$(as head -c 200 "$out/taken" | head -n 1)

set -f
# shellcheck disable=SC2086
set -- $ask
what=${1:-} job=${2:-} file=${3:-}
hex() { case $1 in *[!0-9a-f]*) return 1 ;; esac; [ ${#1} = "$2" ]; }
hex "$job" 12 || exit 0

# 包也不能信：先用后台的身份抄一份到它改不了的地方，查过再交给换版本的命令。只收普通文件和文件夹，不收链接和带特殊权限位的
pack=$status/.pack
trap 'rm -f "$pack"' EXIT
check() {
  hex "${file%.tar.gz}" 40 && [ "$file" = "${file%.tar.gz}.tar.gz" ] || { echo '请求无法识别'; return 1; }
  (umask 077; as head -c $((MOST + 1)) "$out/$file" > "$pack") || { echo '无法读取安装包'; return 1; }
  [ "$(stat -c %s "$pack")" -le "$MOST" ] || { echo '安装包过大，未更新'; return 1; }
  # 用户名里能带空格，会把大小那一列挤开，所以只列编号
  timeout 120 tar --numeric-owner -tvzf "$pack" > "$pack.list" 2>/dev/null || { rm -f "$pack.list"; echo '无法打开安装包，文件可能已损坏'; return 1; }
  awk -v most=$((MOST * 5)) '!/^[-d][-r][-w][-x][-r][-w][-x][-r][-w][-x] / { bad = 1 } { n += $3 } END { exit bad || n > most }' "$pack.list" || { rm -f "$pack.list"; echo '安装包包含不允许的文件或解压后过大，未更新'; return 1; }
  rm -f "$pack.list"
}
if said=$(
  exec 2>&1
  case $what in
    up) check && "$switch" up < "$pack" ;;
    back) "$switch" back ;;
    *) echo '请求无法识别'; exit 1 ;;
  esac
); then good=ok; else good=bad; fi
place
printf '%s %s\n%s\n' "$job" "$good" "$(printf %s "$said" | tail -n 3)" | tell answer
