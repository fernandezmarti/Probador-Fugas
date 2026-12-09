import json
from importlib.resources import files

import pytest

from leak_tester.inspection import load_check_list, parse_check_list


def test_demo_sequence_is_loaded_in_document_order():
    checklist = load_check_list("probes", "BA-A-SEMI")
    assert checklist.version == "0.2-demo"
    assert [check.id for check in checklist.checks] == ["PROBE-001", "PROBE-002", "PROBE-003"]


@pytest.mark.parametrize("field, value", [
    ("id", "PROBE-002"),
    ("image", "../probe_001.png"),
    ("image", r"subdirectory\probe_001.png"),
    ("instruction", ""),
    ("model", "BA-UNKNOWN"),
    ("acceptance", "W" * 101),
])
def test_invalid_control_fields_are_rejected(field, value):
    resource = files("leak_tester").joinpath("assets").joinpath("checks").joinpath("probes.json")
    data = json.loads(resource.read_text(encoding="utf-8"))
    data["checks"][0][field] = value
    with pytest.raises(ValueError):
        parse_check_list(data, "probes")
