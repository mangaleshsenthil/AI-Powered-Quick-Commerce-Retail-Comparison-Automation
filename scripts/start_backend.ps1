$ErrorActionPreference = "Stop"

$root = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $root

$env:OLLAMA_MODELS = if ($env:OLLAMA_MODELS) { $env:OLLAMA_MODELS } else { "D:\ollama" }
$env:PYTHONPATH = ".\.python_packages"

python -c "import sys; sys.path.insert(0, r'.\.python_packages'); import uvicorn; uvicorn.run('backend.main:app', host='127.0.0.1', port=8000)"
