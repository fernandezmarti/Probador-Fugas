import pytest

from leak_tester.data_matrix import DataMatrix


@pytest.mark.parametrize("separator", ["", "\x1d"])
def test_compact_lot_can_contain_date_identifiers(separator):
    scan = DataMatrix.parse(f"]d2010773090802129810A1117{separator}1126121817291218")
    assert scan == DataMatrix.parse("(01)07730908021298(10)A1117(11)261218(17)291218")


@pytest.mark.parametrize("code", [
    "0107730908021298101126121817291218",
    "01077309080212981026-093112612181729121",
    "01077309080212981026-093112612181729121821ABC",
])
def test_incomplete_or_unknown_compact_format(code):
    with pytest.raises(ValueError):
        DataMatrix.parse(code)
