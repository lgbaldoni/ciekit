from datetime import date

import pytest

from ciekit.core.mrz import extract_mrz, format_yymmdd, parse_dg1

MRZ = (
    "C<ITACA00000AA4<<<<<<<<<<<<<<<"
    "8001014M3001015ITA<<<<<<<<<<<6"
    "ROSSI<<MARIO<<<<<<<<<<<<<<<<<<"
)
# Le intestazioni 0x61, 0x5F e 0x5A sono ASCII stampabili: il parser deve usare il TLV.
DG1 = bytes([0x61, 0x5D, 0x5F, 0x1F, 0x5A]) + MRZ.encode()


def test_extract_mrz_from_tlv():
    assert extract_mrz(DG1) == MRZ


def test_extract_mrz_long_form_length():
    assert extract_mrz(bytes([0x61, 0x5E, 0x5F, 0x1F, 0x81, 0x5A]) + MRZ.encode()) == MRZ


def test_extract_mrz_rejects_missing_tag():
    with pytest.raises(ValueError):
        extract_mrz(MRZ.encode())


def test_parse_dg1():
    data = parse_dg1(DG1, today=date(2026, 12, 17))
    assert data.lines == (MRZ[:30], MRZ[30:60], MRZ[60:])
    assert data.birth_date == "01/01/1980"
    assert data.sex == "M"
    assert data.expiry_date == "01/01/2030"
    assert data.nationality == "ITA"


@pytest.mark.parametrize(
    ("raw", "expected"),
    [("280101", "01/01/1928"), ("260101", "01/01/2026"), ("050101", "01/01/2005")],
)
def test_birth_century_never_in_future(raw, expected):
    assert format_yymmdd(raw, past=True, today=date(2026, 12, 17)) == expected


def test_expiry_is_always_2000s():
    assert format_yymmdd("350101", past=False, today=date(2026, 12, 17)) == "01/01/2035"
