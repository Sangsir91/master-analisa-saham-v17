$ErrorActionPreference = "Stop"
$App = $PSScriptRoot
$Root = Split-Path $App -Parent
$Python = Join-Path $Root ".venv\Scripts\python.exe"
if (!(Test-Path $Python)) { throw "Python .venv tidak ditemukan: $Python" }
$Universe = Join-Path $Root "top150_atv20_selected.csv"
if (!(Test-Path $Universe) -and !(Test-Path (Join-Path $App "top150_atv20_selected.csv"))) {
    throw "Universe Top150 tidak ditemukan di $Root atau folder aplikasi."
}
& $Python -m streamlit run (Join-Path $App "app.py")
