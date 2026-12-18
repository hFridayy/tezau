"""Source languages: what is specific to translating FROM Russian or FROM English into Kazakh.

The target is always Kazakh, so everything about the output (Kazakh-only letters, Latin
look-alikes, the Kazakh plural) lives with the code that checks it. A source language only
knows its own text:

- which paragraphs need translating at all (Russian: any Cyrillic; English: any Latin word)
- how to tell that the model left source text in its answer (untranslated, half-translated)
- how to find key terms: the word pattern, stop words, a rough stem, verbs to skip
- roughly how many characters make one token, for cost estimates
"""
import re

CYRILLIC = re.compile(r"[А-Яа-яЁёӘәҒғҚқҢңӨөҰұҮүҺһІі]")
LATIN_WORD = re.compile(r"[A-Za-z]{2,}")


class SourceLanguage:
    code = ""
    name = ""
    store_lang = ""          # the 'lang' column in the memory database
    word = re.compile("")    # a word, for term extraction and glossary matching
    stopwords = frozenset()  # words that are never terms on their own
    function_words = frozenset()  # short words that never appear in Kazakh: two of them = source text left in
    chars_per_token = 3.0    # source text
    out_chars_per_token = 2.5  # the Kazakh translation, per source character

    def __repr__(self) -> str:
        return f"<{self.name}>"

    def needs_translation(self, text: str) -> bool:
        raise NotImplementedError

    def is_source_word(self, word: str) -> bool:
        """A lower-case word written in this language's alphabet and not a Kazakh word."""
        raise NotImplementedError

    def telltale(self, word: str) -> bool:
        """A word copied from the source that proves the sentence was left in the source language
        (shared loanwords and names copied unchanged are fine). `word` keeps its original case."""
        raise NotImplementedError

    def left_in_source(self, source: str, output: str) -> bool:
        """The whole answer (normalized) is still in the source language."""
        raise NotImplementedError

    def unchanged_is_note(self, copied: list) -> bool:
        """A short line copied unchanged: a note to confirm (usually a loanword or a name)
        rather than an error? `copied` are the copied words in their original case."""
        return True

    def stem(self, word: str) -> str:
        return word.lower()

    def is_verb_like(self, word: str) -> bool:
        return False


class Russian(SourceLanguage):
    code, name = "ru", "Russian"
    store_lang = "kk"  # databases from before English was added use "kk" for Russian -> Kazakh
    word = re.compile(r"[А-Яа-яЁё]+(?:-[А-Яа-яЁё]+)?")
    stopwords = frozenset("""
    а без более бы был была были было быть в вам вас весь во вот все всего всех вы где да даже для до его
    ее ей если есть еще же за и из или им их к как ко когда кто ли либо между мне может мы на над
    не него нее нет ни них но о об однако он она они оно от по под при про с со так также такой там
    те тем то того тоже той только том ты у уже хотя чем через что чтобы эта эти это этого этой этом
    этот является являются которые который которая которое которых которым настоящего настоящий
    настоящей данный данной данного иные иных случае случаях соответствии согласно течение также
    должен должна должно должны после перед каждый каждая каждое каждого каждой каждом один одна одно
    одного одной одном отдельно автоматически соответствующий соответствующая соответствующие
    соответствующими соответствующих необходимо возможность возможно можно нужно должна иметь
    быть будет будут были время раз всегда сразу далее ниже выше например любой любого других другой
    """.split())
    function_words = frozenset("""и в на для по как что при с из к до или его их если после только также
    должен должна должно должны является являются который которая которые которых чтобы""".split())
    # grammatical endings that Kazakh words (and shared loanwords like "принтер") do not have
    endings = ("ого", "его", "ому", "ему", "ыми", "ими", "ых", "их", "ется", "ются", "ается", "яется",
               "ует", "ание", "ения", "ение", "ости", "ость", "ией", "ями", "ами", "ую", "ая", "яя",
               "ое", "ые", "ий", "ый", "ой")
    # noun and adjective endings, longest first, for stems
    case_endings = sorted("""иями иях ией ием иям ами ями ого его ому ему ыми ими ых их ии ах ях ов ев ей ий ый ой
    ая яя ое ее ые ие ую юю ом ем ам ям ия ию а я о е ы и у ю ь""".split(), key=len, reverse=True)
    # terms are nouns and noun phrases, so phrases with verbs are skipped
    verb_endings = ("ть", "ться", "тся", "ется", "ются", "ает", "яет", "ует", "ают", "яют", "уют")
    _letters = re.compile(r"[А-Яа-яЁё]")
    _kazakh_only = set("әғқңөұүһіӘҒҚҢӨҰҮҺІ")

    def needs_translation(self, text):
        return bool(self._letters.search(text))

    def is_source_word(self, word):
        return not self._kazakh_only.intersection(word) and re.search(r"[а-яё]", word) is not None

    def telltale(self, word):
        return word.lower().endswith(self.endings)

    def left_in_source(self, source, output):
        return output == source and len(source.split()) >= 3

    def stem(self, word):
        """Drop the case ending, so 'договор', 'договора', 'договору' -> 'договор'."""
        w = word.lower().replace("ё", "е")
        for ending in self.case_endings:
            if w.endswith(ending) and len(w) - len(ending) >= 3:
                return w[:-len(ending)]
        return w

    def is_verb_like(self, word):
        return len(word) > 4 and word.endswith(self.verb_endings)


