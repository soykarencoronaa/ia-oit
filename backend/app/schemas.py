from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt, StrictStr


class VoiceProposal(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    valido: StrictBool
    transcripcion: Annotated[StrictStr, Field(max_length=500)]
    codigo: StrictInt | None
    duracion_ms: Annotated[StrictInt, Field(ge=0, le=3000)] | None


class VoiceTextRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    vehicle_id: Annotated[StrictInt, Field(gt=0)]
    provider: Annotated[StrictStr, Field(pattern="^(gemini|groq)$")]
    transcripcion: Annotated[StrictStr, Field(min_length=2, max_length=500)]
