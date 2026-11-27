---
name: setup-video-tools
description: 영상 편집 도구 5개(Remotion, HyperFrames, FFmpeg, Whisper, yt-dlp)를 이 컴퓨터에 설치하고 각각 작동하는지 확인한다. "도구 설치해줘", "세팅해줘", "작동 확인해줘" 같은 요청에 사용.
---

# 영상 편집 도구 설치 + 작동 확인

1. 운영체제를 확인한다 (`uname` 또는 PowerShell `$PSVersionTable`).
2. 설치 스크립트를 실행한다. 몇 분 걸린다고 먼저 알린다.
   - macOS/Linux: `bash setup/install-mac.sh`
   - Windows: `powershell -ExecutionPolicy Bypass -File setup\install-windows.ps1`
   - Homebrew/winget 이 없다는 메시지가 나오면, 사용자가 직접 해야 할 일(설치 링크)을 한 줄로 안내하고 멈춘다.
     관리자 암호가 필요한 단계는 사용자에게 직접 실행해 달라고 한다.
3. 실제 작동 테스트: `PY pipeline/check.py --full` (PY 는 CLAUDE.md 참고).
   - Whisper 모델(약 1.6GB)을 처음 받으므로 시간이 걸린다.
   - ❌ 가 있으면 메시지를 읽고 고친 뒤 그 항목만 다시 확인한다.
4. 결과를 표로 보고한다: 도구 | 버전 | 작동 여부. 마지막에 다음 단계 한 줄:
   "`input/` 폴더에 영상을 넣고 `/edit-video input/파일.mp4` 라고 해 보세요."
