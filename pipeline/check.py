"""다섯 도구가 제대로 설치·작동하는지 확인한다.

사용법:
  python pipeline/check.py          # 설치 여부/버전 확인 (빠름)
  python pipeline/check.py --full   # 실제로 짧은 영상을 만들어 다섯 도구를 모두 돌려본다
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from common import HYPERFRAMES, IS_WINDOWS, REMOTION

OK, FAIL = "✅", "❌"
results: list[tuple[str, bool, str]] = []


def sh(cmd: list[str], cwd: Path | None = None, timeout: int = 600) -> tuple[int, str]:
    if IS_WINDOWS and cmd[0] in ("npx", "npm"):
        cmd = [cmd[0] + ".cmd", *cmd[1:]]
    try:
        p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
        return p.returncode, (p.stdout + p.stderr).strip()
    except FileNotFoundError:
        return 127, "명령을 찾을 수 없음"
    except subprocess.TimeoutExpired:
        return 124, "시간 초과"


def record(name: str, ok: bool, detail: str) -> None:
    results.append((name, ok, detail))
    print(f"{OK if ok else FAIL} {name:<12} {detail}", flush=True)


def quick() -> None:
    code, out = sh(["ffmpeg", "-version"])
    record("FFmpeg", code == 0, out.splitlines()[0][:70] if code == 0 else "설치 필요 (setup 스크립트 실행)")

    code, out = sh([sys.executable, "-m", "yt_dlp", "--version"])
    record("yt-dlp", code == 0, f"버전 {out}" if code == 0 else "pip install -r pipeline/requirements.txt")

    try:
        import faster_whisper  # noqa: F401
        record("Whisper", True, f"faster-whisper {faster_whisper.__version__}")
    except ImportError:
        try:
            import whisper  # noqa: F401
            record("Whisper", True, "openai-whisper")
        except ImportError:
            record("Whisper", False, "pip install -r pipeline/requirements.txt")

    code, out = sh(["node", "--version"])
    major = int(re.sub(r"\D", "", out.split(".")[0]) or 0) if code == 0 else 0
    record("Node.js", major >= 22, out if code == 0 else "Node.js 22 이상 설치 필요")

    rem = REMOTION / "node_modules" / "remotion" / "package.json"
    if rem.exists():
        import json
        record("Remotion", True, f"remotion {json.loads(rem.read_text(encoding='utf-8'))['version']}")
    else:
        record("Remotion", False, "cd remotion && npm install")

    code, out = sh(["npx", "hyperframes", "--version"], cwd=HYPERFRAMES, timeout=120)
    vendor = (HYPERFRAMES / "assets" / "vendor" / "gsap.min.js").exists()
    record("HyperFrames", code == 0 and vendor,
           f"hyperframes {out.splitlines()[-1]}" if code == 0 and vendor else "cd hyperframes && npm install")


def full(model: str) -> None:
    sys.path.insert(0, str(Path(__file__).parent))
    tmp = Path(tempfile.mkdtemp(prefix="vidcheck-"))
    print(f"\n— 실제 작동 테스트 (임시 폴더 {tmp}) —", flush=True)

    # 1) FFmpeg: 테스트 영상 생성 + 무음 감지
    vid = tmp / "test.mp4"
    code, out = sh(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=720x1280:r=30:d=4", "-f", "lavfi",
                    "-i", "sine=f=330:d=4", "-af", "volume='if(lt(t,2),1,0)':eval=frame", "-shortest",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(vid)])
    record("FFmpeg 작동", code == 0 and vid.exists(), "테스트 영상 인코딩" if code == 0 else out[-200:])

    # 2) yt-dlp: 다운로드 없이 URL 해석만
    js = ["--js-runtimes", "node"] if shutil.which("node") else []
    code, out = sh([sys.executable, "-m", "yt_dlp", *js, "--simulate", "--no-playlist", "--print", "title",
                    "https://www.youtube.com/watch?v=jNQXAC9IVRw"], timeout=120)
    record("yt-dlp 작동", code == 0, f"유튜브 접근 OK ({out.splitlines()[-1][:40]})" if code == 0 else out[-200:])

    # 3) Whisper: 모델 다운로드 + 받아쓰기 (테스트음이라 결과 문장은 비어 있어도 정상)
    try:
        from faster_whisper import WhisperModel
        m = WhisperModel(model, device="cpu", compute_type="int8")
        list(m.transcribe(str(vid), language="ko")[0])
        record("Whisper 작동", True, f"모델 '{model}' 로드·실행 OK")
    except Exception as e:  # noqa: BLE001
        record("Whisper 작동", False, str(e)[:200])

    # 4) HyperFrames: 1초짜리 카드 렌더
    from hf_card import render_card
    card = tmp / "card.mp4"
    try:
        render_card("title", {"headline": "테스트"}, 1.0, card)
        record("HyperFrames 작동", card.exists(), "카드 렌더 OK")
    except BaseException as e:  # noqa: BLE001
        record("HyperFrames 작동", False, str(e)[:200])

    # 5) Remotion: 스틸 한 장 렌더
    extra = [f"--browser-executable={os.environ['REMOTION_BROWSER']}"] if os.environ.get("REMOTION_BROWSER") else []
    code, out = sh(["npx", "remotion", "still", "src/index.ts", "Short", str(tmp / "still.jpg"), "--frame=30",
                    "--scale=0.25", *extra], cwd=REMOTION, timeout=900)
    record("Remotion 작동", code == 0, "스틸 렌더 OK" if code == 0 else out[-300:])
    shutil.rmtree(tmp, ignore_errors=True)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--full", action="store_true")
    p.add_argument("--model", default="large-v3-turbo", help="--full 에서 미리 받아둘 Whisper 모델")
    a = p.parse_args()
    quick()
    if a.full:
        full(a.model)
    bad = [n for n, ok, _ in results if not ok]
    print("\n" + ("모든 도구가 준비됐습니다 🎬" if not bad else f"문제 있는 항목: {', '.join(bad)}"))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
