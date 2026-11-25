param(
    [Parameter(Mandatory = $true)]
    [string]$BackupFile
)

$ErrorActionPreference = "Stop"
$BackupFile = [System.IO.Path]::GetFullPath($BackupFile)
if (-not (Test-Path $BackupFile)) {
    throw "Backup no encontrado: $BackupFile"
}

docker compose down

$backupDirectory = Split-Path -Parent $BackupFile
$backupName = Split-Path -Leaf $BackupFile

docker run --rm `
    -v daikoku_daikoku_sessions:/sessions `
    -v daikoku_daikoku_traces:/traces `
    -v "${backupDirectory}:/backup:ro" `
    alpine:3.20 `
    tar -xf "/backup/$backupName" -C /

if ($LASTEXITCODE -ne 0) {
    throw "No se pudo restaurar el backup."
}

Write-Output "Backup restaurado. Ejecuta docker compose up -d --build para iniciar."
