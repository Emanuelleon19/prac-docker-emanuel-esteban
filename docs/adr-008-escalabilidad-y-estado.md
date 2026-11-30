# ADR-008: Escalabilidad por mecanismo y propiedad del estado

- **Estado:** Decisión de despliegue propuesta para revisión del equipo
- **Decisores:** Emanuel y Esteban

## Contexto

CampusBite utiliza REST, gRPC, TCP y WebSockets. La práctica exige al menos dos réplicas REST, pero no todos los servicios poseen estado compartido. Escalar procesos sin evaluar sus datos puede crear resultados inconsistentes.

## Decisión

Se ejecutan dos réplicas de REST mediante `API_REPLICAS=2`, detrás de Nginx. Ambas consultan PostgreSQL para pedidos, estados e idempotencia. La base compartida evita que un pedido creado a través de una réplica desaparezca al consultar la otra.

La suscripción WebSocket sigue siendo una conexión local al proceso API que la aceptó. Un evento enviado en otra réplica no despierta su objeto `asyncio.Event`. Para no perder el aviso en este despliegue, cada conexión WebSocket comprueba el estado compartido en PostgreSQL hasta detectar `READY` (intervalo de hasta aproximadamente un segundo entre consultas). Se conserva el aviso inmediato cuando el evento se genera en la misma réplica. Este mecanismo es adecuado para la demostración con poca carga; con muchos clientes convendría un canal de eventos compartido, como Redis Pub/Sub.

Se mantiene una sola instancia de **caja gRPC**, porque las ventas y comprobantes aún se registran en memoria. Se mantiene una sola instancia de **cocina TCP**, porque su registro interno de pedidos está en memoria. PostgreSQL y el proxy también quedan en una instancia en este entorno académico.

## Alternativas consideradas

- **REST única:** evita inconsistencias de memoria, pero no cumple el requisito de dos réplicas.
- **REST replicada sin base compartida:** una réplica puede devolver `404` para pedidos creados en otra; Emanuel documentó este resultado en ADR-006.
- **REST replicada con PostgreSQL:** permite compartir pedidos e idempotencia, con un costo de acceso a BD.
- **Duplicar caja o cocina sin persistencia:** podría fragmentar facturas y estados de preparación.
- **Broker de eventos para notificaciones:** elimina sondeo por conexión y permite mayor escala; requiere infraestructura adicional y cambios fuera del alcance mínimo de la práctica.

## Consecuencias

- REST puede escalar modificando `API_REPLICAS`; cada proceso consume recursos adicionales, y PostgreSQL continúa siendo un recurso compartido.
- El proxy debe re-resolver las direcciones de las réplicas ante recreaciones.
- Los WebSockets no necesitan afinidad de sesión para conocer `READY`, ya que comprueban el estado compartido; el sondeo añade consultas a PostgreSQL por cliente conectado.
- Al reiniciar cocina o caja se pierde su memoria interna. En particular, un pedido que persiste como `PREPARING` en PostgreSQL puede no existir después en cocina. Esto es una limitación del alcance y no debe afirmarse que todos los datos del negocio persisten.
- No se ofrece garantía de disponibilidad de todo el sistema mientras PostgreSQL o el proxy estén caídos.

## Escenarios de calidad relacionados

- **Integridad e idempotencia:** distintas réplicas REST obtienen el mismo pedido cuando se repite la clave.
- **Continuidad ante desconexión:** un estudiante se reconecta y consulta `READY` desde la base compartida.
- **Notificación asíncrona:** la conexión WebSocket recibe `order_ready`, incluso si el cambio se realizó desde otra réplica, una vez comprobado PostgreSQL.
- **Disponibilidad:** una API replicada puede seguir respondiendo si la otra falla, sujeto al estado del proxy y sus dependencias.

## Verificación

Registrar los casos de `docs/pruebas-despliegue.md`. Las pruebas del escenario de dos réplicas sin BD y con BD ya registradas en ADR-006 corresponden a una ejecución anterior; no sustituyen la nueva prueba del stack completo.
