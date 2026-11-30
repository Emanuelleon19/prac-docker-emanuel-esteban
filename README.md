# CampusBite — Sistema de pedidos distribuido

Proyecto académico con REST, gRPC, Sockets TCP y WebSockets. Los pedidos y las claves de idempotencia se guardan en PostgreSQL; caja y cocina conservan estado interno temporal en memoria.

## Despliegue completo con Docker Compose

**Requisitos:** Docker Desktop en funcionamiento y Docker Compose V2. No es necesario instalar Python, generar archivos gRPC ni abrir terminales para cada servicio en la máquina anfitriona.

Desde una copia limpia del repositorio, ejecuta **un solo comando**.

**Windows (PowerShell):**

```powershell
powershell -ExecutionPolicy Bypass -File .\iniciar.ps1
```

**Linux o macOS:**

```bash
./iniciar.sh
```

El iniciador crea `.env` a partir de `.env.example` cuando no existe, genera una contraseña aleatoria para PostgreSQL, y ejecuta `docker compose up --build --wait`. No se guardan credenciales reales en Git.

Abre <http://localhost:8080/docs> para Swagger y utiliza `ws://localhost:8080/ws/orders/{order_id}` para las notificaciones. Si se cambia `PROXY_PORT` en `.env`, actualiza el puerto de estas direcciones.

| Servicio | Imagen / Dockerfile | Réplicas | Acceso |
| --- | --- | --- | --- |
| Proxy Nginx | `Dockerfile.proxy` | 1 | Único puerto publicado: `PROXY_PORT` (8080 por defecto) |
| API REST | `Dockerfile.api` | `API_REPLICAS` (2 por defecto) | Solo redes Docker, puerto interno `API_PORT` |
| Caja gRPC | `Dockerfile.billing` | 1 | Solo red `interna` |
| Cocina TCP | `Dockerfile.kitchen` | 1 | Solo red `interna` |
| PostgreSQL | `postgres:16.6-alpine3.20` | 1 | Solo red `interna`, volumen `pedidos_postgres` |

La red `frontal` conecta proxy con API; la red `interna` conecta API, PostgreSQL, caja y cocina. Nginx admite HTTP y WebSockets y reparte solicitudes entre las réplicas REST. Los pedidos persistentes se comparten por `DATABASE_URL`, configurado por Compose.

### Administración

```powershell
docker compose ps
docker compose logs -f
docker compose down
```

`docker compose down` conserva el volumen de pedidos. Para iniciar otra vez, usa el mismo comando de arranque. **No ejecutes `docker compose down -v` si quieres conservar los pedidos.**

Para cambiar el puerto de acceso o las réplicas, edita solo tu `.env` local, por ejemplo `PROXY_PORT=8081` o `API_REPLICAS=3`, y vuelve a ejecutar el comando de inicio. La contraseña y los demás parámetros se mantienen fuera de Git.

### Prueba rápida

Con todo ejecutándose:

```powershell
.\scripts\probar_flujo.ps1
```

Este script crea un pedido, lo consulta y verifica idempotencia. Para marcarlo listo desde PowerShell:

```powershell
.\scripts\probar_flujo.ps1 -MarcarListo
```

En Swagger, `POST /orders/{order_id}/ready` cambia el estado mediante TCP y la API envía la notificación por WebSockets. Para demostración manual y capturas, consulta [Pruebas de despliegue](docs/pruebas-despliegue.md).

### Decisiones de despliegue

- [ADR-006: PostgreSQL y volumen persistente](docs/adr-006-persistencia-pedidos.md)
- [ADR-007: exposición y redes](docs/adr-007-redes-y-exposicion.md)
- [ADR-008: escalabilidad y estado](docs/adr-008-escalabilidad-y-estado.md)
- [Diagrama de contenedores](docs/despliegue-api-db.md)
- [Bitácora técnica de Dockerización](docs/bitacora-ia-docker-esteban.md)

---

## Ejecución local sin Docker (práctica anterior)

## Requisitos

- Python 3.10 o superior
- pip

## Instalación

Desde la carpeta raíz del proyecto, crea y activa un entorno virtual:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Instala las dependencias fijadas:

