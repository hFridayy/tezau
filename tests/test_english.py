"""English -> Kazakh: detection of English left in the answer, terms, the glossary, and the pipeline.
The sentences are invented; the patterns are the ones the Russian rules were tuned on."""
import pytest

from tezau.engine import PageTranslator, detect_problems, is_bad, looks_untranslated, translate_document
from tezau.glossary import Glossary, extract_terms, stem
from tezau.languages import ENGLISH, RUSSIAN, detect, get_language
from tezau.memory import Store

# (English source, model output, expected problems)
CASES = [
    # --- real problems --------------------------------------------------------------------------
    pytest.param("After any rule is updated, the system must recalculate the schedule and notify staff.",
                 "After any rule is updated, the system must recalculate the schedule and notify staff.",
                 ["untranslated"], id="left completely in English"),
    pytest.param("After any rule is updated, the system must recalculate the schedule and notify staff.",
                 "Кез келген ереже жаңартылғаннан кейін the system must recalculate кестені.",
                 ["half_translated"], id="half English"),
    pytest.param("The contract enters into force upon signature by both parties and remains valid.",
                 "Договор вступает в силу с момента подписания обеими сторонами и остается.",
                 ["untranslated"], id="answered in Russian instead of Kazakh"),
    pytest.param("Access settings", "Access settings", ["untranslated"], id="short line, ordinary words kept"),
    pytest.param("● available resources", "● available ресурстар", ["half_translated"], id="short line, half English"),
    pytest.param("The employee must not have access to the archive.",
                 "Қызметкердің мұрағатқа кіругe рұқсаты болмауы тиіс.", ["mixed_script"], id="Latin e in Kazakh"),
    # --- correct translations: must NOT be flagged ---------------------------------------------
    pytest.param("Booking data for the meeting room must be shown in the Reports section.",
                 "Келіссөз бөлмесін брондау туралы деректер «Есептер» бөлімінде көрсетілуі тиіс.", [], id="good"),
    pytest.param("Logo: upload an image in PNG or SVG format;",
                 "Логотип: PNG немесе SVG форматындағы суретті жүктеу;", [], id="Latin file formats"),
    pytest.param("The user can export data to Microsoft Excel and Google Sheets via the API.",
                 "Пайдаланушы деректерді API арқылы Microsoft Excel және Google Sheets қолданбаларына экспорттай алады.",
                 [], id="product names"),
    pytest.param("Send it by e-mail or upload it online.", "Оны e-mail арқылы жіберіңіз немесе online жүктеңіз.",
                 [], id="words Kazakh borrows from English"),
    pytest.param("Microsoft Office 365", "Microsoft Office 365", ["unchanged"], id="a name: a note, not an error"),
    pytest.param("Zoom", "Zoom", ["unchanged"], id="one name"),
]


@pytest.mark.parametrize("source, translation, expected", CASES)
def test_english_cases(source, translation, expected):
    assert sorted(detect_problems(source, translation, "en")) == sorted(expected)


def test_names_are_notes_not_errors():
    assert not is_bad("Microsoft Teams", "Microsoft Teams", ENGLISH)
    assert is_bad("Access settings", "Access settings", ENGLISH)


def test_looks_untranslated_english():
    assert looks_untranslated("Supply of goods contract", "Supply of goods contract", "en")
    assert not looks_untranslated("Supply of goods contract", "Тауар жеткізу шарты", "en")
    assert not looks_untranslated("Microsoft Office 365", "Microsoft Office 365", "en")


def test_which_paragraphs_need_translation():
    assert ENGLISH.needs_translation("Supply contract") and not ENGLISH.needs_translation("12.5 %")
    assert not ENGLISH.needs_translation("Договор поставки")
    assert RUSSIAN.needs_translation("Договор поставки") and not RUSSIAN.needs_translation("Supply contract")


def test_language_names_and_detection():
    assert get_language("English") is get_language("en") is ENGLISH
    assert get_language(None) is RUSSIAN  # the default stays Russian
    with pytest.raises(ValueError):
        get_language("de")
    assert detect(["Договор поставки, см. API и PNG"]) is RUSSIAN
    assert detect(["The supply contract, see «Договор»"]) is ENGLISH


# ------------------------------------------------------------------ terms and glossary

def test_english_stem_groups_plurals():
    assert stem("contract", "en") == stem("contracts", "en") == stem("contract's", "en")
    assert stem("category", "en") == stem("categories", "en")
    assert stem("status", "en") == "status" and stem("process", "en") == "process"


def test_extract_english_terms():
    paragraphs = ["The supply contract is signed.", "Terms of the supply contracts.",
                  "Under the supply contract the buyer pays.", "The supply contract is valid."] * 2
    terms = extract_terms(paragraphs, max_terms=5, lang="en")
    assert "supply contract" in terms
    assert not {"the", "is", "of"} & set(terms)


def test_english_glossary_matches_plurals_not_prefixes():
    g = Glossary({"field": "өріс", "supply contract": "жеткізу шарты"}, "en")
    assert g.for_text("Fill in the fields") == [("field", "өріс")]
    assert g.for_text("A fielder") == []
    assert g.for_text("Terms of the supply contracts") == [("supply contract", "жеткізу шарты")]


def test_each_source_language_has_its_own_memory_and_terms(tmp_path):
    db = str(tmp_path / "t.db")
    ru, en = Store(db, RUSSIAN.store_lang), Store(db, ENGLISH.store_lang)
    ru.term_put("договор", "шарт")
    en.term_put("contract", "келісімшарт")
    assert ru.terms() == {"договор": ("шарт", "agreed")}
    assert en.terms() == {"contract": ("келісімшарт", "agreed")}
    en.tm_put_many([("Supply contract", "Жеткізу шарты", "x")])
    assert ru.tm_get_many(["Supply contract"]) == {}
    assert en.tm_get_many(["Supply contract"]) == {"Supply contract": "Жеткізу шарты"}


# ------------------------------------------------------------------ the pipeline

def test_prompt_names_english(make_provider):
    assert "from English to Kazakh" in PageTranslator(make_provider(), "en").system


def test_english_document_end_to_end(make_docx, make_provider, tmp_path):
    from tezau.docx_io import iter_paragraphs, open_document
    src = make_docx(["Supply contract.", "Договор поставки.", "12.5"])
    out = str(tmp_path / "out.docx")
    provider = make_provider()
    r = translate_document(src, out, [provider], lang="en")
    texts = [p.text for p in iter_paragraphs(open_document(out))]
    assert texts == ["[қаз] Supply contract.", "Договор поставки.", "12.5"]  # only the English paragraph
    assert r.paragraphs == 1
