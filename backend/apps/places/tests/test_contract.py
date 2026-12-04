import json
from pathlib import Path

import pytest

from apps.places.rules import ATTRIBUTION, MAX_TEXT_LENGTH, MIN_TEXT_LENGTH

PATH = "/api/v1/public/municipalities/"
VERSIONED_SPEC = Path(__file__).resolve().parents[3] / "openapi.json"


@pytest.fixture(scope="module")
def operation():
    spec = json.loads(VERSIONED_SPEC.read_text())
    return spec["paths"][PATH]["get"]


def test_the_versioned_contract_names_the_operation_and_its_tag(operation):
    assert operation["operationId"] == "listMunicipalitySuggestions"
    assert operation["tags"] == ["public"]


def test_the_versioned_contract_carries_the_attribution(operation):
    assert ATTRIBUTION in operation["description"]


def test_the_versioned_contract_documents_the_error_responses(operation):
    for status in ("400", "405", "429"):
        schema = operation["responses"][status]["content"]["application/json"]["schema"]
        assert schema == {"$ref": "#/components/schemas/ApiError"}


def test_the_versioned_contract_publishes_the_limits_of_q(operation):
    (parameter,) = [item for item in operation["parameters"] if item["name"] == "q"]

    assert parameter["in"] == "query"
    assert parameter["required"] is True
    assert parameter["schema"]["minLength"] == MIN_TEXT_LENGTH
    assert parameter["schema"]["maxLength"] == MAX_TEXT_LENGTH
