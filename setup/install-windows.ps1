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

# 진짜 Python 찾기. Windows 에는 Microsoft Store 로 연결되는 가짜 python.exe (WindowsApps) 가 기본으로 있어서
# Get-Command python 만으로는 설치 여부를 알 수 없다. 실제로 실행되는지까지 확인한다.
function Find-Python {
  $cands = @()
  if (Has py) { foreach ($v in "-3.12", "-3") { try { $p = (& py $v -c "import sys; print(sys.executable)" 2>$null); if ($p) { $cands += $p.Trim() } } catch {} } }
  $cands += (Get-Command python -All -ErrorAction SilentlyContinue | Where-Object { $_.Source -notlike "*\WindowsApps\*" } | ForEach-Object Source)
  $cands += Get-ChildItem "$env:LOCALAPPDATA\Programs\Python\Python3*\python.exe", "$env:ProgramFiles\Python3*\python.exe" -ErrorAction SilentlyContinue | ForEach-Object FullName
  foreach ($c in $cands) {
    if ($c -and (Test-Path $c)) {
      try { $ver = (& $c -c "import sys; print(sys.version_info >= (3, 10))" 2>$null); if ($ver -match "True") { return $c } } catch {}
    }
  }
  return $null
}

$Python = Find-Python
if (-not $Python) {
  winget install -e --id Python.Python.3.12 --accept-source-agreements --accept-package-agreements
  Refresh-Path
  $Python = Find-Python
}
if (-not $Python) { Write-Host "Python 설치를 확인하지 못했습니다. PowerShell 을 닫았다 다시 열고 이 스크립트를 다시 실행하세요."; exit 1 }
Write-Host "Python: $Python"
Refresh-Path

Say "Python 가상환경(.venv) + yt-dlp + Whisper(faster-whisper)"
if (-not (Test-Path .venv\Scripts\python.exe)) {
  if (Test-Path .venv) { Remove-Item -Recurse -Force .venv }   # 실패한 반쪽짜리 가상환경 정리
  & $Python -m venv .venv
}
.\.venv\Scripts\python -m pip install -q --upgrade pip
.\.venv\Scripts\python -m pip install -q -r pipeline\requirements.txt

Say "Remotion 설치 (remotion\)"
Push-Location remotion; npm install --no-fund --no-audit; npx remotion browser ensure; Pop-Location

Say "HyperFrames 설치 (hyperframes\)"
Push-Location hyperframes; npm install --no-fund --no-audit; npx hyperframes browser ensure; Pop-Location

if ($WithModel) {
  Say "Whisper 모델 미리 받기 (large-v3-turbo)"
  $env:HF_HUB_DISABLE_XET = "1"
  .\.venv\Scripts\python -c "from faster_whisper import WhisperModel; WhisperModel('large-v3-turbo', device='cpu', compute_type='int8')"
}

Say "작동 확인"
.\.venv\Scripts\python pipeline\check.py
Write-Host "`n완료! 실제 렌더까지 시험하려면: .\.venv\Scripts\python pipeline\check.py --full"
