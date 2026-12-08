import pytest
from fastapi import HTTPException

from app.schemas import VoiceProposal
from app.validation import validate_proposal

CATALOG = [
    {"id_comando": 12, "nombre": "Avanzar", "codigo": 0, "activo": True},
    {"id_comando": 13, "nombre": "Retroceder", "codigo": 2, "activo": True},
]


def proposal(transcript="avanza", code=0, duration=700, valid=True):
    return {"valido": valid, "transcripcion": transcript, "codigo": code, "duracion_ms": duration}


def test_accepts_only_code_in_active_catalog_and_caps_duration():
    result = validate_proposal(proposal(duration=2500), CATALOG, 1500)
    assert result == VoiceProposal(valido=True, transcripcion="avanza", codigo=0, duracion_ms=1500)


def test_accepts_clear_synonym_only_when_catalog_contains_same_action():
    result = validate_proposal(proposal(transcript="muévete hacia adelante", code=0), CATALOG, 3000)
    assert result.valido is True


@pytest.mark.parametrize("transcript", ["", "silencio", "no avances", "avanza y gira", "detén"])
def test_rejects_silence_negation_and_multiple_commands(transcript):
    result = validate_proposal(proposal(transcript=transcript), CATALOG, 3000)
    assert result.valido is False and result.codigo is None


def test_rejects_unknown_code():
    result = validate_proposal(proposal(code=999), CATALOG, 3000)
    assert result.valido is False and result.codigo is None


@pytest.mark.parametrize("transcript", ["ruido de fondo", "algo así como avanzar", "avanza y gira a la derecha"])
def test_rejects_noise_uncertainty_or_multiple_actions(transcript):
    result = validate_proposal(proposal(transcript=transcript), CATALOG, 3000)
    assert result.valido is False and result.codigo is None


def test_rejects_code_that_does_not_match_recognized_action():
    result = validate_proposal(proposal(transcript="retrocede", code=0), CATALOG, 3000)
    assert result.valido is False and result.codigo is None


def test_rejects_extra_or_wrong_typed_model_fields():
    with pytest.raises(HTTPException):
        validate_proposal({**proposal(), "route": "/danger"}, CATALOG, 3000)
    with pytest.raises(HTTPException):
        validate_proposal(proposal(code="0"), CATALOG, 3000)
