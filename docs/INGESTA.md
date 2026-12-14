# Ingesta de fuentes oficiales (paso 2)

La ingesta trae todos los días hábiles lo nuevo de las fuentes oficiales, guarda
cada documento con su hash, lo clasifica con IA y, para lo más importante, arma
un borrador de ficha en lenguaje simple con cita textual al documento oficial.
Nada se publica solo: todo termina en revisión humana.

Corre en GitHub Actions, sin servidor propio, a las 8:00 de Argentina de lunes
a viernes. Cada corrida queda registrada en la pestaña Actions del repositorio y
los datos se guardan en [`datos/`](../datos/README.md).

## Flujo

```
fuentes oficiales ──► descargar ──► filtro ──► clasificar ──► ficha en 3 pasos ──────────────────────► revisión humana
                     (hash SHA-256)  (Haiku 5.5)    1. Extractor (modelo barato)              (paso 3)
                                                    2. Traductor (modelo principal)
                                                    3. Auditor (modelo barato, guardian/)
```

Estados de cada publicación: `descargado` → `clasificando` → `clasificado` →
`en_revision_humana`. Además: `archivado` (el filtro la vio administrativa o
de forma; ver abajo), `duplicado` (la misma norma llegó por otra
fuente) y `revision_manual` (no se pudo obtener el texto, es demasiado largo,
el Extractor citó algo que no está en el documento o el Auditor rechazó la
ficha dos veces). Los estados `redactando`, `ficha_borrador` y `auditando`
son del flujo anterior de un solo prompt y solo aparecen en items viejos.

### Ficha en 3 pasos

Código en [`ingesta/cadena.py`](../ingesta/cadena.py), esquemas JSON estrictos
(pydantic) en [`ingesta/esquemas.py`](../ingesta/esquemas.py) y auditor en
[`guardian/auditor.py`](../guardian/auditor.py).

1. **Extractor** (`prompts/extraer_ficha.md`, modelo barato): lee el texto
   oficial y devuelve solo un JSON con qué cambia, montos y plazos, grupos
   afectados, lo que el documento no informa y la cita textual exacta de cada
   dato. El código verifica que cada cita aparezca tal cual en el texto.
2. **Traductor** (`prompts/traducir_ficha.md` + `prompts/guia_estilo.md`,
   modelo principal): recibe únicamente ese JSON, nunca el texto legal, y
   redacta la ficha. Cada frase indica qué citas del paso 1 la respaldan.
3. **Auditor** (`prompts/auditar_coloquial.md`, modelo barato): primero
   controles sin IA (citas que no existen, palabras de la lista negra de la
   guía y de la lista de palabras valorativas) y después el modelo compara la
   ficha contra las citas del paso 1. Devuelve `aprobado` y la lista de
   errores (alucinación, sesgo político, lista negra). Si está
   `guardian/validacion.py`, también corre ese validador sin IA antes del
   Auditor.

Modelos: sección `cadena` de [`config/ingesta.yaml`](../config/ingesta.yaml),
o las variables de entorno `LUPA_MODELO_BARATO` y `LUPA_MODELO_PRINCIPAL`.

Frenos de costo:

- **Un solo reintento.** Si la ficha se rechaza (validador o Auditor), el
  Traductor la rehace una vez con el feedback. Si vuelve a fallar, se guarda
  en `datos/fichas/` con estado `revision_manual` y no se gasta nada más.
- **Límite de tamaño.** Una norma de más de 50.000 caracteres no se manda
  entera: se divide por artículos, capítulos o anexos y el Extractor procesa
  cada sección. Si harían falta más de `max_secciones` (4) pedidos, queda
  para revisión manual sin llamar a la API.
- **Caché por hash.** Antes de llamar a la API se busca el SHA-256 del texto
  en `datos/cache_fichas/`. Si esa norma ya se procesó (aunque haya llegado
  por otra fuente), se reutiliza el resultado. Si el paso previo trajo el
  texto anterior de InfoLEG, ese texto también entra en el hash: una norma
  procesada sin él (porque InfoLEG no respondió) se rehace cuando aparece.
  Para forzar que se rehaga, borrar ese archivo.

