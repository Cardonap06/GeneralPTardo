# Manual técnico: transporte, puentes y helicóptero

Parte de Juanfe. La lógica vive en `transporte/` y no importa `pygame`. La interfaz solo lee estado y envía órdenes a través de `ui/acciones.py`. Las decisiones abiertas y su costo están en `decisiones.md`.

## Modelo de dominio

| Entidad | Archivo | Responsabilidad |
|---|---|---|
| `Soldado` | `soldado.py` | Un único estado y posición: `base`, `transito` (sin posición), `torre`, `detenido`, `obra`. Las transiciones inválidas se rechazan sin cambios. |
| `Torre` | `torre.py` | Ocupantes más reservas, máximo 3. `reservar`, `ocupar` (reserva a ocupante), `salir`, `cancelar_reserva`. |
| `Transporte` | `servicio.py` | Soldados, torres, traslados activos y detenidos, bitácora de eventos. Programa cada tramo en el reloj. |
| `GestorPuentes` | `puentes.py` | Desgaste por cruce en moto, colapso y reconstrucción. |
| `Helicoptero` | `helicoptero.py` | Capacidad 4, velocidad, costo y usos restantes. |
| `ServicioVuelos` | `vuelos.py` | Autorización atómica, vuelo, desembarco, excedentes y retorno. |
| `Sesion` | `sesion.py` | Arma todo desde un escenario validado, sobre una copia del GE. |
| puertos | `puertos.py` | Contratos mínimos del reloj y el presupuesto, con implementaciones simples. |
| invariantes | `invariantes.py` | Verificador de solo lectura de las reglas de consistencia. |

## Estructuras y complejidad

Sea V posiciones, E conexiones, S soldados, T torres y n eventos pendientes.

| Operación | Estructura | Costo |
|---|---|---|
| Ruta a pie o en moto | Dijkstra con `heapq`; el costo de arista es el tiempo del medio y se ignoran las aristas deshabilitadas o prohibidas (`None`). | O((V + E) log V) |
| Validar un traslado | Comprobaciones sobre el soldado y la torre más una búsqueda de ruta; no muta. | O(k + E log V), con k ≤ 2 |
| Cupos de una torre | Dos conjuntos (ocupantes y reservas). | O(1) por operación |
| Cola de eventos | Montículo ordenado por (instante, orden de inserción). | O(log n) por evento; el orden de inserción da repetibilidad |
| Recalcular al llegar a un vértice | Una consulta de arista por tramo; Dijkstra solo si se perdió la conexión. | O(1), o O(E log V) |
| Desgaste de un puente | Reemplazo de una arista inmutable en un diccionario. | O(1) |
| Elegir obreros | Orden por ID de los soldados libres. | O(S log S) |
| Siguiente torre de un excedente | Recorrido de las torres con cupo. | O(T) |
| Reintento de detenidos | Una validación por grupo. | O(G · E log V) |

## Invariantes

1. Una unidad ocupa una sola posición (en tránsito no tiene ninguna).
2. Ocupantes más reservas por torre ≤ 3, también con vuelos y traslados simultáneos.
3. Una conexión destruida no inicia cruces nuevos (`_iniciar_tramo` lanza `RuntimeError` si ocurre); los cruces iniciados terminan.
4. Un puente está habilitado si y solo si su resistencia actual es mayor que cero, y siempre entre 0 y la máxima.
5. El presupuesto disponible y el reservado nunca son negativos.
6. Los soldados en tránsito u obra no atacan.
7. Una operación rechazada no cambia ningún estado.

`tests/test_invariantes.py` ejecuta 150 escenarios aleatorios y verifica los invariantes tras cada evento; `tests/test_determinismo.py` comprueba que las mismas entradas generan el mismo registro de eventos.

## Flujo de un traslado en moto que destruye un puente

1. `ordenar_traslado` valida origen, destino, medio, soldados, cupos y ruta; ninguna comprobación modifica nada.
2. Reserva los cupos en la torre destino, saca a los soldados de su torre actual y los pone en tránsito.
3. Programa la llegada al primer vértice (instante actual + tiempo en moto del tramo).
4. Al terminar un tramo sobre un puente en moto, `GestorPuentes.cruce_terminado` resta uno a su resistencia, sin importar los ocupantes. Si llega a cero, el puente queda destruido y sale de las búsquedas.
5. En cada vértice se revisa el siguiente tramo. Si está caído se recalcula desde ahí. Sin alternativa, el grupo queda detenido y libera su reserva.
6. Al terminar una reconstrucción se reintentan los grupos detenidos.

## Pruebas

`pytest -q` ejecuta todas las pruebas sin ventana. Las de interfaz usan `SDL_VIDEODRIVER=dummy`.
