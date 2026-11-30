# Bitácora de uso de IA — Emanuel

**Responsable:** Emanuel
**Parte del proyecto:** Caja y facturación mediante gRPC y Dockerización
**Herramienta:** Codex (OpenAI)

## Registro de consultas

Las consultas están resumidas; no son transcripciones literales.

| Lo que pregunté | En qué me ayudó Codex | Qué hice o comprobé |
| --- | --- | --- |
| ¿Cómo conectar pedidos con caja usando gRPC? | Me orientó con el contrato del servicio y la comunicación entre cliente y servidor. | Revisé la integración desde REST y probé el pago y la respuesta de caja. |
| ¿Cómo evitar que un reintento registre dos pagos? | Me ayudó a revisar el uso del ID del pedido para reconocer pagos repetidos. | Comprobé con las pruebas que repetir el pago no registra otra venta. |
| ¿Qué ocurre si caja no responde? | Me orientó para manejar el tiempo de espera, mantener el pedido pendiente y permitir reintentar. | Apagué caja, observé el `503`, la volví a iniciar y probé el pago de nuevo; el pedido quedó `PAID`. |
| ¿Cómo guardar los pedidos en PostgreSQL y mantener la idempotencia entre réplicas? | Codex modificó `OrdersService` para guardar pedidos y claves en PostgreSQL cuando existe `DATABASE_URL`, y comparar el contenido de una solicitud repetida. | Revisé los cambios y probé la misma clave contra dos réplicas. Ambas devolvieron el mismo ID y la base guardó una sola fila. |
| ¿Qué pasa si las réplicas guardan los pedidos solo en memoria? | Codex ejecutó una prueba con dos API sin `DATABASE_URL`. | La réplica donde creé el pedido lo encontró; la otra respondió `404`. Así comprobé que la memoria de una réplica no se comparte con la otra. |
| ¿Cómo preparar la API y caja para Docker? | Codex preparó los Dockerfiles de API y caja, el `.dockerignore`, las variables de entorno y el healthcheck de la API. | Con Codex comprobé que ambas imágenes se construían y que la API respondía en `/health`. |
| ¿Los pedidos siguen después de recrear los contenedores? | Codex ejecutó la prueba recreando las API y PostgreSQL y conservando el volumen de datos. | Consulté el pedido después de recrear los contenedores; seguía disponible como `PENDING`. La clave de idempotencia continuaba asociada a una sola fila. Los `POST` respondieron `503` porque caja no estaba levantada, así que esta prueba verificó persistencia, no el pago. |
| ¿Qué dirección uso para abrir Swagger? | Codex primero me indicó `http://localhost:8000/docs`, que no cargó en mi navegador. Luego comprobó la API y me indicó `http://127.0.0.1:8000/docs`. | Probé la segunda dirección y Swagger cargó. También se comprobó que `/health` y `/openapi.json` respondían. |
| ¿Qué faltaba para cumplir la práctica de Dockerización? | Al principio Codex dijo que mi parte estaba lista sin completar las verificaciones del ADR. Después contrastó el proyecto con el PDF y señaló los requisitos que faltaban en la integración general. | Le pedí revisar nuevamente la consigna. Quedó claro que todavía hacen falta Compose, cocina y proxy, además de completar decisiones, evidencias y la prueba desde un clon limpio. |

## Reflexión

Usé Codex como apoyo para implementar y revisar cambios de persistencia y
Docker. No todas sus respuestas fueron correctas desde el inicio: tuve que
corregir la dirección de Swagger y pedir una revisión más completa de los
requisitos y de las pruebas del ADR. Comprobé los resultados en Docker y dejé
registrados también los `503` que aparecieron porque caja no estaba iniciada.
La integración de Compose con cocina y proxy sigue pendiente.
