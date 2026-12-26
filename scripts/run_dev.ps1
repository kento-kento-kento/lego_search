$ErrorActionPreference = "Stop"
if (-not (Test-Path ".venv")) {
  py -3.11 -m venv .venv
}
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
if (-not (Test-Path ".env")) {
  Copy-Item ".env.example" ".env"
  Write-Host ".env を作成しました。APP_ACCESS_TOKEN を変更してください。"
}
python -m uvicorn server.main:app --host 0.0.0.0 --port 8000 --reload
