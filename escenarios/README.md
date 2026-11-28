# Escenarios JSON

`cargar_escenario(ruta)` lee un archivo UTF-8. Devuelve `ge`, `gm`, `ruta_inicial`, `plan_defensivo` y `configuracion`. Si falla la lectura o validación, lanza `ValueError` con un mensaje en español.

## Grafos

Los vértices y las conexiones son listas de registros con un campo `id`. Los IDs son enteros o cadenas con al menos un carácter distinto de un espacio en blanco. Las referencias usan el mismo valor y tipo que el ID original.

- `ge.posiciones` contiene `id`, `x`, `y` y `tipo` (`base`, `candidato`, `transito` o `helipuerto`). Debe haber exactamente una base. Cada candidata exige `radio_vigilancia` y `altura`, ambos finitos y no negativos.
- `ge.caminos` y `ge.puentes` contienen `id`, `origen`, `destino`, `tiempo_pie` y `tiempo_moto`. Los tiempos se dan en segundos y deben ser positivos. `null` indica que ese medio está prohibido en la conexión. Debe permitirse al menos un medio. Los puentes también tienen `resistencia_maxima` y `resistencia_actual`, enteros positivos con la actual menor o igual a la máxima.
- `gm.vertices` contiene `id`, `x` e `y`. `gm.corredores` contiene `id`, `origen`, `destino`, `longitud` y `velocidad`. `gm.entrada` y `gm.salida` son IDs distintos de vértices conectados por al menos una ruta.

Ambos grafos comparten unidades de distancia para las coordenadas, longitudes, radios y alturas. Las velocidades se expresan en unidades de distancia por segundo. Las coordenadas de GE son positivas y las de GM pueden ser cero o negativas.

## Configuración

| Campo | Contenido |
| --- | --- |
| `nombre` | Texto opcional para el catálogo y la planificación. Si se omite, el juego usa el nombre del archivo. |
| `k`, `d0` | Máximo de torres, entero positivo, y tiempo de referencia positivo en segundos. |
| `alfa`, `beta` | Coeficientes finitos no negativos. `alfa` convierte daño estimado en segundos y `beta` se expresa en inverso de la unidad de altura. |
| `presupuesto_inicial` | Saldo inicial no negativo en unidades monetarias del juego. |
| `unidades_defensivas` | `infanteria`, `francotirador` y `artillero`, cada uno con `costo`, `dano` por ataque, `alcance_base` y `frecuencia` en ataques por segundo. Los valores son los del enunciado. |
| `convoy` | Cantidades enteras no negativas en `tanques`, `camiones` y `robots`. |
| `helicoptero` | `velocidad` positiva, `costo` no negativo y `usos` máximos como entero no negativo. |
| `reconstruccion` | `tiempo` positivo en segundos y `personal` como entero positivo. |

El cargador agrega `configuracion["alturas"]`, un diccionario de alturas indexado por ID de candidata.

```python
from escenarios.carga import cargar_escenario

escenario = cargar_escenario("escenarios/pequeno.json")
tanques = escenario.configuracion["convoy"]["tanques"]
helicoptero = escenario.configuracion["helicoptero"]
velocidad_vuelo = helicoptero["velocidad"]
```