```powershell
python -m pip install -r requirements.txt
```

## Generar el código gRPC

Desde la raíz del proyecto, después de instalar las dependencias:

```powershell
python -m grpc_tools.protoc -I . --python_out=. --grpc_python_out=. src/proto/billing.proto
```

Los archivos generados no se incluyen en Git. Repite este comando si cambia el
contrato `.proto`.

## Ejecutar los servicios

En una terminal con el entorno virtual activado, inicia caja:

```powershell
python -m src.billing_server
```

Caja escucha en `127.0.0.1:50051`. En otra terminal, también desde la raíz y con
el entorno activado, inicia REST:

```powershell
python -m uvicorn src.main:app --reload
```

La API queda disponible en <http://127.0.0.1:8000>. FastAPI publica la
documentación interactiva en <http://127.0.0.1:8000/docs> y el esquema OpenAPI
en <http://127.0.0.1:8000/openapi.json>.

## Endpoints

| Método | Ruta | Descripción |
|---|---|---|
| `POST` | `/orders/` | Crea un pedido y calcula `total` como `quantity * unit_price`. Requiere `X-Idempotency-Key`. |
| `GET` | `/orders/` | Lista todos los pedidos. |
| `GET` | `/orders/{order_id}` | Consulta un pedido por su ID de 8 caracteres. |
| `POST` | `/orders/{order_id}/pay` | Reintenta el pago de un pedido pendiente. No requiere cuerpo. |
| `PATCH` | `/orders/{order_id}/status` | Actualiza el estado a `PENDING`, `PREPARING`, `READY` o `PAID`. |

Ejemplo de cuerpo para crear un pedido:

```json
{
  "product": "Café",
  "quantity": 2,
  "unit_price": 3.50
}
```

El pedido se registra inicialmente con estado `PENDING`. REST llama a caja por
gRPC y, si el pago se aprueba, devuelve el pedido en `PAID`. La llamada tiene un
límite de espera de dos segundos. Si falla, REST responde `503` con el ID del
pedido y lo conserva en `PENDING`. El precio unitario debe
ser mayor que cero y tener hasta dos posiciones decimales. Los estados
aceptados están restringidos por el modelo; se permite seleccionar cualquiera
de ellos en una actualización.

## Prueba de idempotencia

Envía el mismo `POST` más de una vez con la misma clave y el mismo cuerpo. La
API devolverá el mismo pedido y no creará un duplicado:

```powershell
curl.exe -i -X POST "http://127.0.0.1:8000/orders/" `
  -H "Content-Type: application/json" `
  -H "X-Idempotency-Key: pedido-cliente-123" `
  -d '{"product":"Cafe","quantity":2,"unit_price":"3.50"}'
```

Repite el comando exactamente para comprobar que la respuesta conserva el
mismo `id`. Si se reutiliza una clave con un cuerpo diferente, la API responde
`409 Conflict`. Si falta la clave, FastAPI rechaza la petición. Con
`DATABASE_URL` configurada, PostgreSQL conserva los pedidos y las claves al
reiniciar la API. Sin esa variable se guardan en memoria. Las ventas y los
comprobantes se pierden al detener caja.

## Pruebas de caja y gRPC

Con el código gRPC generado:

```powershell
python -m unittest discover -s tests -v
```

Las seis pruebas levantan servidores gRPC locales temporales; no requieren
iniciar caja ni REST manualmente. Comprueban pagos, resumen de ventas,
reintentos, validaciones y desconexión de caja con recuperación del pago.

Para demostrar manualmente el fallo de caja:

1. Mantén REST ejecutándose y detén caja con `Ctrl+C` en su terminal.
2. Crea un pedido en `http://127.0.0.1:8000/docs` usando una nueva clave
   `X-Idempotency-Key`. Obtendrás `503` y el `order_id` en el detalle del error.
3. Consulta ese ID con `GET /orders/{order_id}`: estará en `PENDING`.
4. Inicia caja otra vez y ejecuta `POST /orders/{order_id}/pay` sin cuerpo.
   El pedido pasará a `PAID`.
5. Repite el pago: el pedido seguirá en `PAID` y no se registrará otra venta.

