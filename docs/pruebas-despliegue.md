# Pruebas de despliegue y evidencias

Los procedimientos siguientes se ejecutan sobre una **copia limpia** del repositorio con Docker Desktop y Docker Compose V2. No se deben rellenar resultados ni anexar capturas hasta verificar cada escenario. Las observaciones previas de PostgreSQL constan en [ADR-006](adr-006-persistencia-pedidos.md).

## 1. Arranque desde un clon limpio

En PowerShell, desde la raíz del repositorio:

```powershell
powershell -ExecutionPolicy Bypass -File .\iniciar.ps1
```

El script genera `.env` si no existe, construye las imágenes y ejecuta `docker compose up --build --wait`. Ningún secreto generado se sube al repositorio.

```powershell
docker compose ps
docker compose config --services
```

**Criterio:** `db`, `billing`, `kitchen`, dos réplicas de `api` y `proxy` en ejecución; servicios saludables y `http://localhost:8080/docs` disponible (ajustar si cambiaste `PROXY_PORT`).

## 2. Flujo integrado y pedidos compartidos

```powershell
.\scripts\probar_flujo.ps1
```

El script crea un pedido, lo consulta y repite la solicitud con la misma clave. Si caja y cocina responden, el estado esperado es `PREPARING`. Conserva el ID impreso en `ID_PARA_EVIDENCIAS`.

Para completar el flujo, conecta un cliente WebSocket a `ws://localhost:8080/ws/orders/ID_REAL` y, en Swagger, ejecuta `POST /orders/ID_REAL/ready`. Debe llegar el aviso `order_ready` y `GET /orders/ID_REAL` debe mostrar `READY`.

Con Nginx y dos réplicas REST, las consultas pueden llegar a instancias diferentes. El estado permanece compartido en PostgreSQL. El aviso WebSocket puede demorar aproximadamente un segundo cuando la actualización se procesa en otra réplica.

## 3. Persistencia después de eliminar y recrear

Conserva el ID real del escenario 2. Ejecuta:

```powershell
docker compose down
powershell -ExecutionPolicy Bypass -File .\iniciar.ps1
```

Consulta `GET /orders/ID_REAL` a través de Swagger o:

```powershell
Invoke-RestMethod -Uri "http://localhost:8080/orders/ID_REAL"
```

**Criterio:** el mismo pedido persiste con sus datos y estado. `docker compose down` elimina los contenedores, pero conserva el volumen; **no utilices `down -v`**, pues elimina el volumen y sus datos.

## 4. Comprobar que el proxy es el único punto público

```powershell
docker compose ps
docker compose port proxy 8080
docker compose port db 5432
docker compose port billing 50051
docker compose port kitchen 50052
```

Los tres últimos comandos no deben mostrar un puerto publicado (pueden devolver un mensaje de ausencia de puerto). Si cambias los puertos internos desde `.env`, sustituye sus valores. No confundir un servicio ajeno instalado en Windows con un puerto publicado por estos contenedores.

## 5. Recuperación tras caída no planificada

Mantén disponible Swagger. Desde otra terminal:

```powershell
docker compose exec -T kitchen sh -c 'kill -9 1'
docker compose ps
docker compose logs --tail=25 kitchen
```

El proceso principal del contenedor termina; Docker debe reiniciarlo por `restart: unless-stopped`. Durante el fallo, una creación de pedido puede devolver `503`, dejando `PAID` para reintentar el despacho. Cuando cocina vuelva a estar saludable, utiliza `POST /orders/ID_REAL/dispatch` para reintentar sin volver a cobrar. Si el contenedor se recupera demasiado rápido, el `503` podría no observarse: documenta lo sucedido realmente.

También puede comprobarse la continuidad HTTP al terminar abruptamente **una de las réplicas API**. Ejecutar `docker compose ps api` para identificar un contenedor y usar `docker kill NOMBRE_O_ID`. Docker debería reiniciar la instancia y el proxy debería seguir sirviendo mientras al menos otra réplica funcione.

## 6. Verificación automatizada existente

Dentro del entorno local de Python (con dependencias instaladas y clases gRPC generadas):

```powershell
python -m unittest discover -s tests -v
```

`test_websocket_replicas.py` comprueba que una conexión WebSocket puede detectar un `READY` guardado por otra instancia, aunque no exista una notificación local.

Para las pruebas contra PostgreSQL, se necesita un `DATABASE_URL` válido en el entorno de pruebas. No se presupone que las pruebas contra la base se ejecuten si esa variable no está configurada.


| Escenario | Resultado real | Captura o salida | Verificado por |
| --- | --- | --- | --- |
| Un comando desde clon limpio | Completar con resultado observado | ![Contenedores](assets/01-contenedores.png) | Esteban |
| Dos réplicas y flujo REST/gRPC/TCP/WS | Completar con resultado observado | ![Flujo](assets/03-flujo-pedido.png) ![WebSocket](assets/04-websocket-ready.png) | Esteban |
| Persistencia tras down y nuevo arranque | Completar con resultado observado | ![Antes](assets/05-antes-reinicio.png) ![Después](assets/06-despues-reinicio.png) | Esteban |
| Servicios internos sin puertos públicos | Completar con resultado observado | ![Puertos](assets/07-puertos-privados.png) | Esteban |
| Caída de cocina y recuperación | Completar con resultado observado | ![Caída](assets/08-caida-cocina-recuperacion.png) | Esteban |


