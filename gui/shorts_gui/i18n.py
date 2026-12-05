"""User-interface language (Korean by default, English, Simplified Chinese).

UI text is written in Korean directly in the code and wrapped in ``tr()``;
``translations.py`` maps each Korean text to English and Chinese. A test
checks that every ``tr()`` text has both translations with the same
``{placeholders}``.

    tr("댄서 {n}명", n=3)    # -> "3 dancers" when English is selected
    LABELS = [N_("그룹샷")]  # mark now, translate later with tr(LABELS[0])
"""

from __future__ import annotations

import logging

from .translations import CATALOGS

logger = logging.getLogger(__name__)

LANGUAGES: dict[str, str] = {
    "ko": "한국어",
    "en": "English",
    "zh": "简体中文",
}
DEFAULT_LANGUAGE = "ko"
# Qt's own translations (standard buttons, file dialogs) per language
_QT_LOCALES = {"ko": "ko", "en": "en", "zh": "zh_CN"}

_language = DEFAULT_LANGUAGE
_qt_translators: list = []


def language() -> str:
    return _language


def set_language(code: str) -> None:
    global _language
    _language = code if code in LANGUAGES else DEFAULT_LANGUAGE


def tr(text: str, **kwargs: object) -> str:
    """Translate a Korean UI text into the current language."""
    if _language != "ko":
        text = CATALOGS[_language].get(text, text)
    return text.format(**kwargs) if kwargs else text


def N_(text: str) -> str:  # noqa: N802 - gettext convention
    """Mark ``text`` for translation without translating it yet."""
    return text


def install_qt_translations(app) -> None:
    """Load Qt's translations for standard dialogs/buttons, if available."""
    from PySide6.QtCore import QLibraryInfo, QLocale, QTranslator

    for t in _qt_translators:
        app.removeTranslator(t)
    _qt_translators.clear()
    locale = QLocale(_QT_LOCALES[_language])
    QLocale.setDefault(locale)
    path = QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)
    translator = QTranslator(app)
    if translator.load(locale, "qtbase", "_", path):
        app.installTranslator(translator)
        _qt_translators.append(translator)
    else:
        logger.debug(f"No Qt translations for {_language} in {path}")


def ui_font_family() -> str | None:
    """Windows' default UI font has no Korean/Chinese glyph coverage tuned
    for UI text; pick the system font made for the language."""
    import sys

    if sys.platform != "win32":
        return None
    return {"ko": "Malgun Gothic", "zh": "Microsoft YaHei UI"}.get(_language, "Segoe UI")
