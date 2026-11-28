"""Hậu xử lý ASR cho cuộc gọi trực tiếp: chữ thường, ITN, tên catalog, size — không đổi bộ luật ASR đã khóa."""
import unittest

from tests import _helpers  # noqa: F401

from src.channels.live_asr import clean_live_transcript


class LiveAsrTest(unittest.TestCase):
    def test_cases(self):
        cases = {
            "CHO CHỊ HỎI AI PUA Y CÒN HÀNG KHÔNG": "cho chị hỏi AirPure Y còn hàng không",
            "GIÀY CHẠY BỘ RAN LAI MỘT SAI BỐN MƯƠI HAI": "giày chạy bộ RunLite 1 size 42",
            "RAN LAI HAI PRO SAI BA TÁM MÀU ĐEN": "RunLite 2 Pro size 38 màu đen",
            "MÁY LỌC NƯỚC KA RÔ PHI CHÍN LÕI GIÁ BAO NHIÊU": "máy lọc nước Karofi 9 lõi giá bao nhiêu",
            "TƯ VẤN MÁY LỌC KHÔNG KHÍ CHO PHÒNG HAI MƯƠI LĂM MÉT VUÔNG GIÁ DƯỚI NĂM TRIỆU":
                "tư vấn máy lọc không khí cho phòng 25 mét vuông giá dưới 5.000.000",
            "SỐ CỦA EM LÀ KHÔNG CHÍN BA TÁM SÁU MỘT MỘT TÁM HAI NĂM": "số của em là 0938611825",
            "EM NÓI SAI RỒI": "em nói sai rồi",
            "CHỊ CHỜ CHÚT NHÉ EM": "chị chờ chút nhé em",
        }
        for raw, want in cases.items():
            self.assertEqual(clean_live_transcript(raw, "0900000000"), want, raw)
        self.assertEqual(clean_live_transcript("", "0900000000"), "")


if __name__ == "__main__":
    unittest.main()
