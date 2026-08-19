$ErrorActionPreference = 'Stop'
$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$BundledRoot = Join-Path $env:USERPROFILE '.cache\codex-runtimes\codex-primary-runtime\dependencies'
$PythonExe = if (Get-Command python -ErrorAction SilentlyContinue) { (Get-Command python).Source } elseif (Test-Path (Join-Path $BundledRoot 'python\python.exe')) { Join-Path $BundledRoot 'python\python.exe' } else { $null }
$PnpmExe = if (Get-Command pnpm -ErrorAction SilentlyContinue) { (Get-Command pnpm).Source } elseif (Test-Path (Join-Path $BundledRoot 'bin\fallback\pnpm.cmd')) { Join-Path $BundledRoot 'bin\fallback\pnpm.cmd' } else { $null }
if (-not $PythonExe -or -not $PnpmExe) { throw 'Python과 pnpm(Node.js)이 필요합니다.' }
if (-not (Test-Path (Join-Path $ProjectRoot '.venv\Scripts\python.exe'))) { & $PythonExe -m venv (Join-Path $ProjectRoot '.venv') }
& (Join-Path $ProjectRoot '.venv\Scripts\python.exe') -m pip install -r (Join-Path $ProjectRoot 'requirements.txt')
$BundledNodeDir = Join-Path $BundledRoot 'node\bin'
if (Test-Path $BundledNodeDir) { $env:PATH = "$BundledNodeDir;$env:PATH" }
& $PnpmExe install
if ($LASTEXITCODE -ne 0) { throw '프런트엔드 패키지 설치에 실패했습니다.' }
& $PnpmExe build
if ($LASTEXITCODE -ne 0) { throw '프런트엔드 빌드에 실패했습니다.' }
Write-Host '설치 완료. start.ps1을 실행하세요.' -ForegroundColor Green
