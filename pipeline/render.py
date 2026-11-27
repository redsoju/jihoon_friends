"""plan.json 대로 최종 영상을 만든다: HyperFrames 카드 → Remotion 합성(자막·레이아웃) → FFmpeg 음량 정규화.

사용법:
  python pipeline/render.py <작업이름>              # 최종 렌더 → output/<작업이름>.mp4
  python pipeline/render.py <작업이름> --stills     # 확인용 스틸 이미지만 (빠름) → work/<작업이름>/stills/
  python pipeline/render.py <작업이름> --scale 0.5  # 저해상도 미리보기 렌더

work/<작업이름>/plan.json 이 없으면 인서트 없이 자막만 넣은 기본 계획으로 렌더한다.
plan.json 형식은 CLAUDE.md 의 'plan.json' 절을 참고.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
from pathlib import Path

from common import OUTPUT, REMOTION, ROOT, STYLES, WORK, log, media_info, read_json, run, write_json
from hf_card import render_card

IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".gif"}


def deep_merge(base: dict, over: dict) -> dict:
    out = dict(base)
    for k, v in (over or {}).items():
        out[k] = deep_merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


def load_style(name_or_path: str, overrides: dict | None) -> dict:
    p = Path(name_or_path)
    if not p.suffix:
        p = STYLES / f"{name_or_path}.json"
    if not p.is_absolute():
        p = ROOT / p if not p.exists() else p
    base = read_json(STYLES / "default.json")
    style = deep_merge(base, read_json(p)) if p.resolve() != (STYLES / "default.json").resolve() else base
    return deep_merge(style, overrides or {})


def link_or_copy(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists() and dst.stat().st_size == src.stat().st_size and dst.stat().st_mtime >= src.stat().st_mtime:
        return
    dst.unlink(missing_ok=True)
    try:
        os.link(src, dst)
    except OSError:
        shutil.copy2(src, dst)


def resolve_path(p: str, job_dir: Path) -> Path:
    for base in (job_dir, ROOT):
        cand = (base / p).resolve()
        if cand.exists():
            return cand
    raise SystemExit(f"파일을 찾을 수 없습니다: {p}")


def build_words(transcript: dict, replace: dict[str, str], drop: list[str]) -> list[dict]:
    words = []
    for seg in transcript["segments"]:
        for w in seg["words"]:
            text = w["text"]
            for a, b in replace.items():
                text = text.replace(a, b)
            if not text.strip() or text.strip() in drop:
                continue
            words.append({"text": text.strip(), "start": w["start"], "end": w["end"]})
    # 문장 단위 교정: {"원래 문장 일부": "바꿀 문장"} 중 공백이 있는 키는 연속 단어에 걸쳐 적용
    for a, b in replace.items():
        if " " not in a:
            continue
        src_tokens, dst_tokens = a.split(), b.split()
        n = len(src_tokens)
        i = 0
        while i <= len(words) - n:
            if [w["text"] for w in words[i:i + n]] == src_tokens:
                s, e = words[i]["start"], words[i + n - 1]["end"]
                step = (e - s) / max(1, len(dst_tokens))
                new = [{"text": t, "start": round(s + k * step, 3), "end": round(s + (k + 1) * step, 3)}
                       for k, t in enumerate(dst_tokens)]
                words[i:i + n] = new
                i += len(new)
            else:
                i += 1
    return words


def prepare_inserts(plan: dict, job_dir: Path, pub: Path, style: dict, width: int, height: int, duration: float) -> list[dict]:
    panel_h = round(height * style["panel"]["height"])
    out = []
    for idx, ins in enumerate(plan.get("inserts", [])):
        start, end = float(ins["start"]), min(float(ins["end"]), duration)
        if end - start < 0.2:
            log(f"인서트 {idx} 는 너무 짧아 건너뜁니다 ({start}~{end})")
            continue
        layout = ins.get("layout", "split")
        w, h = (width, panel_h) if layout == "split" else (width, height)
        if "template" in ins or "project" in ins:
            vars_ = ins.get("vars", {})
            key = hashlib.md5(json.dumps([ins.get("template"), ins.get("project"), vars_, round(end - start, 2), w, h],
                                         ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:10]
            dst = pub / "inserts" / f"{idx:02d}-{ins.get('template') or Path(ins['project']).name}-{key}.mp4"
            project = resolve_path(ins["project"], job_dir) if ins.get("project") else None
            if project and dst.exists() and any(f.stat().st_mtime > dst.stat().st_mtime for f in project.rglob("*.html")):
                dst.unlink()  # 직접 만든 카드가 수정됐으면 다시 렌더
            if not dst.exists():
                render_card(ins.get("template"), vars_, end - start, dst, w, h, project)
            kind = "video"
        else:
            src = resolve_path(ins["src"], job_dir)
            dst = pub / "inserts" / f"{idx:02d}-{src.name}"
            link_or_copy(src, dst)
            kind = "image" if src.suffix.lower() in IMAGE_EXT else "video"
        out.append({"start": start, "end": end, "src": dst.relative_to(pub).as_posix(),
                    "kind": kind, "layout": layout, "audio": bool(ins.get("audio", False))})
    return out


def remotion_cmd() -> list[str]:
    if not (REMOTION / "node_modules").exists():
        log("remotion/ 의존성 설치 (최초 1회)")
        run(["npm", "install"], cwd=REMOTION)
    return ["npx", "remotion"]


def loudnorm(src: Path, dst: Path, lufs: float) -> None:
    """2-pass loudnorm 으로 SNS 기준 음량(-14 LUFS)에 맞춘다. 영상은 그대로 복사."""
    res = run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(src), "-af",
               f"loudnorm=I={lufs}:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"], capture=True)
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", res.stderr, re.S)
    af = f"loudnorm=I={lufs}:TP=-1.5:LRA=11"
    if m:
        j = json.loads(m.group(0))
        af += (f":measured_I={j['input_i']}:measured_TP={j['input_tp']}:measured_LRA={j['input_lra']}"
               f":measured_thresh={j['input_thresh']}:offset={j['target_offset']}:linear=true")
    run(["ffmpeg", "-y", "-v", "error", "-i", str(src), "-c:v", "copy", "-af", af, "-ar", "48000",
         "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(dst)])


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("job")
    p.add_argument("--stills", action="store_true", help="최종 렌더 대신 확인용 스틸 이미지만 뽑는다")
    p.add_argument("--scale", type=float, default=1.0, help="해상도 배율 (0.5 = 빠른 미리보기)")
    p.add_argument("--concurrency", default=None, help="Remotion 동시 렌더 수 (예: 4 또는 50%%)")
    a = p.parse_args()

    job_dir = WORK / a.job
    if not job_dir.exists():
        raise SystemExit(f"{job_dir} 가 없습니다. 먼저 `python pipeline/prep.py <영상>` 을 실행하세요.")
    job = read_json(job_dir / "job.json")
    transcript = read_json(job_dir / "transcript.json") if (job_dir / "transcript.json").exists() else {"segments": []}
    plan_path = job_dir / "plan.json"
    plan = read_json(plan_path) if plan_path.exists() else {}
    if not plan:
        log("plan.json 이 없어 자막만 넣은 기본 계획으로 렌더합니다")

    width = int(plan.get("output", {}).get("width", 1080))
    height = int(plan.get("output", {}).get("height", 1920))
    fps = 30
    duration = float(job["duration"])
    style = load_style(plan.get("style", "default"), plan.get("style_overrides"))

    # 작업마다 별도의 public 폴더를 Remotion 에 넘긴다 (다른 작업 영상까지 복사하지 않도록)
    pub = job_dir / "public"
    pub.mkdir(parents=True, exist_ok=True)
    for f in (ROOT / "assets" / "fonts").glob("*.woff2"):
        link_or_copy(f, pub / "fonts" / f.name)
    link_or_copy(job_dir / job["cut"], pub / "speaker.mp4")

    inserts = prepare_inserts(plan, job_dir, pub, style, width, height, duration)
    music = None
    if plan.get("music"):
        src = resolve_path(plan["music"]["src"], job_dir)
        link_or_copy(src, pub / f"music{src.suffix}")
        music = {"src": f"music{src.suffix}", "volume": float(plan["music"].get("volume", 0.12))}
    sfx = []
    for i, s in enumerate(plan.get("sfx", [])):
        src = resolve_path(s["src"], job_dir)
        link_or_copy(src, pub / "sfx" / f"{i:02d}{src.suffix}")
        sfx.append({"src": f"sfx/{i:02d}{src.suffix}", "at": float(s["at"]), "volume": float(s.get("volume", 0.6))})

    props = {
        "video": "speaker.mp4",
        "sourceWidth": job["width"], "sourceHeight": job["height"],
        "durationInFrames": max(1, round(duration * fps)), "fps": fps, "width": width, "height": height,
        "style": style,
        "words": build_words(transcript, plan.get("replace", {}), plan.get("drop_words", [])),
        "highlights": plan.get("highlights", []),
        "inserts": inserts,
        "zooms": plan.get("zooms", []),
        "hook": plan.get("hook"),
        "music": music,
        "sfx": sfx,
    }
    props_path = job_dir / "props.json"
    write_json(props_path, props)
    rcmd = remotion_cmd()
    common_flags = [f"--props={props_path}", f"--public-dir={pub}"]
    if os.environ.get("REMOTION_BROWSER"):  # 인터넷이 막힌 환경에서 설치된 크롬을 쓰고 싶을 때
        common_flags.append(f"--browser-executable={os.environ['REMOTION_BROWSER']}")

    if a.stills:
        stills = job_dir / "stills"
        shutil.rmtree(stills, ignore_errors=True)
        times = {0.5, duration / 2, max(0, duration - 1)}
        for ins in inserts:
            times |= {ins["start"] + 0.1, (ins["start"] + ins["end"]) / 2}
        for t in sorted(times):
            frame = min(props["durationInFrames"] - 1, round(t * fps))
            run([*rcmd, "still", "src/index.ts", "Short", str(stills / f"{t:06.2f}s.jpg"), *common_flags,
                 f"--frame={frame}", "--scale=0.5", "--image-format=jpeg"], cwd=REMOTION)
        log(f"스틸 이미지 → {stills}")
        return

    raw = job_dir / "render.mp4"
    cmd = [*rcmd, "render", "src/index.ts", "Short", str(raw), *common_flags, "--codec=h264",
           f"--scale={a.scale}"]
    if a.concurrency:
        cmd.append(f"--concurrency={a.concurrency}")
    run(cmd, cwd=REMOTION)

    OUTPUT.mkdir(exist_ok=True)
    final = OUTPUT / f"{a.job}.mp4"
    loudnorm(raw, final, float(style.get("audio", {}).get("lufs", -14)))
    run(["ffmpeg", "-y", "-v", "error", "-ss", str(min(1.0, duration / 2)), "-i", str(final), "-frames:v", "1",
         "-q:v", "3", str(OUTPUT / f"{a.job}.jpg")])
    info = media_info(final)
    log(f"완성: {final}  ({info['width']}x{info['height']}, {info['duration']:.1f}s)")


if __name__ == "__main__":
    main()
