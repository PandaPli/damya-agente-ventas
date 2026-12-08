# AGENTE DE VENTAS DÄMYA — Fase 1

Servicio en Python que **contesta** los WhatsApp que llegan a la instancia
`damya-ventas` de Evolution API: habla como persona (prohibido el menú
numerado), pide al encargado, se presenta con un análisis del negocio,
califica sin interrogar y deriva a Don Ro cuando corresponde.

Sin dependencias externas: solo stdlib de Python 3.8+ (en el VPS no hay que
instalar nada).

## Cómo se levanta

```bash
cd "DAMYA VENTAS"

# 1. Base de prospectos de prueba (falsa, solo desarrollo local)
python scripts/crear_prospectos_prueba.py

# 2. Levantar el servicio (modo prueba por defecto)
set PROSPECTOS_DB=data/prospectos_prueba.db        # Windows cmd
set CONVERSACIONES_DB=data/conversaciones.db
python -m agente.main
```

En Git Bash / Linux: `PROSPECTOS_DB=data/prospectos_prueba.db python -m agente.main`.

Al arrancar imprime un banner con el modo de envío, el modo de recepción y
las rutas de las bases. Si `prospectos.db` no existe o no tiene columna de
teléfono, falla con un mensaje claro (no inventa el esquema).

## Variables de entorno

| Variable | Default | Qué hace |
|---|---|---|
| `MODO_ENVIO` | `prueba` | `apagado` (nada sale), `prueba` (solo a `NUMERO_PRUEBA`), `real` |
| `NUMERO_PRUEBA` | `56944277770` | NETAA, el número de prueba del brief |
| `EVOLUTION_API_URL` | — | URL de Evolution API (ej. `http://localhost:8080`) |
| `EVOLUTION_API_KEY` | — | apikey global o de la instancia |
| `EVOLUTION_INSTANCE` | `damya-ventas` | Nombre de la instancia |
| `MODO_RECEPCION` | `auto` | `webhook`, `polling` o `auto` (webhook si hay URL pública; si no, polling si hay API configurada) |
| `PUERTO_WEBHOOK` | `8000` | Puerto local del receptor webhook |
| `RUTA_WEBHOOK` | `/webhook` | Ruta que recibe los eventos POST |
| `WEBHOOK_PUBLIC_URL` | — | URL pública que Evolution alcanza (activa modo webhook en `auto`) |
| `AUTO_CONFIGURAR_WEBHOOK` | `false` | Si es `true`, al arrancar hace `POST /webhook/set` en la instancia (opt-in explícito) |
| `POLLING_INTERVALO_SEG` | `30` | Intervalo del polling |
| `PROSPECTOS_DB` | `data/prospectos.db` | Base de prospectos (**solo lectura**) |
| `CONVERSACIONES_DB` | `data/conversaciones.db` | Base propia del agente (todas las escrituras) |
| `PROSPECTOS_COLUMNA_TELEFONO` (y `_ID`, `_NOMBRE`, `_COMUNA`, `_TIPO`, `_SISTEMA`) | — | Fuerzan el nombre de columna si la introspección no lo encuentra |
| `GUION_PATH` | `GUION.md` | Guion editable por Don Ro |
| `MUESTRA_CARTA_URL` | — | URL de carta pública de muestra (si está, aparece en el puente) |
| `ALERTAS_PATH` | `data/alertas.log` | Archivo donde cae cada escalada a Don Ro (resumen + número) |
| `NUMEROS_EQUIPO` | — | Números internos extra (separados por coma); se suman a la base: 56966807356, 56999011141, 56944277770. Un número del equipo no recibe flujo comercial ni escala |
| `TELEGRAM_BOT_TOKEN` | — | Token del bot (@sstteban_bot) para alertas; en producción está en `/opt/hermes/home/.env` |
| `TELEGRAM_OWNER_ID` | `6793340479` | Chat destino de las alertas |
| `TELEGRAM_ALERTAS` | `true` | `false` apaga los avisos de escalada por Telegram |
| `VIGIA_SILENCIO` | `true` | `false` apaga la vigía de silencio |
| `VIGIA_SILENCIO_HORAS` | `12` | Horas sin entrantes antes de avisar «Sin mensajes entrantes desde hace 12 h — revisar webhook» (máx. 1 aviso por período; solo con `MODO_ENVIO=real`) |
| `VIGIA_INTERVALO_MIN` | `15` | Cada cuántos minutos revisa la vigía |
| `TIMEOUT_HTTP_SEG` | `15` | Timeout de llamadas a Evolution |
| `LOG_NIVEL` | `INFO` | Nivel de log |

**Pasaje a modo real (bandera explícita):** `MODO_ENVIO=real` + credenciales.
Sin credenciales, incluso el modo `prueba` degrada a simulado (queda en el
log y en la base como `simulado`, nada sale por WhatsApp).

## Cómo se prueba SIN mandar mensajes reales

