# Build InputLock.exe with PyInstaller (run from project root with venv active)
Write-Host "Building InputLock.exe..."
python -m PyInstaller --noconfirm InputLock.spec
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
Write-Host ""
Write-Host "Done: dist\InputLock.exe"
