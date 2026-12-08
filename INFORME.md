# INFORME — Correcciones al agente de ventas DämYa (fix/agente-v1)

Fecha: 2026-12-08. Autora: Sofía (Kimi Code). Encargo: `BRIEF-CORRECCIONES-AGENTE.md`
(4 correcciones sobre el agente en producción). Rama: `fix/agente-v1`.
**Sin desplegar**: el deploy lo hace Zeus.

## Base de trabajo y advertencia de sincronización

Trabajé sobre el repo `github.com/PandaPli/damya-agente-ventas` (commit
`92b4e17`, versión del 7-dic). **No tengo acceso al VPS** (sin clave ni
config SSH en este PC), así que no pude sincronizar el repo con lo que hay
en el servidor. Diferencias conocidas entre el repo y producción, según el
propio brief:

- Producción tiene **83 pruebas**; el repo tiene **79**. Las 4 extra existen
  solo en el servidor: no las pude ver ni correr. Zeus debe confirmar que
  siguen pasando tras el merge.
- El `GUION.md` de producción fue editado a mano (de ahí salieron la frase
  «¿Qué le gustaría ordenar hoy en su local?» y el saludo «soy el agente de
  DämYa»). Esas frases **no existen en el repo**; la corrección 2 deja
  tests que bloquean su reaparición, pero **Zeus debe reemplazar también el
  `GUION.md` del servidor** con el de esta rama (o borrar esas dos frases a
  mano), porque el guion del servidor pisa los defaults del código.
- La escalada a Telegram «funciona» en producción, pero en el repo el módulo
  `telegram.py` existía **sin cablear** (faltaban campos de config, la
  llamada en `servicio.py` y la construcción en `main.py`). Lo cableé para
  poder implementar las correcciones 1 y 4. Si el servidor tiene su propio
  cableado, Zeus debe quedarse con uno solo (el de esta rama es el que
  cubren los tests).

## Causa raíz de cada problema

### 1. Le vende a su propio dueño

**Causa:** no existía la noción de «números del equipo». Todo remitente
entraba al flujo comercial: `servicio.procesar_entrante` pasaba directo de
la normalización del número al cerebro de ventas, y una escalada de un
número interno gatillaba la alerta a Telegram como si fuera un prospecto.

**Corrección:** `agente/equipo.py` nuevo con la lista base
(56966807356 = el agente, 56999011141 = Don Ro, 56944277770 = NETAA) y
comparación por clave de 9 dígitos (sirve con o sin +56). En
`servicio.procesar_entrante`, antes de cualquier lógica comercial: si el
remitente es del equipo, se registra un evento `mensaje_equipo`, **no** se
crea conversación comercial, **no** se escala y **no** se avisa a Telegram;
solo si el mensaje empieza con `#` se responde una línea corta de modo
equipo. Se amplía con `NUMEROS_EQUIPO` (coma-separados) sin tocar código.

### 2. La pregunta de contexto está mal

**Causa:** el `GUION.md` editado en el servidor introdujo la variante
«¿Qué le gustaría ordenar hoy en su local?» (lenguaje para cliente del
restaurante, no para el dueño) y el saludo «soy el agente de DämYa». En el
repo esas frases no estaban, pero las preguntas de calificación tampoco
eran de vendedor.

**Corrección:** `pregunta_sistema` queda «¿Cómo llevan hoy las comandas,
en papel o con algo digital?» / «¿Qué usan hoy para la caja?»;
`pregunta_locales` queda «¿Cuántos locales son?» / «Otra cosa: ¿es un solo
local o tienen varios?» (en `guion.py` DEFAULTS y en `GUION.md`, cambios
marcados para Don Ro en la sección de notas). Tests nuevos que escanean
todo el código y `GUION.md` y fallan si reaparece «qué le gustaría ordenar»
o «soy el agente». Además sincronicé los DEFAULTS con dos ediciones que el
GUION.md ya traía del 6-dic (`respuesta_origen` con el origen confirmado
por Don Ro — búsqueda en internet de contactos públicos, vía Scrapling).

### 3. Marca escaladas que no existen

**Causa (verificada en el código):** la intención `afirmacion` calzaba con
cualquier mensaje que **partiera** con «Sí» (`^(si|dale|ya|...)\b`). «Si uso
fudo» → `afirmacion`; y en la fase `propuesta` cualquier `afirmacion`
escalaba con el motivo «aceptó reunión/llamada con Don Ro». El prospecto
estaba diciendo qué sistema usa, no aceptando nada.

**Corrección (dos piezas):**
- `afirmacion` ahora es **afirmación pura**: se evalúa por tokens y exige
  que TODO el mensaje sea de acuerdo («sí», «dale», «sí, dale», «me
  interesa»). «Si uso fudo» ya no calza: cae en `contenido` y de paso
  captura `fudo` como sistema actual.
- Intención nueva `acepto` para aceptación **explícita** («agendemos»,
  «mándame la hora», «confirmo», «llámame el lunes», «nos vemos»): solo esa
  escala como «aceptó reunión/llamada con Don Ro». La mera mención de
  reunión (`reunion`) sigue escalando pero con motivo honesto: «pidió
  información de reunión».

### 4. No avisa cuando se queda sordo

**Causa:** no existía ningún chequeo de actividad: si el webhook se cae, el
agente no recibe nada y nadie se entera (pasó: último entrante 7-dic 12:13,
+25 h de silencio).

