"""원본 영상 전처리: (1) 무음 구간 컷 편집 → (2) Whisper 받아쓰기.

사용법:
  python pipeline/prep.py input/원본.mp4 [--name 작업이름] [--no-cut] [--model large-v3-turbo]

결과: work/<작업이름>/
  job.json         작업 정보 (원본, 길이, 해상도, 잘라낸 구간)
  cut.mp4          무음을 잘라낸 영상 (30fps, H.264)
  transcript.json  cut.mp4 기준 단어 타임스탬프
  transcript.txt   읽기 쉬운 타임라인  ← Claude 가 이걸 보고 plan.json 을 만든다
  captions.srt
"""
from __future__ import annotations

import argparse
import re
import subprocess
from pathlib import Path

from common import WORK, log, media_info, run, which_or_die, write_json
from transcribe import transcribe


def ffmpeg_major() -> int:
    out = subprocess.run(["ffmpeg", "-version"], capture_output=True, text=True).stdout
    m = re.search(r"ffmpeg version n?(\d+)", out)
    return int(m.group(1)) if m else 6


def detect_silences(src: Path, noise_db: float, min_silence: float) -> list[tuple[float, float]]:
    res = run(
        ["ffmpeg", "-hide_banner", "-nostats", "-i", str(src), "-vn",
         "-af", f"silencedetect=noise={noise_db}dB:d={min_silence}", "-f", "null", "-"],
        capture=True,
    )
    silences, start = [], None
    for line in res.stderr.splitlines():
        if "silence_start" in line:
            start = float(line.split("silence_start:")[1].split()[0])
        elif "silence_end" in line and start is not None:
            end = float(line.split("silence_end:")[1].split("|")[0])
            silences.append((max(0.0, start), end))
            start = None
    if start is not None:
        silences.append((start, 10**9))
    return silences


def keep_ranges(duration: float, silences, pad_before: float, pad_after: float, min_keep: float):
    """무음의 여집합(말하는 구간)을 여유 패딩과 함께 돌려준다."""
    ranges, cursor = [], 0.0
    for s, e in silences:
        if s > cursor:
            ranges.append([cursor, s])
        cursor = max(cursor, e)
    if cursor < duration:
        ranges.append([cursor, duration])
    padded = []
    for s, e in ranges:
        s, e = max(0.0, s - pad_before), min(duration, e + pad_after)
        if padded and s <= padded[-1][1] + 0.05:  # 패딩 때문에 겹치면 합친다
            padded[-1][1] = max(padded[-1][1], e)
        else:
            padded.append([s, e])
    return [(round(s, 3), round(e, 3)) for s, e in padded if e - s >= min_keep]


def cut_video(src: Path, dst: Path, ranges, info: dict, fps: int = 30) -> None:
    parts, labels = [], []
    for i, (s, e) in enumerate(ranges):
        fade = min(0.012, (e - s) / 4)
        parts.append(f"[0:v]trim=start={s}:end={e},setpts=PTS-STARTPTS,fps={fps}[v{i}]")
        if info["has_audio"]:
            parts.append(
                f"[0:a]atrim=start={s}:end={e},asetpts=PTS-STARTPTS,"
                f"afade=t=in:d={fade},afade=t=out:st={max(0, e - s - fade):.3f}:d={fade}[a{i}]"
            )
            labels.append(f"[v{i}][a{i}]")
        else:
            labels.append(f"[v{i}]")
    a = 1 if info["has_audio"] else 0
    parts.append(f"{''.join(labels)}concat=n={len(ranges)}:v=1:a={a}" + ("[v][a]" if a else "[v]"))
    script = dst.with_suffix(".filter.txt")
    script.write_text(";\n".join(parts), encoding="utf-8")
    flag = ["-/filter_complex", str(script)] if ffmpeg_major() >= 7 else ["-filter_complex_script", str(script)]
    cmd = ["ffmpeg", "-y", "-v", "error", "-stats", "-i", str(src), *flag, "-map", "[v]"]
    if a:
        cmd += ["-map", "[a]", "-c:a", "aac", "-b:a", "192k", "-ar", "48000"]
    cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(dst)]
    run(cmd)
    script.unlink(missing_ok=True)


def reencode(src: Path, dst: Path, fps: int = 30) -> None:
    run(["ffmpeg", "-y", "-v", "error", "-stats", "-i", str(src), "-vf", f"fps={fps}", "-c:v", "libx264", "-preset", "veryfast",
         "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", str(dst)])


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("src")
    p.add_argument("--name", default=None, help="작업 이름 (기본: 파일 이름)")
    p.add_argument("--no-cut", action="store_true", help="무음 컷 편집을 하지 않는다")
    p.add_argument("--noise", type=float, default=-35.0, help="무음으로 볼 음량 dB (기본 -35)")
    p.add_argument("--min-silence", type=float, default=0.45, help="이 길이(초) 이상의 무음만 자른다")
    p.add_argument("--pad", type=float, default=0.12, help="말 앞뒤로 남길 여유(초)")
    p.add_argument("--model", default="large-v3-turbo", help="Whisper 모델")
    p.add_argument("--language", default="ko")
    p.add_argument("--prompt", default=None, help="Whisper 고유명사 힌트")
    p.add_argument("--skip-transcribe", action="store_true")
    a = p.parse_args()

    which_or_die("ffmpeg", "FFmpeg 를 설치하세요 (setup 폴더 참고).")
    src = Path(a.src).resolve()
    name = a.name or re.sub(r"[^\w가-힣-]+", "_", src.stem)
    job_dir = WORK / name
    job_dir.mkdir(parents=True, exist_ok=True)
    info = media_info(src)
    log(f"원본: {src.name} {info['width']}x{info['height']} {info['duration']:.1f}s")

    cut = job_dir / "cut.mp4"
    ranges = [(0.0, info["duration"])]
    if a.no_cut or not info["has_audio"]:
        reencode(src, cut)
    else:
        silences = detect_silences(src, a.noise, a.min_silence)
        ranges = keep_ranges(info["duration"], silences, a.pad, a.pad + 0.03, min_keep=0.25)
        kept = sum(e - s for s, e in ranges)
        log(f"무음 {len(silences)}곳 → {len(ranges)}개 구간 유지, {info['duration']:.1f}s → {kept:.1f}s "
            f"({info['duration'] - kept:.1f}s 절약)")
        if not ranges:
            raise SystemExit("말소리를 찾지 못했습니다. --noise 값을 높여 보세요 (예: --noise -45).")
        cut_video(src, cut, ranges, info)

    cut_info = media_info(cut)
    write_json(job_dir / "job.json", {
        "name": name, "source": str(src), "cut": "cut.mp4",
        "duration": cut_info["duration"], "width": cut_info["width"], "height": cut_info["height"], "fps": 30,
        "kept_ranges": ranges,
    })
    if not a.skip_transcribe:
        transcribe(cut, job_dir, a.model, None if a.language == "auto" else a.language, a.prompt, cut_info["duration"])
    log(f"전처리 완료 → {job_dir}")
    log("다음 단계: transcript.txt 를 보고 plan.json 을 작성한 뒤 `python pipeline/render.py " + name + "`")


if __name__ == "__main__":
    main()
