import pytest

from ciekit.cli import is_verify_mode, parse_args


def test_single_p7m_opens_verify():
    files, mode = parse_args(["doc.pdf.p7m"])
    assert is_verify_mode(files, mode)


def test_sign_flag_overrides_p7m():
    files, mode = parse_args(["--sign", "doc.pdf.p7m"])
    assert not is_verify_mode(files, mode)


def test_verify_flag_on_pdf():
    files, mode = parse_args(["--verify", "doc.pdf"])
    assert is_verify_mode(files, mode)


def test_verify_requires_one_file():
    with pytest.raises(SystemExit):
        parse_args(["--verify", "a.pdf", "b.pdf"])


def test_unknown_option_is_rejected():
    with pytest.raises(SystemExit):
        parse_args(["--verfy", "a.pdf"])
