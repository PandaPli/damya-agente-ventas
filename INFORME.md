# INFORME — Agente de ventas DämYa, Fase 1

Fecha: 2026-12-06. Autora: Sofía (Kimi Code). Alcance: `BRIEF-AGENTE-VENTAS.md`
(versión con «LA REGLA MÁS IMPORTANTE: tiene que parecer humano» y «El guion
de apertura», que mandan sobre lo anterior).

## Causa raíz

Hoy los scripts del VPS (`contactar.py`, `contactar_lote.py`,
`monitorear_respuestas.py`) **envían** primeros mensajes y sondean, pero
**nadie contesta** cuando el prospecto responde. Ese silencio mata la venta:
el interesado escribe y no pasa nada. La fase 1 cierra ese hueco con un
servicio que contesta en segundos, habla como persona, llega al encargado y
deja al prospecto agendado o con el dato listo para que Don Ro lo llame.

## Decisiones de diseño (y por qué)

- **Solo stdlib (Python 3.8+)**: en el VPS no hay que instalar nada; menos
  piezas móviles para el despliegue que hará Zeus.
- **Conversación libre con motor de reglas, no con LLM**: no hay credenciales
  de IA en el entorno y las reglas duras piden determinismo («no inventar»).
  Se implementa con: intenciones por regex en español de Chile, **variantes
  de frase** por mensaje (no se repiten dentro de la conversación y la semilla
  es el teléfono, así dos conversaciones no reciben el mismo texto),
  **tuteo/usted** según cómo le hablen, y **calificación sin interrogar**
  (los datos sistema/locales/boleta se capturan del texto y nunca se
  repregunta lo que la ficha ya sabe). Limitación: no entiende lenguaje
  arbitrario como un LLM; lo que no calza en una regla sigue el camino
  conservador (avanzar el embudo o escalar a humano a los 3 sin-avance).
- **`prospectos.db` solo lectura real**: se abre con `mode=ro`; cualquier
  escritura falla a nivel SQLite. Las escrituras van a `conversaciones.db`,
  base **nueva** y separada (tablas `conversaciones`, `mensajes`, `eventos`,
  `mensajes_vistos`). No se tocan las tablas existentes.
- **Esquema de prospectos no asumido**: se introspecciona al arrancar
  (`PRAGMA table_info`) con listas de candidatas para teléfono, nombre,
  comuna, tipo y sistema; si no encuentra la de teléfono, falla con un
  mensaje que lista las columnas reales, y se puede forzar con
  `PROSPECTOS_COLUMNA_*`.
- **Modo prueba por defecto** (`MODO_ENVIO=prueba`, número NETAA
  +56 9 4427 7770): solo ese número recibiría mensajes, y solo si hay
  credenciales. Sin credenciales todo se simula. Modo real requiere bandera
  explícita `MODO_ENVIO=real`.
- **Anti-spam estructural**: el agente nunca inicia conversaciones; en
  polling, la primera lectura de cada chat marca el historial como visto sin
  responder (línea base); los duplicados de Evolution se descartan por
  `evolution_id`; tras escalar o descartar hay silencio total; quien pide no
  ser contactado queda en `no_contactar` para siempre.
- **Apertura fija del brief**: pedir al encargado/administrador nombrando el
  local; si no lo pasan, pedir el contacto y **seguir en el mismo WhatsApp**;
  presentación como agente de ventas que «viene con un análisis hecho».
  Precio: no se esquiva («depende del local» + 15 minutos) y se escala.

## Archivos creados

- `agente/`: `config.py`, `telefonos.py`, `db.py`, `guion.py`,
  `intenciones.py`, `cerebro.py`, `evolution.py`, `despachador.py`,
  `servicio.py`, `receptor_webhook.py`, `receptor_polling.py`, `main.py`
- `scripts/crear_prospectos_prueba.py` (incluye NETAA con comuna/rubro en
  NULL: no constan y no se inventan), `scripts/simular_conversacion.py`
- `tests/`: 79 tests (`test_telefonos`, `test_db`, `test_guion`,
  `test_intenciones`, `test_cerebro`, `test_despachador`, `test_webhook`,
  `test_polling`, `util`)
- `GUION.md` (editable por Don Ro: secciones `## clave`, variantes con `---`,
  versiones `_tu` para tuteo), `README.md`, `INFORME.md`
- `data/` en runtime: `prospectos_prueba.db`, `conversaciones.db`,
  `alertas.log` (cada escalada a Don Ro con resumen y número)

