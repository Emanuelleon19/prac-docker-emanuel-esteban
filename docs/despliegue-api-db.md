# Despliegue de pedidos y base de datos

Diagrama de la parte REST y PostgreSQL. El proxy y los servicios de caja y
cocina se incorporan desde la configuración de despliegue de la pareja.

```mermaid
flowchart LR
    estudiante[Estudiante] -->|HTTP / WebSocket| proxy[Proxy de entrada]
    proxy -->|HTTP 8000| api1[API REST réplica 1]
    proxy -->|HTTP 8000| api2[API REST réplica 2]
    api1 -->|DATABASE_URL, red privada| db[(PostgreSQL)]
    api2 -->|DATABASE_URL, red privada| db
    db --- volume[(Volumen persistente)]
    api1 -->|gRPC por red privada| caja[Caja]
    api2 -->|gRPC por red privada| caja
    api1 -->|TCP por red privada| cocina[Cocina]
    api2 -->|TCP por red privada| cocina
```

El proxy es el único servicio que debe publicar un puerto al host. PostgreSQL,
caja y cocina se mantienen en redes internas. Las dos réplicas REST comparten
`DATABASE_URL`; PostgreSQL conserva la tabla en el volumen definido por
Compose.

La persistencia se verifica creando un pedido, recreando los contenedores sin
borrar el volumen y consultando el mismo ID. La prueba de idempotencia de
PostgreSQL está en `tests/test_orders_postgres.py` y requiere `DATABASE_URL`.
