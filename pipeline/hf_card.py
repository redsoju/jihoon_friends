"""HyperFrames 로 모션 그래픽 카드(HTML → MP4)를 렌더한다.

템플릿(hyperframes/templates/*.html)에 변수와 길이를 넣어 렌더하거나,
Claude 가 직접 만든 HyperFrames 프로젝트 폴더를 그대로 렌더한다.

사용법:
  python pipeline/hf_card.py cards --var title="영상 편집 도구" --var badge=5 --duration 4 -o output/cards.mp4
  python pipeline/hf_card.py --project work/내작업/hf/intro -o output/intro.mp4
  python pipeline/hf_card.py --list          # 템플릿과 변수 목록
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
from pathlib import Path

from common import HYPERFRAMES, ROOT, log, run, which_or_die

TEMPLATES = HYPERFRAMES / "templates"
RENDER_DIR = HYPERFRAMES / ".render"


def hf_cmd() -> list[str]:
    local = HYPERFRAMES / "node_modules" / ".bin" / "hyperframes"
    if local.exists() or local.with_suffix(".cmd").exists():
        return [str(local.with_suffix(".cmd") if local.with_suffix(".cmd").exists() else local)]
    if shutil.which("hyperframes"):
        return ["hyperframes"]
    which_or_die("npx", "Node.js 22 이상을 설치하세요.")
    return ["npx", "--yes", "hyperframes@0.9.102"]


def template_vars(name: str) -> list[dict]:
    html = (TEMPLATES / f"{name}.html").read_text(encoding="utf-8")
    m = re.search(r"data-composition-variables='(.*?)'", html, re.S)
    return json.loads(m.group(1)) if m else []


def list_templates() -> None:
    for f in sorted(TEMPLATES.glob("*.html")):
        print(f"\n■ {f.stem}")
        for v in template_vars(f.stem):
            print(f"   {v['id']:<10} {v.get('label', '')}  (기본값: {v.get('default')})")


def ensure_assets() -> None:
    vendor = HYPERFRAMES / "assets" / "vendor" / "gsap.min.js"
    if not vendor.exists():
        log("hyperframes/ 의존성 설치 (최초 1회)")
        run(["npm", "install"], cwd=HYPERFRAMES)


def prepare_template(name: str, duration: float, width: int, height: int) -> Path:
    """템플릿을 임시 프로젝트로 복사하고 길이·크기를 맞춘다."""
    ensure_assets()
    html = (TEMPLATES / f"{name}.html").read_text(encoding="utf-8")
    html = re.sub(r'data-duration="[\d.]+"', f'data-duration="{duration:.3f}"', html)
    html = html.replace('data-width="1080"', f'data-width="{width}"').replace('data-height="922"', f'data-height="{height}"')
    html = html.replace("width: 1080px; height: 922px;", f"width: {width}px; height: {height}px;")
    html = html.replace('content="width=1080, height=922"', f'content="width={width}, height={height}"')
    key = hashlib.md5(f"{name}{duration}{width}{height}".encode()).hexdigest()[:8]
    proj = RENDER_DIR / f"{name}-{key}"
    if proj.exists():
        shutil.rmtree(proj)
    proj.mkdir(parents=True)
    (proj / "index.html").write_text(html, encoding="utf-8")
    shutil.copytree(HYPERFRAMES / "assets", proj / "assets")
    (proj / "hyperframes.json").write_text(json.dumps({"paths": {"assets": "assets"}}), encoding="utf-8")
    return proj


def render_project(project: Path, out: Path, variables: dict | None = None) -> Path:
    out = out.resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    cmd = [*hf_cmd(), "render", str(project.resolve()), "-o", str(out), "--quiet"]
    if variables:
        vf = project / "variables.json"
        vf.write_text(json.dumps(variables, ensure_ascii=False), encoding="utf-8")
        cmd += ["--variables-file", str(vf.resolve())]
    run(cmd, cwd=project)
    if not out.exists():
        raise SystemExit(f"HyperFrames 렌더 실패: {out} 가 만들어지지 않았습니다")
    log(f"카드 렌더 완료: {out}")
    return out


def render_card(template: str | None, variables: dict, duration: float, out: Path,
                width: int = 1080, height: int = 922, project: Path | None = None) -> Path:
    if project:
        return render_project(Path(project), out, variables or None)
    if not (TEMPLATES / f"{template}.html").exists():
        raise SystemExit(f"템플릿 '{template}' 이 없습니다. `python pipeline/hf_card.py --list` 로 확인하세요.")
    proj = prepare_template(template, duration, width, height)
    try:
        return render_project(proj, out, variables)
    finally:
        shutil.rmtree(proj, ignore_errors=True)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("template", nargs="?")
    p.add_argument("--project", default=None, help="직접 만든 HyperFrames 프로젝트 폴더")
    p.add_argument("--var", action="append", default=[], help="변수 (이름=값), 여러 번 사용 가능")
    p.add_argument("--duration", type=float, default=4.0)
    p.add_argument("--width", type=int, default=1080)
    p.add_argument("--height", type=int, default=922)
    p.add_argument("-o", "--out", default=None)
    p.add_argument("--list", action="store_true")
    a = p.parse_args()
    if a.list or not (a.template or a.project):
        list_templates()
        return
    variables = dict(kv.split("=", 1) for kv in a.var)
    out = Path(a.out) if a.out else ROOT / "output" / f"{a.template or Path(a.project).name}.mp4"
    render_card(a.template, variables, a.duration, out, a.width, a.height, Path(a.project) if a.project else None)


if __name__ == "__main__":
    main()