## Consultar ventas por gRPC

Con caja ejecutándose, desde PowerShell:

```powershell
@'
import grpc
from src.proto import billing_pb2, billing_pb2_grpc

with grpc.insecure_channel("127.0.0.1:50051") as channel:
    client = billing_pb2_grpc.BillingServiceStub(channel)
    summary = client.GetSalesSummary(billing_pb2.SalesSummaryRequest(), timeout=2)
    print("Ventas:", summary.sales_count)
    print("Total recaudado:", summary.total_revenue)
'@ | python -
```

## Documentación

- [ADR de persistencia de pedidos](docs/adr-006-persistencia-pedidos.md)
- [Diagrama de despliegue de pedidos y base](docs/despliegue-api-db.md)
- [Escenarios de calidad priorizados](docs/escenarios-calidad.md)
- [ADR de REST](docs/adr-001-rest.md)
- [ADR de gRPC](docs/adr-002-grpc.md)
- [Mapa de microservicios](docs/mapa-microservicios.md)
- [Prueba de caja no disponible](docs/prueba-grpc.md)

## Diagrama de Contexto C4 — Nivel 1

```mermaid
C4Context
    title Sistema de pedidos — Contexto

    Person(cliente, "Cliente", "Crea pedidos, consulta su estado y actualiza su avance.")
    System(sistema, "Sistema de pedidos", "API REST en FastAPI; persiste pedidos e idempotencia en PostgreSQL cuando se configura DATABASE_URL.")

    Rel(cliente, sistema, "Gestiona pedidos", "HTTPS/JSON")
```


## Cocina con Sockets TCP (Integrante 3; implementación asistida por IA)

En una tercera terminal con el entorno virtual activado, inicia cocina:

```powershell
python -m src.kitchen_server
```

Cocina escucha en `127.0.0.1:50052`. Inicia los tres procesos por separado:
**caja**, **cocina** y **REST**. Luego crea un pedido en
<http://127.0.0.1:8000/docs> con encabezado `X-Idempotency-Key` nuevo.

El flujo REST → gRPC → TCP registra el pago y recibe confirmación de cocina;
con todos los servicios activos el pedido pasa a `PREPARING`. Para simular que
el personal terminó de prepararlo, llama:

```powershell
# Cambia ABC12345 por el ID obtenido al crear tu pedido.
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/orders/ABC12345/ready"
```

Esto usa `READY_ORDER` por TCP y cambia el estado a `READY` en REST.
El estudiante puede abrir `ws://127.0.0.1:8000/ws/orders/{order_id}` para
seguir su pedido. Al conectarse, recibe `order_status` con el estado actual.
Si el pedido queda listo mientras la conexión está abierta, recibe
`order_ready`. Si se reconecta después, recibe `order_status` con `READY`.

Consulta los pasos y resultados en la [prueba de WebSockets](docs/prueba-websockets.md).

Si cocina está detenida cuando se crea un pedido, REST responde `503` **después
de cobrarlo**, pero conserva el pedido como `PAID`. Al reiniciar cocina:

```powershell
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/orders/ABC12345/dispatch"
```

El mismo endpoint permite resubir un pedido `PREPARING` si cocina se reinició.
Un reintento con el mismo ID no genera un segundo pedido en cocina; un ID
reutilizado con otro producto o cantidad es rechazado.

> Limitaciones: ventas, comprobantes, pedidos internos de cocina y
> notificaciones se mantienen en memoria; el cambio manual mediante
> `PATCH /orders/{id}/status` puede omitir la cocina. Para la demostración del
> flujo completo, utiliza `POST /orders/{id}/ready`.

### Pruebas TCP

```powershell
python -m unittest discover -s tests -p "test_kitchen_tcp.py" -v
```

Estas pruebas levantan un servidor TCP temporal y simulan la aprobación de pago
para verificar la integración. No reemplazan la demostración en vivo con caja
real. Ver [ADR de TCP](docs/adr-003-sockets-tcp.md),
[pruebas de TCP](docs/prueba-tcp.md) y
[bitácora de IA](docs/bitacora-ia-esteban.md).
