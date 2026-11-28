#!/usr/bin/env bash
# 28/11 ~19:50 (duyệt ~193k): commit 76ca674 (CRITIC + PAL giảm HR), 1 lượt × 277 mỗi cấu hình: full, baseline_no_memory, kg0 — chạy song song. Shard chạm trần thì tự chạy bù 1 lần.
MAIN=/d/Sudo_Code/Harness_Agent/Code
. $MAIN/runs/improve_1128/env.inc
PY=C:/Users/GIGA/anaconda3/envs/nlp_env/python.exe
SC=$MAIN/runs/m1_final28_1128/scen_all
shard() {  # $1=dir $2=cfg $3=file $4=scenarios dir $5..=ids
  local D=$1 cfg=$2 f=$3 sdir=$4; shift 4
  mkdir -p $D
  [ -f $D/part.jsonl ] && { cat $D/part.jsonl >> $D/$f; rm $D/part.jsonl; mv $D/console_part.txt $D/console.txt; }  # máy tắt giữa chừng: gộp phần dở
  if [ -f $D/$f ] && grep -q "chi phí LLM tích lũy" $D/console.txt 2>/dev/null; then return; fi
  local miss=$($PY $MAIN/scripts/resume_shard.py $D/$f "$@")
  [ -z "$miss" ] && return
  $PY run_eval.py --scenarios $sdir --config $cfg --out $D/part.jsonl --seed 42 --no-report --max-cost-vnd 22000 --only $miss > $D/console_part.txt 2>&1
  echo "  $D part exit $?" >> $ST
  cat $D/part.jsonl >> $D/$f && rm $D/part.jsonl && mv $D/console_part.txt $D/console.txt
}
R=$MAIN/runs/m1_final30_1128; ST=$R/status.txt
cd /d/Sudo_Code/Harness_Agent/wt_final_1128
one() {  # $1=tên $2=config $3=file  (kg0 đặt KB_SUPPLEMENT=off trước khi gọi)
  local D=$R/$1
  echo "$1 start $(date '+%F %T')" >> $ST
  for pass in 1 2; do
    shard $D/sample $2 $3 BTC-Data-Vong1-TEAMS/test_set/public_sample $(ls BTC-Data-Vong1-TEAMS/test_set/public_sample/*.json | xargs -n1 basename | sed 's/\.json$//')
    for i in 1 2 3; do shard $D/s$i $2 $3 BTC-Data-Vong1-TEAMS/test_set/team_eval $(cat $MAIN/runs/m1_final3/shard$i.ids); done
  done
  cat $D/sample/$3 $D/s1/$3 $D/s2/$3 $D/s3/$3 > $D/$3
  echo "$1 done $(date '+%F %T')" >> $ST
}
# 20:20: 3 lượt song song làm sập máy (3 bộ reranker GPU > 8 GB, mcp-memory treo TimeoutError) → full ‖ baseline, kg0 chạy sau full
( one full full full.jsonl; export KB_SUPPLEMENT=off; one kg0 full full.jsonl ) &
( one baseline baseline_no_memory baseline.jsonl ) &
wait
SC=$MAIN/runs/m1_final28_1128/scen_277
$PY $MAIN/BTC-Data-Vong1-TEAMS/eval/reference_eval.py --scenarios $SC --trace $R/full/full.jsonl --baseline $R/baseline/baseline.jsonl --out $R/report277_vs_baseline.json > $R/report277_vs_baseline.txt 2>&1
$PY $MAIN/BTC-Data-Vong1-TEAMS/eval/reference_eval.py --scenarios $SC --trace $R/kg0/full.jsonl --out $R/kg0/report277.json > $R/kg0/report277.txt 2>&1
echo "ALL DONE $(date '+%F %T')" >> $ST
