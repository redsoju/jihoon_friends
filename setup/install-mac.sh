#!/usr/bin/env bash
# macOS(및 Linux) 설치 스크립트: FFmpeg · Node.js · Python 가상환경 · yt-dlp · Whisper · Remotion · HyperFrames
# 사용법: bash setup/install-mac.sh [--with-model]   (--with-model: Whisper 모델(약 1.6GB)까지 미리 받기)
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT="$(pwd)"
say() { printf "\n\033[1;35m▶ %s\033[0m\n" "$*"; }

if [[ "$(uname)" == "Darwin" ]]; then
  if ! command -v brew >/dev/null; then
    echo "Homebrew 가 없습니다. 먼저 https://brew.sh 의 한 줄 설치 명령을 터미널에 붙여넣어 설치한 뒤 다시 실행하세요."
    exit 1
  fi
  say "Homebrew 로 FFmpeg / Node.js / Python 설치"
  command -v ffmpeg >/dev/null || brew install ffmpeg
  if ! command -v node >/dev/null || [[ "$(node -p 'process.versions.node.split(".")[0]')" -lt 22 ]]; then
    brew install node
  fi
  command -v python3 >/dev/null || brew install python
else
  say "Linux: apt 로 FFmpeg / Python 설치 (Node.js 22+ 는 https://nodejs.org 참고)"
  command -v ffmpeg >/dev/null || sudo apt-get install -y ffmpeg
  command -v python3 >/dev/null || sudo apt-get install -y python3 python3-venv
  command -v node >/dev/null || { echo "Node.js 22 이상을 설치해 주세요."; exit 1; }
fi

say "Python 가상환경(.venv) + yt-dlp + Whisper(faster-whisper)"
[[ -d .venv ]] || python3 -m venv .venv
.venv/bin/python -m pip install -q --upgrade pip
.venv/bin/python -m pip install -q -r pipeline/requirements.txt

say "Remotion 설치 (remotion/)"
(cd remotion && npm install --no-fund --no-audit && npx remotion browser ensure)

say "HyperFrames 설치 (hyperframes/)"
(cd hyperframes && npm install --no-fund --no-audit && npx hyperframes browser ensure)

if [[ "${1:-}" == "--with-model" ]]; then
  say "Whisper 모델 미리 받기 (large-v3-turbo, 시간이 좀 걸립니다)"
  HF_HUB_DISABLE_XET=1 .venv/bin/python -c "from faster_whisper import WhisperModel; WhisperModel('large-v3-turbo', device='cpu', compute_type='int8')"
fi

say "작동 확인"
.venv/bin/python pipeline/check.py
echo
echo "완료! 실제 렌더까지 시험하려면: .venv/bin/python pipeline/check.py --full"
