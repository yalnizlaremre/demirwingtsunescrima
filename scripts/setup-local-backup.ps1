# BU BILGISAYARDA BIR KEZ calistirilir. Haftalik yedek indirmeyi kurar:
#   powershell -ExecutionPolicy Bypass -File .\scripts\setup-local-backup.ps1
#
# 1) Sadece yedek indirmek icin sifresiz bir SSH anahtari olusturur (%USERPROFILE%\.ssh\wteo_backup)
# 2) Anahtari sunucuya tanitir (sunucu sifresi BIR KEZ sorulur)
# 3) Windows Gorev Zamanlayicisi'na haftalik gorev ekler (Pazar 12:00; bilgisayar
#    o saatte kapaliysa acildiginda calisir)
# 4) Ilk indirmeyi hemen yapar

param(
    [string]$ServerHost = "ubuntu@51.79.172.252",
    [string]$Day = "Sunday",
    [string]$Time = "12:00"
)

$ErrorActionPreference = "Stop"
$SshDir = Join-Path $env:USERPROFILE ".ssh"
$Key = Join-Path $SshDir "wteo_backup"
$PullScript = (Resolve-Path (Join-Path $PSScriptRoot "pull-backup.ps1")).Path
$TaskName = "WTEO Haftalik Yedek"

Write-Host "==> 1/4 SSH anahtari"
if (-not (Test-Path $SshDir)) { New-Item -ItemType Directory -Path $SshDir | Out-Null }
if (Test-Path $Key) {
    Write-Host "Anahtar zaten var: $Key"
} else {
    # cmd uzerinden: bos parola (-N "") PowerShell surumlerinden bagimsiz dogru gecsin
    cmd /c "ssh-keygen -q -t ed25519 -N """" -C wteo-backup -f ""$Key"""
    if (-not (Test-Path $Key)) { throw "Anahtar olusturulamadi." }
    Write-Host "Anahtar olusturuldu: $Key"
}

Write-Host "==> 2/4 Anahtar sunucuya tanitiliyor (sunucu sifresini girin)"
$pub = (Get-Content "$Key.pub" -Raw).Trim()
$remoteCmd = "mkdir -p ~/.ssh && chmod 700 ~/.ssh && touch ~/.ssh/authorized_keys && " +
             "chmod 600 ~/.ssh/authorized_keys && (grep -qF '$pub' ~/.ssh/authorized_keys || echo '$pub' >> ~/.ssh/authorized_keys)"
& ssh -o StrictHostKeyChecking=accept-new $ServerHost $remoteCmd
if ($LASTEXITCODE -ne 0) { throw "Anahtar sunucuya eklenemedi." }

& ssh -i $Key -o BatchMode=yes $ServerHost "echo baglanti-tamam"
if ($LASTEXITCODE -ne 0) { throw "Anahtarla sifresiz baglanti calismadi." }

Write-Host "==> 3/4 Haftalik gorev ekleniyor ($Day $Time)"
$action = New-ScheduledTaskAction -Execute "powershell.exe" `
    -Argument "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$PullScript`""
$trigger = New-ScheduledTaskTrigger -Weekly -DaysOfWeek $Day -At $Time
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Hours 1)
Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger -Settings $settings `
    -Description "Demir Wing Tsun sunucusundaki veritabani ve dosya yedeklerini backups klasorune indirir." `
    -Force | Out-Null
Write-Host "Gorev eklendi: '$TaskName'"

Write-Host "==> 4/4 Ilk yedek indiriliyor"
& powershell.exe -NoProfile -ExecutionPolicy Bypass -File $PullScript
Write-Host ""
Write-Host "Kurulum tamam. Yedekler: $(Resolve-Path (Join-Path $PSScriptRoot '..\backups'))"
Write-Host "Kayit dosyasi: backups\pull-backup.log"
