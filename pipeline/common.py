"""파이프라인 공통 유틸: 경로, 명령 실행, ffprobe."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT / "work"
OUTPUT = ROOT / "output"
STYLES = ROOT / "styles"
REMOTION = ROOT / "remotion"
HYPERFRAMES = ROOT / "hyperframes"

IS_WINDOWS = os.name == "nt"

# Hugging Face 의 새 다운로드 방식(Xet)은 일부 PC 에서 Whisper 모델 받기가 0바이트에서 멈춘다.
# 예전 방식(일반 HTTP)으로 받게 한다. 사용자가 직접 값을 정했으면 그대로 둔다.
os.environ.setdefault("HF_HUB_DISABLE_XET", "1")

# Windows 콘솔(cp949)에서도 한글·이모지 출력이 깨지지 않게
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass


def log(msg: str) -> None:
    print(f"[pipeline] {msg}", flush=True)


def which_or_die(name: str, hint: str) -> str:
    path = shutil.which(name)
    if not path:
        sys.exit(f"'{name}'을(를) 찾을 수 없습니다. {hint}")
    return path


def run(cmd: list[str], cwd: Path | None = None, capture: bool = False, check: bool = True) -> subprocess.CompletedProcess:
    """명령 실행. Windows 에서 npx 같은 .cmd 도 동작하도록 shell 해석을 맞춘다."""
    printable = " ".join(str(c) for c in cmd)
    log(f"$ {printable}")
    if IS_WINDOWS and cmd and cmd[0] in ("npx", "npm"):
        cmd = [cmd[0] + ".cmd", *cmd[1:]]
    return subprocess.run(
        [str(c) for c in cmd],
        cwd=str(cwd) if cwd else None,
        check=check,
        text=True,
        encoding="utf-8",
        errors="replace",
        stdout=subprocess.PIPE if capture else None,
        stderr=subprocess.PIPE if capture else None,
    )


def ffprobe(path: Path) -> dict:
    which_or_die("ffprobe", "FFmpeg 를 설치하세요 (setup 폴더의 설치 스크립트 참고).")
    out = run(
        ["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(path)],
        capture=True,
    ).stdout
    return json.loads(out)


def media_info(path: Path) -> dict:
    """길이, 해상도, fps, 오디오 유무를 간단히 돌려준다."""
    info = ffprobe(path)
    v = next((s for s in info["streams"] if s["codec_type"] == "video"), None)
    a = next((s for s in info["streams"] if s["codec_type"] == "audio"), None)
    fps = 30.0
    if v and v.get("avg_frame_rate", "0/0") not in ("0/0", "0"):
        n, d = v["avg_frame_rate"].split("/")
        fps = float(n) / float(d) if float(d) else 30.0
    width, height = (v["width"], v["height"]) if v else (0, 0)
    # 세로로 찍은 폰 영상은 rotation 메타데이터가 있을 수 있다
    rotation = 0
    if v:
        for sd in v.get("side_data_list", []) or []:
            if "rotation" in sd:
                rotation = int(sd["rotation"])
        rotation = int((v.get("tags") or {}).get("rotate", rotation))
    if abs(rotation) in (90, 270):
        width, height = height, width
    return {
        "duration": float(info["format"].get("duration", 0)),
        "width": width,
        "height": height,
        "fps": fps,
        "has_audio": a is not None,
        "has_video": v is not None,
    }


def read_json(path: Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_json(path: Path, data) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def fmt_ts(t: float, srt: bool = False) -> str:
    h = int(t // 3600)
    m = int(t % 3600 // 60)
    s = t % 60
    if srt:
        return f"{h:02d}:{m:02d}:{int(s):02d},{int(round((s - int(s)) * 1000)):03d}"
    return f"{m:02d}:{s:05.2f}" if h == 0 else f"{h}:{m:02d}:{s:05.2f}"