**Corrección:** `agente/vigia_silencio.py` nuevo. Un hilo revisa cada
`VIGIA_INTERVALO_MIN` (15 min por defecto) el último mensaje entrante en la
base; si pasan `VIGIA_SILENCIO_HORAS` (12 por defecto) sin entrantes —o
nunca ha llegado ninguno— envía por Telegram «Sin mensajes entrantes desde
hace 12 h — revisar webhook». Máximo un aviso por período (la marca queda
en la tabla `eventos`, así un reinicio no reenvía). Solo se arma con
`MODO_ENVIO=real` + Telegram configurado + `VIGIA_SILENCIO` activo
(`VIGIA_SILENCIO=false` lo apaga). Si Telegram falla, no marca el período y
reintenta en la siguiente pasada.

## Archivos tocados

- **Nuevos:** `agente/equipo.py`, `agente/vigia_silencio.py`,
  `tests/test_equipo.py`, `tests/test_correcciones.py`, `tests/test_vigia.py`.
- **Modificados:** `agente/config.py` (campos y env de equipo, Telegram y
  vigía), `agente/servicio.py` (gate de equipo + envío Telegram en
  escaladas), `agente/intenciones.py` (afirmación pura por tokens, intención
  `acepto`), `agente/cerebro.py` (rama `acepto`, motivo «pidió información
  de reunión»), `agente/guion.py` (preguntas de vendedor, `respuesta_origen`
  sincronizado), `agente/db.py` (`ultimo_entrante`, `ultimo_evento`),
  `agente/main.py` (cableado Telegram + arranque de la vigía), `GUION.md`
  (dos secciones corregidas, cambios marcados para Don Ro), `README.md`
  (variables nuevas), `tests/test_cerebro.py`, `tests/test_intenciones.py`,
  `tests/test_webhook.py`, `scripts/simular_conversacion.py` (la demo ahora
  usa La Picá, porque NETAA es número de equipo).
- **No tocados** (según lo prohibido): `evolution.py`, `receptor_webhook.py`,
  `despachador.py`, el opt-out (`no_contactar`), el registro en la base, y
  el guion salvo las frases señaladas.

## Pruebas ejecutadas (comando y salida real)

**1. Suite completa — 105 tests OK** (79 del repo + 26 nuevos; las 4 de
producción que faltan en el repo no las pude correr, ver arriba):

```
$ python -m unittest discover -s tests -t .
Ran 105 tests in 8.117s
OK
```

Los 26 nuevos cubren: lista de equipo y su ampliación por entorno; gate de
equipo (sin flujo, sin escalada, sin Telegram, línea `#`, dedupe); frase
prohibida ausente en código y GUION; saludo «agente de ventas»; preguntas
de vendedor; «Si uso fudo» en las tres fases; aceptación explícita vs
mención; vigía (dispara con base vacía, no con recientes, sí con 13 h, no
repite, reintenta si Telegram falla, cableado por modo/config).

**2. Número interno 999011141** (script directo sobre el agente armado):

```
respuestas del flujo comercial: []
conversación comercial creada: False
alertas Telegram enviadas: []
con '#': ['Recibido. Este número es del equipo: no aplico el flujo comercial.']
```

**3. Frase prohibida:**

```
$ grep -rni "gustaría ordenar\|gustaria ordenar" agente/ scripts/ GUION.md
(sin coincidencias)
```

**4. «Si uso fudo»:**

```
fase=presentado: escalada=False motivo=None sistema=Si uso fudo
fase=analisis:   escalada=False motivo=None sistema=Si uso fudo
fase=propuesta:  escalada=False motivo=None sistema=Si uso fudo
```

**5. Vigía de silencio:**

```
base vacía: alerta=True mensaje=['Sin mensajes entrantes desde hace 12 h — revisar webhook']
entrante hace 0 h: alerta=False mensajes=[]
entrante hace 13 h: alerta=True
segunda pasada (no repite): alerta=False total_mensajes=1
```

**Extra — sintaxis compatible con Python 3.10** (producción corre 3.10.12;
este PC tiene 3.13, así que se validó parseando con gramática 3.10):

```
archivos revisados: 31; incompatibles con 3.10: 0
```

## Lo que NO se pudo verificar

1. **Nada se verificó contra el servidor ni la instancia real**: sin acceso
   SSH al VPS. Las 4 correcciones se probaron en local contra el código del
   repo. Zeus debe revisar el diff de `fix/agente-v1` contra los archivos
   del servidor antes de desplegar, en particular `GUION.md` (el del
   servidor tiene las frases malas que aquí no existen) y el cableado de
   Telegram si difiere.
2. **Las 83 pruebas del brief**: el repo tiene 79; las 4 restantes viven
   solo en el servidor. Todas las del repo (79) + 26 nuevas pasan.
3. **El envío real a Telegram** (api.telegram.org) no se ejercitó: no hay
   token en este PC y no correspondía mandar mensajes reales. El cliente
   está probado con transporte falso (payload, chat_id, manejo de fallo).
4. **La vigía en un servicio real corriendo 12+ horas**: se probó con
   fechas simuladas (`revisar_ahora` con reloj inyectado), no con espera
   real.
5. **Python 3.10 real**: la sintaxis se validó con gramática 3.10
   (`ast.parse(feature_version=(3,10))`) y no se usan APIs de 3.11+, pero
   no se ejecutó la suite en un intérprete 3.10 (no hay en este PC). Zeus
   puede correr `python3 -m unittest discover -s tests -t .` en el VPS
   antes de reiniciar el servicio.
6. **El motivo «pidió información de reunión»** es texto nuevo visible en
   alertas y base: si Don Ro prefiere otra redacción, es una línea en
   `cerebro.py`.
