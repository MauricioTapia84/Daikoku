param(
    [string]$Tag = ""
)

$ErrorActionPreference = "Stop"
$commit = (git rev-parse --short HEAD).Trim()
if (-not $Tag) { $Tag = $commit }

$images = @(
    "daikoku-daikoku-agent",
    "daikoku-daikoku-api",
    "daikoku-daikoku-dashboard",
    "daikoku-daikoku-mcp",
    "daikoku-daikoku-web"
)

docker compose build
if ($LASTEXITCODE -ne 0) { throw "Falló el build base de Docker." }

foreach ($image in $images) {
    docker tag "${image}:latest" "${image}:${Tag}"
    if ($LASTEXITCODE -ne 0) { throw "No se pudo etiquetar $image:$Tag" }
}

@{
    created_at_utc = (Get-Date).ToUniversalTime().ToString("o")
    commit = $commit
    tag = $Tag
    images = $images | ForEach-Object { "${_}:${Tag}" }
} | ConvertTo-Json -Depth 4 | Set-Content -Encoding UTF8 (Join-Path $PSScriptRoot "..\docs\data\evidence\release_manifest.json")

Write-Output "Release creado y etiquetado: $Tag"
