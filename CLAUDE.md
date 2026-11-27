# 영상 편집 자동화 — Claude Code 작업 지침

이 저장소는 Claude Code 가 다섯 도구로 숏폼(9:16) 영상을 편집하는 작업장이다.
사용자는 한국어로 말한다. 답변도 한국어로, 비개발자도 알아듣게 짧게.

| 도구 | 역할 | 위치 |
| --- | --- | --- |
| **yt-dlp** | 참고(스타일) 영상·소스 영상 다운로드 | `pipeline/download.py` |
| **FFmpeg** | 무음 컷 편집, 장면 분석, 음량(-14 LUFS) 맞추기 | `pipeline/prep.py`, `render.py` |
| **Whisper** | 한국어 받아쓰기 + 단어 단위 타임스탬프 (faster-whisper) | `pipeline/transcribe.py` |
| **HyperFrames** | 위 패널에 들어갈 모션 그래픽 카드 (HTML → MP4) | `hyperframes/templates/*.html`, `pipeline/hf_card.py` |
| **Remotion** | 최종 합성: 화자 영상 + 분할 레이아웃 + 자막 + 인서트 | `remotion/src/` |

## 파이썬 실행

항상 가상환경의 파이썬을 쓴다. 아래 문서의 `PY` 는:
- macOS/Linux: `.venv/bin/python`
- Windows: `.venv\Scripts\python`

`.venv` 가 없으면 설치부터 (`/setup-video-tools`).

## 전체 흐름

```
input/원본.mp4
  │  PY pipeline/prep.py input/원본.mp4 --name 작업이름 [--prompt "고유명사 힌트"]
  ▼
work/작업이름/  cut.mp4 · transcript.txt · transcript.json · job.json
  │  ← Claude 가 transcript.txt 를 읽고 plan.json 작성 (아래 형식)
  │  PY pipeline/render.py 작업이름 --stills   → stills/*.jpg 를 직접 열어 확인·수정
  ▼
  │  PY pipeline/render.py 작업이름
  ▼
output/작업이름.mp4 (+ .jpg 썸네일)
```

### 1) 전처리 — `prep.py`
- 무음(-35dB, 0.45초 이상)을 잘라 템포를 올리고 30fps H.264 로 맞춘 뒤 Whisper 로 받아쓴다.
- 말이 너무 잘리면 `--min-silence 0.7` / `--pad 0.2`, 잡음 때문에 안 잘리면 `--noise -30`.
- 컷 편집이 필요 없으면 `--no-cut`. 고유명사가 많으면 `--prompt "클로드 코드, Remotion, HyperFrames"`.
- Whisper 기본 모델은 `large-v3-turbo` (첫 실행 때 약 1.6GB 다운로드). 느린 PC 는 `--model small`.

### 2) 편집 계획 — `work/<작업>/plan.json` (Claude 가 작성)
`transcript.txt` 를 끝까지 읽고 내용 흐름에 맞춰 작성한다. 시각은 모두 **cut.mp4 기준 초**.

```json
{
  "style": "default",
  "hook": { "text": "인스타 영상, 아직도 손으로 편집하세요?", "start": 0.1, "end": 3.0 },
  "highlights": ["다섯 가지", "자동으로"],
  "replace": { "클로드 코드": "Claude Code", "리모션": "Remotion" },
  "drop_words": ["어", "음"],
  "zooms": [{ "start": 1.5, "end": 3.2, "scale": 1.12 }],
  "inserts": [
    { "start": 3.3, "end": 6.3, "template": "cards", "vars": { "title": "영상 편집 도구", "badge": "5", "items": "Remotion|HyperFrames|FFmpeg|Whisper|yt-dlp" } },
    { "start": 9.0, "end": 12.0, "template": "stat", "vars": { "value": "90", "suffix": "%", "label": "편집 시간 단축" } },
    { "start": 15.0, "end": 18.0, "project": "hf/intro", "layout": "split" },
    { "start": 20.0, "end": 23.0, "src": "input/broll.mp4", "layout": "full" }
  ],
  "music": { "src": "input/bgm.mp3", "volume": 0.12 },
  "sfx": [{ "src": "input/whoosh.mp3", "at": 3.3, "volume": 0.5 }],
  "style_overrides": { "caption": { "fontSize": 88 } }
}
```

