# Contrato de despliegue para API y caja

Esta nota define la interfaz de despliegue de la parte REST y gRPC para
integrarla en Docker Compose.

## API REST

- Dockerfile: `Dockerfile.api`
- Proceso: `uvicorn src.main:app --host 0.0.0.0 --port 8000`
- Puerto interno: `8000`
- `DATABASE_URL`: cadena de conexión PostgreSQL; obligatoria para persistir
  pedidos y claves de idempotencia.
- `BILLING_ADDRESS`: host y puerto gRPC de caja. En Compose usar el nombre del
  servicio, por ejemplo `billing:50051`.
- `KITCHEN_HOST` y `KITCHEN_PORT`: host y puerto TCP de cocina. En Compose usar
  el nombre del servicio y el puerto interno de cocina.

Los valores de ejemplo están en `.env.example`. Compose debe interpolar esos
valores y el equipo debe proporcionar una contraseña propia en `.env`, que no
se versiona.

La API crea la tabla `orders` al inicializarse. El servicio de base de datos
debe estar saludable antes de iniciar las réplicas REST. La ruta `/health` se
usa como healthcheck HTTP de la API.

## Caja gRPC

- Dockerfile: `Dockerfile.billing`
- Proceso: `python -m src.billing_server`
- Puerto interno: `50051`
- `BILLING_HOST`: interfaz de escucha, por defecto `0.0.0.0` para permitir
  comunicación dentro de la red de contenedores.
- `BILLING_PORT`: puerto de escucha, por defecto `50051`.

Caja y API no publican puertos al host en sus Dockerfiles. El Compose y el proxy
deben decidir qué puertos se publican externamente; la base de datos y los
servicios internos deben quedarse en redes internas según el diseño acordado.

## Persistencia de pedidos

PostgreSQL guarda los campos del pedido y la clave de idempotencia en la misma
fila. La clave es única en la base compartida, de modo que las réplicas REST
consultan el mismo registro. El volumen persistente de PostgreSQL debe ser
definido por Compose.

La elección de PostgreSQL y la topología de red deben justificarse por la pareja
en sus ADR de despliegue. Esta nota solo fija las variables e interfaces que
necesita la integración.
