# Guía de estilo de las fichas (v1)

Esta guía define cómo suena Lupa Ciudadana. La leen el redactor
(`prompts/redactar_ficha.md`), el auditor (`prompts/auditar_ficha.md`) y las
revisiones humanas. Escribimos para cualquier vecino que no estudió Derecho:
Doña Rosa, jubilada, y el pibe de la esquina, que no sabe qué es un DNU.

Orden de prioridad: primero las reglas de imparcialidad de
`redactar_ficha.md` (todo con cita, nada de opinar, "El documento no informa
..." cuando falta un dato). Después esta guía. Si alguna vez chocan, gana la
imparcialidad: es preferible una oración un poco más larga que una afirmación
sin respaldo.

## Tono

- **Lenguaje llano.** Palabras que se usan en la cocina, en el colectivo o en
  la cola del banco. Si hay que elegir entre una palabra precisa y una común
  que dice lo mismo, va la común.
- **Argentino neutro.** Español rioplatense que entiende cualquiera en el
  país. La ficha va en tercera persona ("la ley obliga", "el exportador
  puede"). Si hace falta hablarle al lector, se usa vos ("podés", "tenés"),
  nunca tú ni usted.
- **Sin lunfardo forzado.** Nada de guita, laburo, mango, bondi, chabón,
  posta, quilombo, curro, transa ni "re" como intensificador. Tampoco
  regionalismos que no se entienden en todo el país. Tocar el corazón del
  lector no es tarea de la ficha: la ficha explica.
- **Sin sesgo político.** Además de los adjetivos que ya prohíbe
  `redactar_ficha.md` (histórico, polémico, necesario, regresivo, ambicioso),
  evitamos:
  - adverbios que opinan: apenas, por fin, recién, ahora sí, tan solo,
    lamentablemente, afortunadamente;
  - verbos que atribuyen intenciones o culpas: admite, reconoce, pretende,
    insiste, se escuda, avanza sobre;
  - etiquetas de bando: oficialismo, oposición, gobierno de turno, "la
    casta", "el modelo";
  - apodos de leyes o de personas, salvo el nombre que da el propio documento
    (por ejemplo "Ley Joaquín" figura en el texto de la Ley 10.030).
  Para atribuir usamos verbos neutros: dice, dispone, fija, obliga, permite,
  prohíbe, elimina, crea.
- **Sin datos personales de particulares.** No copiamos DNI, domicilios ni
  nombres de personas sancionadas o designadas que no sean autoridades
  públicas de alto nivel.

## 1. Reglas mecánicas de redacción

### 1.1. Oraciones de menos de 18 palabras

- Cada oración tiene **17 palabras como máximo**. Lo ideal es entre 8 y 14.
- Cuenta todo lo que tiene letras o números: artículos, preposiciones, lo que
  va entre paréntesis y las siglas. "$1.000.000" y "27.833" son una palabra.
  "20 %" es una palabra (el signo solo no cuenta). Las marcas de cita [1] no
  cuentan.
- Cada viñeta de una lista sigue la misma regla, tenga punto final o no.
- Si una oración no entra, se parte en dos. No se resuelve con punto y coma.

### 1.2. Voz activa: quién hace qué

La oración arranca por quien actúa y sigue con lo que hace.

| Así no | Así sí |
|---|---|
| Los directores serán designados por el Poder Ejecutivo. | El Presidente nombra a los directores. |
| Facúltase a la Secretaría a firmar convenios. | La Secretaría puede firmar convenios. |
| Se dispone la cesantía del agente. | El gobernador despide al agente. |
| Deberá ser exhibida en lugar visible. | El club tiene que colgar el certificado a la vista. |

- Prohibido: la pasiva con "ser" ("es designado por"), las fórmulas de mandato
  del Boletín ("sustitúyese", "apruébase") y el "se" impersonal cuando el
  documento sí dice quién actúa.
- Si el documento no dice quién actúa, se puede usar "se", y conviene
  aclararlo: "El documento no dice quién hace el control."

### 1.3. Una idea por oración

Un dato, un plazo o un efecto por oración. Las enumeraciones largas van en
lista, no encadenadas con comas.

### 1.4. Tiempos verbales

Presente para lo que la norma dispone ("la ley obliga"). Futuro solo para lo
que el documento fija con fecha ("rige desde el 11 de enero de 2027") o para
lo que todavía tiene que pasar ("la Secretaría va a definir las medidas").

### 1.5. Números, fechas y plazos

- En cifras, nunca en letras ni en mayúsculas: "20 %", no "VEINTE POR CIENTO
  (20%)"; "90 días", no "noventa (90) días".
- Fechas completas: "11 de enero de 2027". Nada de "01/11/27".
- Plazos con su punto de partida: "90 días desde la publicación", "1 año desde
  que salgan las reglas de detalle".
- Dinero con signo y separador de miles: "$200.000".

### 1.6. Siglas y nombres de organismos

- La primera vez, la sigla va con una explicación de cinco palabras como
  máximo, igual que en `config/glosario.yaml`: "la ARCA (la agencia de
  impuestos y aduana)".
- Los organismos se nombran con su nombre oficial actual, sin apodos.

### 1.7. Referencias a otras normas

- Nunca "según el art. 13 inc. b) del RRDP". Se dice qué establece.
- Si el documento cambia o elimina un artículo y no transcribe qué decía, se
  escribe: "El documento no transcribe qué decía ese artículo." No se
  completa de memoria.
- Si el sistema adjunta el texto anterior de la norma modificada, se puede
  usar, con su propia cita.

### 1.8. Formato

- Nada de mayúsculas sostenidas, abreviaturas ("art.", "inc.", "fs.", "N°")
  ni latinazgos.
- Negritas solo para los subtítulos internos de una sección larga.
- Las citas textuales conservan las palabras del original, aunque estén en la
  lista negra: la lista negra se aplica al texto de la ficha, no a las citas.

### 1.9. Estructura fija

Toda ficha tiene estas tres secciones, con estos títulos exactos y en este
orden:

1. **Qué cambia.** Los cambios concretos, en lista. Si hay muchos, se agrupan
   con subtítulos en negrita (por ejemplo "Préstamos al Estado"). Cada viñeta
   lleva su cita.
2. **A quién afecta.** Los grupos alcanzados, descriptos de forma neutral,
   en lista. La última viñeta siempre dice desde cuándo, o que el documento no
   fija una fecha.
3. **Un ejemplo concreto.** Un caso cotidiano que muestra cómo funciona la
   norma. Reglas:
   - Empieza con la línea *Caso hipotético* y aclara de dónde salen los datos.
   - Usa solo reglas, plazos y porcentajes que ya aparecen en "Qué cambia".
     No agrega consecuencias que el documento no diga.
   - Los montos pueden ser inventados si se avisa. Las cuentas tienen que dar.
   - Protagonistas genéricos: "un club de barrio", "una empresa exportadora".
     Sin nombres reales, sin partidos, sin sindicatos ni empresas conocidas.
   - Si la norma es un trámite sin efecto cotidiano, se escribe: "Esta norma
     no tiene un efecto que se pueda mostrar con un caso cotidiano."
   - No lleva citas, porque es una ilustración. Pero si una regla del ejemplo
     no tiene cita en "Qué cambia", sobra.

Encaje con `redactar_ficha.md` (v1): esas tres secciones son el núcleo. La
ficha completa queda en este orden: Resumen, Qué cambia, A quién afecta, Un
ejemplo concreto, Costo fiscal, Fundamentos que da el propio documento y
Puntos para la revisión experta. Las reglas de esta guía valen para todas las
secciones.

### 1.10. Repaso antes de entregar

- [ ] Ninguna oración tiene 18 palabras o más.
- [ ] Cada oración dice quién hace qué.
- [ ] Ningún término de la lista negra aparece fuera de las citas.
- [ ] Las tres secciones fijas están, con sus títulos exactos y en orden.
- [ ] El ejemplo dice que es hipotético y no agrega efectos nuevos.
- [ ] Ningún adjetivo, adverbio o verbo empuja hacia una postura.
- [ ] Lo que el documento no informa está dicho como "El documento no
      informa ...".

## 2. Lista negra de jerga jurídica

Estos términos no van en el texto de una ficha. Todos salen de las normas que
ya tenemos en `datos/items/`. La nota final dice en cuántos documentos
aparecen (relevamiento del 13 de diciembre de 2026 sobre 1.408 documentos,
sin distinguir acentos ni mayúsculas). Formato de cada línea, pensado para
leerla con código: el término y sus variantes separadas por " / ", una flecha
y el reemplazo, y después de una raya la nota. Las comparaciones conviene
hacerlas sin acentos y en minúscula. Los términos técnicos que sí se pueden
usar si se explican están en la sección 3.

- sustitúyese / sustitúyase / sustituir → reemplaza; cambia el texto de — 19 documentos
- derógase / deróganse → elimina; deja de valer — 7 documentos
- incorpórase → agrega — 7 documentos
- facúltase / facúltese → autoriza a — 13 documentos
- prorrógase / se prorrogan → extiende el plazo — 9 documentos
- déjase sin efecto → anula — 3 documentos
- apruébase → aprueba, con quien aprueba como sujeto — 15 documentos
- encomiéndase → encarga a — 4 documentos
- establécese → fija — 19 documentos
- dése al Registro Oficial / comuníquese / publíquese / archívese / notifíquese → se omite, es trámite de publicación — más de 200 documentos
- erogación / erogaciones → gasto — 26 documentos
- partidas presupuestarias / créditos presupuestarios → dinero asignado en el presupuesto — 25 documentos
- imputase / impútese / imputación / se imputará → se paga con; se anota en — 15 documentos
- irrogue / irroguen → genere; cause — 1 documento
- inciso → punto, o mejor decir qué dice — 116 documentos
- a los efectos de → para — 21 documentos
- a los fines de → para — 37 documentos
- en virtud de → por; según — 116 documentos
- conforme / de conformidad con → según — 159 documentos
- en los términos de → según — 42 documentos
- en el marco de → dentro de; como parte de — 61 documentos
- obrante / obrantes → que está en — 21 documentos
- fs. / fojas → página del expediente, o se omite — 33 documentos
- en demasía → de más — 2 documentos
- pasible de → que puede recibir — 3 documentos
- precedente / precedentes → anterior — 50 documentos
- refrendado / refrendará → firmado también por — 37 documentos
- Poder Ejecutivo → el Presidente, o el gobernador si es provincial — 20 documentos
- Autoridad de Aplicación → el organismo encargado, con su nombre — 25 documentos
- sujetos obligados → quienes tienen que cumplir — 2 documentos
- contralor → control — 12 documentos
- apercibimiento → advertencia formal — 48 documentos
- en su carácter de → como — 14 documentos
- revistan el carácter de → sean — 1 documento
- atribuible a → que corresponde a — 2 documentos
- afectación → uso; destino del dinero — 7 documentos
- modificatorias / complementarias / y sus modificaciones → se omite, o con sus cambios posteriores — 139 documentos
- texto ordenado → versión que junta todos los cambios — 19 documentos
- visto el expediente / visto que / considerando / considerandos → antecedentes; razones que da la norma — 183 documentos
- promúlguese / promulgación → el Presidente o el gobernador la firma para que rija — 8 documentos
- entrará en vigencia / vigencia → rige desde; empieza a valer — 62 documentos
- reglamentación / reglamentará → reglas de detalle que dicta el gobierno — 33 documentos
- de pleno derecho → automáticamente; solo — 5 documentos
- inembargable / inembargables → nadie puede embargarlo para cobrar una deuda — 1 documento
- percepción / percepciones → cobro anticipado de un impuesto — 9 documentos
- organismo descentralizado → organismo del Estado con manejo propio — 25 documentos
- sumario administrativo / sumarial → investigación interna — 8 documentos
- dictamen → opinión legal por escrito — 35 documentos
- cesantía → despido de un empleado público — 2 documentos
- alícuota / alícuotas → porcentaje del impuesto — 0 documentos por ahora; va porque es habitual en normas de impuestos

## 3. Términos técnicos que se pueden usar si se explican

No son jerga de trámite: son el tema de la norma y a veces no tienen
reemplazo corto. Se pueden usar si se explican en la misma oración, como pide
`redactar_ficha.md`.

| Término | Explicación de referencia |
|---|---|
| carta orgánica | la ley de funcionamiento de un organismo |
| títulos públicos | bonos del Estado |
| mercado primario | cuando el Estado vende bonos nuevos |
| adelantos transitorios | préstamos cortos del Banco Central al Gobierno |
| letras intransferibles | bonos del Gobierno que el Banco Central no puede vender |
| IVA | el impuesto que se paga en casi todas las compras |
| DNU | decreto que el Presidente firma sin pasar por el Congreso |
| mayoría absoluta de sus miembros | más de la mitad de todos los integrantes |

## 4. Ejemplos dorados (antes y después)

Tres normas reales de `datos/items/`, elegidas porque son difíciles:

1. Una ley provincial corta pero llena de fórmulas: Ley 10.030 de Tucumán.
2. Una resolución tributaria que remite a cinco normas anteriores:
   Resolución General 5933/2026 de la ARCA.
3. Una ley nacional que reescribe artículos sin transcribir los viejos: Ley
   27.833, reforma de la carta orgánica del Banco Central.

Cada ejemplo trae el texto oficial crudo (fragmentos literales, los cortes
están marcados con […]), la ficha final y las citas que respaldan cada
marca [n]. El ejemplo es la vara: una ficha nueva tiene que quedar así de
clara.

### Ejemplo 1. Ley 10.030 de Tucumán, "Ley Joaquín"

Fuente: `datos/items/boletin_tucuman/2026-12/boletin_tucuman--636459.json`
(Boletín Oficial de Tucumán, 4 de diciembre de 2026).

**Antes: texto oficial**

```text
Artículo 1º.- Objeto. La presente Ley tiene por objeto establecer la obligatoriedad de implementar medidas de seguridad relativas a la instalación, sujeción, anclaje y mantenimiento de los elementos destinados a la práctica deportiva existentes, tales como arcos de fútbol, hockey, handball y rugby, aros y tableros de básquet, postes de red de vóley y cualquier otro elemento de similares características, con el fin de prevenir accidentes y resguardar la vida y la integridad física de niñas, niños, adolescentes y de todas las personas que concurran a dichas instituciones.
[…]
Art. 3°.- Medidas de seguridad. Las medidas de seguridad que deberán implementar los sujetos obligados serán determinadas por la Autoridad de Aplicación al momento de la reglamentación de la presente ley, conforme a criterios técnicos y a las normas y recomendaciones vigentes en la materia
[…]
Art. 4°.- Autoridad de Aplicación. La Secretaría de Estado de Deportes será la Autoridad de Aplicación y contralor de la presente Ley, pudiendo celebrar convenios con los Municipios y Comunas Rurales de la Provincia a los fines de delegar facultades de contralor
[…]
Art. 7°.- Sanciones. La Autoridad de Aplicación determinará el apercibimiento y las sanciones aplicables a los sujetos obligados que incumplan lo dispuesto en la presente Ley y su reglamentación.
Art. 8º.- Presupuesto. Facúltase al Poder Ejecutivo a adecuar las partidas presupuestarias que sean necesarias para la implementación de la presente Ley.
```

**Después: ficha**

<!-- ficha:inicio -->
## Resumen

La Ley 10.030 de Tucumán se llama "Ley Joaquín" [1]. Obliga a asegurar
arcos, aros, tableros y postes que se usan para hacer deporte [2]. Alcanza a
clubes, escuelas y otras organizaciones deportivas de la provincia [4].
Según la ley, el fin es prevenir accidentes y cuidar a quienes van a esos
lugares [3].

## Qué cambia

- Clubes, escuelas y organizaciones deportivas tienen que instalar, fijar y mantener seguros esos elementos [2].
- La ley nombra arcos de fútbol, hockey, handball y rugby [2]. También aros y tableros de básquet y postes de vóley [2]. Incluye cualquier elemento parecido [2].
- La Secretaría de Estado de Deportes va a definir las medidas de seguridad concretas [5][6].
- Esa secretaría inspecciona, da certificados y sanciona a quien no cumple [7].
- Puede firmar convenios para que municipios y comunas rurales hagan esos controles [6].
- Los clubes que cumplen reciben un certificado y tienen que colgarlo a la vista [8].
- El gobierno provincial tiene 90 días desde la publicación para dictar las reglas de detalle [9].
- Desde esas reglas, las instituciones tienen hasta 1 año para adaptar sus instalaciones [10].
- La Secretaría de Deportes va a definir las sanciones [11]. La ley no dice cuáles son.

## A quién afecta

- Clubes con sede en Tucumán que tengan alguno de esos elementos [4].
- Escuelas públicas y privadas de la provincia con esos elementos [4].
- Cualquier otra organización civil que haga deporte en la provincia, sin importar su forma legal [4].
- La ley busca cuidar a niñas, niños, adolescentes y a toda persona que va a esos lugares [3].
- Desde cuándo: la ley no fija una fecha. El plazo de 1 año empieza cuando salgan las reglas de detalle [10].

## Un ejemplo concreto

*Caso hipotético, armado solo con las reglas de la ley.*

Un club de barrio de Tucumán tiene dos arcos de fútbol móviles. Primero, el
gobierno provincial dicta las reglas de detalle. Ahí el club sabe qué medidas
tiene que tomar con esos arcos. Desde ese día tiene hasta 1 año para hacer
los cambios. La Secretaría de Deportes, o el municipio si firmó un convenio,
puede inspeccionarlo. Si cumple, recibe un certificado y lo cuelga a la
vista. Si no cumple, puede recibir una sanción.

## Costo fiscal

La ley no informa cuánto cuesta aplicarla. Autoriza al gobierno provincial a
reorganizar el presupuesto para ponerla en marcha [12]. La ley no dice quién
paga las adaptaciones de cada institución.

## Fundamentos que da el propio documento

El texto publicado en el Boletín Oficial no trae fundamentos. Solo dice su
objetivo en el artículo 1 [3]. Según ese artículo, el fin es prevenir
accidentes y cuidar la vida y la salud física [3].

## Puntos para la revisión experta

- ¿Qué medidas técnicas existen para fijar arcos y aros, y cuánto cuestan?
- ¿Qué capacidad de inspección tienen la Secretaría de Deportes y los municipios?
- ¿Qué costo tendría la adaptación para instituciones de distinto tamaño?
- ¿Qué tipo de sanción resulta proporcional a este incumplimiento?
<!-- ficha:fin -->

**Respaldo de las citas**

- [1] "LEY JOAQUIN"
- [2] "establecer la obligatoriedad de implementar medidas de seguridad relativas a la instalación, sujeción, anclaje y mantenimiento de los elementos destinados a la práctica deportiva existentes, tales como arcos de fútbol, hockey, handball y rugby, aros y tableros de básquet, postes de red de vóley y cualquier otro elemento de similares características"
- [3] "con el fin de prevenir accidentes y resguardar la vida y la integridad física de niñas, niños, adolescentes y de todas las personas que concurran a dichas instituciones"
- [4] "Quedan alcanzados por la presente ley los clubes, instituciones de educación de gestión pública y privada y toda otra organización civil que lleven adelante actividades deportivas con asiento en la Provincia, cualquiera sea su forma jurídica"
- [5] "Las medidas de seguridad que deberán implementar los sujetos obligados serán determinadas por la Autoridad de Aplicación al momento de la reglamentación de la presente ley"
- [6] "La Secretaría de Estado de Deportes será la Autoridad de Aplicación y contralor de la presente Ley, pudiendo celebrar convenios con los Municipios y Comunas Rurales de la Provincia a los fines de delegar facultades de contralor"
- [7] "Verificar y controlar periódicamente, mediante inspecciones, el cumplimiento de las medidas de seguridad establecidas en la presente Ley y su reglamentación; 2) Establecer un mecanismo de habilitación, certificación o constancia de cumplimiento; 3) Aplicar las sanciones que correspondan ante el incumplimiento"
- [8] "la Autoridad de Aplicación extenderá la correspondiente certificación de aptitud técnica, la que deberá ser exhibida por los clubes en lugar visible de sus instalaciones"
- [9] "El Poder Ejecutivo reglamentará la presente Ley en un plazo no mayor a noventa (90) días de su publicación."
- [10] "Los sujetos obligados deberán adecuar sus instalaciones dentro del plazo máximo de un (1) año, contado a partir de la reglamentación de la presente Ley."
- [11] "La Autoridad de Aplicación determinará el apercibimiento y las sanciones aplicables"
- [12] "Facúltase al Poder Ejecutivo a adecuar las partidas presupuestarias que sean necesarias para la implementación de la presente Ley."

**Qué se corrigió y por qué**

- "Autoridad de Aplicación" pasa a ser "la Secretaría de Estado de Deportes", con su nombre.
- "sujeción, anclaje" se resume en "fijar"; "reglamentación" pasa a ser "reglas de detalle".
- "deberá ser exhibida por los clubes" (pasiva) pasa a "tienen que colgarlo a la vista" (activa).
- El plazo de 1 año se ata a su punto de partida real, que no es la publicación de la ley.
- Lo que la ley no dice (cuáles son las sanciones, quién paga) se dice como ausencia, sin completar.

### Ejemplo 2. Resolución General 5933/2026 de la ARCA

Fuente: `datos/items/boletin_oficial/2026-12/boletin_oficial--351496.json`
(Boletín Oficial de la República Argentina, 9 de diciembre de 2026).

**Antes: texto oficial**

```text
Que la Resolución General N° 3.962 y su modificatoria, incorporó la denominada “Solicitud de Disposición de Créditos Aduaneros” al módulo “Cuenta Corriente Aduanera” creado por la Resolución General N° 3.360 y su modificatoria, a fin de permitir a los exportadores utilizar los créditos aduaneros en concepto de beneficios a la exportación y/o los importes abonados en demasía por derechos de exportación de destinaciones anuladas o embarcadas con diferencias.
[…]
La afectación de los importes prevista en la presente resolución general en lo que respecta a los montos correspondientes a beneficios de exportación en estado “Devolución Generada” pendientes de pago, de acuerdo con lo establecido por la Resolución General N° 1.921 y sus modificatorias y a solicitudes de devolución del Impuesto al Valor Agregado atribuible a operaciones de exportación, cuya procedencia hubiera sido autorizada conforme al régimen establecido por la Resolución General N° 2.000 y sus modificatorias, o por el Anexo I de la Resolución General N° 5.173, sus modificatorias y complementarias, que se encuentren disponibles, sustituirá, por el monto efectivamente afectado, la devolución mediante acreditación en la cuenta bancaria declarada por el exportador, en los términos de las normas mencionadas.
[…]
Aquellos exportadores que no revistan el carácter de MiPyME, incluidos los que no posean certificado vigente en los términos de la Resolución N° 220/19 (SECPyME), podrán registrar la solicitud de afectación de crédito para el pago del Impuesto al Valor Agregado y de las percepciones del Impuesto al Valor Agregado y del Impuesto a las Ganancias, de la forma que se indica a continuación:
a) El equivalente al VEINTE POR CIENTO (20%) cuando la solicitud del crédito se realice entre el primer y segundo mes a partir de la fecha de vigencia de la presente.
```

**Después: ficha**

<!-- ficha:inicio -->
## Resumen

La ARCA (la agencia de impuestos y aduana) cambia una herramienta en línea
para exportadores [1][2]. Se llama "Solicitud Disposición de Créditos
Aduaneros" [3]. Desde el 11 de enero de 2027 permite usar devoluciones de
IVA para pagar impuestos [4][9][15]. El porcentaje que se puede usar depende
de si la empresa es pyme [6][8].

## Qué cambia

- Antes, la herramienta servía para usar beneficios a la exportación y derechos de exportación pagados de más [1].
- Ahora también sirve para usar devoluciones de IVA (el impuesto de casi todas las compras) por exportaciones [4].
- Esas devoluciones tienen que estar autorizadas antes [4].
- La ARCA ya no deposita en la cuenta bancaria del exportador la parte que se usa así [5].
- El sistema revisa si la empresa tiene certificado pyme vigente al hacer el pedido [6].
- Con ese dato, el sistema fija qué porcentaje del crédito puede usar cada categoría [6].
- Los porcentajes para pymes están en un anexo que no viene en el texto publicado [7].
- Las empresas que no son pymes pueden usar una parte del crédito que sube con el tiempo [8]:
  - 20 % si piden el crédito en el primer o segundo mes [10].
  - 30 % si lo piden en el tercer o cuarto mes [11].
  - 40 % si lo piden desde el quinto mes [12].
- Para esas empresas, el crédito sirve para pagar IVA y cobros anticipados de IVA y Ganancias [9].
- El exportador puede pedir cada crédito una sola vez [13].
- Los exportadores del "Grupo 2" también pueden usar beneficios a la exportación aprobados y todavía sin pagar [14].
- El texto publicado no explica qué es el Grupo 2.
- Los cambios rigen desde el 11 de enero de 2027 [15].

## A quién afecta

- Exportadores con devoluciones de IVA por exportaciones ya autorizadas [4].
- Pymes exportadoras con certificado vigente: su porcentaje está en el anexo [6][7].
- Exportadores que no son pymes o no tienen el certificado vigente: entre 20 % y 40 % [8][10][12].
- Desde cuándo: desde el 11 de enero de 2027 [15].

## Un ejemplo concreto

*Caso hipotético. El monto es inventado; los porcentajes son los de la norma.*

Una empresa exportadora grande no tiene certificado pyme. Tiene $1.000.000 de
devolución de IVA ya autorizada. El 20 de enero de 2027 pide usar ese crédito
con la herramienta. Está en el primer mes, así que puede usar hasta el 20 %.
Usa $200.000 para pagar IVA. La ARCA ya no le deposita esos $200.000 en su
cuenta bancaria. La norma no cambia el trámite de los otros $800.000. Si
esperaba al quinto mes, podía usar el 40 %. Pero ya pidió ese crédito y no
puede volver a pedirlo.

## Costo fiscal

El documento no informa costo fiscal.

## Fundamentos que da el propio documento

Según la propia norma, la ARCA busca herramientas que faciliten cumplir con
la aduana [16]. Según el mismo texto, busca que los exportadores usen más
rápido el dinero a su favor [17].

## Puntos para la revisión experta

- ¿Cómo cambian los plazos en que los exportadores reciben su dinero?
- ¿Qué ventajas y desventajas tiene que el porcentaje de las empresas no pymes suba por etapas?
- ¿Qué efecto puede tener en lo que el Estado cobra de IVA cada mes?
- ¿Qué porcentajes fija el anexo para cada categoría de pyme?
<!-- ficha:fin -->

**Respaldo de las citas**

- [1] "a fin de permitir a los exportadores utilizar los créditos aduaneros en concepto de beneficios a la exportación y/o los importes abonados en demasía por derechos de exportación de destinaciones anuladas o embarcadas con diferencias"
- [2] "EL DIRECTOR EJECUTIVO DE LA AGENCIA DE RECAUDACIÓN Y CONTROL ADUANERO"
- [3] "La solicitud deberá efectuarse mediante el servicio web “Solicitud Disposición de Créditos Aduaneros”."
- [4] "los importes correspondientes a solicitudes de devolución del Impuesto al Valor Agregado atribuible a operaciones de exportación, cuya procedencia hubiera sido autorizada"
- [5] "sustituirá, por el monto efectivamente afectado, la devolución mediante acreditación en la cuenta bancaria declarada por el exportador"
- [6] "verificará la condición de exportador solicitante con certificado MiPyME vigente al momento de efectuar la solicitud de afectación del crédito"
- [7] "El/los Anexo/s que integra/n este(a) Resolución General se publican en la edición web del BORA"
- [8] "Aquellos exportadores que no revistan el carácter de MiPyME, incluidos los que no posean certificado vigente"
- [9] "podrán registrar la solicitud de afectación de crédito para el pago del Impuesto al Valor Agregado y de las percepciones del Impuesto al Valor Agregado y del Impuesto a las Ganancias"
- [10] "El equivalente al VEINTE POR CIENTO (20%) cuando la solicitud del crédito se realice entre el primer y segundo mes a partir de la fecha de vigencia de la presente."
- [11] "El equivalente al TREINTA POR CIENTO (30%) cuando la solicitud del crédito se realice entre el tercer y cuarto mes"
- [12] "El equivalente al CUARENTA POR CIENTO (40%) cuando la solicitud del crédito se realice a partir del quinto mes"
- [13] "Una vez realizada la solicitud de un determinado crédito, el exportador no podrá volver a efectuar una nueva solicitud por el mismo concepto."
- [14] "Cuando se trate de Beneficios de Exportación en estado “Devolución Generada” pendientes de pago, los exportadores integrantes del Grupo 2 podrán solicitar"
- [15] "Esta resolución general entrará en vigencia el día 11 de enero del año 2027."
- [16] "procurando instaurar herramientas informáticas destinadas a facilitar el cumplimiento de las obligaciones por parte de los usuarios aduaneros"
- [17] "a fin de agilizar la utilización de los importes a favor de los exportadores"

**Qué se corrigió y por qué**

- Una sola oración oficial de 120 palabras se convierte en cuatro viñetas cortas.
- Las cinco resoluciones citadas (3.962, 3.360, 2.000, 5.173, 1.921) no aparecen: al vecino le importa qué hace la herramienta.
- "afectación", "revistan el carácter de", "en demasía" y "percepciones" pasan a palabras comunes.
- "VEINTE POR CIENTO (20%)" pasa a "20 %".
- Lo que el texto no define (el Grupo 2, los porcentajes de las pymes) se dice como ausencia.

### Ejemplo 3. Ley 27.833, reforma de la carta orgánica del Banco Central

Fuente: `datos/items/boletin_oficial/2026-12/boletin_oficial--351465.json`
(Boletín Oficial de la República Argentina, 9 de diciembre de 2026).

**Antes: texto oficial**

```text
Artículo 8°- Sustitúyese el inciso a) del artículo 19 de la Carta Orgánica del Banco Central de la República Argentina, aprobada por el artículo 1° de la ley 24.144 y sus modificaciones, por el siguiente:
a) Conceder préstamos al Gobierno nacional, a las provincias, a la Ciudad Autónoma de Buenos Aires y a las municipalidades.
[…]
Artículo 10.- Incorpórase como inciso i) del artículo 19 de la Carta Orgánica del Banco Central de la República Argentina, aprobada por el artículo 1° de la ley 24.144 y sus modificaciones, el siguiente:
i) Comprar títulos públicos del Estado nacional en el mercado primario.
[…]
La parte del resultado del ejercicio originada como consecuencia de las variaciones del tipo de cambio sobre la valuación en moneda nacional de los activos y pasivos en moneda extranjera así como la originada en variaciones en la valuación del oro se imputará a una cuenta de capital del Banco.
[…]
Artículo 19.- Deróganse el párrafo segundo del artículo 12, los incisos o), q) y w) del artículo 14, el inciso f) del artículo 17 y los artículos 20, 22 y 25 de la Carta Orgánica del Banco Central de la República Argentina, aprobada por el artículo 1° de la ley 24.144 y sus modificaciones.
[…]
Artículo 20.- Hasta la cancelación total de los adelantos transitorios otorgados al Estado nacional y las letras intransferibles, las partes del resultado del ejercicio mencionadas en el segundo y tercer párrafo del artículo 38 de la Carta Orgánica del Banco Central de la República Argentina, aprobada por el artículo 1° de la ley 24.144 y sus modificaciones, se pondrán a disposición del Gobierno nacional exclusivamente para la cancelación de esas obligaciones.
Los plazos de vencimiento de los adelantos transitorios se prorrogan de pleno derecho hasta su cancelación total.
```

**Después: ficha**

<!-- ficha:inicio -->
## Resumen

La Ley 27.833 cambia la carta orgánica del Banco Central (su ley de
funcionamiento) [1]. Fija como misión principal del Banco cuidar el valor de
la moneda [2]. Prohíbe que el Banco preste dinero a la Nación y a las
provincias [7][8]. Tampoco puede prestar a la Ciudad de Buenos Aires ni a los
municipios [8]. También cambia cómo reparte
sus ganancias y cómo se nombra y remueve a sus autoridades [11][20][23].

## Qué cambia

**Misión y funciones**

- La ley fija como misión principal del Banco cuidar el valor de la moneda [2].
- El Banco puede regular las condiciones de los créditos: riesgo, plazos, tasas, comisiones y cargos [3].
- Puede exigir a los bancos que guarden una parte de los depósitos como reserva [4].
- Esa reserva puede formarse en parte con bonos del Estado, a precio de mercado [5].
- Nadie puede embargar las reservas del Banco para cobrar una deuda [6].

**Préstamos al Estado**

- El Banco no puede prestarle a la Nación ni a las provincias [7][8]. Tampoco a la Ciudad de Buenos Aires ni a los municipios [8].
- Tampoco puede comprar bonos del Estado nacional cuando el Estado los vende por primera vez [7][9].
- Los plazos de los adelantos transitorios (préstamos cortos del Banco al Gobierno) se extienden solos [10].
- Esos plazos corren hasta que el Gobierno los pague completos [10].

**Ganancias del Banco**

- El Banco solo reparte ganancias cobradas que no vengan del valor de monedas extranjeras u oro [11].
- Las ganancias por cambios en monedas extranjeras u oro van a una cuenta de capital del Banco [12].
- Las ganancias todavía no cobradas van a una reserva especial [13]. El Banco no puede pasarlas al Gobierno [13].
- Las ganancias repartibles van primero a reservas, hasta llegar al 50 % del capital del Banco [14].
- Lo que sobra puede pasar al Gobierno nacional, solo para pagar deuda pública [15].
- Hay una excepción mientras existan adelantos transitorios y letras intransferibles (bonos que el Banco no puede vender) [16].
- Mientras existan esas deudas, el Banco pone esas dos clases de ganancias a disposición del Gobierno [17].
- El Gobierno solo puede usarlas para cancelar esas deudas con el Banco [17].
- Si el Banco pierde dinero por otras causas, primero usa sus reservas [18]. Si no alcanzan, usa su capital [18].

**Autoridades**

- El Presidente nombra al presidente, al vicepresidente y a los directores del Banco [19].
- Necesita el acuerdo de más de la mitad de todos los senadores [19].
- Duran 6 años en el cargo [20]. El Presidente puede volver a nombrarlos [20].
- Mientras el Senado decide, el Presidente puede nombrarlos de forma provisoria [21].
- El Presidente solo puede removerlos por las causas que fija la ley [22].
- Por ejemplo, violar las prohibiciones del Banco o cometer una falta grave en el cargo [7][23].
- Para removerlos necesita la aprobación previa de más de la mitad de todos los senadores [24].

**Controles**

- Una misma firma auditora puede revisar las cuentas del Banco 4 años seguidos como máximo [25].
- Después tiene que esperar otros 4 años para volver [25].
- El informe de los auditores va al Presidente y al Congreso [26].
- Las ganancias del Banco no pagan impuesto a las ganancias [27].

**Normas que elimina**

- Elimina los artículos 20, 22 y 25 de la carta orgánica y otros puntos [28].
- También elimina artículos de las leyes 23.928, 11.672 y 24.156 [29][30].
- El documento no transcribe qué decían esos artículos.

**Empresas del Estado**

- Las empresas del Estado pueden endeudarse dentro de los límites de su patrimonio [31].
- Si necesitan una garantía del Gobierno, la tiene que autorizar el presupuesto o una ley específica [32].

## A quién afecta

- La Nación, las provincias, la Ciudad de Buenos Aires y los municipios: el Banco no les presta [7][8].
- Los bancos, por las reglas sobre reservas de depósitos y sobre condiciones del crédito [3][4].
- Quienes piden créditos, porque el Banco puede regular tasas, comisiones y cargos [3].
- Las empresas del Estado que quieran endeudarse [31].
- Las autoridades del Banco y el Senado, por las reglas para nombrar y remover [19][24].
- Desde cuándo: la ley no fija una fecha propia de inicio.

## Un ejemplo concreto

*Caso hipotético, armado solo con las reglas de la ley.*

El Gobierno nacional necesita dinero para pagar gastos. Con esta ley, no
puede pedirle un préstamo al Banco Central. Tampoco puede venderle bonos
nuevos de forma directa. La ley no dice de dónde tiene que sacar ese dinero.

Otro caso: sube el dólar y las reservas en dólares del Banco valen más pesos.
Esa diferencia no es una ganancia para repartir. Va a una cuenta de capital
del Banco. Pero mientras queden adelantos transitorios o letras intransferibles, va al
Gobierno. El Gobierno solo puede usarla para cancelar esas deudas con el Banco.

## Costo fiscal

El documento no informa costo fiscal.

## Fundamentos que da el propio documento

El texto publicado en el Boletín Oficial no trae fundamentos.

## Puntos para la revisión experta

- ¿Qué efectos tiene prohibir préstamos y compras directas de bonos al Gobierno?
- ¿Qué cambia en la práctica con las nuevas reglas para repartir las ganancias del Banco?
- ¿Qué decían los artículos eliminados y qué efecto tiene sacarlos?
- ¿Cómo cambia la relación entre el Banco, el Presidente y el Senado?
- ¿Qué efecto puede tener usar bonos del Estado como parte de las reservas de los bancos?
<!-- ficha:fin -->

**Respaldo de las citas**

- [1] "Sustitúyese el artículo 3° de la Carta Orgánica del Banco Central de la República Argentina, aprobada por el artículo 1° de la ley 24.144"
- [2] "Es misión primaria y fundamental del Banco Central de la República Argentina preservar el valor de la moneda."
- [3] "Regular las condiciones del crédito en términos de riesgo, plazos, tasas de interés, comisiones y cargos de cualquier naturaleza."
- [4] "puede exigir que las entidades financieras mantengan disponibles determinadas proporciones de los diferentes depósitos y otros pasivos"
- [5] "podrá disponer que la integración de los requisitos de reserva se realice parcialmente con títulos públicos valuados a precios de mercado"
- [6] "Los bienes que integran las reservas son inembargables."
- [7] "Violación de alguna de las prohibiciones establecidas en el artículo 19 de esta Carta Orgánica"
- [8] "Conceder préstamos al Gobierno nacional, a las provincias, a la Ciudad Autónoma de Buenos Aires y a las municipalidades."
- [9] "Comprar títulos públicos del Estado nacional en el mercado primario."
- [10] "Los plazos de vencimiento de los adelantos transitorios se prorrogan de pleno derecho hasta su cancelación total."
- [11] "Solo se considerarán distribuibles las utilidades realizadas y líquidas, no originadas por variaciones en el tipo de cambio o en el valor del oro"
- [12] "se imputará a una cuenta de capital del Banco"
- [13] "se destinará a una reserva especial de resultados no realizados. Esta reserva no podrá ser distribuida ni transferida al Gobierno nacional"
- [14] "Las utilidades distribuibles se destinarán a la reserva general y otras reservas de resultados hasta que alcancen al menos el cincuenta por ciento (50%) del capital del Banco."
- [15] "podrán ser transferidas al Gobierno nacional, previa manifestación en cuanto a que se destinarán exclusivamente a la cancelación de deuda pública"
- [16] "Hasta la cancelación total de los adelantos transitorios otorgados al Estado nacional y las letras intransferibles"
- [17] "se pondrán a disposición del Gobierno nacional exclusivamente para la cancelación de esas obligaciones"
- [18] "se imputarán a las reservas de resultados constituidas en ejercicios anteriores y, si ello no fuera suficiente, afectarán al capital de la institución"
- [19] "serán designados por el Poder Ejecutivo nacional con acuerdo del Honorable Senado de la Nación, otorgado por el voto de la mayoría absoluta de sus miembros"
- [20] "Durarán seis (6) años en sus funciones y podrán ser designados nuevamente."
- [21] "El Poder Ejecutivo nacional podrá realizar nombramientos en comisión durante el tiempo que insuma el otorgamiento del acuerdo del Honorable Senado de la Nación."
- [22] "Los integrantes del Directorio podrán ser removidos de sus cargos por las siguientes causales"
- [23] "Falta grave y manifiesta en el ejercicio de sus funciones"
- [24] "la remoción de los miembros del Directorio será decretada por el Poder Ejecutivo nacional, debiéndose contar para ello con la previa aprobación del Honorable Senado de la Nación, otorgada por el voto de la mayoría absoluta de sus miembros"
- [25] "no podrán prestar el servicio por más de cuatro (4) ejercicios contables consecutivos, no pudiendo reanudar su prestación hasta que hayan transcurrido por lo menos otros cuatro (4) ejercicios"
- [26] "El informe de los auditores externos será enviado al Poder Ejecutivo nacional y al Honorable Congreso de la Nación"
- [27] "Las utilidades del Banco Central de la República Argentina no están sujetas al impuesto a las ganancias."
- [28] "Deróganse el párrafo segundo del artículo 12, los incisos o), q) y w) del artículo 14, el inciso f) del artículo 17 y los artículos 20, 22 y 25"
- [29] "Deróganse los artículos 3° y 6° de la ley 23.928 y sus modificaciones, y el artículo 51 de la ley 11.672"
- [30] "Derógase el artículo 61 de la ley 24.156"
- [31] "las empresas y sociedades del Estado podrán realizar operaciones de crédito público dentro de los límites que fije su responsabilidad patrimonial"
- [32] "Cuando estas operaciones requieran de avales, fianzas o garantías de cualquier naturaleza de la administración central, la autorización para su otorgamiento debe estar prevista en la ley de presupuesto general o en una ley específica."

**Qué se corrigió y por qué**

- La ley repite 18 veces "Sustitúyese el artículo X de la Carta Orgánica ... aprobada por el artículo 1° de la ley 24.144 y sus modificaciones". La ficha lo dice una sola vez y agrupa los cambios por tema.
- La ficha no dice cómo eran los artículos viejos, porque la ley no los transcribe. Lo deja escrito como ausencia.
- "Prohibiciones del artículo 19" se reconstruye con dos citas: la lista del artículo 19 y la causal de remoción que la llama "prohibiciones".
- "Poder Ejecutivo nacional" pasa a "el Presidente"; "mayoría absoluta de sus miembros" pasa a "más de la mitad de todos los senadores".
- "adelantos transitorios" y "letras intransferibles" se mantienen porque son el tema, con su explicación entre paréntesis en la misma oración.
