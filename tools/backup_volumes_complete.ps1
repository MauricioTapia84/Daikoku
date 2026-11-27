param(
    [string]$OutputDir = (Join-Path $PSScriptRoot "..\docs\data\evidence\backups"),
    [string]$Tag = ""
)

$ErrorActionPreference = "Stop"
$OutputDir = [System.IO.Path]::GetFullPath($OutputDir)
New-Item -ItemType Directory -Force -Path $OutputDir | Out-Null

$stamp = Get-Date -Format "yyyyMMdd-HHmmss"
$archive = Join-Path $OutputDir "daikoku-$stamp.tar"
$commit = (git rev-parse --short HEAD).Trim()
if (-not $Tag) { $Tag = $commit }

docker run --rm `
    -v daikoku_daikoku_sessions:/sessions:ro `
    -v daikoku_daikoku_traces:/traces:ro `
    -v "${OutputDir}:/backup" `
    alpine:3.20 `
    tar -cf "/backup/daikoku-$stamp.tar" -C / sessions traces

if ($LASTEXITCODE -ne 0) { throw "No se pudo crear el backup de volúmenes." }

@{
    created_at_utc = (Get-Date).ToUniversalTime().ToString("o")
    commit = $commit
    tag = $Tag
    archive = $archive
    sessions_volume = "daikoku_daikoku_sessions"
    traces_volume = "daikoku_daikoku_traces"
} | ConvertTo-Json -Depth 4 | Set-Content -Encoding UTF8 (Join-Path $OutputDir "daikoku-$stamp.json")

Write-Output "Backup creado: $archive"