class English(SourceLanguage):
    code, name = "en", "English"
    store_lang = "en-kk"
    word = re.compile(r"[A-Za-z]+(?:-[A-Za-z]+)?")
    stopwords = frozenset("""
    a about above after again all also am an and any are as at be been before being below between both but
    by can cannot could did do does doing down during each either else etc every few for from further had
    has have having he her here hers him his how however if in into is it its itself just may me might
    more most must my no nor not now of off on once only or other our out over own per same shall she
    should so some such than that the their them then there these they this those through thus to too
    under until up upon us very via was we were what when where whether which while who whom why will
    with within without would yes yet you your new used using based following given each required
    necessary possible available automatically also other another always already
    """.split())
    # words Kazakh never uses: two of them outside «quotes» = English left in the text
    function_words = frozenset("""the of and to in for with on is are be by from that this which
    must should will can not or as at an it its into than then there these those""".split())
    chars_per_token = 4.0
    out_chars_per_token = 2.2  # Kazakh is longer than English and uses more tokens per character
    _irregular = {"criteria": "criterion", "data": "data", "analyses": "analysis", "indices": "index",
                  "matrices": "matrix", "people": "person", "children": "child"}

    def needs_translation(self, text):
        return bool(LATIN_WORD.search(text))

    def is_source_word(self, word):
        return CYRILLIC.search(word) is None and re.search(r"[a-z]", word) is not None

    def telltale(self, word):
        return word.islower()  # proper names and acronyms (Microsoft, API, PNG) are fine to keep

    def left_in_source(self, source, output):
        """Three or more words without a single Cyrillic letter, and some of them ordinary
        lower-case English words: names and codes alone ('Microsoft Office 365') are fine."""
        return (len(output.split()) >= 3 and not CYRILLIC.search(output)
                and re.search(r"\b[a-z]{3,}\b", output) is not None)

    def unchanged_is_note(self, copied):
        return not any(w.islower() for w in copied)  # 'Zoom' may stay, 'Access settings' may not

    def stem(self, word):
        """Drop the plural and possessive, so 'contract', 'contracts', "contract's" -> 'contract'."""
        w = word.lower().removesuffix("'s").removesuffix("’s")
        if w in self._irregular:
            return self._irregular[w]
        if len(w) > 4 and w.endswith("ies"):
            return w[:-3] + "y"
        if len(w) > 4 and w.endswith(("sses", "shes", "ches", "xes", "zes")):
            return w[:-2]
        if len(w) > 3 and w.endswith("s") and not w.endswith(("ss", "us", "is")):
            return w[:-1]
        return w


RUSSIAN, ENGLISH = Russian(), English()
LANGUAGES = {"ru": RUSSIAN, "en": ENGLISH}
NAMES = {"russian": "ru", "english": "en"}


def get_language(code) -> SourceLanguage:
    """'ru', 'en', 'Russian', 'English' or a SourceLanguage -> SourceLanguage."""
    if isinstance(code, SourceLanguage):
        return code
    key = str(code or "ru").strip().lower()
    key = NAMES.get(key, key)
    if key not in LANGUAGES:
        raise ValueError(f"Unknown source language {code!r}: use one of {', '.join(LANGUAGES)}")
    return LANGUAGES[key]


def detect(texts: list) -> SourceLanguage:
    """The source language of a document: Russian if it has more Cyrillic than Latin letters."""
    text = " ".join(texts)
    cyrillic = len(re.findall(r"[А-Яа-яЁё]", text))
    latin = len(re.findall(r"[A-Za-z]", text))
    return RUSSIAN if cyrillic >= latin else ENGLISH