`python -m ingesta estado` muestra cuántas hay en cada uno.

### Filtro de publicaciones sin interés público

Buena parte del Boletín Oficial es administrativa o de forma: nombramientos,
renuncias, prórrogas de cargos, correcciones de errores, edictos y trámites de
un particular. Antes de la IA, [`ingesta/filtro.py`](../ingesta/filtro.py)
decide qué hacer con cada norma de un boletín (los proyectos de ley no pasan
por acá). Las reglas son públicas y se cambian sin tocar código, en
[`config/filtro.yaml`](../config/filtro.yaml).

1. **Reglas fijas, sin IA.** Se busca la parte que "manda" (lo que sigue a
   RESUELVE:, DECRETA:, "ha resuelto:", o el Artículo 1°) y se mira con qué
   frase empieza. "Desígnase", "Acéptase la renuncia", "Rectifícase" o
   "Prorrógase la designación" se descartan. "Establécese", "Modifícase la
   Ley", "Fíjase", "Créase" o "Derógase" pasan siempre. Las leyes y los DNU
   pasan siempre; los edictos, avisos, concursos y remates se descartan, salvo
   que mencionen una audiencia pública, una tarifa, un precio o un impuesto.
2. **Puntaje de impacto, sin IA.** Lo que quedó en duda se puntúa de 0 a 5:
   un punto por cada grupo que aparece en la parte que manda (plata,
   impuestos, precios, derechos y servicios). Con 0 se archiva; con 1 o más va
   a la clasificación con IA, que recibe el puntaje como pista y tiene la
   última palabra: si la ve `administrativo_rutinario` o `ceremonial`, también
   se archiva. Lo que las reglas marcaron "pasa" no lo archiva la IA.
3. **Archivo, no basura.** Nada se borra. El item queda en estado `archivado`
   con el motivo, la regla que decidió y un resumen de una línea, y se agrega
   una fila a `datos/archivo/<AAAA-MM>.csv` (se abre con Excel) para auditar.

Para ver cuánto archivaría sin tocar nada:

```bash
python -m ingesta filtro                               # totales por fuente y motivo
python -m ingesta filtro --fuente boletin_tucuman --detalle descartar   # una línea por publicación
```

Medición con lo descargado hasta el 14/12/2026: en el Boletín nacional se
archivan 3 de cada 4 publicaciones (193 de 253) y pasan seguras 31; en el de
Tucumán se archivan 26 de 131 (los edictos de fideicomisos de las comunas pasan, porque manejan plata pública) y la mitad queda para la IA, porque allí el
título no dice qué hace la norma.

### Paso previo opcional: texto anterior de lo que se modifica

Antes de redactar, `ingesta/texto_anterior.py` revisa si la norma dice
"modifícase / sustitúyese / derógase / incorpórase el artículo N de la Ley X"
(o, si el texto es corto, si cita un artículo de otra norma). Cuando lo
detecta, busca en InfoLEG el texto actualizado de esa norma, recorta el
artículo citado y lo guarda en la ficha como `texto_anterior`, para comparar
"antes vs. ahora". Al modelo le llega como texto aparte, nunca como documento
citable: la ficha cita solo la norma nueva.

Dónde busca, en orden: las normas de InfoLEG ya descargadas por el conector
semanal (índice local) y, si no está, `argentina.gob.ar/normativa/<tipo>-<número>/texto`.

El paso no puede frenar la ingesta: los pedidos no reintentan, tienen timeout
propio y un tiempo total por norma (`texto_anterior` en `config/ingesta.yaml`).
Si algo falla, cada referencia queda con `texto_vigente: null` y un `motivo`
("timeout", "norma no encontrada", "artículo no encontrado...") y la ficha se
redacta igual que sin este paso. Para apagarlo: `texto_anterior.activo: false`.

## Fuentes

