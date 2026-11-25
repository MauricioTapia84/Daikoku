param(
    [Parameter(Mandatory = $true)]
    [string]$Tag,
    [switch]$Production,
    [switch]$Staging
)

$ErrorActionPreference = "Stop"

$composeFile = "docker-compose.yml"
if ($Production) { $composeFile = "docker-compose.production.yml" }
if ($Staging) { $composeFile = "docker-compose.staging.yml" }

$images = @(
    "daikoku-daikoku-agent",
    "daikoku-daikoku-api",
    "daikoku-daikoku-dashboard",
    "daikoku-daikoku-mcp",
    "daikoku-daikoku-web"
)

foreach ($image in $images) {
    docker image inspect "${image}:${Tag}" *> $null
    if ($LASTEXITCODE -ne 0) { throw "La imagen ${image}:${Tag} no existe localmente." }
}

$env:DAIKOKU_IMAGE_TAG = $Tag
if ($Production) {
    docker compose -f $composeFile up -d --force-recreate
} elseif ($Staging) {
    docker compose -f $composeFile up -d --force-recreate
} else {
    docker compose -f $composeFile up -d --force-recreate
}

if ($LASTEXITCODE -ne 0) { throw "Falló el rollback al tag $Tag." }
Write-Output "Rollback iniciado con tag $Tag usando $composeFile"
