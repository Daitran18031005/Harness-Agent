#!/usr/bin/env bash
# Judge M2 (duyệt 28/11 ~350k): gpt-6.1-terra chấm trace full lượt 1, 3 lần chấm độc lập (s1–s3), trần 116.000 VND mỗi lần → ≤ 348.000.
cd /d/Sudo_Code/Harness_Agent/Code
R=runs/m1_final28_1128
until grep -q "full r1 done" $R/status.txt; do sleep 60; done
export PYTHONIOENCODING=utf-8 PYTHONUTF8=1 LLM_SERVICE_TIER=
PY=C:/Users/GIGA/anaconda3/envs/nlp_env/python.exe
for s in s1 s2 s3; do
  $PY scripts/llm_judge.py judge --trace $R/full/r1/full.jsonl --scenarios $R/scen_all --out $R/judge/$s --model gpt-6.1-terra --max-cost-vnd 116000 > $R/judge_$s.txt 2>&1
  echo "judge $s exit $? $(date '+%F %T')" >> $R/status.txt
done