1. **Tests unitarios** (79, todos en modo apagado, Evolution falso):

   ```bash
   python -m unittest discover -s tests -t .
   ```

2. **Simulador de conversación** (conversa por terminal como si fueras el
   prospecto; nada sale por WhatsApp):

   ```bash
   python scripts/simular_conversacion.py          # interactivo
   python scripts/simular_conversacion.py --demo   # conversación guionizada contra NETAA
   ```

3. **Webhook local con curl** (modo apagado):

   ```bash
   PROSPECTOS_DB=data/prospectos_prueba.db MODO_ENVIO=apagado python -m agente.main
   curl -X POST http://127.0.0.1:8000/webhook \
     -H "Content-Type: application/json" \
     -d '{"event":"messages.upsert","instance":"damya-ventas","data":{"key":{"remoteJid":"56944277770@s.whatsapp.net","fromMe":false,"id":"T-1"},"message":{"conversation":"Hola"}}}'
   ```

   La respuesta del agente queda en el log (`[SIMULADO -> ...]`) y en
   `data/conversaciones.db`.

4. **Sonda contra la instancia real** (la corre Zeus en el VPS; solo lee):

   ```bash
   EVOLUTION_API_URL=... EVOLUTION_API_KEY=... python -m agente.main --sonda
   ```

   Informa `connectionState` y el webhook configurado, para decidir entre
   webhook y polling con datos reales.

## Cómo conversa

- **Apertura fija:** saluda y pide al encargado o administrador **nombrando
  el local** (`¿Podría comunicarme con el encargado o administrador de
  NETAA?`). Si no lo pasan, pide el contacto directo; la conversación sigue
  en el mismo WhatsApp con quien responda.
- **Presentación:** agente de ventas de DämYa que **viene con un análisis
  hecho** del negocio (usa la ficha: local, comuna, tipo, sistema actual).
- **Conversación libre:** sin menús numerados; variantes de frases que no se
  repiten dentro de la conversación y cambian entre conversaciones; tuteo o
  usted según le hablen; una sola pregunta de calificación por mensaje y
  nunca dos veces la misma.
- **Audacia comercial:** ante la duda insiste una vez con argumento
  concreto; si no hay tiempo ofrece 15 minutos o dejar el dato; si preguntan
  precio no esquiva: "depende del local" + 15 minutos + deriva a Don Ro.
- **Escala a humano** (y avisa en `data/alertas.log` con resumen y número)
  cuando: piden precio exacto, piden reunión, se enojan, o 3 intercambios
  sin avanzar. Tras escalar, el agente guarda silencio en esa conversación.
- **Nunca** da precios, plazos ni condiciones. **Nunca** inicia
  conversaciones: solo contesta. Quien pide no ser contactado queda
  bloqueado (`no_contactar`).
- **Números del equipo** (el del agente, Don Ro, NETAA y los que agregue
  `NUMEROS_EQUIPO`): no reciben flujo comercial ni generan escaladas; si el
  mensaje empieza con `#` reciben una línea corta de modo equipo.
- **Vigía de silencio** (solo `MODO_ENVIO=real`): si pasan 12 h sin
  mensajes entrantes avisa una vez por Telegram («revisar webhook»).

## Datos

- `prospectos.db` se abre **solo lectura** (`mode=ro`); el esquema no se
  asume: se introspecciona al arrancar y se puede forzar por variables de
  entorno.
- Las escrituras van a `conversaciones.db` (base **nueva** del agente):
  tablas `conversaciones`, `mensajes`, `eventos`, `mensajes_vistos`.
- Polling: la primera lectura de cada chat marca los mensajes históricos
  como vistos **sin responderlos** (línea base). Solo contesta lo que llega
  después del arranque.

## Estructura

```
agente/            # el servicio (stdlib pura)
  config.py        # variables de entorno y validación
  telefonos.py     # normalización de números chilenos y JIDs
  db.py            # prospectos read-only + conversaciones (escrituras)
  guion.py         # carga GUION.md (secciones, variantes, placeholders)
  intenciones.py   # detector de intenciones por reglas (español de Chile)
  cerebro.py       # apertura fija + conversación libre + escalaciones
  evolution.py     # cliente Evolution API v2 (tolerante, sin excepciones)
  despachador.py   # seguro de envío: apagado | prueba | real
  servicio.py      # orquestador (dedupe, ficha, alertas a Don Ro)
  receptor_webhook.py  # POST /webhook (payloads MESSAGES_UPSERT)
  receptor_polling.py  # polling con línea base anti-históricos
  main.py          # entrada: servicio o --sonda
scripts/
  crear_prospectos_prueba.py   # base falsa local (incluye NETAA)
  simular_conversacion.py      # conversación de prueba por terminal
tests/               # 79 tests, todos sin envíos reales
GUION.md             # guion editable por Don Ro (variantes con ---)
INFORME.md           # causa raíz, pruebas y lo NO verificado
```
