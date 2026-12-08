import os

import httpx
from fastapi import HTTPException


async def get_active_commands(vehicle_id: int) -> list[dict]:
    base = os.getenv("API_BASE_URL", "").rstrip("/")
    if not base:
        raise HTTPException(503, "API_BASE_URL no está configurada")
    headers = {"Accept": "application/json"}
    token = os.getenv("API_BEARER_TOKEN", "").strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    try:
        async with httpx.AsyncClient(timeout=float(os.getenv("API_TIMEOUT_SECONDS", "8"))) as client:
            response = await client.get(f"{base}/api/vehiculos/{vehicle_id}/comandos", headers=headers)
            response.raise_for_status()
            data = response.json()
    except httpx.HTTPStatusError as exc:
        raise HTTPException(502, f"La API IoT respondió HTTP {exc.response.status_code} al consultar comandos") from exc
    except (httpx.HTTPError, ValueError) as exc:
        raise HTTPException(502, "No se pudo consultar el catálogo activo de la API IoT") from exc
    if not isinstance(data, list):
        raise HTTPException(502, "La respuesta de comandos no es la lista esperada")
    return [row for row in data if isinstance(row, dict) and row.get("activo") in (True, 1, "1")]
