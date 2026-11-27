# Windows 설치 스크립트: FFmpeg · Node.js · Python 가상환경 · yt-dlp · Whisper · Remotion · HyperFrames
# 사용법 (PowerShell):  powershell -ExecutionPolicy Bypass -File setup\install-windows.ps1 [-WithModel]
param([switch]$WithModel)
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
function Say($m) { Write-Host "`n▶ $m" -ForegroundColor Magenta }
function Has($c) { [bool](Get-Command $c -ErrorAction SilentlyContinue) }
function Refresh-Path { $env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [Environment]::GetEnvironmentVariable("Path", "User") }

if (-not (Has winget)) { Write-Host "winget 이 없습니다. Microsoft Store 에서 '앱 설치 관리자'를 설치하세요."; exit 1 }

Say "winget 으로 FFmpeg / Node.js / Python 설치"
if (-not (Has ffmpeg)) { winget install -e --id Gyan.FFmpeg --accept-source-agreements --accept-package-agreements }
if (-not (Has node))   { winget install -e --id OpenJS.NodeJS.LTS --accept-source-agreements --accept-package-agreements }
if (-not (Has python)) { winget install -e --id Python.Python.3.12 --accept-source-agreements --accept-package-agreements }
Refresh-Path

Say "Python 가상환경(.venv) + yt-dlp + Whisper(faster-whisper)"
if (-not (Test-Path .venv)) { python -m venv .venv }
.\.venv\Scripts\python -m pip install -q --upgrade pip
.\.venv\Scripts\python -m pip install -q -r pipeline\requirements.txt

Say "Remotion 설치 (remotion\)"
Push-Location remotion; npm install --no-fund --no-audit; npx remotion browser ensure; Pop-Location

Say "HyperFrames 설치 (hyperframes\)"
Push-Location hyperframes; npm install --no-fund --no-audit; npx hyperframes browser ensure; Pop-Location

if ($WithModel) {
  Say "Whisper 모델 미리 받기 (large-v3-turbo)"
  .\.venv\Scripts\python -c "from faster_whisper import WhisperModel; WhisperModel('large-v3-turbo', device='cpu', compute_type='int8')"
}

Say "작동 확인"
.\.venv\Scripts\python pipeline\check.py
Write-Host "`n완료! 실제 렌더까지 시험하려면: .\.venv\Scripts\python pipeline\check.py --full"
