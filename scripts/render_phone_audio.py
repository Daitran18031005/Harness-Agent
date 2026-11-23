"""Xuất bản mô phỏng KÊNH ĐIỆN THOẠI của audio TTS sạch, để nghe và để đo riêng.

    python scripts/render_phone_audio.py --spec phone+codec            # cả 196 hội thoại -> asr/phone/
    python scripts/render_phone_audio.py --spec phone --ids T01,D01 --out-dir asr/phone_demo

Công thức lấy từ `src/channels/audio_sim.py` (trộn tiếng ồn trước, rồi kênh điện thoại; thứ tự hợp lý nhưng KHÔNG phải mô hình kênh đã kiểm chứng):
`phone` = lọc 300–3400 Hz, hạ 8 kHz, nâng lại 16 kHz · `phone+codec` = thêm nén G.711 µ-law 8-bit ·
`phone+opus@12+loss@5` = Opus băng hẹp 12 kbit/s kèm 5 % gói mất (xấp xỉ cuộc gọi VoIP, KHÔNG phải AMR-NB).
Đây là MÔ PHỎNG, không thay thế ghi âm tổng đài thật — xem phần giới hạn trong docs/ASR_WER_2026-11-22.md.
"""
import argparse
import os
import sys
import wave

import numpy as np

CODE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, CODE)
ASR = os.path.join(CODE, "BTC-Data-Vong1-TEAMS", "asr")
SR = 16000


def write_wav(path: str, x: np.ndarray) -> None:
    pcm = np.clip(x, -1.0, 1.0)
    with wave.open(path, "w") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((pcm * 32767).astype("<i2").tobytes())


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", default="phone+codec", help="công thức audio_sim, vd phone | phone+codec | phone+street@10")
    ap.add_argument("--ids", default="", help="danh sách mã hội thoại cách nhau bằng dấu phẩy (mặc định: tất cả trong asr/clean)")
    ap.add_argument("--src-dir", default=os.path.join(ASR, "clean"))
    ap.add_argument("--out-dir", default=os.path.join(ASR, "phone"))
    args = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    from src.channels.audio_sim import parse_spec, simulate
    from src.channels.audio_vad import load_audio_16k
    parse_spec(args.spec)                                   # báo lỗi cú pháp sớm

    wanted = {i.strip() for i in args.ids.split(",") if i.strip()}
    names = sorted(n for n in os.listdir(args.src_dir) if n.endswith(".wav") and (not wanted or n[:-4] in wanted))
    os.makedirs(args.out_dir, exist_ok=True)
    total = 0.0
    for n in names:
        x = simulate(load_audio_16k(os.path.join(args.src_dir, n)), args.spec, seed=7, pad_s=0.25)
        write_wav(os.path.join(args.out_dir, n), x)
        total += len(x) / SR
    print(f"{len(names)} file · {total / 60:.1f} phút · '{args.spec}' -> {args.out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
