"""yt-dlp 로 영상을 내려받는다 (참고 스타일 영상, 소스 영상 등).

사용법:
  python pipeline/download.py <URL> [--out references] [--name 이름]
"""
from __future__ import annotations

import argparse
import re
import shutil
from pathlib import Path

from common import ROOT, log, run, which_or_die


def slugify(text: str) -> str:
    text = re.sub(r"[^\w가-힣-]+", "_", text).strip("_")
    return text[:60] or "video"


def download(url: str, out_dir: Path, name: str | None = None) -> Path:
    which_or_die("yt-dlp", "`pip install -r pipeline/requirements.txt` 로 설치하세요.")
    out_dir.mkdir(parents=True, exist_ok=True)
    # 유튜브 추출에 JS 런타임이 필요하다 (기본은 deno 만 찾음). Remotion 용 Node.js 를 쓰게 한다.
    js = ["--js-runtimes", "node"] if shutil.which("node") else []
    if name is None:
        title = run(["yt-dlp", *js, "--no-playlist", "--print", "title", url], capture=True).stdout.strip()
        name = slugify(title.splitlines()[0] if title else "video")
    target = out_dir / f"{name}.mp4"
    run([
        "yt-dlp",
        *js,
        "--no-playlist",
        # 1080p 이하 mp4 우선, 없으면 최선 포맷을 mp4 로 합친다
        "-f", "bv*[height<=1920][ext=mp4]+ba[ext=m4a]/bv*[height<=1920]+ba/b",
        "--merge-output-format", "mp4",
        "-o", str(target),
        url,
    ])
    log(f"다운로드 완료: {target}")
    return target


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("url")
    p.add_argument("--out", default=str(ROOT / "references"))
    p.add_argument("--name", default=None)
    a = p.parse_args()
    download(a.url, Path(a.out), a.name)


if __name__ == "__main__":
    main()
