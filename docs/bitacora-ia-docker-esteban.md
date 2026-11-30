# Bitácora de consultas técnicas — Dockerización (Esteban)

Este registro describe las consultas relevantes utilizadas como apoyo. La validación final y la elección de alternativas corresponden al equipo.

| Consulta | Orientación obtenida | Acción realizada y revisión necesaria |
| --- | --- | --- |
| ¿Cómo aislar PostgreSQL, cocina y caja manteniendo un único puerto público para HTTP y WebSockets? | Separar una red frontal de otra interna y publicar solo el puerto de Nginx. | Se propusieron redes `frontal` e `interna`, con `internal: true`; verificar los puertos reales al levantar los contenedores. |
| ¿Cómo preparar imágenes reproducibles sin ejecutar como root y sin perder las clases generadas de Protocol Buffers? | Fijar imágenes base, instalar dependencias antes de copiar el código y generar los módulos gRPC en la construcción. | Se revisaron `Dockerfile.api` y `Dockerfile.billing` e incorporó `Dockerfile.kitchen`; probar un `docker compose build` desde clon limpio. |
| ¿Cómo activar dos réplicas REST sin duplicar puertos y detectar cambios de IP al recrear contenedores? | Utilizar la escala de Compose y un upstream Nginx que re-resuelve nombres con el DNS interno de Docker. | Se definió `API_REPLICAS` y Nginx con resolución dinámica; comprobar su configuración al ejecutar Docker. |
| ¿Cómo evitar perder notificaciones WebSocket cuando el evento READY se origina en otra réplica REST? | La memoria local no está compartida: propuso una consulta periódica a PostgreSQL y, a mayor escala, un broker de eventos. | Se incorporó la consulta al estado de pedidos compartido y una prueba aislada; documentar el costo y la limitación del sondeo. |
| ¿Cómo garantizar un arranque de un comando sin publicar contraseñas reales en el repositorio? | Generar un secreto aleatorio local a partir de `.env.example` mediante un iniciador y no versionar `.env`. | Se prepararon scripts PowerShell y shell; la contraseña solo se genera al ejecutarlos y debe verificarse que Git la ignore. |
| ¿Cómo reunir evidencias de persistencia, aislamiento y recuperación? | Probar el flujo completo, recrear contenedores conservando el volumen, comprobar puertos y forzar una caída inesperada. | Se documentaron los procedimientos; los resultados y capturas se completan después de la ejecución real en Docker. |

## Correcciones y limitaciones identificadas

- El proyecto base no contenía en Git los módulos generados de gRPC. Copiar `src` sin generarlos en la imagen habría impedido el arranque de API y caja; se añadió generación durante el build.
- La propuesta inicial de usar únicamente `notify_ready()` en memoria no servía para avisar entre dos réplicas REST. Se agregó una consulta al estado de PostgreSQL para recuperar `READY` aunque la actualización ocurra en otra instancia.
- El reinicio automático del contenedor no equivale a persistir el estado interno de caja o cocina. La persistencia garantizada en esta práctica corresponde a pedidos e idempotencia en PostgreSQL.
- Los resultados de pruebas del stack completo no deben darse por aprobados hasta ejecutarse en Docker; registrar capturas y salidas después de comprobarlos.
