$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$archivo = Join-Path $PSScriptRoot ".env"
if (-not (Test-Path $archivo)) {
    $plantilla = Get-Content (Join-Path $PSScriptRoot ".env.example") -Raw -Encoding UTF8
    $bytes = New-Object byte[] 24
    $generador = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    try {
        $generador.GetBytes($bytes)
    } finally {
        $generador.Dispose()
    }
    $secreto = [System.BitConverter]::ToString($bytes).Replace("-", "").ToLowerInvariant()
    $contenido = $plantilla.Replace("REEMPLAZAR_POR_SECRETO", $secreto)
    [System.IO.File]::WriteAllText($archivo, $contenido, [System.Text.UTF8Encoding]::new($false))
    Write-Host "Configuracion local generada en .env (no se sube a Git)."
}

docker compose up --build --wait
if ($LASTEXITCODE -ne 0) {
    throw "No se pudo iniciar CampusBite. Revisa docker compose ps y docker compose logs."
}
Write-Host "CampusBite iniciado. Abre http://localhost:8080/docs (o el puerto PROXY_PORT de .env)."
