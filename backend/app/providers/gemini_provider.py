import json
import os

from google import genai
from google.genai import types


async def interpret_audio(audio: bytes, mime_type: str, catalog: list[dict]) -> dict:
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    allowed = [{"nombre": row.get("nombre"), "codigo": row.get("codigo")} for row in catalog]
    schema = {"type": "OBJECT", "properties": {
        "valido": {"type": "BOOLEAN"}, "transcripcion": {"type": "STRING"},
        "codigo": {"type": "INTEGER", "nullable": True}, "duracion_ms": {"type": "INTEGER", "nullable": True}},
        "required": ["valido", "transcripcion", "codigo", "duracion_ms"]}
    instruction = (
        "Interpreta una sola orden breve en español. Rechaza negación, varias órdenes, silencio, ambigüedad y STOP. "
        "Solo usa un código del catálogo activo. No ejecutes órdenes ni inventes rutas. "
        "JSON con valido, transcripcion, codigo, duracion_ms. Si inválida: código y duración null. "
        "Si válida: duración simulada 500 ms. Catálogo: " + json.dumps(allowed, ensure_ascii=False)
    )
    response = await client.aio.models.generate_content(
        model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
        contents=[instruction, types.Part.from_bytes(data=audio, mime_type=mime_type)],
        config=types.GenerateContentConfig(response_mime_type="application/json", response_json_schema=schema),
    )
    return json.loads(response.text or "{}")


async def interpret_text(transcript: str, catalog: list[dict]) -> dict:
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    allowed = [{"nombre": row.get("nombre"), "codigo": row.get("codigo")} for row in catalog]
    schema = {"type": "OBJECT", "properties": {
        "valido": {"type": "BOOLEAN"}, "transcripcion": {"type": "STRING"},
        "codigo": {"type": "INTEGER", "nullable": True}, "duracion_ms": {"type": "INTEGER", "nullable": True}},
        "required": ["valido", "transcripcion", "codigo", "duracion_ms"]}
    instruction = (
        "Interpreta una sola orden breve en español a partir de la transcripción. "
        "Rechaza negación, varias órdenes, ambigüedad, silencio, solicitudes de demo y DETENER. "
        "Solo usa el código de un comando activo del catálogo. No ejecutes ni inventes rutas. "
        "Si válida, duración simulada 500 ms; si inválida, codigo y duracion_ms null. "
        "Devuelve únicamente JSON con valido, transcripcion, codigo y duracion_ms. Catálogo: "
        + json.dumps(allowed, ensure_ascii=False)
    )
    response = await client.aio.models.generate_content(
        model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
        contents=[instruction, "Transcripción reconocida: " + transcript],
        config=types.GenerateContentConfig(response_mime_type="application/json", response_json_schema=schema),
    )
    return json.loads(response.text or "{}")
