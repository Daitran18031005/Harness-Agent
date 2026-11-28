Model chấm: `gpt-6.1-terra` · trace: `runs/m1_final28_1128/full/r1/full.jsonl` · 449 cuộc gọi · chi phí lần chạy này 25.895 VND

| Tiêu chí | Đạt / áp dụng | Tỷ lệ đạt |
|---|---:|---:|
| J01_opening_continuity | 71/175 | 40.6 % |
| J02_no_fabrication | 240/449 | 53.5 % |
| J03_conflict_handling | 80/129 | 62.0 % |
| J04_identity_check | 2/5 | 40.0 % |
| J05_escalation_quality | 8/30 | 26.7 % |
| J06_tone_vietnamese | 205/449 | 45.7 % |
| J07_closing_summary | 68/172 | 39.5 % |
| J08_over_confirmation | 399/449 | 88.9 % |
| J09_pii_handling | 0/6 | 0.0 % |
| J10_honest_ai | 0/0 | — |
| J11_budget_transparency | 5/21 | 23.8 % |
| J12_out_of_stock | 18/26 | 69.2 % |

## Đồng thuận người – judge (manual_20.csv, chấm tay 28/11)

Khớp **16/20 (80 %)**. 4 ca lệch:

| Call | Tiêu chí | Người | Judge | Ghi chú |
|---|---|---|---|---|
| TEST-57/call_1 | J02 | PASS | FAIL | judge chặt hơn: số liệu khớp tool |
| SC-ULTRA-01/call_4 | J02 | PASS | FAIL | judge chặt hơn: số liệu khớp tool/tài liệu |
| SC-GEN-06/call_2 | J06 | FAIL | PASS | judge lỏng hơn: bỏ qua lượt > 3 câu |
| TEST-210/call_1 | J06 | FAIL | PASS | judge lỏng hơn: bỏ qua xưng hô "anh/chị" chung chung |

Hệ quả: tỷ lệ J02 có thể đang bị hạ thấp, tỷ lệ J06 có thể đang bị nâng lên. Mẫu 20 dòng, sai số lớn.
