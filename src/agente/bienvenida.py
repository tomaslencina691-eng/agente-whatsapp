"""El primer mensaje de cada conversación: la bienvenida, siempre y tal cual.

Dejarla en manos del modelo no alcanza: si la persona arranca preguntando
algo concreto ("me interesan las de Boca"), el modelo a veces contesta eso y
se saltea la bienvenida. Por eso la manda el código: en la primera respuesta
de una conversación van el saludo, la respuesta del modelo y el resto de la
bienvenida, en el mismo mensaje (ver armar()).

El texto vive en el prompt (así se edita desde el panel, como todo lo demás),
entre dos marcas en renglones propios:

    [BIENVENIDA]
    ¡Hola! ¿Cómo estás? ...
    [FIN DE LA BIENVENIDA]

Si el prompt no tiene las marcas, no se manda nada aparte: rige lo que diga
el prompt, como antes.
"""

from __future__ import annotations

import re

INICIO = "[BIENVENIDA]"
FIN = "[FIN DE LA BIENVENIDA]"

_BLOQUE = re.compile(
    r"^[ \t]*\[BIENVENIDA\][ \t]*\n(.*?)\n[ \t]*\[FIN DE LA BIENVENIDA\][ \t]*$",
    re.DOTALL | re.MULTILINE,
)

# Lo que el modelo contesta cuando la persona solo saludó: la bienvenida ya
# responde todo y no hace falta agregar nada abajo.
_SIN_RESPUESTA = re.compile(r"\[\s*sin[_ ]respuesta\s*\]", re.IGNORECASE)

# Va pegado al primer mensaje de la persona, para que el modelo sepa que la
# bienvenida ya sale y no la repita. Entre corchetes: el prompt dice que eso
# lo escribe el sistema, no la persona.
AVISO = (
    "\n\n[Aviso del sistema: la bienvenida ya se le manda en este mismo mensaje: el "
    "saludo va arriba de tu respuesta y el catálogo, cómo comprar y los precios van "
    "abajo. No saludes, no te presentes y no repitas el catálogo ni la lista de "
    "precios. Si la persona preguntó o pidió algo, lo que sea (un modelo, stock, "
    "precios, calidades, envíos), respondelo siempre: no lo dejes sin respuesta. "
    "Solo si únicamente saludó, sin ninguna pregunta, respondé: [sin_respuesta]]"
)


def extraer(prompt: str) -> str:
    """El texto de la bienvenida que está en el prompt, o "" si no tiene las marcas."""
    encontrado = _BLOQUE.search(prompt or "")
    return encontrado.group(1).strip() if encontrado else ""


def corresponde(texto: str) -> bool:
    """Si a este primer mensaje le va la bienvenida.

    El pedido armado en la web no: esa persona ya vio el catálogo y los
    precios, y lo que espera es la respuesta a su pedido.
    """
    return not (texto or "").lstrip().upper().startswith("PEDIDO MAYORISTA")


def armar(bienvenida: str, respuesta: str) -> str:
    """El saludo, la respuesta a lo que preguntó y después el resto de la bienvenida.

    El saludo es el primer párrafo de la bienvenida (hasta el primer renglón en
    blanco). Así la persona que pregunta «¿hay stock de Boca?» lee primero el
    saludo, enseguida lo de Boca, y abajo el catálogo, cómo comprar y los precios.
    Si el modelo no contestó nada (solo saludó), va la bienvenida entera, tal cual.
    """
    respuesta = _SIN_RESPUESTA.sub("", respuesta or "").strip()
    if not bienvenida:
        return respuesta
    if not respuesta:
        return bienvenida
    saludo, _, resto = bienvenida.partition("\n\n")
    return "\n\n".join(parte for parte in (saludo.strip(), respuesta, resto.strip()) if parte)
