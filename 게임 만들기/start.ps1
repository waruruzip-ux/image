$ErrorActionPreference = 'Stop'
$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$BundledRoot = Join-Path $env:USERPROFILE '.cache\codex-runtimes\codex-primary-runtime\dependencies'
$PythonExe = if (Get-Command python -ErrorAction SilentlyContinue) { (Get-Command python).Source } elseif (Test-Path (Join-Path $BundledRoot 'python\python.exe')) { Join-Path $BundledRoot 'python\python.exe' } else { $null }
if (-not $PythonExe) { throw 'Python 3.11 이상을 설치한 후 다시 실행하세요.' }
$VenvPython = Join-Path $ProjectRoot '.venv\Scripts\python.exe'
if (-not (Test-Path $VenvPython)) {
  & $PythonExe -m venv (Join-Path $ProjectRoot '.venv')
  & $VenvPython -m pip install -r (Join-Path $ProjectRoot 'requirements.txt')
}
$env:PYTHONPATH = $ProjectRoot
Start-Process 'http://127.0.0.1:8765' | Out-Null
& $VenvPython -m uvicorn backend.main:app --host 127.0.0.1 --port 8765

