# Decisiones de diseño

Cada decisión abierta del enunciado, con su motivo y su costo. Las de transporte, puentes y helicóptero son de Juanfe. Las demás secciones son de los otros integrantes.

## Transporte, puentes y helicóptero

### 1. ¿De dónde salen las N personas de la reconstrucción?

**Decisión.** Son soldados libres en la base (estado `base`, posición = base). Se toman los N de menor ID y pasan al estado `obra` hasta terminar. En obra no pueden ser trasladados ni atacan, y al terminar vuelven a `base`.

**Motivo.** Cumple «ocupará a N personas» sin crear una población nueva. Mantiene el invariante de que cada unidad está en un solo lugar y vuelve la reconstrucción una decisión táctica: reparar cuesta defensores.

**Costo.** Reconstruir exige tener N soldados ociosos en la base; si no los hay, la orden se rechaza con el motivo. Elegir a los N de menor ID cuesta O(S log S) por solicitud.

### 2. ¿Dónde salen y llegan los vuelos?

**Decisión.** La recogida puede ser **cualquier posición de GE** donde estén los soldados (base, torre, helipuerto o el vértice donde quedaron detenidos). El destino debe ser una **torre, un helipuerto o la base**. En un helipuerto los soldados quedan `detenido` y siguen a pie o en moto desde ahí.

**Motivo.** El enunciado habla de «posiciones del grafo elevado» y de desembarcar en torres. Los helipuertos son la salida para quien queda aislado por un puente caído. Solo se aterriza donde la ocupación está definida.

**Costo.** El helicóptero aparece instantáneamente en la recogida: no se modela el traslado en vacío hasta ella. Se simplifica a cambio de no inventar una posición inicial de la aeronave.

### 3. Desempate de vuelos y puente destruido durante un vuelo

**Decisión.** Un solo helicóptero opera a la vez: una segunda orden mientras vuela se rechaza (`El helicóptero está en vuelo`). Los excedentes van a la torre más cercana con cupo, medida desde la posición actual del helicóptero y recalculada tras cada parada. Si hay empate de distancia, gana el menor ID (con IDs enteros y de texto ordenados por su representación en texto). Un puente destruido **no afecta a un vuelo**, porque el helicóptero no usa aristas de GE.

**Motivo.** El enunciado ordena por distancia y luego por identificador. Los vuelos no dependen de la conectividad terrestre.

**Costo.** Recalcular desde la posición actual es O(T) por parada, con T torres.

### 4. Vuelo autorizado cuya torre destino pierde capacidad

**Decisión.** Al autorizar se **reservan** los cupos libres del destino (hasta los soldados a bordo). Esa reserva no se puede perder por otros vuelos ni traslados, porque cuenta en la capacidad. Al aterrizar, la reserva se confirma y, si entretanto se liberó un cupo, también se ocupa con soldados excedentes. Los que no caben se redistribuyen (decisión 3) o regresan a la base. Los cupos se reservan en cada tramo antes de despegar hacia él.

**Motivo.** Es lo que impide la sobreocupación por vuelos simultáneos que exige el enunciado.

**Costo.** Las reservas ocupan cupo mientras el helicóptero vuela, aunque los soldados aún no hayan llegado.

### 5. Cuándo se cobra y se consume un uso

**Decisión.** Al autorizar se **reserva** el costo en el presupuesto y se consume **un uso**. Al terminar toda la operación (entrega, excedentes y retorno) se **confirma** el gasto. Las reservas de presupuesto son la última comprobación: si fallan, nada se había modificado.

**Motivo.** Una operación completa es un solo uso y el saldo nunca queda negativo.

### 6. Soldados detenidos

**Decisión.** Un grupo queda detenido si, al llegar a un vértice, no existe ruta hacia el destino. Libera su reserva de cupo. Reintenta cuando una reconstrucción termina (el único cambio que **aumenta** la conectividad). El reintento se valida como una orden nueva: puede seguir detenido si el destino se llenó, y el motivo queda en la bitácora.

**Costo.** Una búsqueda de ruta por grupo detenido en cada reconstrucción.

### 7. Cruces y desgaste

**Decisión.** El desgaste ocurre cuando termina el cruce de cada moto, sin importar el número de ocupantes. Un cruce iniciado en un puente que luego colapsa termina, pero no gasta un puente que ya está en cero. Un puente destruido se identifica por resistencia 0 y `habilitado = False` (`GrafoElevado.establecer_resistencia` mantiene ambos coherentes).

### 8. Contratos con el reloj y el presupuesto

**Decisión.** `transporte/puertos.py` define lo mínimo que se usa: del reloj, `ahora`, `programar(instante, accion)`; del presupuesto, `reservar`, `confirmar`, `liberar`. `RelojSimple` y `PresupuestoSimple` cumplen esos contratos para ejecutar y probar solos.

**Pendiente.** Sustituirlos por el reloj y el presupuesto del equipo (Compañero 2). Del mismo modo, `Sesion.comprar_soldado` es una compra **provisional** para poder usar el transporte desde la interfaz; debe reemplazarla el módulo de compras. `controlar_reloj("avanzar")` también avanza solo el reloj de transporte hasta integrar la simulación.

### 9. Cambio en el módulo del grafo

Se añadió `GrafoElevado.establecer_resistencia`, el único camino para cambiar el estado de un puente (valida antes de reemplazar la arista). Isabella debe revisarlo, porque es su módulo.

## Planificación (Isabella)

Pendiente de documentar por su responsable: el criterio de desempate entre árboles de expansión mínima equivalentes (Kruskal ya implementado).
