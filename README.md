# General P Tardo

Ejecuta el proyecto con Python 3.14.8.

```powershell
python -m pip install -r requirements.txt
python main.py
```

El catálogo lee los JSON compatibles que estén en `escenarios/`. También puedes añadir terrenos durante la sesión con **Importar JSON**. Consulta `escenarios/README.md` para ver el formato.

Para revisar las tres pantallas de Resultado, los puentes colapsados o en obra y las órdenes de ejemplo, abre una sesión separada.

```powershell
python main.py --prueba-visual
```

Los puntos de integración para los módulos pendientes están en `ui/acciones.py`. Cada acción recibe el escenario activo de `VistaPlanificacion.escenario`.
