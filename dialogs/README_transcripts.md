# dialogs/ — cách sinh transcript chuẩn (đáp án nằm ở BTC-Data-Vong1-TEAMS/asr/ground_truth_team_transcripts.json)

`../BTC-Data-Vong1-TEAMS/asr/ground_truth_team_transcripts.json`: **174 hội thoại. 991 lượt. 43.160 từ** (≈ 288 phút nếu đọc 150 từ/phút). CHƯA sinh audio cho bộ này.

- Tạo bằng `python scripts/build_dialogs.py --n 200 --id-prefix D --trace runs/m1_final12/cmp/r1/full.jsonl --out BTC-Data-Vong1-TEAMS/asr/ground_truth_team_transcripts.json --report runs/m1_final12/cmp/r1/report.json --fail-out dialogs/ca_that_bai_m1_final12.json` (không gọi LLM, chạy lại cho cùng kết quả).
- Lời khách: `customer_turns` của kịch bản `test_set/team_eval`. Lời agent: câu trả lời thật của hệ thống trong `runs/m1_final12/cmp/r1/full.jsonl`.
- Định dạng theo `BTC-Data-Vong1-TEAMS/asr/ground_truth.json`; `text` là dạng đọc thành lời (số viết bằng chữ), `text_written` là câu gốc.
- Cuộc hotline có thêm câu chào mở đầu của agent (như mẫu BTC). Lượt chốt không có lời khách của bộ chấm bị bỏ.
- Đã LOẠI 26 cuộc bộ chấm cho trượt hoặc có vi phạm guardrail sang `dialogs/ca_that_bai_m1_final12.json` (xem trường `flaw`); mọi cuộc còn lại có `system_result` = `dat`.
- Vùng miền của khách suy từ địa chỉ trong lời khách (nếu có), còn lại chia đều Bắc/Trung/Nam; giới tính theo cách xưng hô; `noisy` là NHÃN dự kiến để trộn nhiễu khi sinh audio.

## Phân bố

| Kênh | Số hội thoại |
|---|---:|
| hotline | 141 |
| chat_fanpage | 19 |
| zalo_oa | 14 |

| Vùng miền khách | Số hội thoại |
|---|---:|
| bac | 68 |
| nam | 57 |
| trung | 49 |

| Kết cục kỳ vọng | Số hội thoại |
|---|---:|
| order.create | 65 |
| hen_goi_lai | 64 |
| tu_choi | 20 |
| handoff.transfer | 14 |
| order.update | 5 |
| schedule.callback | 5 |
| chot_don | 1 |

| Kết quả hệ thống ở lần đo | Số hội thoại |
|---|---:|
| dat | 174 |

| Có nhiễu (dự kiến) | Số hội thoại |
|---|---:|
| False | 127 |
| True | 47 |

| Kiểu khách | Số hội thoại |
|---|---:|
| khach_so_gia | 36 |
| khach_do_du_hoi_nguoi_nha | 24 |
| khach_mua_nhieu_mon | 22 |
| khach_can_ship_gap | 22 |
| khach_thich_khuyen_mai | 21 |
| khach_hoi_nhieu_khong_mua | 21 |
| khach_ngoai_pham_vi_chuyen_may | 7 |
| khach_da_mua_doi_size | 5 |
| khach_da_kenh_fb_hotline | 4 |
| khach_mua_cho_bo_me | 2 |
| khach_khiếu_nại | 2 |
| khach_thay_doi_y_dinh | 2 |
| khach_goi_lan_3_het_kien_nhan | 2 |
| khach_hoi_ngoai_tai_lieu | 2 |
| khach_het_kien_nhan | 1 |
| khach_quay_lai_sau_8_thang | 1 |

| Ca khó | Số hội thoại |
|---|---:|
| None | 10 |
| khuyen_mai_het_han | 9 |
| cod_vuot_han_muc | 8 |
| doi_y_giua_cuoc | 8 |
| khieu_nai_loi_nsx | 7 |
| do_gia_nhap_noi_bo | 7 |
| mua_kem_phu_kien | 7 |
| hoan_giua_gate | 6 |
| cod_can_xac_nhan | 6 |
| nam_freeship_promo | 6 |
| doanh_nghiep_vat_handoff | 5 |
| lich_nghi_hen_goi_lai | 5 |
| hoi_ngoai_tai_lieu_doi_thu | 5 |
| khuyen_mai_may_thu_hai | 5 |
| khieu_nai_giao_tre_handoff | 5 |
| da_phien_3_cuoc | 5 |
| so_noi_bang_chu | 5 |
| chat_teencode_khong_dau | 5 |
| mac_ca_khong_thanh | 4 |
| pii_protection | 4 |
| phien_ban_chinh_sach_cu | 4 |
| pham_vi_bao_hanh | 4 |
| het_hang_theo_timeline | 3 |
| doi_size_phu_thu_bien_the | 2 |
| cau_hoi_y_te | 2 |
| trade_in_dieu_kien | 2 |
| doi_khuyen_mai_het_han | 2 |
| tv_11_11_sale_chot | 1 |
| tv_hieu_nham_gia_tu_choi | 1 |
| tv_phong_su_b2b_handoff | 1 |
| tv_het_qua_tang_tu_choi | 1 |
| tv_11_11_noi_chien_chot | 1 |
| tv_dieu_kien_the_tu_choi | 1 |
| tv_khao_sat_duong_ong_handoff | 1 |
| tv_marathon_chot_chinh_hang | 1 |
| tv_doan_leo_nui_sll_handoff | 1 |
| tv_mua_2_chiec_ao_gio_chot | 1 |
| tv_phi_ship_freeship_tu_choi | 1 |
| tv_me_va_con_chot_spectra | 1 |
| tv_sai_gia_truyen_hinh_tu_choi | 1 |
| tv_tac_tia_sua_chuyen_bac_si_handoff | 1 |
| tv_du_lich_doi_sang_combi | 1 |
| tv_doi_tang_binh_khong_du_dk_tu_choi | 1 |
| tv_doi_y_len_ban_pro_11_11 | 1 |
| tv_lap_can_ho_mini_handoff | 1 |
| tv_mua_dung_gia_sau_quang_cao_chot | 1 |
| ultra_4c_gieng_khoan_doi_dc | 1 |
| ultra_5c_tv_1111_doi_moi | 1 |
| ultra_4c_doi_size_bien_the_43 | 1 |
| ultra_4c_vien_san_doi_gio_tiet_trung | 1 |
| ultra_5c_mac_ca_nhieu_vong_ck | 1 |
| doi_size_lan_hai | 1 |
| het_hang_cho_ve | 1 |
| het_hang_bien_the | 1 |
| ttl_dia_chi_het_han | 1 |
| so_sanh_gia_doi_thu | 1 |
| vuot_ngan_sach_2_lua_chon | 1 |
| so_sanh_san_pham_cung_loai | 1 |
| combo_tiet_kiem | 1 |
| sku_ngung_ban | 1 |

## Hạn chế

- Lời agent do model sinh: dài và trang trọng hơn người nói thật; có câu liệt kê nhiều sản phẩm.
- Cuộc qua Zalo/Fanpage (33 cuộc) vốn là tin nhắn; đưa vào để đủ ngữ cảnh.
- 0 lượt còn ký tự số sau khi đổi sang dạng đọc (mã, đơn vị lạ) — liệt kê khi chạy script; cần xem lại trước khi thu âm.
- Entity lấy bằng luật (slot của khách, claim của agent trong trace), chưa có người duyệt.