필드 설명 (전부 선택 사항):
- `style`: `styles/<이름>.json`. 없으면 `default`.
- `hook`: 첫 2~3초 상단 제목. 영상의 핵심 질문/약속을 15자 안팎으로.
- `highlights`: 금색 그라디언트로 강조할 말 (숫자, 핵심 명사). 문장당 0~1개, 남발 금지.
- `replace`: Whisper 오타 교정. 공백 없는 키는 단어 안에서 치환, 공백 있는 키는 연속 단어를 통째로 교체.
- `drop_words`: 자막에서 뺄 군말.
- `zooms`: 전체 화면 구간의 펀치인(1.08~1.15). 강조 문장, 문단 시작에. 컷 편집 이음새를 가리는 데도 좋다.
- `inserts`: 위 패널(기본 `layout: "split"`) 또는 전체 화면(`"full"`)에 띄울 것.
  - `template` + `vars`: HyperFrames 템플릿. 목록과 변수는 `PY pipeline/hf_card.py --list`.
    `title`(제목 카드), `cards`(도구/항목 카드 최대 6개), `stat`(숫자 카운트업), `checklist`(단계 체크, 최대 5개), `prompt`(채팅창 타이핑).
  - `project`: 템플릿으로 안 되는 그래픽은 `work/<작업>/hf/<이름>/index.html` 에 HyperFrames 컴포지션을 직접 만든다
    (`hyperframes/templates/title.html` 을 복사해 시작; 크기 1080×922, 길이는 인서트 길이와 같게, `assets/` 는 `hyperframes/assets` 복사).
  - `src`: 사용자가 준 이미지/영상(B-roll). `input/` 에 둔다.
  - 인서트는 말하는 내용과 **동시에** 나와야 한다: 해당 단어가 나오는 시각 0.1~0.2초 전에 시작.
  - 2.5~5초 길이, 15~20초에 2~4개 정도가 숏폼 템포. 인서트끼리 0.4초 미만 간격이면 패널이 이어진다.
- `music` / `sfx`: 사용자가 파일을 줬을 때만. 배경음악 볼륨 0.08~0.15.
- `output`: 기본 `{ "width": 1080, "height": 1920 }`.

### 3) 확인 → 렌더
- `PY pipeline/render.py <작업> --stills` 로 스틸을 뽑아 **Read 로 이미지를 직접 보고** 확인한다:
  자막이 얼굴을 가리는지, 글자가 넘치는지, 인서트 타이밍·내용이 맞는지. 고칠 게 있으면 plan.json 수정 후 다시.
- 괜찮으면 `PY pipeline/render.py <작업>` → `output/<작업>.mp4`. 빠른 시안은 `--scale 0.5`.
- 사용자에게는 결과 경로, 길이, 잘라낸 시간, 들어간 인서트 목록을 짧게 보고한다.

## 스타일 (`styles/*.json`)
- `default.json` 이 기준값. 다른 스타일 파일은 바꿀 값만 적어도 된다 (나머지는 default 에서 채움).
- 참고 영상에서 스타일 만들기: `/learn-style <URL>` (자세한 방법은 `styles/README.md`).

## 규칙
- `input/`, `work/`, `output/`, `references/` 는 git 에 올리지 않는다 (영상 용량).
- 사용자의 원본 파일은 수정·삭제하지 않는다. 결과는 항상 `output/` 에.
- 다운로드는 사용자가 권리를 가진 영상이거나 스타일 참고용으로만. 남의 영상을 그대로 재업로드하는 편집은 하지 않는다.
- 렌더가 실패하면 에러 마지막 부분을 읽고 원인을 고친 뒤 다시 시도한다. 같은 실패를 반복하지 않는다.
- 인터넷이 막힌 곳에서 Remotion 이 크롬을 못 받으면: 환경변수 `REMOTION_BROWSER` 에 설치된 크롬/headless-shell 경로를 넣는다.
