# Despliegue completo de CampusBite con Docker Compose

```mermaid
flowchart TB
    alumno[Estudiante: navegador HTTP / WebSockets]
    subgraph maquina[Máquina anfitriona]
        puerto[Puerto publicado: PROXY_PORT 8080 por defecto]
        subgraph frontal[Red frontal: bridge]
            proxy[Nginx sin root: 8080]
            api1[API REST réplica 1: API_PORT 8000]
            api2[API REST réplica 2: API_PORT 8000]
        end
        subgraph interna[Red interna: internal true]
            db[(PostgreSQL: 5432)]
            caja[Caja gRPC: 50051]
            cocina[Cocina TCP: 50052]
            datos[(Volumen: pedidos_postgres)]
        end
    end

    alumno -->|HTTP y WS| puerto
    puerto --> proxy
    proxy -->|HTTP / Upgrade WS| api1
    proxy -->|HTTP / Upgrade WS| api2
    api1 -->|SQL y estado READY| db
    api2 -->|SQL y estado READY| db
    db --- datos
    api1 -->|gRPC| caja
    api2 -->|gRPC| caja
    api1 -->|JSON / TCP| cocina
    api2 -->|JSON / TCP| cocina
```

## Topología y visibilidad

| Contenedor | Red | Puerto interno | Puerto publicado | Persistencia |
| --- | --- | --- | --- | --- |
| `proxy` | `frontal` | 8080 | `PROXY_PORT`, por defecto 8080 | No |
| `api` (2 réplicas) | `frontal` e `interna` | `API_PORT`, por defecto 8000 | Ninguno | Pedidos en PostgreSQL |
| `billing` | `interna` | `BILLING_PORT`, por defecto 50051 | Ninguno | Ventas en memoria |
| `kitchen` | `interna` | `KITCHEN_PORT`, por defecto 50052 | Ninguno | Estados internos en memoria |
| `db` | `interna` | `POSTGRES_PORT`, por defecto 5432 | Ninguno | Volumen `pedidos_postgres` |

El servicio `api` de Compose se replica mediante `API_REPLICAS`. Nginx consulta el DNS de Docker y equilibra sus conexiones entre las réplicas. Un cliente WebSocket permanece conectado a la réplica asignada hasta su desconexión; el estado `READY` se consulta en PostgreSQL para mantener la notificación entre réplicas.

## Orden de inicio y recuperación

PostgreSQL, caja y cocina deben pasar sus healthchecks antes de iniciar API. El proxy espera a que API esté saludable. Todos los contenedores aplican `restart: unless-stopped` ante una salida no solicitada. Los secretos se mantienen en el `.env` local ignorado por Git.

## Documentos relacionados

- [ADR-006: persistencia](adr-006-persistencia-pedidos.md)
- [ADR-007: redes y exposición](adr-007-redes-y-exposicion.md)
- [ADR-008: escalabilidad](adr-008-escalabilidad-y-estado.md)
- [Pruebas y evidencias de despliegue](pruebas-despliegue.md)
