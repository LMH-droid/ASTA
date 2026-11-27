#!/bin/bash
# 断点续拉：在 fetch_curl.sh 中断后继续拉取剩余代码
# 前置：output/ 下需存在 missing_codes_remain.txt（每行一个股票代码）

set -e

cd "$(dirname "$0")/.."

mkdir -p output
out=output/missing_data.jsonl

if [ ! -f output/missing_codes_remain.txt ]; then
  echo "缺少 output/missing_codes_remain.txt，无需续拉" >&2
  exit 1
fi

total=$(wc -l < output/missing_codes_remain.txt)
i=0

while IFS= read -r code; do
  sym="${code//./}"
  json=$(curl -s --max-time 15 "https://quotes.sina.cn/cn/api/json_v2.php/CN_MarketDataService.getKLineData?symbol=${sym}&scale=240&ma=no&datalen=10")
  printf '%s\t%s\n' "$code" "$json" >> "$out"
  i=$((i+1))
  if [ $((i % 50)) -eq 0 ]; then
    echo "进度 $i/$total" >&2
  fi
  sleep 0.1
done < output/missing_codes_remain.txt

echo "续拉完成: $i" >&2
