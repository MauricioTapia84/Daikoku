param(
    [string]$CertificateDirectory = (Join-Path $PSScriptRoot "..\deploy\certs")
)

$ErrorActionPreference = "Stop"
$CertificateDirectory = [System.IO.Path]::GetFullPath($CertificateDirectory)
New-Item -ItemType Directory -Force -Path $CertificateDirectory | Out-Null

$crt = Join-Path $CertificateDirectory "tls.crt"
$key = Join-Path $CertificateDirectory "tls.key"

if (-not (Get-Command openssl -ErrorAction SilentlyContinue)) {
    throw "OpenSSL no está disponible. Instala OpenSSL o monta certificados comerciales/CAS en deploy/certs."
}

openssl req -x509 -nodes -days 365 -newkey rsa:2048 `
    -keyout $key `
    -out $crt `
    -subj "/CN=localhost/O=Daikoku Local"

Write-Output "Certificados locales generados en $CertificateDirectory"
