# dIAra · Prototipo local Limoncito

Implementación por etapas basada en los documentos aportados, prevalece versión 1.2. Drive ya está conectado y existe una primera prueba real con Gemini; el piloto aún requiere revisar los resultados y completar el análisis de la muestra. No contiene detecciones sintéticas para sustituir análisis pendientes.

Antes de subir código a GitHub, sigue [docs/SECURITY.md](docs/SECURITY.md) y ejecuta `python scripts/check_secrets.py --staged`. Para compartir un ZIP seguro usa `python scripts/export_source.py`; no comprimas .secrets ni data.

## Instalación y ejecución (PowerShell)

Abre una terminal dentro de esta carpeta. Necesitas Python 3.10 o posterior.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --no-cache-dir -r requirements.txt
python -m diara status
python -m diara serve
```

Si PowerShell bloquea Activate.ps1, usa directamente `.\.venv\Scripts\python.exe` en lugar de `python`, sin cambiar la política del sistema. Abre http://127.0.0.1:8765 para el mockup y http://127.0.0.1:8765/review para la limpieza revisable. El servidor se limita a loopback. Detén con Ctrl+C.

También puedes hacer doble clic en `INICIAR.cmd`: inicia el servidor y abre el navegador. Mantén abierta la consola mientras lo usas. Abrir `web/index.html` directamente permite ver estilos, pero no cargar datos del backend; mostrará un aviso con la dirección correcta.

## Etapa 1 · Drive e inventario

Sigue [docs/DRIVE.md](docs/DRIVE.md) para crear OAuth de escritorio de lectura. No se requieren carpetas descargadas manualmente.

```powershell
python -m diara auth
python -m diara inventory
python -m diara sample
```

`data/manifest.json` y CSV conservan metadatos, versiones, selección y omisiones. Con `months=[]` el inventario examina metadatos accesibles bajo la carpeta, y sample propone tres meses espaciados entre los disponibles. Tras revisarlo, fija `months` a los tres meses elegidos (formato YYYY-MM) y repite inventory/sample. No interpreta modificación de Drive como captura. Fechas probables del nombre o carpeta; EXIF bruto y zona horaria permanecen separados de captura confirmada.

## Etapa 2 · Calidad y revisión

```powershell
python -m diara quality
python -m diara serve
python -m diara review IMAGEN_ID approved --reason "Pertenencia, encuadre y calidad revisados" --privacy local_reviewed
```

Revisa `/review` y `data/quality-report.json`. Cada foto empieza `review`, incluso si pasa métricas. Puedes usar rejected o review con motivo. Duplicados exactos y fechas discrepantes no se aprueban para inferencia. Se leen solo candidatas; originales en memoria, derivados persistentes. Repetir quality no reutiliza decisiones de una fuente que cambió. Aprobación de calidad no autoriza publicación. El informe automático se genera en quality; manifest y review-history conservan las decisiones posteriores.

En revisión, el filtro «Posiblemente borrosas» muestra solo candidatas marcadas probable_blur; «Sin señal de desenfoque» muestra el resto, sin asegurar calidad. `rotation_by_camera` configura orientación manual por cámara. `python -m diara orient-cache` corrige derivados ya recuperados sin descargar originales, deja trazabilidad e invalida decisiones previas. Navegar no ejecuta esa corrección.

## Etapa 3 · Análisis por imagen

Consulta [docs/MODEL.md](docs/MODEL.md). No ejecutar API ni contratar un modelo sin acuerdo.

El contrato activo 1.2 recoge elementos constructivos, materiales y procesos aparentes con evidencia e incertidumbre. Consulta [qué observará el análisis ampliado y sus límites de extensión](docs/ANALYSIS_SCHEMA.md). Las instrucciones visual-v7-sample-descriptive usan el formato descriptivo elegido; los resultados anteriores se conservan intactos.

La muestra de 36 fotos está autorizada: 35 resultados válidos permanecen pendientes de revisión y una solicitud quedó interrumpida. La vista `/?preview=1` muestra esos resultados sin aprobarlos ni publicarlos; navegar no llama al modelo. La vista normal solo incluye aprobados. Ver [registro del mockup con la muestra real](data/PRUEBA_MOCKUP_MUESTRA.md). El script `python scripts/analyze_sample.py` requiere autorización exacta de las 36 fotos, reutiliza caché y detiene el lote ante errores de API; no ejecuta reintentos automáticos.

```powershell
python -m diara analyze --limit 1
python -m diara review-analysis IMAGEN_ID approved --reason "Contrastado con la fotografía"
```

Adapter disabled falla de forma explícita sin enviar fotos. El adaptador local opcional genera `data/analysis/images/IMAGEN_ID.json`; validar no sustituye revisión humana. Errores por archivo en analysis/errors. Cada resultado conserva modelo/versión, prompt, hash y transformación. La primera ejecución limita el lote a una inferencia; ampliar después de revisión.

## Etapa 4 · Agregados y mockup

```powershell
python -m diara aggregate
python -m diara serve
```

Genera `proyecto.json`, diarios y mensuales, con muestra parcial, días calendario/inventariados/seleccionados/analizados, omisiones y referencias. Conserva versiones anteriores en data/history. Solo cuenta análisis vigente y aprobado por persona. Si cambian fuentes/modelo/revisión, vuelve a inventariar y regenerar. `/api/snapshot` recalcula desde las fuentes persistidas; no infiere ni llama a Drive durante navegación.

El mockup muestra resumen reciente, fotos, último día analizado, timeline de meses y calendario. El historial tiene **un visualizador** bajo el resumen mensual, reutilizado al seleccionar día; «Ver todo el mes» lo restaura. Cambiar mes limpia la selección anterior. Los comentarios son simulados, sin persistencia ni envío. Rangos y comparación se dejan fuera del alcance obligatorio.

Para revisar representativas, configura `visualization.representative_policy` (first/middle/last) o `visualization.overrides` como `{ "2026-05-10": "drive_ID" }` con fechas/IDs reales. Solo admite fotos de ese día con inferencia vigente revisada. No sustituye un override inválido por otra fecha; registra su ausencia. La selección para visualizar es independiente de las fotos seleccionadas para análisis.

## Verificación

```powershell
python -m unittest discover -s tests -v
node --check web/app.js
node --check web/review.js
```

Las pruebas usan fixtures sintéticas **solo en directorios temporales de tests**; no aparecen como datos de Limoncito ni en el frontend. Prueban fechas inválidas, duplicados, selección, calidad, esquema, cobertura parcial e invalidación. Consulta [docs/VERIFICATION.md](docs/VERIFICATION.md) para resultados y límites actuales.

## Estructura

- diara/: OAuth, inventario, calidad, análisis, agregación, servidor y CLI.
- schemas/: contratos JSON Schema; desconocido=null, cero visible=0.
- web/: frontend HTML/CSS/JS sin credenciales ni dependencias de build.
- data/: resultados reales/cache, creados al ejecutar; ignorado por Git.
- .secrets/: OAuth, ignorado por Git y nunca servido.
- docs/: decisiones, autenticación, modelo, verificación.

No ejecutar varios procesos de mutación a la vez. Caché local acotada; sin CDN ni despliegue. No se garantiza comparabilidad de encuadres, detección de cámara movida ni anonimización automática. No hay porcentaje de avance físico ni conclusión contractual. Los meses y conteos reales se conocerán al autenticar Drive.

## Consulta ciudadana

Un visor y resumen compartidos por día, mes y rango, con inicio en el último registro elegible. Observaciones consultables por fotografía, Detalles contractual y comentario simulado. Diseño azul compacto según preferencia de la usuaria. Ver [decisiones y comprobaciones de interfaz](docs/INTERFACE.md). La consulta por rango se calcula localmente, sin IA adicional.
