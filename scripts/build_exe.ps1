#requires -Version 5.1
<#
    build_exe.ps1 — Đóng gói bản chạy độc lập tiếng Việt (Windows x64) bằng PyInstaller.

    Đầu ra:
      dist\AgyPromptPatcher-VI.exe   (tệp .exe độc lập, đã nhúng recipes/, payloads/, data/)

    Lưu ý:
      - Khi chạy không đối số (nhấp đúp), tệp .exe tự mở giao diện đồ họa tiếng Việt.
      - Vẫn hỗ trợ đầy đủ mọi lệnh CLI:
          .\dist\AgyPromptPatcher-VI.exe --version
          .\dist\AgyPromptPatcher-VI.exe menu
          .\dist\AgyPromptPatcher-VI.exe status
          .\dist\AgyPromptPatcher-VI.exe verify
      - Nếu đặt thư mục recipes/ hoặc payloads/ cạnh tệp .exe, công cụ tự ưu tiên thư mục ngoài.
#>
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Push-Location $root
try {
    $py = (Get-Command python -ErrorAction SilentlyContinue)
    if (-not $py) { throw "Không tìm thấy python trong PATH." }

    & python -m PyInstaller --version | Out-Null
    if ($LASTEXITCODE -ne 0) {
        throw "Chưa cài PyInstaller. Cài bằng lệnh: pip install pyinstaller"
    }

    Write-Host "[1/3] Đang đóng gói AgyPromptPatcher-VI.exe ..." -ForegroundColor Cyan
    & python -m PyInstaller `
        --noconfirm `
        --clean `
        --onefile `
        --console `
        --name "AgyPromptPatcher-VI" `
        --add-data "recipes;recipes" `
        --add-data "payloads;payloads" `
        --add-data "data;data" `
        --hidden-import "tkinter" `
        --hidden-import "tkinter.ttk" `
        --hidden-import "tkinter.filedialog" `
        --hidden-import "tkinter.messagebox" `
        agy_patcher.py
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller build thất bại (exit $LASTEXITCODE)" }

    $exe = Join-Path $root "dist\AgyPromptPatcher-VI.exe"
    if (-not (Test-Path $exe)) { throw "Không thấy tệp thành phẩm: $exe" }

    Write-Host "[2/3] Kiểm thử nhanh tệp .exe vừa đóng gói ..." -ForegroundColor Cyan
    & $exe --version
    if ($LASTEXITCODE -ne 0) { throw "Smoke test --version thất bại" }
    & $exe recipes
    if ($LASTEXITCODE -ne 0) { throw "Smoke test recipes thất bại" }
    & $exe verify --help | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "Smoke test verify --help thất bại" }

    Write-Host "[3/3] Hoàn tất đóng gói:" -ForegroundColor Green
    Get-Item $exe | Select-Object FullName, Length, LastWriteTime | Format-Table -AutoSize
} finally {
    Pop-Location
}
