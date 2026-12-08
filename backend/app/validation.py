import re
import unicodedata

from fastapi import HTTPException

from app.schemas import VoiceProposal

NEGATION = re.compile(r"\b(no|nunca|det[eé]n|deten|detente|detener|alto|para|cancelar|cancela)\b", re.I)
MULTI = re.compile(r"\b(y|luego|después|despues|también|tambien)\b", re.I)
SILENCE = {"", "silencio", "[silencio]", "inaudible", "[inaudible]"}
UNCERTAIN = re.compile(r"\b(algo as[ií]|tal vez|quiz[aá]s|creo que|no s[eé]|podr[ií]as|me parece)\b", re.I)

ACTION_PATTERNS = {
    "avance": re.compile(r"\b(avanz(?:a|ar|e|ando)?|adelante)\b"),
    "retroceso": re.compile(r"\b(retroced(?:e|er|a|iendo)?|atr[aá]s)\b"),
    "izquierda": re.compile(r"\b(gira|girar|gire|voltea|mueve)\b.{0,18}\bizquierda\b|\bizquierda\b.{0,18}\b(gira|girar|gire|voltea|mueve)\b"),
    "derecha": re.compile(r"\b(gira|girar|gire|voltea|mueve)\b.{0,18}\bderecha\b|\bderecha\b.{0,18}\b(gira|girar|gire|voltea|mueve)\b"),
    "subir_brazo": re.compile(r"\b(sub(?:e|ir)|levant(?:a|ar)|eleva)\b.{0,18}\bbrazo\b|\bbrazo\b.{0,18}\b(sub(?:e|ir)|levant(?:a|ar)|eleva)\b"),
    "bajar_brazo": re.compile(r"\b(baj(?:a|ar)|desciende)\b.{0,18}\bbrazo\b|\bbrazo\b.{0,18}\b(baj(?:a|ar)|desciende)\b"),
    "abrir_pala": re.compile(r"\b(abre|abrir|abre|extiende)\b.{0,18}\bpala\b|\bpala\b.{0,18}\b(abre|abrir|extiende)\b"),
    "cerrar_pala": re.compile(r"\b(cierra|cerrar|pliega)\b.{0,18}\bpala\b|\bpala\b.{0,18}\b(cierra|cerrar|pliega)\b"),
    "led": re.compile(r"\b(enciende|apaga|prende|activa|desactiva)\b.{0,18}\b(led|luz|luces)\b|\b(led|luz|luces)\b.{0,18}\b(enciende|apaga|prende|activa|desactiva)\b"),
    "sonido": re.compile(r"\b(enciende|apaga|activa|desactiva|sube|baja|activa)\b.{0,18}\b(sonido|volumen)\b|\b(sonido|volumen)\b.{0,18}\b(enciende|apaga|activa|desactiva|sube|baja)\b"),
}


def _normalize(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.lower())
    return " ".join("".join(char for char in decomposed if not unicodedata.combining(char)).split())


def _recognized_action(text: str) -> str | None:
    normalized = _normalize(text)
    matches = [name for name, pattern in ACTION_PATTERNS.items() if pattern.search(normalized)]
    return matches[0] if len(matches) == 1 else None


def validate_proposal(raw: dict, catalog: list[dict], max_duration_ms: int) -> VoiceProposal:
    try:
        proposal = VoiceProposal.model_validate(raw)
    except Exception as exc:
        raise HTTPException(502, "El proveedor devolvió una propuesta fuera del esquema permitido") from exc
    transcript = proposal.transcripcion.strip()
    if not transcript or transcript.lower() in SILENCE or NEGATION.search(transcript) or MULTI.search(transcript) or UNCERTAIN.search(transcript):
        return VoiceProposal(valido=False, transcripcion=transcript[:500], codigo=None, duracion_ms=None)
    if not proposal.valido or proposal.codigo is None or proposal.duracion_ms is None:
        return VoiceProposal(valido=False, transcripcion=transcript, codigo=None, duracion_ms=None)
    action = _recognized_action(transcript)
    matching_codes = {
        row.get("codigo") for row in catalog
        if isinstance(row.get("codigo"), int) and _recognized_action(str(row.get("nombre", ""))) == action
    } if action else set()
    if proposal.codigo not in matching_codes:
        return VoiceProposal(valido=False, transcripcion=transcript, codigo=None, duracion_ms=None)
    return VoiceProposal(valido=True, transcripcion=transcript, codigo=proposal.codigo, duracion_ms=min(proposal.duracion_ms, max_duration_ms))
