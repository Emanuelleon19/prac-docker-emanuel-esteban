# ADR-007: Proxy único y aislamiento de redes

- **Estado:** Decisión de despliegue propuesta para revisión del equipo
- **Decisores:** Emanuel y Esteban

## Contexto

La práctica requiere publicar un solo punto de entrada y mantener inaccesibles desde el exterior la base de datos, caja, cocina y las réplicas REST. El proxy debe admitir HTTP y WebSockets.

## Decisión

Se utiliza Nginx 1.27.5 como único servicio con `ports` en Docker Compose. El puerto del anfitrión se define mediante `PROXY_PORT`; Nginx escucha en el puerto interno 8080. La API se ejecuta detrás de Nginx con dos o más réplicas y sin puertos publicados.

Se definen dos redes bridge: `frontal` (proxy y API) e `interna` (`internal: true`, API, PostgreSQL, caja y cocina). La API es el único servicio propio conectado a ambas redes. El proxy utiliza el DNS de Docker para descubrir las réplicas REST y revalidar sus direcciones al recrearlas. Los encabezados `Upgrade` y `Connection` preservan las conexiones WebSocket.

PostgreSQL guarda sus datos en el volumen `pedidos_postgres`. Los servicios propios usan imágenes con versiones base fijas, procesos no root y healthchecks. El arranque comprueba `service_healthy` para PostgreSQL, caja, cocina y API. Los contenedores tienen `restart: unless-stopped` para recuperarse de cierres inesperados.

El archivo `.env` local contiene la contraseña y no se sube a Git. Los scripts `iniciar.ps1` e `iniciar.sh` generan un secreto aleatorio desde `.env.example` si aún no existe el archivo, y ejecutan Compose.

## Alternativas consideradas

- **Publicar cada servicio:** facilita pruebas directas, pero amplía la superficie expuesta y contradice el punto de entrada único.
- **Una sola red compartida:** reduce configuración, pero no separa el proxy de los componentes de datos.
- **Nginx con dos redes:** concentra el acceso HTTP/WS en el proxy y mantiene caja, cocina y datos fuera de la red frontal.

## Consecuencias

- Swagger y WebSockets se acceden a través del mismo puerto publicado del proxy.
- La API puede abrir conexiones internas gRPC, TCP y PostgreSQL mediante nombres de servicio.
- Un `docker compose ps` solo debe listar el puerto publicado por `proxy`.
- `internal: true` y la ausencia de `ports` reducen la exposición desde el anfitrión; no equivalen a autenticación ni cifrado entre servicios.
- El proxy es un punto único de falla; el despliegue académico no incluye alta disponibilidad del proxy.
- Las políticas de reinicio atienden fallos de proceso; no reinician contenedores detenidos intencionalmente con `docker compose stop`.

## Escenarios de calidad relacionados

- **Disponibilidad:** servicio interno detenido inesperadamente; recuperación por `restart` y reasignación del tráfico después de que vuelva a estar saludable.
- **Robustez:** cocina atiende mensajes TCP solo desde la red interna.
- **Aislamiento:** desde el anfitrión únicamente debe estar publicado `PROXY_PORT`; intentar usar los puertos de caja, cocina o PostgreSQL debe fallar.

## Verificación

Seguir `docs/pruebas-despliegue.md` para registrar `docker compose ps`, acceso a `/docs`, prueba WebSocket y aislamiento de puertos. Anotar capturas y resultados reales después de ejecutarlas.
