"""Lượt chạy trước (cuộc gọi thoại, bước A — docs/TTFA_P95_CUOC_GOI_2026-11-28.md).

Trang gọi gửi âm thanh khi khách vừa im ~200 ms (chưa chốt hết câu, VAD chốt ở 700 ms). Server chạy lượt NGAY với bản ASR đó,
nhưng giữ mọi thứ có hậu quả sau `SpecGate`: tool ghi (tạo/sửa đơn, chuyển máy, hẹn gọi…) và bước chốt ghi bộ nhớ của lượt.
Khách nói tiếp (hoặc bản ASR cuối khác chữ) → hủy: bộ nhớ abort_turn, trạng thái trong RAM của pipeline/orchestrator trả về bản chụp.
Theo: Speculative Interaction Agents (arXiv 2605.13360, tool chỉ đọc chạy trước, tool ghi chờ chốt), Voice-Light (arXiv 2609.20995,
bản nháp riêng tới khi ASR cuối cho phép), 2610.07641 (trường hợp xấu nhất bằng đường tuần tự).
Mặc định không có gate → mọi đường khác (chấm điểm, chat) không đổi.
"""
import contextvars
import copy
import re
import threading
from typing import Any, Dict, List, Tuple

SPEC_GATE: contextvars.ContextVar = contextvars.ContextVar("speculative_turn_gate", default=None)


class SpeculationAborted(BaseException):
    """Lượt chạy trước bị hủy (khách nói tiếp / bản ASR cuối khác / hết hạn chờ).
    BaseException: vòng tool của LLMClient và orchestrator bắt Exception rồi biến thành lỗi tool — ngoại lệ này phải thoát thẳng ra pipeline."""


class SpecGate:
    def __init__(self, timeout_s: float = 15.0):
        self._ev = threading.Event()
        self.ok = None
        self.timeout_s = timeout_s

    def commit(self) -> None:
        if self.ok is None:
            self.ok = True
        self._ev.set()

    def abort(self) -> None:
        if self.ok is None:
            self.ok = False
        self._ev.set()

    def wait(self) -> None:
        """Chặn tới khi chốt; hủy hoặc quá hạn → SpeculationAborted."""
        if not self._ev.wait(self.timeout_s):
            self.abort()
        if not self.ok:
            raise SpeculationAborted()


def hold_if_speculative(tool_name: str, read_only) -> None:
    """Gọi ngay trước khi chạy một tool: lượt chạy trước + tool không chỉ đọc → chờ chốt."""
    gate = SPEC_GATE.get()
    if gate is not None and tool_name not in read_only and not tool_name.startswith("memory."):   # bộ nhớ có giao dịch theo lượt riêng (abort_turn)
        gate.wait()


def same_utterance(a: str, b: str) -> bool:
    """Voice-Light: khác hoa/thường, dấu câu, khoảng trắng thì giữ bản nháp; khác chữ thì bỏ."""
    norm = lambda s: re.sub(r"[\W_]+", " ", (s or "").lower()).strip()
    return norm(a) == norm(b)


def snapshot(objs: List[Any]) -> List[Tuple[Any, str, Any]]:
    """Chụp các thuộc tính dict/list/set (trạng thái theo phiên) của từng đối tượng.
    shortcut: thuộc tính không deepcopy được (khóa, client, pool) bị bỏ qua — chỉ đúng vì trạng thái theo phiên nằm trong dict/list/set thuần;
    thêm trạng thái lượt vào đối tượng khác thì phải thêm đối tượng đó vào danh sách chụp."""
    out = []
    for obj in objs:
        for name, val in list(vars(obj).items()):
            if isinstance(val, (dict, list, set)):
                try:
                    out.append((obj, name, copy.deepcopy(val)))
                except Exception:
                    continue
    return out


def restore(snap: List[Tuple[Any, str, Any]]) -> None:
    for obj, name, val in snap:
        setattr(obj, name, val)
