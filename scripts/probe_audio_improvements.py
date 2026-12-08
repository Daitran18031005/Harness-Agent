"""Local audio probe, no paid model calls. --tts also runs the installed speech engine."""
import argparse
import io
import json
import os
from pathlib import Path
import re
import sys
import time
import wave

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def old_split(text):
    """Reference first-phrase-only splitter from the pre-fix audio audit."""
    parts = [x.strip() for x in re.split(r"(?<=[.!?…])\s+", text.strip()) if x.strip()]
    if len(parts[0]) > 30:
        head = parts[0]
        match = re.search(r"[,:;]", head[12:30])
        cut = 12 + match.start() + 1 if match else head.rfind(" ", 12, 30)
        if 0 < cut < len(head):
            parts[:1] = [head[:cut].strip(), head[cut:].strip()]
    return parts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tts", action="store_true")
    parser.add_argument("--out", default="runs/audio_improvements_2026-12-05")
    args = parser.parse_args()
    out = ROOT / args.out
    out.mkdir(parents=True, exist_ok=True)
    from src.channels.live_asr import clean_live_transcript
    from src.channels.normalizer import RequestNormalizer, InputChannel
    from src.memory.memory_extractor import extract_easy_slots
    rows = []
    for raw in ("ngân sách của tôi năm triệu rưỡi mua ai pua y",
                "ngày mùng một tháng một năm hai nghìn không trăm hai mươi bảy",
                "số điện thoại không chín tám bốn bảy hai sáu bảy một tư",
                "số điện thoại không chín tám bốn bảy hai sáu bảy một",
                "giao về ba mươi bốn lê văn sĩ phú nhận"):
        start = time.perf_counter()
        text = clean_live_transcript(raw, "0900000000", "2026-12-05")
        turn = RequestNormalizer().normalize(text, InputChannel.HOTLINE, "0900000000", is_audio=True)
        rows.append({"raw": raw, "written": text, "pipeline_text": turn.normalized_text,
                     "entities": turn.extracted_entities,
                     "slots": extract_easy_slots(turn.normalized_text, turn.extracted_entities),
                     "elapsed_ms": (time.perf_counter() - start) * 1000})
    (out / "normalization_after.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    if not args.tts:
        return
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
    from src.channels.tts import synthesize_wav
    from api.call_routes import split_for_speech
    text = ("Dạ em xin thông tin cho mình, máy lọc có chế độ tự động và có thể dùng trong phòng khách, "
            "giá 5.500.000 đồng đã bao gồm phần ưu đãi hiện tại, anh chị kiểm tra lại địa chỉ nhận hàng "
            "và thời gian có thể nhận giúp em để em tư vấn phương án phù hợp trước khi xác nhận đặt hàng.")
    start = time.perf_counter()
    ready = synthesize_wav("Dạ em xin nghe ạ.")
    result = {"cold_warmup_s": time.perf_counter() - start, "text": text,
              "note": "one local warm-engine sample; excludes ASR, agent and network; not an end-to-end latency claim", "modes": {}}
    if not ready:
        raise SystemExit("Local TTS unavailable; no network model download attempted")
    for mode, chunks in (("old", old_split(text)), ("new", split_for_speech(text))):
        rows = []
        for chunk in chunks:
            start = time.perf_counter()
            audio = synthesize_wav(chunk)
            elapsed = time.perf_counter() - start
            duration = 0
            if audio:
                with wave.open(io.BytesIO(audio), "rb") as wav:
                    duration = wav.getnframes() / wav.getframerate()
            rows.append({"chars": len(chunk), "inference_s": elapsed, "audio_s": duration, "text": chunk})
        result["modes"][mode] = {"chunks": rows, "max_next_chunk_s": max((r["inference_s"] for r in rows[1:]), default=0),
                                 "total_generation_s": sum(r["inference_s"] for r in rows)}
        (out / "tts_chunk_benchmark.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        print(mode, "chunks:", len(rows), "total:", round(result["modes"][mode]["total_generation_s"], 3), flush=True)


if __name__ == "__main__":
    main()
