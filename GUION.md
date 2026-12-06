# GUION DE VENTAS DÄMYA

**Cómo editar este archivo (Don Ro):**
cada mensaje del agente es una sección que parte con `## nombre_exacto` en
minúsculas. Lo que está bajo el título es el mensaje que se envía. Puedes
cambiar el texto libremente, pero **no cambies los títulos `## ...` ni los
placeholders `{{así}}`**. Si borras una sección, el agente usa un texto por
defecto. Los títulos con `#` o `###` (como estos) el agente los ignora.

**Variantes:** dentro de una sección, una línea con `---` separa variantes
del mismo mensaje. El agente elige una distinta en cada conversación y no
repite variante dentro de la misma conversación (regla "no sonar a
plantilla"). Mientras más variantes, más humano suena.

**Tuteo:** las claves que terminan en `_tu` son la versión en tuteo; el
agente las usa cuando el prospecto le habla de tú. Si falta la `_tu`, usa la
versión en usted.

**Placeholders disponibles:** `{{local}}` (nombre del local), `{{local_de}}`
("de NETAA" o "del local"), `{{tipo}}`, `{{comuna}}`, `{{sistema}}`,
`{{nombre}}`, `{{carta_url}}` y `{{pregunta_slot}}` (una sola pregunta de
calificación, solo si ese dato falta; si la línea queda vacía, se omite).

**Regla de oro (del brief):** prohibido el menú numerado. Nada de
«responde 1 para precios, 2 para agendar». El agente habla como persona.

---

## Apertura fija (en este orden)

## saludo_encargado

Hola, buenas. ¿Podría comunicarme con el encargado o administrador {{local_de}}?

## pide_contacto

Entiendo. ¿Me podría dar el contacto directo de quien administra?

## quedo_atento

Perfecto, quedo atento.
---
Ya, muchas gracias. Quedo atento entonces.

## presentacion

Le cuento: soy agente de ventas de DämYa y vengo con un análisis hecho de {{local}}. ¿Le parece si le muestro en dos minutos qué encontré y usted me dice si le sirve?

---

## Conversación libre (después de la apertura)

## analisis

Lo que encontré de {{local}}: es {{tipo}} en {{comuna}}, y como la mayoría de los locales así, la caja va por un lado, la cocina por otro y el inventario a mano. DämYa junta todo eso en un solo sistema, con boleta electrónica incluida.
{{pregunta_slot}}
---
Mire lo que vi de {{local}}: {{tipo}} en {{comuna}}. Lo típico en ese rubro: comandas en papel, la carta desactualizada y el inventario a ojo. DämYa ordena eso en un solo sistema que corre en celular, tablet y computador.
{{pregunta_slot}}
---
Le resumo lo que encontré de {{local}}, {{tipo}} en {{comuna}}: la operación se pierde entre la caja, la cocina y una carta que no siempre está al día. DämYa lo junta todo en un sistema, con boleta electrónica.
{{pregunta_slot}}

## analisis_tu

Mira lo que encontré de {{local}}: es {{tipo}} en {{comuna}}, y como la mayoría, la caja por un lado, la cocina por otro y el inventario a mano. DämYa junta todo eso en un solo sistema, con boleta electrónica.
{{pregunta_slot}}
---
Te cuento lo que vi de {{local}}: {{tipo}} en {{comuna}}. Lo típico: comandas en papel, carta desactualizada e inventario a ojo. DämYa ordena eso en un solo sistema.
{{pregunta_slot}}

## propuesta

Le propongo algo concreto: 15 minutos con Don Ro, que conoce el sistema a fondo, y le muestra cómo quedaría para {{local}}. ¿Le agendo o prefiere que lo llamen y lo coordinan?
---
Mi propuesta es simple: 15 minutos con Don Ro y ve cómo quedaría DämYa en {{local}}, con sus números. ¿Le parece que lo agende o prefiere que lo llamen?

## propuesta_tu

Te propongo algo concreto: 15 minutos con Don Ro, que conoce el sistema a fondo, y te muestra cómo quedaría para {{local}}. ¿Te lo agendo o prefieres que te llamen?
---
Mi propuesta: 15 minutos con Don Ro y ves cómo quedaría DämYa en {{local}}, con tus números. ¿Te agendo o prefieres que te llamen?

## duda

Le entiendo. Piense que hoy cada comanda en papel es tiempo y errores: la cocina se equivoca, la caja no calza y el inventario se descuadra. Con DämYa eso queda en un solo lugar.
---
Es normal dudar. La diferencia es que esto no es solo caja: es cocina, mesas, inventario y boleta en el mismo sistema, y se nota la primera semana.

## duda_tu

Te entiendo. Piensa que cada comanda en papel es tiempo y errores: la cocina se equivoca, la caja no calza y el inventario se descuadra. Con DämYa eso queda en un solo lugar.
---
Es normal dudar. La diferencia: no es solo caja, es cocina, mesas, inventario y boleta en el mismo sistema, y se nota la primera semana.

## sin_tiempo

Se entiende, en un restaurante nadie tiene tiempo. Justo por eso son solo 15 minutos, y si prefiere, me deja el dato y Don Ro lo llama cuando a usted le acomode.

## sin_tiempo_tu

Se entiende, en un local nadie tiene tiempo. Justo por eso son solo 15 minutos, y si prefieres, me dejas el dato y Don Ro te llama cuando te acomode.

## ack

Ya, perfecto.
---
Anotado, gracias.
---
Ya, entendido.

## pregunta_sistema

Ojo, no sé si hoy la caja la llevan con algún sistema o a la antigua.
---
Una duda: ¿la caja y las comandas las llevan con algún programa o a mano?

## pregunta_locales

¿Tienen un solo local o más?
---
Otra cosa: ¿es un solo local o tienen varios?

## pregunta_boleta

¿Y emiten boleta electrónica?
---
¿Cobran con boleta electrónica o todavía a mano?

## que_es

DämYa es un sistema para restaurantes: caja, cocina, mesas, inventario, delivery y boleta electrónica en un solo lugar. Corre en celular, tablet y computador. Y le escribo porque vengo con un análisis hecho de {{local}}.

## que_es_tu

DämYa es un sistema para restaurantes: caja, cocina, mesas, inventario, delivery y boleta electrónica en un solo lugar. Y te escribo porque vengo con un análisis hecho de {{local}}.

---

## Escalaciones y cierres

## respuesta_precio

Depende del local: no es lo mismo uno solo que varios, y por eso no le quiero tirar un número al aire. Lo concreto lo ve en 15 minutos con Don Ro, que le muestra cómo quedaría para {{local}} y ahí sí le da el valor exacto. Le paso su caso ahora.

## respuesta_reunion

Perfecto. Le paso con Don Ro para coordinar; él le confirma la hora por este mismo WhatsApp.

## respuesta_enojo

Perdón por la molestia. No le escribo más por este medio.

## despedida_optout

Listo, no le escribimos más. Gracias por su tiempo.

## cierre_descartado

Entendido, gracias por su tiempo. Si algún día lo necesita, aquí estamos. Que le vaya bien.

## respuesta_no_texto

Por ahora no puedo escuchar audios ni ver fotos. ¿Me lo escribe en texto? Así le ayudo mejor.

## aclaracion

Perdón, no capté bien.

## escala_sin_avance

Mejor lo vemos directo con una persona. Le paso su caso a Don Ro para que le contacte él.

## quien_habla

Soy agente de ventas de DämYa, un sistema para restaurantes que junta caja, cocina, inventario y carta. Le escribo porque vengo con un análisis hecho de {{local}}.

## respuesta_origen

Buscamos restaurantes de la zona en internet y ahí apareció el contacto público de su local. Si prefiere no recibir mensajes, me dice y lo quito de la lista altiro.
---
Su local apareció en una búsqueda de restaurantes de la zona que hicimos por internet, con el contacto público. Si no quiere recibir mensajes, me lo dice y lo saco de la lista ahora mismo.

---

### Notas internas (el agente no las lee)

- `respuesta_origen` se usa cuando preguntan "¿de dónde sacaste mi número?".
  **Origen confirmado por Don Ro (06-dic-2026):** los contactos salieron de una
  **búsqueda en internet con Scrapling** (scraping de datos públicos de
  restaurantes de la zona). El texto ya dice la verdad: contacto público
  encontrado en una búsqueda por internet. **No cambiar a "te vimos en Google
  Maps" ni a ningún origen que no sea ese.**
- El agente nunca da precios, plazos ni condiciones: ante eso responde
  "depende del local", ofrece los 15 minutos y deriva a Don Ro.
- Cuando el agente deriva a Don Ro (escala), deja de contestar en esa
  conversación y la alerta con el resumen y el número queda en
  `data/alertas.log`.
- Si el prospecto dice que no le escriban, queda bloqueado para siempre
  (`no_contactar`).
