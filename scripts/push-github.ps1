#requires -Version 5.1
<#
    push-github.ps1 — Đẩy kho mã nguồn lên GitHub (không lưu PAT vào .git/config).
#>
param(
    [string]$Branch  = 'main',
    [string]$Remote  = 'origin',
    [string]$RepoUrl = ''
)

$ErrorActionPreference = 'Continue'
try { [Console]::OutputEncoding = [Text.Encoding]::UTF8 } catch {}

function Say([string]$text, [string]$color = 'Gray') { Write-Host $text -ForegroundColor $color }
function Fail([string]$text, [int]$code) { Say "[X] $text" 'Red'; exit $code }
function GitQuiet {
    param([Parameter(ValueFromRemainingArguments = $true)][string[]]$GitArgs)
    & git @GitArgs 2>$null | Out-Null
    return $LASTEXITCODE
}

$root = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $root

if ((GitQuiet rev-parse --is-inside-work-tree) -ne 0) { Fail "Thư mục hiện tại không phải kho Git: $root" 1 }
Say "[1/5] Thư mục kho mã nguồn: $root"

$dirty = & git status --porcelain 2>$null
if ($dirty) {
    Say '[!] Còn thay đổi chưa commit, hãy commit trước khi đẩy:' 'Yellow'
    & git status --short
    exit 2
}
Say '[2/5] Cây làm việc sạch'

if ((GitQuiet rev-parse --verify --quiet "refs/heads/$Branch") -ne 0) {
    Fail "Không tìm thấy nhánh '$Branch'." 6
}

if ([string]::IsNullOrWhiteSpace($RepoUrl)) {
    $RepoUrl = Read-Host 'Nhập URL kho GitHub (vd: https://github.com/tondaik113/agy-prompt-patcher.git)'
}
if ([string]::IsNullOrWhiteSpace($RepoUrl)) { Fail 'URL kho trống' 3 }
$RepoUrl = $RepoUrl.Trim()

GitQuiet remote remove $Remote | Out-Null
if ((GitQuiet remote add $Remote $RepoUrl) -ne 0) { Fail 'Thêm remote thất bại' 3 }

if ($RepoUrl -notmatch '^https://') {
    Say '[3/5] Dùng SSH key của máy'
    Say "[4/5] Đang đẩy nhánh $Branch ..."
    $env:GIT_TERMINAL_PROMPT = '0'
    & git push -u $Remote $Branch
    if ($LASTEXITCODE -ne 0) { Fail "Đẩy SSH thất bại (mã $LASTEXITCODE)" 5 }
} else {
    $token = $env:GITHUB_TOKEN
    if ([string]::IsNullOrWhiteSpace($token)) {
        Say 'Nhập GitHub Personal Access Token (ẩn ký tự, quyền repo):' 'Cyan'
        $secure = Read-Host 'PAT' -AsSecureString
        $bstr   = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
        try   { $token = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr) }
        finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr) }
    }
    if ([string]::IsNullOrWhiteSpace($token)) { Fail 'Thiếu token xác thực' 4 }

    $basic = [Convert]::ToBase64String([Text.Encoding]::ASCII.GetBytes("x-access-token:$token"))
    Say '[3/5] Đã cấu hình remote sạch (PAT chỉ dùng tạm trong header bộ nhớ)'
    Say "[4/5] Đang đẩy nhánh $Branch ..."
    $env:GIT_TERMINAL_PROMPT = '0'
    & git -c "http.extraheader=AUTHORIZATION: basic $basic" push -u $Remote $Branch
    $rc = $LASTEXITCODE
    $basic = $null
    $token = $null
    if ($rc -ne 0) { Fail "Đẩy HTTPS thất bại (mã $rc)" 5 }
}

$web = $RepoUrl -replace '\.git$', ''
Say ''
Say '[5/5] Hoàn tất!' 'Green'
& git remote -v
& git log --oneline -3
Say "Mở kho: $web" 'Cyan'
