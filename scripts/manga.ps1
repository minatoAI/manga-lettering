# Use pwsh -File from the current job's workspace. Scope environment to this process.
$ErrorActionPreference = 'Stop'
$cacheRoot = (New-Item -ItemType Directory -Force -Path 'work').FullName
$env:TEMP = $cacheRoot
$env:TMP = $cacheRoot
$env:UV_CACHE_DIR = Join-Path $cacheRoot 'uv-cache'
$env:UV_PYTHON_INSTALL_DIR = Join-Path $cacheRoot 'python'
$env:UV_PYTHON_PREFERENCE = 'only-managed'
$env:UV_LINK_MODE = 'copy'
$env:PYTHONUTF8 = '1'
$env:PYTHONDONTWRITEBYTECODE = '1'
uv run --no-project --python 3.12 --script (Join-Path $PSScriptRoot 'manga.py') @args
exit $LASTEXITCODE