| Fuente | Qué trae | Cómo se accede | Frecuencia |
|---|---|---|---|
| Boletín Oficial, 1ª sección | Leyes, DNU, decretos, resoluciones, disposiciones. También detecta las consultas públicas (elaboración participativa de normas) que se convocan por resolución | Scraping del HTML del sitio, con paginación | Diaria |
| Datos abiertos de Diputados (`proyectos-parlamentarios`) | Proyectos de ley, resolución y declaración de ambas cámaras de origen | CSV del portal CKAN, URL resuelta con la API en cada corrida | Diaria |
| Senado, Mesa de Entradas | Proyectos ingresados al Senado, con extracto y autor | Formulario de búsqueda por fecha del sitio | Diaria |
| InfoLEG (datos.jus.gob.ar) | Normas nacionales con texto actualizado y modificatorias | ZIP del dataset abierto | Semanal (lunes) |
| SAIJ normativa provincial (datos.jus.gob.ar) | Leyes y decretos de las 24 jurisdicciones | CSV del dataset abierto | Semanal (lunes) |
| Boletines provinciales, municipales y comunales | Normas locales | Molde sin código en `config/fuentes.yaml` | Diaria |
| Boletín Oficial de Tucumán (piloto) | Leyes, decretos, acordadas y resoluciones provinciales, con texto. De los avisos generales, solo los que emite una municipalidad, un concejo deliberante o una comuna rural (decretos, ordenanzas, resoluciones, licitaciones), con jurisdicción municipal o comunal | Servicio JSON de la portada (`/api/frontend/GetAvisosFromTodayBoletin/2` y `/1`) y página de cada aviso | Diaria |
| Legislatura de Tucumán (piloto) | Nóminas de asuntos entrados (proyectos nuevos), órdenes del día y asuntos sancionados de cada sesión | Servicio JSON de sesiones y PDFs | Diaria |
| Concejo Deliberante de San Miguel de Tucumán (piloto) | Órdenes del día y temarios de sesión | API pública de WordPress (`/wp-json/wp/v2/media`, PDFs) | Diaria |

La prueba de humo (`.github/workflows/pruebas.yml`, trabajo `humo`) consulta
los sitios reales en cada PR sin guardar nada. `python -m ingesta diagnostico`
muestra qué responde cada sitio.

Resultado verificado el 8 de diciembre de 2026 desde los servidores de GitHub:

| Fuente | Resultado |
|---|---|
| Boletín Oficial | Funciona: listado, paginación y texto de cada aviso |
| InfoLEG y SAIJ | Funcionan; los datasets llegaban hasta el 30 de noviembre (una semana de demora) |
| Senado | Funciona: búsqueda por fecha de Mesa de Entradas, con el token del formulario |
| Datos abiertos de Diputados | **Bloqueado fuera de Argentina**: el portal responde "Este sitio solo admite conexiones desde la República Argentina" |

Resultado verificado el 9 de diciembre de 2026 desde el runner en Argentina:

| Fuente | Resultado |
|---|---|
| Datos abiertos de Diputados | Funciona desde Argentina **sin VPN** (con VPN el portal también rechaza) |
| Buscador de proyectos de Diputados (API `www.hcdn.gob.ar/proyectos/buscador/api/v1/proyectos`) | Relevado el 11/12/2026 desde la PC: al día (proyectos del 3/12). Desde entonces es la fuente principal de `hcdn`; el portal de datos abiertos, que quedó en el 6/10/2026, queda de respaldo |
| Boletín Oficial de Tucumán | Funciona: 49 normas de la edición del 4 de diciembre |
| Legislatura de Tucumán y Concejo de San Miguel de Tucumán | Responden; no hubo sesiones en la ventana probada. Los PDFs se verificaron a mano con `python -m ingesta relevar` |
| Avisos municipales y comunales del Boletín de Tucumán (ej. Las Talitas) | **Sin verificar contra el sitio real**: el formato de la sección de avisos generales se supuso igual al de normas. Confirmar en la primera corrida diaria que aparezcan items con jurisdicción `municipal/tucuman/...` |
| Boletín Oficial municipal de San Miguel de Tucumán | **No cubierto**: se consulta en www.smt.gob.ar con usuario y clave, no hay acceso público para automatizar |