## Pruebas ejecutadas

1. **Suite completa: 79 tests, todos OK** (`python -m unittest discover -s
   tests -t .`). Cubre: normalización de números; read-only efectivo de
   `prospectos.db` (INSERT/DROP lanzan error); introspección de columnas
   raras; dedupe por `evolution_id`; parser de GUION.md (secciones,
   variantes, faltantes, desconocidas); las 14 intenciones; flujo completo
   apertura → presentación → análisis → propuesta → escalada; escalaciones
   por precio/plazos/reunión/enojo/3-sin-avance; opt-out y silencio
   posterior; no-repetición de variantes; tuteo; «no preguntar dos veces»;
   despachador (apagado jamás llama a Evolution; prueba solo al número
   NETAA; payload documentado de `sendText`); webhook HTTP real (200,
   duplicados, fromMe, grupos, audio, ruta 404, JSON malo 400); polling
   (línea base sin respuestas, solo mensajes nuevos, ignora fromMe).
2. **Simulación guionizada contra NETAA** (`simular_conversacion.py
   --demo`): saluda nombrando NETAA → «Sí, soy el encargado» → presentación
   con análisis → «Cuéntame» → análisis en tuteo con una sola pregunta de
   calificación → captura sistema y locales sin repreguntar → «Ya,
   agendemos» → escalada con alerta a Don Ro.
3. **Servicio real levantado en local** (`python -m agente.main`,
   `MODO_ENVIO=apagado`): `GET /salud` OK; POST webhook con payload
   `messages.upsert` → respuesta registrada como `simulada`; mensaje
   «No está, pero soy el socio. ¿Cuánto cuesta?» → escalada por precio con
   alerta en `data/alertas.log`; mensaje posterior en estado
   `derivado_humano` → silencio.

## Lo que NO se pudo verificar

1. **Nada se verificó contra la instancia real `damya-ventas`.** Desde esta
   máquina no hay URL ni apikey de Evolution API (el despliegue es de Zeus).
   Por eso:
   - Los payloads de `sendText`, `findChats`, `findMessages` y el evento
     `messages.upsert` siguen la **documentación pública de Evolution API
     v2** (el enum de eventos y `/webhook/set/{instance}` sí se confirmaron
     en doc.evolution-api.com), pero el parser es tolerante a variantes
     (mayúsculas, `data` lista o dict, mensajes anidados
     ephemeral/viewOnce, `records` vs lista) y **hay que correr
     `python -m agente.main --sonda` en el VPS** antes de activar nada.
   - No se sabe si la instancia permite **webhook** (hace falta URL pública)
     o hay que usar **polling**: el modo `auto` lo resuelve en arranque
     (webhook si hay `WEBHOOK_PUBLIC_URL`; si no, polling con credenciales).
   - La **versión exacta** de Evolution API en el VPS se desconoce.
2. **El esquema real de `prospectos.db`** (columnas de teléfono, nombre,
   comuna, tipo, sistema) — la introspección lo resuelve en arranque, pero
   hasta correrlo contra la base real no se confirma; si falta la columna de
   teléfono el servicio se niega a partir y dice por qué.
3. **No se envió ningún WhatsApp real** (ni al número de prueba NETAA): sin
   credenciales no se pudo probar el envío `prueba` end-to-end. El camino de
   envío está probado con transporte falso (payload y manejo de errores).
4. **El «análisis hecho del negocio»** se construye solo con los campos de
   la ficha (local, comuna, tipo, sistema). La cartera con señal
   (`cartera_actual.json`) no estaba disponible localmente; si se quiere un
   análisis más rico, hay que cargarla como fuente adicional (fase 2).
5. **El texto de `respuesta_origen`** («de dónde sacaste mi número») afirma
   que el contacto vino de «una búsqueda de restaurantes de la zona»:
   **pendiente de validar con Don Ro** el origen real de los datos.
6. **Rendimiento bajo carga real** no medido (volumen esperado bajo: 33
   prospectos con señal; `ThreadingHTTPServer` y SQLite WAL sobran para eso).

## Fuera de alcance respetado

No se tocó pagos, payouts ni liquidaciones; no se escribió en las tablas
existentes; no se modificaron los scripts de envío; no se desplegó al VPS;
no se tocó kiosko, carta, POS ni Instagram; no se enviaron mensajes masivos
(el agente solo contesta).
