#!/usr/bin/env bash
# Nối lại launch.sh (28/11 14:5x): shard r1/s1 chạm trần 20.000 (chi phí/shard nay ~20k) → trần shard 22.000; shard dở thì bỏ kịch bản cuối và chạy bù phần thiếu.
# Tổng vẫn trong mức duyệt ~357k (6 lượt × ~60k). Sau full+baseline chạy luôn A (không cơ chế) của so sánh cải tiến; bỏ C để kịp hạn 23:59.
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
run_cfg() {  # $1=root $2=cfg $3=file $4=worktree
  local root=$1 cfg=$2 f=$3; cd $4
  for run in r1 r2 r3; do
    grep -q "$cfg $run done" $ST && continue
    D=$root/$run; echo "$cfg $run start $(date '+%F %T')" >> $ST
    shard $D/sample $cfg $f BTC-Data-Vong1-TEAMS/test_set/public_sample $(ls BTC-Data-Vong1-TEAMS/test_set/public_sample/*.json | xargs -n1 basename | sed 's/\.json$//')
    for i in 1 2 3; do shard $D/s$i $cfg $f BTC-Data-Vong1-TEAMS/test_set/team_eval $(cat $MAIN/runs/m1_final3/shard$i.ids); done
    cat $D/sample/$f $D/s1/$f $D/s2/$f $D/s3/$f > $D/$f
    echo "$cfg $run done $(date '+%F %T')" >> $ST
  done
}
R=$MAIN/runs/m1_final28_1128; ST=$R/status.txt
run_cfg $R/full full full.jsonl /d/Sudo_Code/Harness_Agent/wt_m1_final19
for r in r1 r2 r3; do mkdir -p $R/cmp/$r; cp $R/full/$r/full.jsonl $R/cmp/$r/; $PY $MAIN/BTC-Data-Vong1-TEAMS/eval/reference_eval.py --scenarios $SC --trace $R/cmp/$r/full.jsonl --out $R/cmp/$r/report.json > $R/cmp/$r/report.txt 2>&1; done
run_cfg $R/baseline_no_memory baseline_no_memory baseline.jsonl /d/Sudo_Code/Harness_Agent/wt_m1_final19
for r in r1 r2 r3; do cp $R/baseline_no_memory/$r/baseline.jsonl $R/cmp/$r/; $PY $MAIN/BTC-Data-Vong1-TEAMS/eval/reference_eval.py --scenarios $SC --trace $R/cmp/$r/full.jsonl --baseline $R/cmp/$r/baseline.jsonl --out $R/cmp/$r/report_vs_baseline.json > $R/cmp/$r/report_vs_baseline.txt 2>&1; done
echo "ALL DONE $(date '+%F %T')" >> $ST
I=$MAIN/runs/improve_1128; ST=$I/status.txt; export KB_SUPPLEMENT=off LESSONS=off
run_cfg $I/A full full.jsonl /d/Sudo_Code/Harness_Agent/wt_improve_1128
for r in r1 r2 r3; do $PY $MAIN/BTC-Data-Vong1-TEAMS/eval/reference_eval.py --scenarios $SC --trace $I/A/$r/full.jsonl --out $I/A/$r/report.json > $I/A/$r/report.txt 2>&1; done
echo "ALL DONE $(date '+%F %T')" >> $ST
