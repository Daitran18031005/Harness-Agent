"""TTS cho cuộc gọi giả lập: VieNeu-TTS v3 Turbo (48 kHz) qua SDK `vieneu`, chạy ONNX trên CPU.

Chưa cài `vieneu` → `is_available()` = False, API trả câu chữ không kèm audio và trang gọi dùng giọng đọc của trình duyệt.
Biến môi trường: TTS_VOICE (mặc định giọng mặc định của SDK), TTS_PRECISION (int8 | fp32, mặc định int8).
"""
import io
import logging
import os
import threading
import wave
from typing import Optional

logger = logging.getLogger("harness.tts")
_lock = threading.Lock()
_engine = None
_failed = False


def _get_engine():
    global _engine, _failed
    if _engine is not None or _failed:
        return _engine
    with _lock:
        if _engine is None and not _failed:
            try:
                _engine = _load_local()
            except Exception as e:  # thiếu SDK / model / CPU không hỗ trợ int8
                logger.warning("[tts] VieNeu không khả dụng (%s: %s) — dùng giọng đọc của trình duyệt", type(e).__name__, e)
                _failed = True
    return _engine


MODEL_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "model_TTS", "vieneu-tts-v3-turbo-int8")


def _load_local():
    """Nạp VieNeu từ model_TTS/ (không tải mạng), ép ONNX/CPU: máy có CUDA thì SDK tự chọn PyTorch, cần bản transformers khác."""
    from vieneu import Vieneu
    from vieneu._v3_turbo_engine import onnx_runtime_lite as lite

    model_dir = os.environ.get("TTS_MODEL_DIR", "").strip() or MODEL_DIR
    precision = os.environ.get("TTS_PRECISION", "int8")
    onnx_dir = os.path.join(model_dir, "onnx_int8" if precision == "int8" else "onnx_update")
    codec_dir = os.path.join(model_dir, "MOSS-Audio-Tokenizer-Nano-ONNX")
    for d in (onnx_dir, codec_dir):
        if not os.path.isdir(d):
            raise FileNotFoundError(d)
    orig_init = lite.OnnxV3LiteEngine.__init__

    def init_with_local_codec(self, *a, **k):
        k.setdefault("codec_dir", codec_dir)
        orig_init(self, *a, **k)

    # shortcut: SDK 3.8.5 không chuyển codec_dir xuống engine → vá tạm lúc dựng; nâng SDK thì bỏ khi SDK nhận codec_dir.
    # Có onnx_dir + codec_dir local thì SDK không gọi HuggingFace; KHÔNG sửa os.environ (tiến trình con MCP chép env lúc được tạo).
    lite.OnnxV3LiteEngine.__init__ = init_with_local_codec
    try:
        return Vieneu(backend="onnx", device="cpu", backbone_repo=model_dir, onnx_dir=onnx_dir, precision=precision)
    finally:
        lite.OnnxV3LiteEngine.__init__ = orig_init


def is_available() -> bool:
    return _get_engine() is not None


def to_wav(samples, sample_rate: int = 48000) -> bytes:
    """float32 [-1, 1] → WAV PCM 16-bit mono."""
    import numpy as np

    pcm = (np.clip(np.asarray(samples, dtype=np.float32), -1.0, 1.0) * 32767).astype("<i2")
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sample_rate)
        w.writeframes(pcm.tobytes())
    return buf.getvalue()


def synthesize_wav(text: str) -> Optional[bytes]:
    """Đọc `text` thành WAV; None nếu TTS không khả dụng hoặc lỗi (cuộc gọi vẫn tiếp tục bằng chữ)."""
    from .speech_text import speech_text
    text = speech_text(text)
    engine = _get_engine()
    if engine is None or not (text or "").strip():
        return None
    try:
        voice = os.environ.get("TTS_VOICE", "").strip()
        with _lock:  # shortcut: 1 luồng TTS cho cả server (CPU ONNX chỉ chạy tốt 1–2 luồng); nhiều cuộc gọi song song → dùng infer_stream/GPU
            audio = engine.infer(text, voice=voice) if voice else engine.infer(text)
        return to_wav(audio, int(getattr(engine, "sample_rate", 48000) or 48000))
    except Exception:
        logger.exception("[tts] đọc câu trả lời lỗi")
        return None