### Diputados y otras fuentes que solo aceptan conexiones desde Argentina

Los servidores de GitHub están fuera del país, así que esas fuentes se
informan como "omitidas" (sin hacer fallar la corrida). Para cubrirlas, la
ingesta tiene que correr desde una máquina en Argentina. La forma más simple
es un runner propio de GitHub Actions:

1. En una computadora o servidor en Argentina que quede prendido a las 8:00:
   Settings → Actions → Runners → New self-hosted runner, y seguir los pasos.
2. Crear la variable del repositorio `RUNNER_INGESTA` con el valor
   `self-hosted` (Settings → Secrets and variables → Actions → Variables).

La corrida diaria pasa a ejecutarse ahí, con el mismo código.

En Windows hacen falta Git for Windows (trae el bash que usan los pasos) y que
PowerShell permita correr los scripts locales que instala `setup-python`. Desde
una PowerShell abierta como administrador:

```powershell
Set-ExecutionPolicy -Scope LocalMachine RemoteSigned
```

Después reiniciar el servicio del runner.

`setup-python` además necesita permisos de administrador que el servicio del
runner no tiene, así que en Windows la corrida usa el Python instalado en la
máquina (por el lanzador `py`) dentro de un entorno virtual. Instalarlo una
vez, también como administrador:

```powershell
winget install -e --id Python.Python.3.12 --scope machine
Get-Service actions.runner.* | Restart-Service
```

Si en esa máquina hay una VPN con salida fuera del país, Diputados la rechaza.

Si una fuente diaria lleva más de 5 días sin traer nada, o da error, la Action
falla y GitHub manda un correo. Lo descargado igual se guarda.

## Jurisdicción, categoría e importancia

Cada publicación lleva:

- **Jurisdicción**: `nacional`, `provincial/<provincia>` o
  `municipal/<provincia>/<municipio>`. La app usa este dato para habilitar el voto
  solo a quien tenga domicilio en esa jurisdicción según su DNI. Leer las fichas
  puede cualquiera.
- **Categoría temática**, de una lista pública y no ideológica
  ([`config/categorias.yaml`](../config/categorias.yaml)). Designaciones y
  licitaciones van a `administrativo_rutinario`; declaraciones de interés y
  homenajes, a `ceremonial`. Ninguna de esas dos llega a ser asunto.
- **Importancia de 1 a 5**, por alcance y efecto, con una regla publicada en
  [`prompts/clasificar.md`](../prompts/clasificar.md).

Por día se redactan como máximo `fichas_por_dia` fichas (3 por defecto), las de
mayor importancia. Así se controla el costo.

## Reglas de imparcialidad que aplica el código

- Las instrucciones a la IA están en [`prompts/`](../prompts/) y cada salida guarda
  el hash de la versión que la produjo.
- Cada frase de la ficha y cada pregunta de comprensión remite a una cita del
  Extractor, y el código verifica que esa cita aparezca tal cual en el
  documento. El borrador `.md` muestra las citas como notas al pie.
- Quien redacta (el Traductor) no ve el texto legal: solo los datos extraídos.
  Así no puede agregar nada que no esté respaldado por una cita.
- Un auditor revisa cada ficha buscando alucinaciones, sesgo político y
  palabras de la lista negra.
- Métricas sin IA en cada ficha: porcentaje de frases con cita, palabras
  valorativas de una lista pública y cantidad de preguntas verificadas. Con
  menos de 90 % de frases citadas, cualquier palabra valorativa o menos de 6
  preguntas verificadas, la ficha sale con alerta.
- La sección "Puntos para la revisión experta" son preguntas abiertas para los
  revisores de posturas opuestas. Los argumentos a favor y en contra los aportan
  expertos identificados en la revisión humana, no la IA.

### Validación sin IA entre el Traductor y el Auditor

`guardian/validacion.py` revisa cada ficha que sale del Traductor antes de pagar
el Auditor. Es Python puro, sin llamadas a ningún modelo, así que cualquiera
puede repetir el resultado:

