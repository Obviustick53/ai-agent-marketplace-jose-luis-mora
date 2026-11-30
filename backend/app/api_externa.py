"""Cliente del simulador y de la API de OpenRouter."""
import json

import requests
from flask import current_app


class ErrorApiExterna(RuntimeError):
    pass


def _solicitar(metodo: str, ruta: str, limite: int, cuerpo=None):
    url = f"{current_app.config['EXTERNAL_API_BASE_URL']}/{ruta}"
    encabezados = {
        "Accept": "application/json",
        "Authorization": f"Bearer {current_app.config['EXTERNAL_API_KEY']}",
    }
    try:
        with requests.request(
            metodo, url, headers=encabezados, json=cuerpo, timeout=(3, 8),
            allow_redirects=False, stream=True,
        ) as respuesta:
            if respuesta.status_code != 200:
                raise ErrorApiExterna(f"Respuesta HTTP {respuesta.status_code} del proveedor.")
            contenido = bytearray()
            for fragmento in respuesta.iter_content(chunk_size=8192):
                contenido.extend(fragmento)
                if len(contenido) > limite:
                    raise ErrorApiExterna("La respuesta del proveedor supera el tamaño esperado.")
            return json.loads(contenido)
    except (requests.RequestException, ValueError, RecursionError) as error:
        raise ErrorApiExterna("No fue posible leer la respuesta del proveedor.") from error


def modelos():
    datos = _solicitar("GET", "models", 6 * 1024 * 1024)
    if not isinstance(datos, dict) or not isinstance(datos.get("data"), list):
        raise ErrorApiExterna("No se recibió el catálogo de modelos.")
    return [
        {"id": fila["id"], "nombre": str(fila.get("name", fila["id"]))[:150]}
        for fila in datos["data"]
        if isinstance(fila, dict) and isinstance(fila.get("id"), str) and 1 <= len(fila["id"]) <= 150
    ]


def completar(modelo: str, prompt: str) -> str:
    datos = _solicitar(
        "POST", "chat/completions", 256 * 1024,
        {"model": modelo, "messages": [{"role": "user", "content": prompt}], "max_tokens": 256},
    )
    try:
        resultado = datos["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as error:
        raise ErrorApiExterna("No se recibió una respuesta de texto.") from error
    if not isinstance(resultado, str) or not resultado.strip():
        raise ErrorApiExterna("El resultado recibido está vacío.")
    return resultado.strip()[:1200].encode("utf-8", errors="replace").decode("utf-8")
