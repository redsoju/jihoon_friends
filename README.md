# 🎬 Claude Code 영상 편집 자동화

영상 하나 넣고 Claude Code 에게 **"이 영상 편집해줘"** 라고 하면
무음 컷 → 자막 → 모션 그래픽 카드 → 분할 레이아웃 → 음량 정리까지 해서 **9:16 숏폼**으로 완성합니다.

| # | 도구 | 하는 일 |
| --- | --- | --- |
| 01 | **Remotion** | 화자 영상 + 그래픽 + 자막을 합쳐 최종 영상 렌더 |
| 02 | **HyperFrames** | 위 패널에 들어가는 모션 그래픽 카드 (제목, 도구 카드, 숫자, 체크리스트, 채팅창) |
| 03 | **FFmpeg** | 말 없는 구간 자동 컷, 장면 분석, SNS 음량(-14 LUFS) 맞추기 |
| 04 | **Whisper** | 한국어 받아쓰기 → 단어 단위로 맞춰지는 자막 |
| 05 | **yt-dlp** | 참고하고 싶은 스타일의 영상 다운로드 |

## 1. 처음 한 번: 설치

준비물: [Claude Code](https://claude.com/claude-code), 그리고 macOS 는 [Homebrew](https://brew.sh), Windows 는 winget(기본 포함).

```bash
git clone https://github.com/redsoju/jihoon_friends.git
cd jihoon_friends
claude
```

Claude Code 에서:

```
/setup-video-tools
```

또는 그냥 *"아래 도구들을 내 컴퓨터에 설치하고, 각각 제대로 작동하는지 확인해줘"* 라고 말해도 됩니다.
직접 하려면 `bash setup/install-mac.sh` (Windows: `powershell -ExecutionPolicy Bypass -File setup\install-windows.ps1`).

## 2. 원하는 스타일 가르치기 (선택)

```
/learn-style https://www.youtube.com/shorts/xxxx 내스타일
```

참고 영상을 받아 장면·자막 위치·색·템포를 분석하고 `styles/내스타일.json` 을 만듭니다.
안 하면 기본 스타일(남보라 패널 + 굵은 기울임 흰 자막 + 금색 강조)로 만듭니다.

## 3. 편집

영상을 `input/` 폴더에 넣고:

```
/edit-video input/촬영본.mp4 내스타일
```

Claude 가 하는 일:
1. 무음 구간을 잘라 템포를 올리고, Whisper 로 받아쓰기
2. 대본을 읽고 편집 계획(`work/<작업>/plan.json`)을 세움 — 훅 문구, 강조 단어, 카드 위치, 펀치인
3. 확인용 스틸 이미지를 만들어 직접 보고 고침
4. 최종 렌더 → `output/<작업>.mp4`

결과가 마음에 안 들면 그냥 말하세요: *"카드 문구 바꿔줘"*, *"자막 더 크게"*, *"10초에 숫자 카드 넣어줘"*.

## 폴더 구조

```
input/        원본 영상, B-roll, 배경음악 (git 제외)
work/         작업 중간 파일: cut.mp4, transcript.txt, plan.json, stills/ (git 제외)
output/       완성 영상 (git 제외)
references/   참고 영상 분석 결과 (git 제외)
styles/       스타일 파일 (default.json + 내가 만든 것)
pipeline/     파이썬 스크립트 (download, prep, transcribe, analyze_style, hf_card, render, check)
hyperframes/  모션 그래픽 카드 템플릿 (templates/*.html)
remotion/     최종 합성 (src/Short.tsx, Captions.tsx)
assets/fonts/ Pretendard 폰트 (SIL OFL)
.claude/skills/  /setup-video-tools, /learn-style, /edit-video
CLAUDE.md     Claude Code 작업 지침
```

## 직접 명령으로 쓰기

```bash
PY=.venv/bin/python        # Windows: .venv\Scripts\python
$PY pipeline/download.py <URL> --out input              # 영상 받기
$PY pipeline/prep.py input/a.mp4 --name ep01            # 무음 컷 + 받아쓰기
$PY pipeline/hf_card.py --list                          # 카드 템플릿 목록
$PY pipeline/hf_card.py stat --var value=90 --var label="시간 단축" -o output/stat.mp4
$PY pipeline/render.py ep01 --stills                    # 확인용 스틸
$PY pipeline/render.py ep01                             # 최종 렌더
cd remotion && npm run studio                           # Remotion Studio 로 미리보기
```

## 참고

- Whisper 첫 실행 때 모델(약 1.6GB)을 받습니다. 느린 컴퓨터면 `--model small`.
- 다른 사람 영상은 **스타일 참고용**으로만 쓰고, 그대로 재업로드하지 마세요.
- Remotion 은 개인·소규모 팀(3인 이하) 무료, 그 이상 회사는 [회사 라이선스](https://www.remotion.dev/license)가 필요합니다.
