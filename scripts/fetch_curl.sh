#!/bin/bash
# 用 curl 批量拉取新浪 K 线，输出 JSONL 格式：code<TAB>json数组
# 用法：bash scripts/fetch_curl.sh
# 前置：输出目录 output/ 下需存在 missing_codes.txt（每行一个股票代码，如 sh.600613）

set -e

# 切到项目根目录（脚本所在目录的上级）
cd "$(dirname "$0")/.."

mkdir -p output
out=output/missing_data.jsonl
: > "$out"

if [ ! -f output/missing_codes.txt ]; then
  echo "缺少 output/missing_codes.txt，请先生成待补代码列表" >&2
  exit 1
fi

total=$(wc -l < output/missing_codes.txt)
i=0

while IFS= read -r code; do
  sym="${code//./}"   # sh.600613 -> sh600613
  json=$(curl -s --max-time 15 "https://quotes.sina.cn/cn/api/json_v2.php/CN_MarketDataService.getKLineData?symbol=${sym}&scale=240&ma=no&datalen=10")
  printf '%s\t%s\n' "$code" "$json" >> "$out"
  i=$((i+1))
  if [ $((i % 100)) -eq 0 ]; then
    echo "进度 $i/$total 只" >&2
  fi
  sleep 0.2
done < output/missing_codes.txt

echo "拉取完成: $i 只" >&2
