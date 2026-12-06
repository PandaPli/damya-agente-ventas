# AGENTE DE VENTAS DÄMYA — brief para Sofía (Kimi Code)

> Tarea: construir el agente que atiende WhatsApp y vende DämYa.
> Este archivo es el contrato. Lo que no esté acá, no se hace sin preguntar.

---

## El objetivo en una frase

Que cuando un prospecto responda el WhatsApp de DämYa, **alguien conteste en segundos**, hable
como una persona, llegue al encargado y lo deje agendado.

Hoy hay quien **envía** los primeros mensajes, pero **nadie contesta** cuando el prospecto
responde. Ese es el hueco que hay que cerrar.

## Dónde va a vivir en producción — terreno verificado por Esteban (06-dic-2026)

El agente de ventas será **un servicio systemd más**, hermano de los que ya corren en el VPS.

| Qué | Dónde |
|---|---|
| **Código** | `/opt/hermes/home/scripts/` |
| **Datos y bases** | `/opt/hermes/home/data/` — ahí vive `prospectos.db` |
| **Unidades systemd** | `/etc/systemd/system/` — ya existen `hermes-gateway`, `hermes-cocina`, `hermes-manejo`, `hermes-metalink` |
| **Python** | **`/usr/bin/python3` → 3.10.12** (el del sistema). El venv 3.14 es del gateway: **no usarlo** |
| **SQLite** | CLI `/usr/bin/sqlite3` 3.37.2 · módulo Python probado y OK en ambos runtimes |
| **Evolution API** | `127.0.0.1:8080` · clave en `AUTHENTICATION_API_KEY` dentro de `/opt/evolution/.env` |
| **Instancia** | `damya-ventas` **open**, número +56 9 6680 7356 |

⚠️ **El código debe correr en Python 3.10.** Nada de sintaxis de 3.11+ (sin `except*`, sin `tomllib`,
sin `Self`). Verificar con `/usr/bin/python3` antes de dar por bueno.

**Supervisión por Esteban:** al ser systemd, Esteban lo controla con `systemctl start/stop/status`,
`journalctl` para los logs. No hace falta darle permisos sobre la base ni sobre el código.

**Escaladas a Telegram — hay que construirlas, hoy no existen.**
El servicio llama directamente a `api.telegram.org` usando:
- `TELEGRAM_BOT_TOKEN` y `TELEGRAM_OWNER_ID` desde **`/opt/hermes/home/.env`**
- Bot **@sstteban_bot** · chat destino **6793340479**

Sin librerías extra: `urllib.request` de la stdlib alcanza.

**Sin verificar:** si hay un puerto libre para webhook. Si el servicio usa **polling**, no necesita
puerto y el problema desaparece. Preferir polling en esta fase.

## Qué existe ya (no partir de cero)

**Infraestructura en el VPS `srv1074282`:**
- **Evolution API** (WEVO), instancia **`damya-ventas`**, número **+56 9 6680 7356**
- Base de prospectos: `/opt/hermes/home/data/prospectos.db` — tablas `prospectos` y `envios`
- Cartera con señal: `/opt/hermes/workspace/ZEUS/ventas/cartera_actual.json` —
  33 con señal (20 con celular, 7 con fijo, 6 sin teléfono)
- Scripts actuales: `contactar.py`, `contactar_lote.py`, `monitorear_respuestas.py`
  (envían y sondean; **no conversan**)

**Producto que se vende:**
- **DämYa** (`damya.app`) — plataforma para restaurantes: caja, cocina, mesas, inventario,
  delivery, kiosko de autoatención, boleta electrónica SII y carta digital, en un solo sistema.
  Corre en celular, tablet y computador. Carta pública en `/m/<slug>`, kiosko en `/kiosko/<slug>`.

## Qué hay que construir

Un servicio en **Python** que:

1. **Reciba** los mensajes entrantes de la instancia `damya-ventas` desde Evolution API
   (webhook o polling — **verificar contra la instancia cuál está disponible**; no inventar
   endpoints ni payloads).
2. **Reconozca** a qué prospecto corresponde el mensaje (teléfono → tabla `prospectos`), y
   cargue su ficha: nombre del local, comuna, tipo de negocio, qué sistema usa hoy.
3. **Conteste** con el guion de apertura de arriba y después conversación libre — **nunca un
   menú numerado**.
4. **Mantenga el hilo**: recuerde los últimos mensajes de esa conversación para no repetirse
   ni preguntar dos veces lo mismo.