- **Lista negra:** ningún término de la sección "Lista negra" de
  `prompts/guia_estilo.md` (sin distinguir tildes, mayúsculas ni plural).
- **Legibilidad:** promedio de palabras por oración (máximo 18) e índice de
  Flesch-Szigriszt, `206,835 − 62,3 × sílabas/palabras − palabras/oraciones`,
  con piso 55 ("normal" en la escala INFLESZ). Con menos de 30 palabras el
  índice se informa pero no rechaza.

Si no pasa, `ResultadoValidacion.feedback()` arma las correcciones concretas
(término y reemplazo, oraciones para partir) para el reintento del Traductor.
El reintento comparte el tope único de costo: si el segundo intento tampoco
pasa, la ficha va a revisión manual sin llamar al Auditor. Los umbrales están
en `Umbrales`. Para probar a mano: `python -m guardian.validacion ficha.md`.

Pendiente para pasos siguientes: auditor de un segundo proveedor, prueba de
espejo y la evaluación de los usuarios después de votar.

## Costos

Con la suscripción de Claude no hay costo por token (ver Puesta en marcha).
Con clave de API, la clasificación va por la Message Batches API, que cobra la
mitad. Las fichas en 3 pasos son pedidos sincrónicos (cada paso depende del
anterior), pero el modelo principal ya no lee el texto legal entero: solo el
JSON del Extractor. Estimación con 150 publicaciones por día y 3 fichas por
día hábil:

| Tarea | Modelo | US$ por mes |
|---|---|---|
| Clasificar ~4.500 publicaciones | Claude Haiku 5.5 | ~1 |
| Extraer y auditar ~66 fichas | Claude Haiku 5.5 | ~1 |
| Traducir ~66 fichas (con el reintento, peor caso el doble) | Claude Opus 5.5 | ~5 a 10 |
| **Total** | | **~7 a 12** |

El gasto real queda registrado en `datos/costos/AAAA-MM.json` (las fichas,
como tarea `fichas_3_pasos`) y en cada ficha, en `cadena.llamadas`, para
publicarlo. GitHub Actions es gratis en repositorios públicos.

## Puesta en marcha

La IA puede correr de dos formas. Se usa la que tenga su secreto cargado.

### Con la suscripción de Claude (Pro o Max), sin pagar por token

Usa Claude Code en modo headless con un token de larga duración de la
suscripción. Anthropic documenta este uso para automatizaciones en GitHub
Actions, incluidas las programadas: los pedidos consumen el cupo de la
suscripción en lugar de facturarse por API.

1. En la computadora del runner, instalar Claude Code con el instalador oficial
   (instrucciones en code.claude.com/docs/en/setup)
   y verificar que `claude --version` funcione.
2. En esa misma computadora correr `claude setup-token`, aprobar en el
   navegador y copiar el token que imprime (dura un año).
3. En GitHub: Settings → Secrets and variables → Actions → New repository
   secret, nombre `CLAUDE_CODE_OAUTH_TOKEN`, pegar el token.
4. Si el servicio del runner no encuentra `claude`, crear la variable
   `CLAUDE_BIN` con la ruta completa del ejecutable.

Tener en cuenta:

- Los límites de uso (ventana de 5 horas y semanal) son los de tu cuenta y se
  comparten con tu uso personal de Claude. Si se alcanzan, la etapa se corta y
  lo pendiente se reintenta al día siguiente.
- No hay descuento por lote: cada pedido es un llamado a `claude -p`. Con 150
  publicaciones por día y 3 fichas, son unos 160 llamados diarios, casi todos
  con el modelo chico.
- Claude Code no tiene la función de citas de la API. La ficha pide la cita
  literal después de cada frase y el código verifica cada una contra el
  documento; las que no coinciden quedan listadas en la ficha y bajan el
  porcentaje de frases con cita.
- El token es personal. Cuando el proyecto tenga una asociación civil y la
  plataforma sea un servicio público, conviene pasar a una clave de API de la
  organización.

### Con una clave de API

1. Crear una clave en la consola de Anthropic (platform.claude.com).
2. Cargarla como secreto `ANTHROPIC_API_KEY`. Si existe, tiene prioridad sobre
   el token de la suscripción.

