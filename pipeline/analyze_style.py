"""참고 영상(원하는 스타일)을 분석해 Claude 가 스타일 파일을 만들 수 있도록 재료를 뽑는다.

사용법:
  python pipeline/analyze_style.py <URL 또는 파일> [--name 스타일이름] [--no-transcribe]

결과: references/<이름>/
  contact.jpg     영상 전체를 한눈에 보는 썸네일 시트 (6x4)
  frames/*.jpg    컷(장면 전환)마다 한 장씩 뽑은 프레임
  report.json     컷 수, 평균 컷 길이, 음량(LUFS), 말 속도 등 수치
  transcript.txt  (선택) 받아쓰기

그다음 Claude 가 contact.jpg / frames 를 직접 보고 styles/<이름>.json 을 작성한다.
"""
from __future__ import annotations

import argparse
import re
import shutil
from pathlib import Path

from common import ROOT, log, media_info, run, which_or_die, write_json


def scene_cuts(src: Path, threshold: float) -> list[float]:
    res = run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(src), "-an",
               "-vf", f"scale=320:-2,select='gt(scene,{threshold})',showinfo", "-f", "null", "-"], capture=True)
    return [float(m.group(1)) for m in re.finditer(r"pts_time:([\d.]+)", res.stderr)]


def loudness(src: Path) -> float | None:
    res = run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(src), "-vn", "-af", "ebur128", "-f", "null", "-"],
              capture=True, check=False)
    m = re.findall(r"I:\s+(-?[\d.]+) LUFS", res.stderr)
    return float(m[-1]) if m else None


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("src", help="유튜브/인스타 URL 또는 로컬 파일")
    p.add_argument("--name", default=None)
    p.add_argument("--threshold", type=float, default=0.3, help="장면 전환 감지 민감도 (낮을수록 많이 잡음)")
    p.add_argument("--no-transcribe", action="store_true")
    p.add_argument("--model", default="small", help="분석용 Whisper 모델 (속도 위해 small)")
    a = p.parse_args()

    which_or_die("ffmpeg", "FFmpeg 를 설치하세요.")
    if re.match(r"https?://", a.src):
        from download import download, slugify
        src = download(a.src, ROOT / "references", a.name and slugify(a.name))
    else:
        src = Path(a.src).resolve()
    name = a.name or src.stem
    out = ROOT / "references" / name
    if out.exists():
        shutil.rmtree(out / "frames", ignore_errors=True)
    (out / "frames").mkdir(parents=True, exist_ok=True)

    info = media_info(src)
    dur = info["duration"]
    log(f"분석: {src.name} {info['width']}x{info['height']} {dur:.1f}s")

    cuts = scene_cuts(src, a.threshold)
    shots = [0.0, *cuts, dur]
    shot_lengths = [b - a_ for a_, b in zip(shots, shots[1:]) if b - a_ > 0.05]

    # 컷마다 가운데 프레임 한 장 (최대 30장)
    mids = [(s + e) / 2 for s, e in zip(shots, shots[1:]) if e - s > 0.05]
    step = max(1, len(mids) // 30 + (1 if len(mids) % 30 else 0)) if len(mids) > 30 else 1
    for i, t in enumerate(mids[::step]):
        run(["ffmpeg", "-y", "-v", "error", "-ss", f"{t:.2f}", "-i", str(src), "-frames:v", "1",
             "-vf", "scale=540:-2", "-q:v", "3", str(out / "frames" / f"{i:02d}_{t:06.2f}s.jpg")])

    # 전체 흐름을 보는 6x4 콘택트 시트
    n = 24
    run(["ffmpeg", "-y", "-v", "error", "-i", str(src), "-vf",
         f"fps={n}/{max(dur, 1):.3f},scale=270:-2,tile=6x4:padding=4:color=black", "-frames:v", "1", "-q:v", "3",
         str(out / "contact.jpg")])

    report = {
        "source": str(src),
        "width": info["width"], "height": info["height"],
        "aspect": "vertical(9:16)" if info["height"] > info["width"] else "horizontal(16:9)",
        "duration": round(dur, 2),
        "cuts": len(cuts),
        "cuts_per_minute": round(len(cuts) / dur * 60, 1) if dur else 0,
        "avg_shot_seconds": round(sum(shot_lengths) / len(shot_lengths), 2) if shot_lengths else dur,
        "cut_times": [round(c, 2) for c in cuts],
        "loudness_lufs": loudness(src) if info["has_audio"] else None,
    }

    if info["has_audio"] and not a.no_transcribe:
        from transcribe import transcribe
        data = transcribe(src, out, a.model, "ko", None, dur)
        words = sum(len(s["words"]) for s in data["segments"])
        chars = sum(len(s["text"].replace(" ", "")) for s in data["segments"])
        report["words_per_second"] = round(words / dur, 2) if dur else 0
        report["syllables_per_second"] = round(chars / dur, 2) if dur else 0
        (out / "transcript.json").unlink(missing_ok=True)

    write_json(out / "report.json", report)
    log(f"분석 완료 → {out}")
    log("다음: Claude 가 contact.jpg 와 frames/ 를 보고 styles/" + name + ".json 을 작성합니다 (styles/README.md 참고).")


if __name__ == "__main__":
    main()
