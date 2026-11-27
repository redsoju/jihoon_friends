# 스타일 파일

`default.json` 이 기준값입니다. 새 스타일은 **바꾸고 싶은 값만** 적으면 나머지는 default 에서 채워집니다.

```json
{
  "name": "clean_white",
  "description": "흰 박스 자막, 기울임 없음, 전체 화면 위주",
  "layout": "full",
  "caption": { "skewDeg": 0, "color": "#111111", "background": "rgba(255,255,255,0.92)", "shadow": "none", "fontSize": 80 }
}
```

## 항목

| 키 | 뜻 | 예시 |
| --- | --- | --- |
| `layout` | `dynamic`: 인서트가 있을 때만 위/아래 분할, `full`: 항상 전체 화면 | `"dynamic"` |
| `panel.height` | 분할 시 위 패널 높이 비율 | `0.48` |
| `panel.background` | 위 패널 배경 그라디언트 [위, 아래] | `["#3a3590", "#16163a"]` |
| `speaker.fullZoom` | 전체 화면일 때 화자 기본 확대 | `1.0` |
| `speaker.splitFocusY` | 분할 시 화자 영상에서 보여줄 세로 위치 (0 위 ~ 1 아래) | `0.3` |
| `hook.*` | 첫 몇 초 상단 제목 상자 (크기, 글자색, 배경, 세로 위치) | |
| `caption.fontSize` | 자막 크기(px, 화면 폭 1080 기준) | `96` |
| `caption.fontWeight` | 500 / 800 / 900 (Pretendard) | `900` |
| `caption.color` | 기본 글자색 | `"#ffffff"` |
| `caption.highlightColors` | 강조 단어 색. 2개 이상이면 위→아래 그라디언트 | `["#ffe3a3", "#f2a93b"]` |
| `caption.activeWordColor` | 지금 말하는 단어 색 (가라오케 효과). 끄려면 `null` | `"#7CFFB2"` |
| `caption.strokeColor` / `strokeWidth` | 외곽선 | `"#000"`, `6` |
| `caption.shadow` | CSS text-shadow | |
| `caption.skewDeg` | 기울임 (음수 = 오른쪽으로 기움) | `-8` |
| `caption.maxWords` / `maxChars` | 한 번에 보일 최대 단어 수 / 글자 수 | `3`, `12` |
| `caption.splitY` / `fullY` | 자막 세로 위치 (0 위 ~ 1 아래) — 분할일 때 / 전체 화면일 때 | `0.48`, `0.66` |
| `caption.animation` | `pop` / `slide` / `fade` / `none` | `"pop"` |
| `caption.background` | 자막 뒤 상자 색 (없으면 `null`) | `"rgba(0,0,0,0.6)"` |
| `audio.lufs` | 최종 음량 목표 (인스타·유튜브 숏폼 -14) | `-14` |

## 참고 영상에서 스타일 뽑을 때 보는 것 (`/learn-style`)

1. 화면 구성: 분할인가? 위 그래픽 영역이 화면의 몇 %인가? → `layout`, `panel.height`
2. 자막 위치: 자막 중심이 화면 위에서 몇 %인가? → `splitY`, `fullY`
3. 자막 크기: 한 글자 높이가 화면 폭의 몇 %인가? (폭 1080 기준 px 로 환산) → `fontSize`
4. 자막 모양: 기울임, 외곽선, 그림자, 상자, 강조색 → `skewDeg`, `stroke*`, `shadow`, `background`, `highlightColors`
5. 한 번에 몇 단어? → `maxWords`
6. 배경색 → `panel.background`
7. 템포: `report.json` 의 `avg_shot_seconds` 가 2초 미만이면 컷이 빠른 편 → `prep.py --min-silence 0.3`
