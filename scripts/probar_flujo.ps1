param(
    [string]$Url = "http://localhost:8080",
    [switch]$MarcarListo
)

$ErrorActionPreference = "Stop"
$clave = "prueba-" + [guid]::NewGuid().ToString("N")
$cuerpo = @{ product = "Cafe"; quantity = 2; unit_price = "3.50" } | ConvertTo-Json

$pedido = Invoke-RestMethod -Uri "$Url/orders/" -Method Post -Headers @{ "X-Idempotency-Key" = $clave } -ContentType "application/json" -Body $cuerpo
Write-Host "Pedido creado: ID=$($pedido.id) ESTADO=$($pedido.status)"

$consulta = Invoke-RestMethod -Uri "$Url/orders/$($pedido.id)" -Method Get
Write-Host "Consulta: ID=$($consulta.id) ESTADO=$($consulta.status)"

$repetido = Invoke-RestMethod -Uri "$Url/orders/" -Method Post -Headers @{ "X-Idempotency-Key" = $clave } -ContentType "application/json" -Body $cuerpo
if ($repetido.id -ne $pedido.id) { throw "La clave de idempotencia produjo otro pedido" }
Write-Host "Idempotencia: MISMO_ID"

if ($MarcarListo) {
    $listo = Invoke-RestMethod -Uri "$Url/orders/$($pedido.id)/ready" -Method Post
    if ($listo.status -ne "READY") { throw "El pedido no llego a READY" }
    Write-Host "Cocina: ESTADO=READY"
} else {
    Write-Host "Para marcarlo listo desde Swagger, usa POST /orders/$($pedido.id)/ready"
}

Write-Host "ID_PARA_EVIDENCIAS=$($pedido.id)"
