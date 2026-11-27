---
name: edit-video
description: 원본 영상을 받아 무음 컷 편집, 자막, 모션 그래픽 카드, 분할 레이아웃, 음량 정리까지 해서 9:16 숏폼으로 완성한다. "영상 편집해줘", "릴스 만들어줘", "쇼츠로 만들어줘" 같은 요청에 사용.
argument-hint: <영상 파일 또는 URL> [스타일이름]
---

# 원본 영상 → 완성 숏폼

입력: $ARGUMENTS   (CLAUDE.md 의 '전체 흐름'과 plan.json 형식을 따른다)

1. **준비**: URL 이면 `PY pipeline/download.py <URL> --out input` 으로 받는다. 파일이면 경로 확인.
   작업이름은 파일명 기반 짧은 영문/한글 (예: `ep01`).
2. **전처리**: `PY pipeline/prep.py <파일> --name <작업> --prompt "<영상 주제의 고유명사들>"`
   - 끝나면 job.json 의 원래 길이 → 잘린 길이를 기억해 둔다.
3. **대본 읽기**: `work/<작업>/transcript.txt` 를 끝까지 읽는다. 오타·고유명사 오류를 찾는다.
4. **편집 계획**: `work/<작업>/plan.json` 작성.
   - hook: 첫 문장 요지를 15자 안팎 질문/약속으로
   - highlights: 숫자·핵심어 위주로 문장당 최대 1개
   - inserts: 열거("다섯 가지", "첫째/둘째") → `cards`/`checklist`, 수치 → `stat`, 주제 제시 → `title`,
     프롬프트/명령 언급 → `prompt`. 말하는 시각에 맞춰 2.5~5초. 15~20초에 2~4개.
   - zooms: 인서트가 없는 강조 문장에 1.1 안팎 펀치인
   - 스타일 인자가 있으면 `"style": "<이름>"`
5. **검수**: `PY pipeline/render.py <작업> --stills` → `work/<작업>/stills/*.jpg` 를 Read 로 전부 본다.
   자막 겹침, 글자 넘침, 오타, 인서트 빈 화면, 얼굴 가림을 확인하고 plan.json 을 고쳐 다시 스틸. 최대 3회.
6. **렌더**: `PY pipeline/render.py <작업>` (첫 렌더는 HyperFrames 카드도 함께 만들어 몇 분 걸린다).
7. **보고**: 결과 파일 경로, 최종 길이(원본 대비 몇 초 줄었는지), 인서트 목록(시각·종류·내용), 수정 요청 예시 한 줄
   ("3초 카드 문구 바꿔줘", "자막 더 크게" 등). 수정 요청이 오면 plan.json 만 고쳐 4~6단계를 반복한다.
