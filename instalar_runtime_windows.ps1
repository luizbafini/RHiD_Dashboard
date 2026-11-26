$ErrorActionPreference = 'Stop'
$project = $PSScriptRoot
$tools = Join-Path $project '.tools\uv'
New-Item -ItemType Directory -Force -Path $tools | Out-Null
$uv = Join-Path $tools 'uv.exe'
if (-not (Test-Path -LiteralPath $uv)) {
    $archive = Join-Path $tools 'uv.zip'
    Invoke-WebRequest -Uri 'https://github.com/astral-sh/uv/releases/download/0.13.9/uv-x86_64-pc-windows-msvc.zip' -OutFile $archive
    $sha = [Security.Cryptography.SHA256]::Create()
    $stream = [IO.File]::OpenRead($archive)
    try { $hash = [BitConverter]::ToString($sha.ComputeHash($stream)).Replace('-', '').ToLowerInvariant() }
    finally { $stream.Dispose(); $sha.Dispose() }
    if ($hash -ne 'edd61f7f5728a56cc62455386661860bdfc7bab65872f39b0c25bdcc1d8e1beb') { throw 'Hash do uv invalido; instalacao interrompida.' }
    Expand-Archive -LiteralPath $archive -DestinationPath $tools -Force
    Remove-Item -LiteralPath $archive
}
$env:UV_PYTHON_INSTALL_DIR = Join-Path $project '.python'
$env:UV_PYTHON_BIN_DIR = Join-Path $project '.tools\bin'
$env:UV_PYTHON_INSTALL_BIN = '0'
$env:UV_PYTHON_INSTALL_REGISTRY = '0'
$env:UV_PYTHON_NO_REGISTRY = '1'
$env:UV_NO_MODIFY_PATH = '1'
$env:UV_CACHE_DIR = Join-Path $project '.cache\uv'
$env:PLAYWRIGHT_BROWSERS_PATH = Join-Path $project '.browsers'
& $uv python install 3.14
if ($LASTEXITCODE -ne 0) { throw 'Falha ao instalar o Python local.' }
$runtime = (& $uv python find --system --managed-python 3.14 | Select-Object -Last 1)
if ($LASTEXITCODE -ne 0 -or -not $runtime) { throw 'Python local nao encontrado.' }
$resolvedRuntime = (Resolve-Path -LiteralPath $runtime).Path
$runtimeRoot = [IO.Path]::GetFullPath($env:UV_PYTHON_INSTALL_DIR).TrimEnd('\') + '\'
if (-not $resolvedRuntime.StartsWith($runtimeRoot, [StringComparison]::OrdinalIgnoreCase)) { throw 'O Python encontrado nao pertence ao projeto.' }
$venv = Join-Path $project '.venv'
if ((Test-Path -LiteralPath $venv) -and ((Get-Item -LiteralPath $venv).LinkType -in @('Junction','SymbolicLink'))) { throw 'Ambiente .venv vinculado a outro local; interrompido.' }
& $uv venv --clear --seed --python $resolvedRuntime $venv
if ($LASTEXITCODE -ne 0) { throw 'Falha ao preparar o ambiente local.' }
$python = Join-Path $project '.venv\Scripts\python.exe'
& $uv pip install --python $python -r (Join-Path $project 'requirements.txt')
if ($LASTEXITCODE -ne 0) { throw 'Falha ao instalar dependencias.' }
& $python -m playwright install chromium
if ($LASTEXITCODE -ne 0) { throw 'Falha ao instalar o navegador local.' }
& $python -c "import runtime_projeto; runtime_projeto.registrar()"
if ($LASTEXITCODE -ne 0) { throw 'Falha ao registrar o ambiente local.' }
Write-Host 'Python, bibliotecas e navegador instalados dentro da pasta do projeto.'
