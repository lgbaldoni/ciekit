from pathlib import Path

from ciekit.core.formats import CADES, PADES, XADES, guess_format, plan_outputs, unsupported_inputs


def test_lib_types_match_cie_sign():
    # cie_sign() riconosce solo "pdf" e "xml"; ogni altro valore produce una busta p7m.
    assert (CADES.lib_type, PADES.lib_type, XADES.lib_type) == ("p7m", "pdf", "xml")


def test_guess_format():
    assert guess_format(["a.PDF", "b.pdf"]) is PADES
    assert guess_format(["a.xml"]) is XADES
    assert guess_format(["a.pdf", "b.xml"]) is CADES


def test_unsupported_inputs():
    assert unsupported_inputs(["a.pdf", "b.docx"], PADES) == ["b.docx"]
    assert unsupported_inputs(["a.pdf", "b.docx"], CADES) == []


def test_outputs_next_to_inputs():
    assert plan_outputs(["/d/a.pdf"], CADES) == [Path("/d/a.pdf.p7m")]
    assert plan_outputs(["/d/a.pdf"], PADES) == [Path("/d/a_signed.pdf")]
    assert plan_outputs(["/d/a.xml"], XADES) == [Path("/d/a_signed.xml")]


def test_same_name_in_batch_does_not_collide():
    out = plan_outputs(["/x/a.pdf", "/y/a.pdf", "/z/a.pdf"], PADES, Path("/out"))
    assert out == [Path("/out/a_signed.pdf"), Path("/out/a_signed (2).pdf"), Path("/out/a_signed (3).pdf")]


def test_output_never_overwrites_another_input():
    out = plan_outputs(["/d/a.pdf", "/d/a_signed.pdf"], PADES)
    assert out[0] != Path("/d/a_signed.pdf")
    assert len(set(out)) == 2
