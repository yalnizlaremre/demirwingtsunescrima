# Eski Hetzner sunucusundaki SON yedekleri bu bilgisayara indirir, fotograflari
# (uploads) yeni sunucuya yukler. Veritabanina DOKUNMAZ (yeni sunucudaki DB zaten guncel).
#   powershell -ExecutionPolicy Bypass -File .\scripts\fetch-old-server.ps1

param(
    [string]$OldHost = "root@188.34.180.17",
    [string]$NewHost = "ubuntu@51.79.172.252"
)

$ErrorActionPreference = "Stop"
$LocalDir = (Resolve-Path (Join-Path $PSScriptRoot "..\backups")).Path
$Key = Join-Path $env:USERPROFILE ".ssh\wteo_backup"
$NewOpts = @()
if (Test-Path $Key) { $NewOpts = @("-i", $Key) }

function Check([string]$What) { if ($LASTEXITCODE -ne 0) { throw "$What basarisiz (kod $LASTEXITCODE)" } }

Write-Host "==> 1/4 Eski sunucudaki en yeni yedekler bulunuyor"
$u = (& ssh -o StrictHostKeyChecking=accept-new $OldHost "ls -t /opt/wteo/backups/uploads_*.tar.gz | head -n1" | Out-String).Trim(); Check "ssh"
$d = (& ssh $OldHost "ls -t /opt/wteo/backups/db_*.sql.gz | head -n1" | Out-String).Trim(); Check "ssh"
Write-Host "  $u"
Write-Host "  $d"

Write-Host "==> 2/4 Bilgisayara indiriliyor (25 MB, biraz surebilir)"
$lu = Join-Path $LocalDir "hetzner_son_uploads.tar.gz"
$ld = Join-Path $LocalDir "hetzner_son_db.sql.gz"
& scp "${OldHost}:$u" "$lu"; Check "uploads indirme"
& scp "${OldHost}:$d" "$ld"; Check "db indirme"
Write-Host ("  uploads: {0} MB, db: {1} KB" -f [math]::Round((Get-Item $lu).Length/1MB,1), [math]::Round((Get-Item $ld).Length/1KB))

Write-Host "==> 3/4 Fotograflar yeni sunucuya gonderiliyor"
& scp @NewOpts "$lu" "${NewHost}:/tmp/hetzner_son_uploads.tar.gz"; Check "yeni sunucuya gonderme"

Write-Host "==> 4/4 Yeni sunucuda aciliyor"
$cmd = "V=`$(sudo docker volume ls -q --filter name=uploads_data | head -n1) && " +
       "sudo docker run --rm -v `$V:/data -v /tmp:/in:ro alpine tar xzf /in/hetzner_son_uploads.tar.gz -C /data && " +
       "echo uploads klasorunde `$(sudo docker run --rm -v `$V:/data alpine ls /data | wc -l) dosya var && " +
       "rm -f /tmp/hetzner_son_uploads.tar.gz"
& ssh @NewOpts -t $NewHost $cmd; Check "acma"

Write-Host ""
Write-Host "Tamam. Eski sunucunun son yedekleri: backups\hetzner_son_uploads.tar.gz ve backups\hetzner_son_db.sql.gz"
