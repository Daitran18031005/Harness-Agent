import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
from classify_hard_groups import loose_say  # noqa: E402


def test_loose_say_khop_khi_dao_tu():
    assert loose_say(" thông tin của khách được bảo mật ", "bảo mật thông tin")


def test_loose_say_khong_khop_khi_khac_noi_dung():
    assert not loose_say(" em gửi anh bảng giá sản phẩm ", "bảo mật thông tin")