En los dos casos, correr la primera vez a mano: Actions → Ingesta diaria → Run
workflow.

## Sumar una provincia, un municipio o una comuna

- Si el boletín publica un listado de enlaces: agregar una entrada en
  [`config/fuentes.yaml`](../config/fuentes.yaml) con la URL, el selector CSS de
  los enlaces y la jurisdicción, y probar con
  `python -m ingesta descargar --prueba --fuente <nombre>`.
- Antes de elegir, relevar el sitio: `python -m ingesta relevar <url>` muestra
  los enlaces, formularios y rutas de API que usan sus scripts. Desde GitHub se
  puede correr con el workflow "Relevar sitios" (lee `config/relevar.txt`), útil
  porque muchos `.gob.ar` no responden desde fuera de Argentina o de GitHub.
- Si un sitio manda su certificado sin el intermedio de la cadena (pasa con
  www.smt.gob.ar), agregar el intermedio público en `config/certificados/`. La
  verificación TLS sigue activa.
- Si el sitio es más complejo: escribir un conector en `ingesta/conectores/`
  siguiendo `boletin_oficial.py` y registrarlo en `conectores/__init__.py`.

## Guardián: avisos automáticos

`.github/workflows/guardian.yml` corre cada 2 horas en los servidores de GitHub
(no en la PC de la ingesta, así avisa aunque esté apagada) y apenas termina
cada ingesta. Revisa:

| Qué | Cómo lo detecta | Qué hace |
|---|---|---|
| La corrida programada no arrancó | No hay corrida desde el horario del `cron` + 2 h | La dispara a mano (`workflow_dispatch`) |
| La PC de la ingesta está apagada | Una corrida lleva más de 1 h en la cola | Problema |
| La ingesta falló | La última corrida terminó en rojo | Problema, con enlace al log |
| Datos viejos | La última corrida guardada tiene más de 1 día hábil | Problema |
| Una fuente falló o cambió de formato | `error` o `alerta` en `datos/corridas/` | Problema |
| Una fuente dejó de traer publicaciones | Días hábiles desde `ultimo_con_datos`, con tolerancia por fuente | Problema o aviso |
| La app no abre o sus datos están rotos | Pide la app y sus JSON en GitHub Pages | Problema |
| Enlaces rotos | Prueba algunos enlaces por sitio cada vez; solo cuenta 404/410 | Aviso |

**Dónde se ve:**

- Un issue «Guardián: problemas en la actualización diaria» que se abre solo,
  se actualiza, comenta cuando aparece un problema nuevo (llega por mail a quien
  esté en `avisar_a`, por defecto el dueño del repositorio) y se cierra solo
  cuando todo vuelve a estar bien. Los avisos se listan pero no abren issue.
- `docs/app/datos/estado.json`, que la app muestra en el inicio («Datos
  oficiales revisados el…») y en la pantalla `#/estado`. Solo se hace commit
  cuando el estado cambia.

Las tolerancias se ajustan en `config/guardian.yaml`. Para probar a mano:
`python -m guardian --solo-leer` (no dispara, no toca issues ni archivos).

Para recibir los mails: en GitHub, Settings → Notifications → «Email» activado
para «Participating» y repositorio en «Watching» o «Participating and @mentions».

## Limitaciones conocidas

- Los datos y los originales se guardan en el repositorio (comprimidos). Con el
  Boletín Oficial solo, eso son unos cientos de MB por año. Cuando pase de 1 GB
  conviene mover los originales a almacenamiento de objetos y los items a
  PostgreSQL, como prevé el diseño.
- El listado del Senado y la paginación del Boletín Oficial dependen del HTML
  de esos sitios. Si cambian, la Action avisa con un error o una alerta.
- Los proyectos de Diputados vienen con título pero sin texto. El texto se busca
  en la página del proyecto al momento de redactar la ficha; si no aparece, el
  item pasa a `revision_manual`.
- InfoLEG y SAIJ se actualizan con semanas de demora: sirven para completar, no
  para la novedad del día.
