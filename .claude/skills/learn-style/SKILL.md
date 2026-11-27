---
name: learn-style
description: 원하는 스타일의 참고 영상(URL 또는 파일)을 분석해 자막·레이아웃·색감·템포를 따라 하는 스타일 파일(styles/<이름>.json)을 만든다. "이 영상 스타일로", "이런 느낌으로 편집해줘" 같은 요청에 사용.
argument-hint: <URL 또는 파일> [스타일이름]
---

# 참고 영상 → 스타일 파일

입력: $ARGUMENTS

1. 분석 재료 뽑기: `PY pipeline/analyze_style.py <URL/파일> --name <스타일이름>`
   (이름이 없으면 영어 소문자로 짧게 지어서 사용. 예: `purple_split`)
2. `references/<이름>/contact.jpg` 와 `frames/*.jpg` 여러 장을 **Read 로 직접 본다**. `report.json` 도 읽는다.
3. 다음을 관찰해 적는다 (styles/README.md 의 체크리스트):
   - 레이아웃: 화면 분할(위 그래픽/아래 화자)인지, 전체 화면인지, 분할 비율
   - 자막: 위치(세로 %), 크기(화면 폭 대비), 굵기, 기울임, 색, 외곽선/그림자, 박스 유무, 한 번에 몇 단어, 강조 색
   - 배경/패널 색 (대표 색 두 개, hex)
   - 템포: 평균 컷 길이(`avg_shot_seconds`), 말 속도 → `prep.py` 의 `--min-silence` 추천값
   - 음량: `loudness_lufs` (숏폼은 보통 -14 근처)
4. `styles/<이름>.json` 작성 — default.json 과 **다른 값만** 적는다. `description` 에 한 줄 요약.
5. 확인: 작업 중인 영상이 있으면 그 plan.json 의 `style` 을 바꿔 `render.py --stills` 로 비교 이미지를 만들어 보여준다.
   없으면 관찰 내용과 만든 스타일을 표로 요약한다.
6. 스타일은 흉내만 낸다. 참고 영상의 로고·캐릭터·문구를 그대로 가져오지 않는다.
