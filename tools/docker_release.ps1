param(
    [ValidateSet("build", "rollback")]
    [string]$Action = "build",
    [string]$Tag = ""
)

$ErrorActionPreference = "Stop"
$commit = (git rev-parse --short HEAD).Trim()
if (-not $Tag) { $Tag = $commit }

if ($Action -eq "build") {
    docker compose build
    if ($LASTEXITCODE -ne 0) { throw "Falló el build de imágenes." }

    docker tag daikoku-daikoku-agent:$Tag daikoku-daikoku-agent:$Tag 2>$null
    docker compose up -d
    Write-Output "Release local iniciado con tag de commit: $Tag"
}
else {
    if (-not $Tag) { throw "Se requiere --Tag para rollback." }
    docker compose down
    docker compose up -d --build
    Write-Output "Rollback local reconstruido desde el estado actual; conserva commit $commit como referencia."
}