5. **Califique** sin interrogar: qué usa hoy, cuántos locales, si cobra con boleta.
6. **Registre** la conversación y el estado del prospecto en una tabla **nueva** (no tocar las
   existentes).
7. **Escale a humano** cuando: pida precio exacto, pida reunión, se enoje, o pasen 3
   intercambios sin avanzar. La escalada avisa a Don Ro con el resumen y el número.
8. **Nunca** prometa precios, plazos ni condiciones que no estén definidos por Don Ro.

## LA REGLA MÁS IMPORTANTE: tiene que parecer humano

**Prohibido el menú numerado.** Nada de «responde 1 para precios, 2 para agendar». Eso es lo
que más cansa de un bot y hace que el prospecto cierre la conversación.

El agente debe:

- **Escribir como una persona**: frases cortas, naturales, en español de Chile, con tuteo o
  usted según cómo le hablen. Sin bloques de texto. Sin viñetas. Sin emojis decorativos.
- **Leer el contexto** de lo que le dicen y responder a eso, no a un guion rígido.
- **Tener audacia comercial**: si el prospecto duda, insistir con un argumento concreto; si
  dice que no tiene tiempo, ofrecer 15 minutos o dejar el dato para llamarlo; si pregunta
  precio, no esquivar — decir que depende del local y proponer verlo en 15 minutos.
- **Nunca sonar a plantilla.** Dos conversaciones distintas no deben producir el mismo mensaje.

## El guion de apertura (esto sí es fijo)

Así empieza la conversación, en este orden:

**1. Saludo y pedido del encargado.**

> «Hola, buenas. ¿Podría comunicarme con el encargado o administrador del local?»

Si no lo pasan, se pide el contacto:

> «¿Me podría dar el contacto directo de quien administra?»

**2. Si no se puede hablar con el encargado**, la conversación sigue **en el mismo WhatsApp**
de la empresa contactada. No se abandona: se sigue con quien esté respondiendo.

**3. Presentación.**

> «Le cuento: soy agente de ventas de DämYa y vengo con un análisis hecho de su negocio.
> ¿Le parece si le muestro en dos minutos qué encontré y usted me dice si le sirve?»

La clave del gancho: **viene con un análisis hecho**, no a preguntar si le interesa el producto.
Eso cambia la conversación de «te vendo algo» a «traigo información sobre tu negocio».

**4. Reconoce a quién le habla.** Antes de escribir, mira la ficha del prospecto: nombre del
local, comuna, tipo de negocio, qué usa hoy. Nombra el local en la conversación.

## Ejemplo real de uso

Don Ro va a probar contra **NETAA** — número **+56 9 4427 7770**.

> **Agente:** Hola, buenas. ¿Podría comunicarme con el encargado o administrador de NETAA?
>
> *(si no lo pasan)*
>
> **Agente:** Entiendo. Le cuento igual: soy agente de ventas de DämYa y vengo con un análisis
> hecho de NETAA. ¿Le parece si le muestro en dos minutos qué encontré y usted me dice si le sirve?

Y desde ahí conversación libre, sin menús.

## Reglas duras

- **No inventar** campos, estados, endpoints ni payloads. **Verificar contra producción**
  antes de escribir una sola línea que los toque.
- **No tocar pagos, payouts, liquidaciones** ni la base de DämYa.
- **Solo lectura** sobre `prospectos.db` para consultar; las escrituras van a una tabla nueva
  de conversación, no a las existentes.
- **Nada de mensajes masivos automáticos.** Esta tarea es **contestar**, no iniciar.
- **Español de Chile.** Nada de voseo argentino.
- **No mandar nada a un prospecto real** durante el desarrollo: modo prueba por defecto y
  bandera explícita para pasar a modo real.
- **El número de prueba es NETAA +56 9 4427 7770.** Contra ese se prueba la conversación.

## Entregables

1. El servicio funcionando en local.
2. Un `README.md` con: cómo se levanta, qué variables de entorno pide, cómo se prueba sin
   mandar mensajes reales.
3. Un archivo `INFORME.md` con: causa raíz de lo que hubo que resolver, archivos creados,
   pruebas ejecutadas y **lo que NO se pudo verificar**.
4. Un guion de ventas en `GUION.md`, editable por Don Ro sin tocar código.

## Lo que NO se hace en esta fase

- No se despliega al VPS (eso lo hace Zeus con la clave).
- No se toca el kiosko, la carta ni el POS.
- No se modifica el Instagram.
- No se cambian los scripts de envío existentes.
