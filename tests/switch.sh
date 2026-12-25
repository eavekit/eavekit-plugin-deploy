#!/bin/sh
# 和网站仓库里真的那个一样的规矩，只是文件夹从 SITE 来
set -eu
cd "$SITE"
mkdir -p all
use() { ln -sfn "$1" next && mv -T next now && echo "现在是 $1"; }
case $1 in
  up)
    id=$(date +%Y%m%d-%H%M%S-%N) part=all/.part-$id
    mkdir "$part"
    tar -xzf - -C "$part" --no-same-owner
    [ -s "$part/index.html" ] && [ -s "$part/404.html" ] || { echo '包不完整，没有换'; exit 1; }
    mv -T "$part" "all/$id"; use "all/$id" ;;
  back)
    bad=$(readlink now)
    old=$(ls -d all/* | awk -v bad="$bad" '$0 == bad { exit } { last = $0 } END { print last }')
    [ -n "$old" ] || { echo '没有更早的了'; exit 1; }
    use "$old"; mv -T "$bad" "all/.back-${bad#all/}" ;;
esac
