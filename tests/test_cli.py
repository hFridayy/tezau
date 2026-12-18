"""The `tezau` command, run the way a user runs it (with the fake provider)."""
import json

from tezau.cli import main
from tezau.docx_io import iter_paragraphs, open_document


def test_dry_run_translate_and_check(make_docx, tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)  # reports are written to ./results
    src = make_docx(["Договор поставки товара.", "Пункт второй договора поставки."])
    out = str(tmp_path / "out.docx")

    assert main(["translate", src, out, "--providers", "fake"]) == 0
    assert [p.text for p in iter_paragraphs(open_document(out))][0] == "[қаз] Договор поставки товара."
    assert not (tmp_path / "tezau.db").exists()  # dry runs never touch the memory

    assert main(["eval", "check", src, out]) == 0
    report = json.loads(next((tmp_path / "results").glob("check_*.json")).read_text(encoding="utf-8"))
    assert report["checked"] == 2 and report["pass_rate"] == 100.0


def test_terms_set_and_list(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert main(["terms", "set", "заявки", "өтінімдер"]) == 0
    assert main(["terms", "list"]) == 0
    assert "өтінімдер" in capsys.readouterr().out


def test_escalate_needs_a_listed_provider(make_docx, tmp_path, monkeypatch):
    import pytest
    monkeypatch.chdir(tmp_path)
    src = make_docx(["Договор поставки товара."])
    with pytest.raises(SystemExit, match="not in --providers"):
        main(["translate", src, str(tmp_path / "o.docx"), "--providers", "fake", "--escalate", "claude=x"])
    assert main(["translate", src, str(tmp_path / "o.docx"), "--providers", "fake",
                 "--escalate", "fake=strong"]) == 0


def test_english_terms_are_kept_apart(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert main(["terms", "set", "contract", "келісімшарт", "--from", "en"]) == 0
    assert main(["terms", "set", "договор", "шарт"]) == 0
    capsys.readouterr()
    assert main(["terms", "list", "--from", "en"]) == 0
    out = capsys.readouterr().out
    assert "келісімшарт" in out and "договор" not in out


def test_english_document_is_detected(make_docx, tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    src = make_docx(["The supply contract is signed.", "Terms of the supply contract."])
    assert main(["estimate", src]) == 0
    assert "(English)" in capsys.readouterr().out
    out = str(tmp_path / "out.docx")
    assert main(["translate", src, out, "--providers", "fake"]) == 0
    assert "from English" in capsys.readouterr().out
