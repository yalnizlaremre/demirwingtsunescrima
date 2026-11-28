# Sunucudaki en guncel yedekleri (db + uploads) bu bilgisayardaki backups\ klasorune indirir.
# Windows Gorev Zamanlayicisi her hafta calistirir (kurulum: scripts\setup-local-backup.ps1).
# Elle calistirmak icin:  powershell -ExecutionPolicy Bypass -File .\scripts\pull-backup.ps1
#
# - Sifresiz, sadece bu is icin olusturulan anahtari kullanir: %USERPROFILE%\.ssh\wteo_backup
# - Indirilen dosya zaten varsa tekrar indirmez.
# - Yerelde son 12 veritabani ve son 4 dosya (uploads) yedegini tutar, eskileri siler.
# - Sonuc backups\pull-backup.log dosyasina yazilir.

param(
    [string]$ServerHost = "ubuntu@51.79.172.252",
    [int]$KeepDb = 12,
    [int]$KeepUploads = 4
)

$ErrorActionPreference = "Stop"
$RemoteDir = "/opt/wteo/backups"
$Key = Join-Path $env:USERPROFILE ".ssh\wteo_backup"
$LocalDir = Join-Path $PSScriptRoot "..\backups"
if (-not (Test-Path $LocalDir)) { New-Item -ItemType Directory -Path $LocalDir | Out-Null }
$LocalDir = (Resolve-Path $LocalDir).Path
$LogFile = Join-Path $LocalDir "pull-backup.log"

function Write-Log([string]$Message) {
    $line = "[{0}] {1}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $Message
    Write-Host $line
    Add-Content -Path $LogFile -Value $line -Encoding UTF8
}

$SshOpts = @("-i", $Key, "-o", "BatchMode=yes", "-o", "ConnectTimeout=30")

function Invoke-Remote([string]$Command) {
    $out = & ssh @SshOpts $ServerHost $Command
    if ($LASTEXITCODE -ne 0) { throw "ssh komutu basarisiz ($LASTEXITCODE): $Command" }
    return ($out | Out-String).Trim()
}

function Get-Latest([string]$Pattern, [string]$Label) {
    $remote = Invoke-Remote "ls -t $RemoteDir/$Pattern 2>/dev/null | head -n1"
    if ([string]::IsNullOrWhiteSpace($remote)) {
        Write-Log "UYARI: sunucuda $Label yedegi bulunamadi ($Pattern)."
        return
    }
    $name = Split-Path $remote -Leaf
    $target = Join-Path $LocalDir $name
    if (Test-Path $target) {
        Write-Log "$Label zaten indirilmis: $name"
        return
    }
    & scp @SshOpts -q "${ServerHost}:$remote" "$target"
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path $target) -or (Get-Item $target).Length -eq 0) {
        throw "$Label indirilemedi: $remote"
    }
    $kb = [math]::Round((Get-Item $target).Length / 1KB)
    Write-Log "$Label indirildi: $name ($kb KB)"
}

function Remove-Old([string]$Regex, [int]$Keep, [string]$Label) {
    $files = Get-ChildItem -Path $LocalDir -File | Where-Object { $_.Name -match $Regex } |
        Sort-Object Name -Descending
    $old = $files | Select-Object -Skip $Keep
    foreach ($f in $old) {
        Remove-Item $f.FullName
        Write-Log "Eski $Label yedegi silindi: $($f.Name)"
    }
}

try {
    if (-not (Test-Path $Key)) {
        throw "Anahtar yok: $Key. Once scripts\setup-local-backup.ps1 calistirin."
    }

    # Sunucudaki gece yedeklemesi calisiyor mu? (son 2 gunde yedek olmali)
    $fresh = Invoke-Remote "find $RemoteDir -maxdepth 1 -name 'db_*.sql.gz' -mtime -2 | head -n1"
    if ([string]::IsNullOrWhiteSpace($fresh)) {
        Write-Log "UYARI: sunucudaki en yeni veritabani yedegi 2 gunden eski! Gece yedeklemesi (cron) calismiyor olabilir."
    }

    Get-Latest "db_*.sql.gz" "Veritabani"
    Get-Latest "uploads_*.tar.gz" "Dosya (uploads)"

    Remove-Old '^db_\d{8}_\d{6}\.sql\.gz$' $KeepDb "veritabani"
    Remove-Old '^uploads_\d{8}_\d{6}\.tar\.gz$' $KeepUploads "uploads"

    Write-Log "Tamamlandi."
    exit 0
}
catch {
    Write-Log "HATA: $($_.Exception.Message)"
    exit 1
}
