# Decisiones abiertas (transporte, puentes y helicóptero)

Cada decisión indica el motivo y el costo de análisis. Estado: **propuesta**, por confirmar con el equipo.

## 1. Origen de las N personas para reconstruir un puente
- Propuesta: salen de los soldados libres que están en la base; quedan ocupados durante `reconstruccion.tiempo` y se liberan al terminar.
- Motivo: no existe otro tipo de personal en el enunciado. Costo: O(S) para escoger N soldados libres.

## 2. Posiciones válidas para vuelos
- Propuesta: origen y destino pueden ser cualquier posición válida de GE, no solo helipuertos.
- Motivo: el enunciado dice "entre posiciones del grafo elevado". Costo: O(1) por validación.

## 3. Desempate de vuelos y puente destruido durante un sobrevuelo
- Propuesta: los empates por distancia se resuelven por identificador (mismo criterio que la planificación). El vuelo no usa puentes, así que un colapso no lo afecta.
- Costo: O(T log T) para ordenar T torres candidatas.

## 4. Torre destino sin capacidad antes de que llegue el vuelo
- Propuesta: la reserva garantiza el cupo; si aun así no hay capacidad, se libera la reserva y los excedentes se distribuyen por distancia, con retorno a la base si no caben.
- Costo: O(T log T) por redistribución.
