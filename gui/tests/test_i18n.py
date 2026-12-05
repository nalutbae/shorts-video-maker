"""Every UI text is translated, guides exist in every language."""

import ast
import re
import string
from pathlib import Path

import pytest

from shorts_gui import i18n
from shorts_gui.translations import CATALOGS

PKG = Path(__file__).resolve().parent.parent / "shorts_gui"
HELP = Path(__file__).resolve().parent.parent / "assets" / "help"
HANGUL = re.compile("[가-힣]")


def _modules():
    return [p for p in sorted(PKG.glob("*.py")) if p.name != "translations.py"]


def _marked_texts():
    """(text, file) of every tr("...") / N_("...") literal."""
    found = []
    for path in _modules():
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and node.func.id in ("tr", "N_")
                and node.args
                and isinstance(node.args[0], ast.Constant)
            ):
                found.append((node.args[0].value, path.name))
    return found


def _fields(text):
    return {f for _, f, _, _ in string.Formatter().parse(text) if f}


def test_marked_texts_exist():
    assert len({t for t, _ in _marked_texts()}) > 150


@pytest.mark.parametrize("lang", ["en", "zh"])
def test_every_text_is_translated_with_same_placeholders(lang):
    catalog = CATALOGS[lang]
    missing = sorted({t for t, _ in _marked_texts() if t not in catalog})
    assert not missing, f"missing {lang} translations: {missing}"
    for text, _ in _marked_texts():
        assert _fields(catalog[text]) == _fields(text), text


@pytest.mark.parametrize("lang", ["en", "zh"])
def test_no_unused_translations(lang):
    used = {t for t, _ in _marked_texts()}
    assert not sorted(set(CATALOGS[lang]) - used)


@pytest.mark.parametrize("lang", ["ko", "en", "zh"])
def test_texts_with_placeholders_format(lang):
    i18n.set_language(lang)
    for text, _ in _marked_texts():
        fields = _fields(text)
        if fields:
            out = i18n.tr(text, **dict.fromkeys(fields, 1.0))
            assert "{" not in out


def test_no_korean_text_outside_tr():
    """A Korean literal that is not wrapped in tr()/N_() would stay Korean."""
    allowed = {"한국어"}  # language names are shown in their own language
    offenders = []
    for path in _modules():
        tree = ast.parse(path.read_text(encoding="utf-8"))
        marked = set()
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and node.func.id in ("tr", "N_")
                and node.args
            ):
                marked.add(id(node.args[0]))
            if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                doc = node.body[0] if node.body else None
                if isinstance(doc, ast.Expr) and isinstance(doc.value, ast.Constant):
                    marked.add(id(doc.value))  # docstrings are not UI text
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Constant)
                and isinstance(node.value, str)
                and HANGUL.search(node.value)
                and id(node) not in marked
                and node.value not in allowed
            ):
                offenders.append(f"{path.name}:{node.lineno}: {node.value[:40]}")
    assert not offenders, offenders


def test_tr_switches_language():
    assert i18n.tr("취소") == "취소"
    i18n.set_language("en")
    assert i18n.tr("취소") == "Cancel"
    i18n.set_language("zh")
    assert i18n.tr("취소") == "取消"
    i18n.set_language("xx")  # unknown -> default
    assert i18n.language() == "ko"


def _anchors(path):
    return re.findall(r'<a name="([^"]+)">', path.read_text(encoding="utf-8"))


def test_guides_exist_with_the_same_chapters():
    ko = _anchors(HELP / "guide_ko.html")
    assert len(ko) >= 15
    for lang in ("en", "zh"):
        assert _anchors(HELP / f"guide_{lang}.html") == ko
    for lang in ("ko", "en", "zh"):
        text = (HELP / f"guide_{lang}.html").read_text(encoding="utf-8")
        links = set(re.findall(r'href="#([^"]+)"', text))
        assert links <= set(ko), f"broken links in {lang}: {links - set(ko)}"
        assert "nalutbae@gmail.com" in text and "nalutbae" in text


def test_guides_quote_the_real_defaults():
    """The option tables state default values; keep them true."""
    import sys

    sys.path.insert(0, str(PKG.parent.parent / "cli"))
    from src.app_options import RunOptions

    o = RunOptions()
    expected = [
        f"{o.padding_ratio}",
        f"{o.zoom_factor}",
        f"{o.smoothing}",
        f"{o.zoom_smoothing}",
        f"{round(o.min_coverage * 100)}%",
        f"{o.imgsz}",
        f"{o.crf}",
        o.preset,
        o.model,
    ]
    for lang in ("ko", "en", "zh"):
        text = (HELP / f"guide_{lang}.html").read_text(encoding="utf-8")
        for value in expected:
            assert value in text, (lang, value)
