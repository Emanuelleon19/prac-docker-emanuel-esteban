# ADR-006: Persistencia de pedidos en PostgreSQL

- **Estado:** Decisión de despliegue para la práctica de Dockerización
- **Decisores:** Emanuel y Esteban

## Contexto

La API anterior guarda pedidos y claves de idempotencia en diccionarios del
proceso. Los datos se pierden al reiniciar y cada réplica tendría una copia
distinta. La práctica pide que los pedidos sobrevivan a la detención y
eliminación de los contenedores y que la API pueda ejecutarse con dos réplicas.

## Decisión

Guardar pedidos e idempotencia en PostgreSQL, ejecutado como servicio separado
en un contenedor. Las réplicas REST se conectan a la misma base usando
`DATABASE_URL`. Un volumen de Docker conservará los datos cuando se recreen los
contenedores.

La tabla `orders` guarda ID, producto, cantidad, precio unitario, total, estado,
clave de idempotencia y huella de la solicitud. La clave es única. Si dos
réplicas reciben simultáneamente la misma clave, PostgreSQL deja insertar una
solicitud y la otra recupera el pedido existente. Reutilizar una clave con
otros datos produce conflicto.

## Alternativas consideradas

- **Mantener diccionarios en memoria:** no persiste tras reinicio y no comparte
  estado entre réplicas REST.
- **SQLite en archivo:** simple para un proceso, pero no es una base de datos
  servidor compartida adecuada para varias réplicas escribiendo.
- **PostgreSQL:** requiere un contenedor y configuración adicional, pero ofrece
  una base compartida y un volumen persistente para esta práctica.

## Consecuencias

- Los pedidos e índices de idempotencia sobreviven al reinicio si Compose
  conserva el volumen de PostgreSQL.
- Las réplicas REST consultan el mismo estado y pueden atender reintentos desde
  cualquiera de ellas.
- La base debe estar saludable antes de iniciar REST.
- Credenciales y `DATABASE_URL` se configuran por entorno; los secretos reales
  no se guardan en Git.
- Ventas/comprobantes de caja, pedidos internos de cocina y suscripciones
  WebSocket siguen en memoria en esta etapa; este ADR solo persiste pedidos y
  claves de idempotencia.

## Escenarios de calidad relacionados

- Integridad e idempotencia: mismo pedido repetido conserva ID y pago.
- Persistencia: los pedidos sobreviven al ciclo de detener y recrear Compose.
- Escalabilidad: dos réplicas REST consultan el mismo registro compartido.

## Evidencia requerida

Crear un pedido, detener y recrear el stack conservando el volumen, y consultar
el mismo ID. Repetir una clave en ambas réplicas y comprobar que se obtiene el
mismo pedido. Registrar los resultados después de ejecutar estas pruebas en
Docker.

## Evidencia registrada

Prueba manual en Docker, 2026-11-30:

- Con dos réplicas sin `DATABASE_URL`, el pedido creado en una quedó en estado
  `PENDING` en esa réplica y la otra respondió `404` al consultarlo. Esto
  confirma que la memoria de proceso no se comparte.
- Dos contenedores API (`campusbite-api` y `campusbite-api-2`) se conectaron a
  la misma base PostgreSQL mediante el volumen `campusbite-db-data`.
- Se envió el mismo pedido con la misma clave de idempotencia a ambas réplicas.
  Las dos devolvieron el ID `Avd3MCpe` y PostgreSQL conservó una sola fila para
  esa clave.
- Se eliminaron y recrearon los contenedores de API y PostgreSQL conservando el
  volumen. Después, `GET /orders/Avd3MCpe` devolvió el pedido con estado
  `PENDING`; la base seguía teniendo una sola fila para la clave.
- Los `POST` devolvieron `503` porque caja gRPC no estaba levantada. Esta prueba
  valida persistencia e idempotencia entre réplicas; no valida el flujo de pago
  ni la integración completa con caja y cocina.
