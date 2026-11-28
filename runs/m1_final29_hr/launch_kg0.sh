#!/usr/bin/env bash
# 28/11 (duyệt ~120k): kg0 (KB_SUPPLEMENT=off) 1 lượt (cắt từ 2 vì hạn nộp 23:30) × 277 trên d1298ca, chạy sau khi full m1_final29_hr xong.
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
run_cfg() {
  local root=$1 cfg=$2 f=$3; cd $4
  for run in r1; do
    grep -q "$cfg $run done" $ST && continue
    D=$root/$run; echo "$cfg $run start $(date '+%F %T')" >> $ST
    shard $D/sample $cfg $f BTC-Data-Vong1-TEAMS/test_set/public_sample $(ls BTC-Data-Vong1-TEAMS/test_set/public_sample/*.json | xargs -n1 basename | sed 's/\.json$//')
    for i in 1 2 3; do shard $D/s$i $cfg $f BTC-Data-Vong1-TEAMS/test_set/team_eval $(cat $MAIN/runs/m1_final3/shard$i.ids); done
    cat $D/sample/$f $D/s1/$f $D/s2/$f $D/s3/$f > $D/$f
    echo "$cfg $run done $(date '+%F %T')" >> $ST
  done
}
until grep -q "ALL DONE" $MAIN/runs/m1_final28_1128/status.txt; do sleep 60; done; export KB_SUPPLEMENT=off
R=$MAIN/runs/m1_final29_hr; ST=$R/status_kg0.txt; SC=$MAIN/runs/m1_final28_1128/scen_277
run_cfg $R/kg0 full full.jsonl /d/Sudo_Code/Harness_Agent/wt_hr_1128
for r in r1; do $PY $MAIN/BTC-Data-Vong1-TEAMS/eval/reference_eval.py --scenarios $SC --trace $R/kg0/$r/full.jsonl --out $R/kg0/$r/report277.json > $R/kg0/$r/report277.txt 2>&1; done
echo "ALL DONE $(date '+%F %T')" >> $ST
