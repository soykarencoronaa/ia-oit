import json
import os

from groq import AsyncGroq


async def interpret_audio(audio: bytes, mime_type: str, catalog: list[dict]) -> dict:
    client = AsyncGroq(api_key=os.environ["GROQ_API_KEY"])
    chat_model = os.getenv("GROQ_CHAT_MODEL", "").strip()
    if not chat_model:
        raise RuntimeError("GROQ_CHAT_MODEL debe configurarse con un modelo activo confirmado en tu cuenta")
    extension = {"audio/ogg": "ogg", "audio/mp4": "m4a", "audio/mpeg": "mp3", "audio/wav": "wav", "audio/x-wav": "wav"}.get(mime_type, "webm")
    transcript = await client.audio.transcriptions.create(
        file=(f"voice.{extension}", audio, mime_type), model=os.getenv("GROQ_STT_MODEL", "whisper-large-v3-turbo"),
        language="es", response_format="json", temperature=0)
    text = (transcript.text or "").strip()
    allowed = [{"nombre": row.get("nombre"), "codigo": row.get("codigo")} for row in catalog]
    schema = {"type": "object", "properties": {
        "valido": {"type": "boolean"}, "transcripcion": {"type": "string"},
        "codigo": {"type": ["integer", "null"]}, "duracion_ms": {"type": ["integer", "null"]}},
        "required": ["valido", "transcripcion", "codigo", "duracion_ms"], "additionalProperties": False}
    result = await client.chat.completions.create(
        model=chat_model, temperature=0,
        response_format={"type": "json_object"}, messages=[
            {"role": "system", "content": "Interpreta una orden única, afirmativa y clara en español. Rechaza negación, órdenes múltiples, silencio, ambigüedad y STOP. Elige solo un código del catálogo. No ejecutes. Si válida duración simulada 500 ms; si no, nulls. Esquema: " + json.dumps(schema)},
            {"role": "user", "content": "Catálogo: " + json.dumps(allowed, ensure_ascii=False) + "\nTranscripción: " + text}])
    return json.loads(result.choices[0].message.content or "{}")


async def interpret_text(transcript: str, catalog: list[dict]) -> dict:
    client = AsyncGroq(api_key=os.environ["GROQ_API_KEY"])
    chat_model = os.getenv("GROQ_CHAT_MODEL", "").strip()
    if not chat_model:
        raise RuntimeError("GROQ_CHAT_MODEL debe configurarse con un modelo activo confirmado en tu cuenta")
    allowed = [{"nombre": row.get("nombre"), "codigo": row.get("codigo")} for row in catalog]
    schema = {"type": "object", "properties": {
        "valido": {"type": "boolean"}, "transcripcion": {"type": "string"},
        "codigo": {"type": ["integer", "null"]}, "duracion_ms": {"type": ["integer", "null"]}},
        "required": ["valido", "transcripcion", "codigo", "duracion_ms"], "additionalProperties": False}
    result = await client.chat.completions.create(
        model=chat_model, temperature=0, response_format={"type": "json_object"}, messages=[
            {"role": "system", "content": (
                "Interpreta una orden única, afirmativa y clara en español desde la transcripción. "
                "Rechaza negación, varias órdenes, ambigüedad, silencio, demos y DETENER. Elige solo "
                "un código activo del catálogo. Nunca ejecutes. Si válida duración simulada 500 ms; "
                "si inválida, codigo y duracion_ms null. Cumple este esquema: " + json.dumps(schema)
            )},
            {"role": "user", "content": "Catálogo: " + json.dumps(allowed, ensure_ascii=False) + "\nTranscripción: " + transcript},
        ])
    return json.loads(result.choices[0].message.content or "{}")
