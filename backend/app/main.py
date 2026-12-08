import os
import time
import hmac
from collections import defaultdict, deque
from pathlib import Path
from typing import Annotated

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Request, UploadFile
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictStr
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.catalog import get_active_commands
from app.providers import gemini_provider, groq_provider
from app.schemas import VoiceProposal, VoiceTextRequest
from app.validation import validate_proposal

load_dotenv()
ROOT = Path(__file__).resolve().parents[2]
FRONTEND = ROOT / "frontend"
app = FastAPI(title="Makasan IA IoT auxiliar", version="0.1.0", description="Interpretación de voz a propuesta; no ejecuta automáticamente.")
origins = [x.strip() for x in os.getenv("ALLOWED_ORIGINS", "http://127.0.0.1:8010,http://localhost:8010").split(",") if x.strip()]
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_credentials=False, allow_methods=["GET", "POST"], allow_headers=["Accept", "Content-Type", "Authorization", "X-Lab-Token"])
rate_buckets: dict[str, deque[float]] = defaultdict(deque)
write_buckets: dict[str, deque[float]] = defaultdict(deque)


class ConfirmedState(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    id_comando: Annotated[int, Field(gt=0)]
    conectado: StrictBool
    origen: Annotated[StrictStr, Field(max_length=64)]


@app.get("/health")
async def health():
    return {"status": "ok", "rds": "Sin verificar", "hardware": "desconectado"}


async def require_lab_token(x_lab_token: str | None = Header(default=None, alias="X-Lab-Token")):
    configured = os.getenv("LAB_ACCESS_TOKEN", "").strip()
    if not configured:
        raise HTTPException(503, "LAB_ACCESS_TOKEN no está configurado en el servidor auxiliar")
    if not x_lab_token or not hmac.compare_digest(x_lab_token, configured):
        raise HTTPException(401, "Clave del laboratorio inválida o faltante")


@app.get("/")
async def frontend():
    return FileResponse(FRONTEND / "index.html")


app.mount("/css", StaticFiles(directory=FRONTEND / "css"), name="frontend-css")
app.mount("/js", StaticFiles(directory=FRONTEND / "js"), name="frontend-js")


@app.get("/favicon.svg")
async def favicon():
    return FileResponse(FRONTEND / "favicon.svg", media_type="image/svg+xml")


@app.get("/api/vehicles", dependencies=[Depends(require_lab_token)])
async def vehicles():
    import httpx
    base = os.getenv("API_BASE_URL", "").rstrip("/")
    if not base:
        raise HTTPException(503, "API_BASE_URL no está configurada")
    headers = {"Accept": "application/json"}
    token = os.getenv("API_BEARER_TOKEN", "").strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    try:
        async with httpx.AsyncClient(timeout=float(os.getenv("API_TIMEOUT_SECONDS", "8"))) as client:
            response = await client.get(f"{base}/api/vehiculos", headers=headers)
            response.raise_for_status()
            data = response.json()
    except Exception as exc:
        raise HTTPException(502, "No se pudo consultar la lista de vehículos en la API IoT") from exc
    if not isinstance(data, list):
        raise HTTPException(502, "La lista de vehículos no tiene el formato esperado")
    return data


@app.get("/api/vehicles/{vehicle_id}/commands", dependencies=[Depends(require_lab_token)])
async def catalog(vehicle_id: int):
    if vehicle_id <= 0:
        raise HTTPException(400, "vehicle_id inválido")
    return await get_active_commands(vehicle_id)


@app.get("/api/vehicles/{vehicle_id}/demos", dependencies=[Depends(require_lab_token)])
async def demos(vehicle_id: int):
    if vehicle_id <= 0:
        raise HTTPException(400, "vehicle_id inválido")
    import httpx
    base = os.getenv("API_BASE_URL", "").rstrip("/")
    headers = {"Accept": "application/json"}
    token = os.getenv("API_BEARER_TOKEN", "").strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    try:
        async with httpx.AsyncClient(timeout=float(os.getenv("API_TIMEOUT_SECONDS", "8"))) as client:
            response = await client.get(f"{base}/api/vehiculos/{vehicle_id}/demos", headers=headers)
            response.raise_for_status()
            result = response.json()
    except httpx.HTTPStatusError as exc:
        raise HTTPException(502, f"La API IoT respondió HTTP {exc.response.status_code} al consultar demos") from exc
    except (httpx.HTTPError, ValueError) as exc:
        raise HTTPException(502, "No se pudieron consultar las demos activas") from exc
    if not isinstance(result, list):
        raise HTTPException(502, "La respuesta de demos no es la lista esperada")
    return [row for row in result if isinstance(row, dict) and row.get("activo") in (True, 1, "1")]


@app.get("/api/upstream-health", dependencies=[Depends(require_lab_token)])
async def upstream_health():
    import httpx
    base = os.getenv("API_BASE_URL", "").rstrip("/")
    if not base:
        raise HTTPException(503, "API_BASE_URL no está configurada")
    headers = {"Accept": "application/json"}
    token = os.getenv("API_BEARER_TOKEN", "").strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    try:
        async with httpx.AsyncClient(timeout=float(os.getenv("API_TIMEOUT_SECONDS", "8"))) as client:
            response = await client.get(f"{base}/", headers=headers)
            response.raise_for_status()
            rds_status = "Sin verificar"
            try:
                rds = await client.get(f"{base}/api/health/rds", headers=headers)
                if rds.is_success and rds.json().get("estado") == "disponible":
                    rds_status = "Disponible"
            except (httpx.HTTPError, ValueError, AttributeError):
                pass
        return {"status": "available", "http_status": response.status_code, "rds": rds_status}
    except httpx.HTTPError as exc:
        raise HTTPException(502, "No se pudo comprobar la API IoT") from exc


@app.get("/api/command-status", dependencies=[Depends(require_lab_token)])
async def command_status():
    return {"enabled": os.getenv("ALLOW_API_COMMANDS", "false").lower() == "true"}


@app.post("/api/vehicles/{vehicle_id}/state", dependencies=[Depends(require_lab_token)])
async def send_confirmed_state(vehicle_id: int, body: ConfirmedState, request: Request):
    now = time.monotonic()
    key = request.client.host if request.client else "unknown"
    bucket = write_buckets[key]
    while bucket and now - bucket[0] > 60:
        bucket.popleft()
    if len(bucket) >= 12:
        raise HTTPException(429, "Límite de órdenes del laboratorio alcanzado")
    bucket.append(now)
    if os.getenv("ALLOW_API_COMMANDS", "false").lower() != "true":
        raise HTTPException(423, "El envío REST está deshabilitado en este auxiliar. Revisa el contrato y habilítalo expresamente en el servidor.")
    commands = await get_active_commands(vehicle_id)
    if not any(row.get("id_comando") == body.id_comando for row in commands):
        raise HTTPException(409, "El comando no aparece activo en el catálogo actual; no se envió.")
    import httpx
    base = os.getenv("API_BASE_URL", "").rstrip("/")
    headers = {"Accept": "application/json", "Content-Type": "application/json"}
    token = os.getenv("API_BEARER_TOKEN", "").strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    try:
        async with httpx.AsyncClient(timeout=float(os.getenv("API_TIMEOUT_SECONDS", "8"))) as client:
            response = await client.post(f"{base}/api/vehiculos/{vehicle_id}/estado", headers=headers, json=body.model_dump())
            response.raise_for_status()
            return {"http_status": response.status_code, "data": response.json()}
    except httpx.HTTPStatusError as exc:
        raise HTTPException(502, f"La API IoT respondió HTTP {exc.response.status_code}; revisa el contrato") from exc
    except httpx.HTTPError as exc:
        raise HTTPException(502, "No se pudo completar la petición a la API IoT") from exc


@app.post("/api/vehicles/{vehicle_id}/demos/{demo_id}/execute", dependencies=[Depends(require_lab_token)])
async def execute_demo(vehicle_id: int, demo_id: int, request: Request):
    if vehicle_id <= 0 or demo_id <= 0:
        raise HTTPException(400, "IDs inválidos")
    now = time.monotonic()
    key = request.client.host if request.client else "unknown"
    bucket = write_buckets[key]
    while bucket and now - bucket[0] > 60:
        bucket.popleft()
    if len(bucket) >= 12:
        raise HTTPException(429, "Límite de órdenes del laboratorio alcanzado")
    bucket.append(now)
    if os.getenv("ALLOW_API_COMMANDS", "false").lower() != "true":
        raise HTTPException(423, "El envío REST está deshabilitado en este auxiliar")
    import httpx
    base = os.getenv("API_BASE_URL", "").rstrip("/")
    headers = {"Accept": "application/json"}
    token = os.getenv("API_BEARER_TOKEN", "").strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    try:
        async with httpx.AsyncClient(timeout=float(os.getenv("API_DEMO_TIMEOUT_SECONDS", "180"))) as client:
            demos_response = await client.get(f"{base}/api/vehiculos/{vehicle_id}/demos", headers=headers)
            demos_response.raise_for_status()
            demos_data = demos_response.json()
            if not isinstance(demos_data, list) or not any(
                isinstance(row, dict) and int(row.get("id_demo", -1)) == demo_id and row.get("activo") in (True, 1, "1")
                for row in demos_data
            ):
                raise HTTPException(409, "La demo no está activa para el vehículo seleccionado")
            response = await client.post(f"{base}/api/vehiculos/{vehicle_id}/demos/{demo_id}/ejecutar", headers=headers)
            response.raise_for_status()
            return {"http_status": response.status_code, "data": response.json()}
    except HTTPException:
        raise
    except httpx.HTTPStatusError as exc:
        raise HTTPException(502, f"La API IoT respondió HTTP {exc.response.status_code} al ejecutar la demo") from exc
    except (httpx.HTTPError, ValueError) as exc:
        raise HTTPException(502, "No se pudo ejecutar la demo en la API IoT") from exc


@app.post("/voice/interpret", response_model=VoiceProposal, dependencies=[Depends(require_lab_token)])
async def interpret_voice(request: Request, audio: UploadFile = File(...), vehicle_id: int = Form(..., gt=0), duration_ms: int = Form(..., gt=0, le=8000), provider: str = Form(..., pattern="^(gemini|groq)$")):
    content_length = request.headers.get("content-length")
    if content_length and int(content_length) > int(os.getenv("MAX_AUDIO_BYTES", "2097152")) + 64_000:
        raise HTTPException(413, "La solicitud de audio supera el límite permitido")
    now = time.monotonic()
    key = request.client.host if request.client else "unknown"
    bucket = rate_buckets[key]
    while bucket and now - bucket[0] > 60:
        bucket.popleft()
    if len(bucket) >= int(os.getenv("VOICE_RATE_LIMIT_PER_MINUTE", "10")):
        raise HTTPException(429, "Límite de interpretaciones alcanzado; espera un minuto")
    bucket.append(now)

    max_bytes = int(os.getenv("MAX_AUDIO_BYTES", "2097152"))
    if duration_ms > int(os.getenv("MAX_AUDIO_SECONDS", "8")) * 1000:
        raise HTTPException(413, "El audio supera 8 segundos")
    mime = (audio.content_type or "").split(";")[0].lower()
    if mime not in {"audio/webm", "audio/ogg", "audio/mp4", "audio/mpeg", "audio/wav", "audio/x-wav"}:
        raise HTTPException(415, "Formato de audio no compatible")
    content = await audio.read(max_bytes + 1)
    await audio.close()
    if not content:
        raise HTTPException(400, "El audio está vacío")
    if len(content) > max_bytes:
        raise HTTPException(413, "El audio supera 2 MB")
    commands = await get_active_commands(vehicle_id)
    if not commands:
        raise HTTPException(409, "El vehículo no tiene comandos activos en su catálogo")
    provider_fn = gemini_provider if provider == "gemini" else groq_provider
    key_name = "GEMINI_API_KEY" if provider == "gemini" else "GROQ_API_KEY"
    if not os.getenv(key_name):
        raise HTTPException(503, f"Configura {key_name} solo en el servidor auxiliar")
    try:
        raw = await provider_fn.interpret_audio(content, mime, commands)
    except Exception as exc:
        provider_status = getattr(exc, "status_code", None) or getattr(exc, "code", None)
        response = getattr(exc, "response", None)
        provider_status = provider_status or getattr(response, "status_code", None)
        if str(provider_status) == "429":
            raise HTTPException(429, "El proveedor alcanzó su cuota; no se cambiará a un plan de pago") from exc
        raise HTTPException(502, "El proveedor de IA no pudo interpretar el audio") from exc
    return validate_proposal(raw, commands, int(os.getenv("MAX_COMMAND_DURATION_MS", "3000")))


@app.post("/voice/interpret-text", response_model=VoiceProposal, dependencies=[Depends(require_lab_token)])
async def interpret_text(body: VoiceTextRequest):
    transcript = body.transcripcion.strip()
    if len(transcript) < 2:
        raise HTTPException(400, "No se reconoció una orden suficiente")
    now = time.monotonic()
    key = "voice-text"
    bucket = rate_buckets[key]
    while bucket and now - bucket[0] > 60:
        bucket.popleft()
    if len(bucket) >= int(os.getenv("VOICE_RATE_LIMIT_PER_MINUTE", "10")):
        raise HTTPException(429, "Límite de interpretaciones alcanzado; espera un minuto")
    bucket.append(now)
    commands = await get_active_commands(body.vehicle_id)
    if not commands:
        raise HTTPException(409, "El vehículo no tiene comandos activos en su catálogo")
    provider_fn = gemini_provider if body.provider == "gemini" else groq_provider
    key_name = "GEMINI_API_KEY" if body.provider == "gemini" else "GROQ_API_KEY"
    if not os.getenv(key_name):
        raise HTTPException(503, f"Configura {key_name} solo en el servidor auxiliar")
    try:
        raw = await provider_fn.interpret_text(transcript, commands)
    except Exception as exc:
        provider_status = getattr(exc, "status_code", None) or getattr(exc, "code", None)
        response = getattr(exc, "response", None)
        provider_status = provider_status or getattr(response, "status_code", None)
        if str(provider_status) == "429":
            raise HTTPException(429, "El proveedor alcanzó su cuota; no se cambiará a un plan de pago") from exc
        raise HTTPException(502, "El proveedor de IA no pudo interpretar el texto reconocido") from exc
    # La validación siempre usa exactamente el texto recibido del navegador, no una reformulación del modelo.
    raw["transcripcion"] = transcript
    return validate_proposal(raw, commands, int(os.getenv("MAX_COMMAND_DURATION_MS", "3000")))
