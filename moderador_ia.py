import os
import re
from pathlib import Path
import requests
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
LOCAL_ENV = BASE_DIR / ".env"
if LOCAL_ENV.exists():
    load_dotenv(LOCAL_ENV)
else:
    load_dotenv()

MODELO = "gemini-3.5-flash-lite"
URL = f"https://generativelanguage.googleapis.com/v1beta/models/{MODELO}:generateContent"

SAFETY_SETTINGS = [
    {"category": "HARM_CATEGORY_HARASSMENT", "threshold": "BLOCK_NONE"},
    {"category": "HARM_CATEGORY_HATE_SPEECH", "threshold": "BLOCK_NONE"},
    {"category": "HARM_CATEGORY_SEXUALLY_EXPLICIT", "threshold": "BLOCK_NONE"},
    {"category": "HARM_CATEGORY_DANGEROUS_CONTENT", "threshold": "BLOCK_NONE"},
]


def _obtener_api_key():
    """Obtiene y limpia la API key de Gemini desde las variables de entorno o .env."""
    api_key = os.getenv("GEMINI_APIKEY") or os.getenv("GEMINI_API_KEY") or ""
    return api_key.strip().strip('"').strip("'")


def _extraer_puntuacion(texto_respuesta):
    """Extrae una puntuación decimal entre 0.0 y 1.0 de la respuesta del modelo."""
    texto_normalizado = texto_respuesta.replace(",", ".")
    coincidencias = re.findall(r"\b(?:1(?:\.0+)?|0(?:\.[0-9]+)?)\b", texto_normalizado)
    if not coincidencias:
        raise RuntimeError(
            f"La API no devolvió una puntuación numérica válida: {texto_respuesta!r}"
        )
    return min(1.0, max(0.0, float(coincidencias[-1])))


def analizar_toxicidad(texto):
    """Evalúa la toxicidad de un comentario usando Gemini y retorna un float entre 0.0 y 1.0."""
    api_key = _obtener_api_key()
    if not api_key:
        raise RuntimeError(
            "No se encontró GEMINI_APIKEY en .env ni en las variables de entorno."
        )

    prompt = (
        "Eres un evaluador estricto de toxicidad para un foro. "
        "Evalúa insultos, agresiones, hostilidad, desprecio o comentarios negativos/ofensivos. "
        "Usa esta escala: 0.0 = positivo/neutral/respetuoso, 0.4-0.7 = dudoso/sarcástico/grosero leve, "
        "0.71-1.0 = tóxico/insulto/ofensivo. "
        "Responde EXCLUSIVAMENTE con un número decimal del 0.0 al 1.0.\n"
        f"Comentario: {texto!r}"
    )
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.0},
        "safetySettings": SAFETY_SETTINGS,
    }
    headers = {
        "Content-Type": "application/json",
        "x-goog-api-key": api_key,
    }

    try:
        respuesta = requests.post(URL, json=payload, headers=headers, timeout=15)
        datos = respuesta.json()
    except requests.RequestException as error:
        raise RuntimeError(f"Error de conexión con la API de Gemini: {error}") from error
    except ValueError as error:
        raise RuntimeError(
            f"La API devolvió una respuesta no JSON (HTTP {respuesta.status_code})."
        ) from error

    if not respuesta.ok or "error" in datos:
        err = datos.get("error", {})
        mensaje = err.get("message") or respuesta.text
        estado = err.get("status") or respuesta.status_code
        raise RuntimeError(f"Error de la API de Gemini ({estado}): {mensaje}")

    candidatos = datos.get("candidates") or []
    if not candidatos:
        bloqueo = datos.get("promptFeedback", {}).get("blockReason", "desconocido")
        raise RuntimeError(
            f"La API no devolvió candidatos (posible bloqueo: {bloqueo})."
        )

    candidato = candidatos[0]
    partes = candidato.get("content", {}).get("parts") or []
    for parte in reversed(partes):
        if "text" in parte and not parte.get("thought", False):
            return _extraer_puntuacion(parte["text"])

    razon = candidato.get("finishReason", "desconocida")
    raise RuntimeError(
        f"La respuesta de la API no incluyó texto utilizable (finishReason={razon})."
    )
