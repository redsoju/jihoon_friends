"""Whisper 로 음성을 받아쓰고, 단어 단위 타임스탬프를 만든다.

faster-whisper(Whisper 모델의 빠른 구현)를 기본으로 쓰고,
설치돼 있지 않으면 openai-whisper 로 자동 전환한다.

사용법:
  python pipeline/transcribe.py <영상/음성 파일> [--out 폴더] [--model large-v3-turbo] [--language ko]

출력 (out 폴더):
  transcript.json  단어/문장 타임스탬프 (Remotion 자막이 이 파일을 읽음)
  transcript.txt   사람이(그리고 Claude가) 읽기 쉬운 타임라인
  captions.srt     일반 자막 파일
"""
from __future__ import annotations

import argparse
import re
import tempfile
from pathlib import Path

from common import fmt_ts, log, run, write_json

# Whisper 가 무음 구간에 자주 지어내는 문장들
HALLUCINATIONS = [
    "시청해주셔서 감사합니다", "시청해 주셔서 감사합니다", "구독과 좋아요", "MBC 뉴스", "Thank you.",
    "감사합니다.", "자막 제공", "다음 영상에서 만나요",
]


def extract_audio(src: Path, dst: Path) -> Path:
    run(["ffmpeg", "-y", "-v", "error", "-i", str(src), "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(dst)])
    return dst


def _faster_whisper(audio: Path, model_name: str, language: str | None, prompt: str | None):
    from faster_whisper import WhisperModel

    device, compute = "cpu", "int8"
    try:
        import ctranslate2

        if ctranslate2.get_cuda_device_count() > 0:
            # CUDA 가 잡혀도 float16 을 못 하는 GPU 가 있다 → 지원되는 형식만 쓴다
            supported = ctranslate2.get_supported_compute_types("cuda")
            for c in ("float16", "int8_float16", "int8"):
                if c in supported:
                    device, compute = "cuda", c
                    break
    except Exception:
        pass
    log(f"faster-whisper 모델 로드: {model_name} ({device}/{compute}) — 처음엔 모델 다운로드로 시간이 걸립니다")
    try:
        model = WhisperModel(model_name, device=device, compute_type=compute)
    except (ValueError, RuntimeError) as e:
        if device == "cpu":
            raise
        log(f"GPU 로드 실패 ({e}) → CPU(int8)로 다시 시도")
        device, compute = "cpu", "int8"
        model = WhisperModel(model_name, device=device, compute_type=compute)
    segments, info = model.transcribe(
        str(audio),
        language=language,
        word_timestamps=True,
        vad_filter=True,
        vad_parameters={"min_silence_duration_ms": 400},
        initial_prompt=prompt,
        condition_on_previous_text=False,
        beam_size=5,
    )
    out = []
    for seg in segments:
        words = [
            {"text": w.word.strip(), "start": round(w.start, 3), "end": round(w.end, 3), "prob": round(w.probability, 3)}
            for w in (seg.words or [])
            if w.word.strip()
        ]
        out.append({"start": round(seg.start, 3), "end": round(seg.end, 3), "text": seg.text.strip(), "words": words})
        log(f"  {fmt_ts(seg.start)} {seg.text.strip()}")
    return out, info.language


def _openai_whisper(audio: Path, model_name: str, language: str | None, prompt: str | None):
    import whisper  # openai-whisper

    name = {"large-v3-turbo": "turbo"}.get(model_name, model_name)
    log(f"openai-whisper 모델 로드: {name}")
    model = whisper.load_model(name)
    res = model.transcribe(str(audio), language=language, word_timestamps=True, initial_prompt=prompt,
                           condition_on_previous_text=False)
    out = []
    for seg in res["segments"]:
        words = [
            {"text": w["word"].strip(), "start": round(w["start"], 3), "end": round(w["end"], 3),
             "prob": round(w.get("probability", 1.0), 3)}
            for w in seg.get("words", []) if w["word"].strip()
        ]
        out.append({"start": round(seg["start"], 3), "end": round(seg["end"], 3), "text": seg["text"].strip(), "words": words})
    return out, res.get("language", language)


def clean(segments: list[dict]) -> list[dict]:
    """환각 문장·빈 세그먼트 제거."""
    cleaned = []
    for seg in segments:
        text = seg["text"].strip()
        if not text or not seg["words"]:
            continue
        if any(h in text for h in HALLUCINATIONS) and len(text) < 20:
            log(f"  (환각으로 보이는 문장 제거: {text})")
            continue
        if re.fullmatch(r"[\W♪_]+", text):
            continue
        cleaned.append(seg)
    return cleaned


def write_outputs(segments: list[dict], language: str, duration: float | None, out_dir: Path) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    data = {"language": language, "duration": duration, "segments": segments}
    write_json(out_dir / "transcript.json", data)

    lines = [f"# 받아쓰기 (언어: {language}) — [시작 → 끝] 문장"]
    for s in segments:
        lines.append(f"[{fmt_ts(s['start'])} → {fmt_ts(s['end'])}] {s['text']}")
    (out_dir / "transcript.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")

    srt = []
    for i, s in enumerate(segments, 1):
        srt += [str(i), f"{fmt_ts(s['start'], True)} --> {fmt_ts(s['end'], True)}", s["text"], ""]
    (out_dir / "captions.srt").write_text("\n".join(srt), encoding="utf-8")
    log(f"받아쓰기 저장: {out_dir / 'transcript.json'} ({len(segments)}문장)")
    return data


def transcribe(src: Path, out_dir: Path, model: str = "large-v3-turbo", language: str | None = "ko",
               prompt: str | None = None, duration: float | None = None) -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        audio = extract_audio(src, Path(tmp) / "audio.wav")
        try:
            segments, lang = _faster_whisper(audio, model, language, prompt)
        except ImportError:
            log("faster-whisper 가 없어 openai-whisper 로 시도합니다")
            segments, lang = _openai_whisper(audio, model, language, prompt)
    return write_outputs(clean(segments), lang or language or "ko", duration, out_dir)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("src")
    p.add_argument("--out", default=None, help="출력 폴더 (기본: 입력 파일과 같은 폴더)")
    p.add_argument("--model", default="large-v3-turbo",
                   help="tiny/base/small/medium/large-v3/large-v3-turbo (한국어는 large-v3-turbo 권장)")
    p.add_argument("--language", default="ko", help="언어 코드. 'auto' 면 자동 감지")
    p.add_argument("--prompt", default=None, help="고유명사 힌트 (예: '클로드 코드, Remotion, FFmpeg')")
    a = p.parse_args()
    src = Path(a.src)
    transcribe(src, Path(a.out) if a.out else src.parent, a.model, None if a.language == "auto" else a.language, a.prompt)


if __name__ == "__main__":
    main()
