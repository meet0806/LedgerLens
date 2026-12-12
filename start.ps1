Set-Location -LiteralPath $PSScriptRoot
$python = if (Test-Path -LiteralPath ".venv\Scripts\python.exe") { ".venv\Scripts\python.exe" } else { "python" }
& $python -m uvicorn app:app --host 127.0.0.1 --port 8765
