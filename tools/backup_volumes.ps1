param(
    [string]$OutputDir = (Join-Path $PSScriptRoot "..\docs\data\evidence\backups")
)

$ErrorActionPreference = "Stop"
$OutputDir = [System.IO.Path]::GetFullPath($OutputDir)
New-Item -ItemType Directory -Force -Path $OutputDir | Out-Null

$stamp = Get-Date -Format "yyyyMMdd-HHmmss"
$archive = Join-Path $OutputDir "daikoku-$stamp.tar"

$container = docker run --rm `
    -v daikoku_daikoku_sessions:/sessions:ro `
    -v daikoku_daikoku_traces:/traces:ro `
    -v "${OutputDir}:/backup" `
    alpine:3.20 `
    tar -cf "/backup/daikoku-$stamp.tar" -C / sessions traces

if ($LASTEXITCODE -ne 0) {
    throw "No se pudo crear el backup de los volúmenes Docker."
}

Write-Output "Backup creado: $archive"
