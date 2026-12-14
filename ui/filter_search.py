"""Shared tool metadata and filter search vocabulary."""

import json
import re
import unicodedata
from functools import cache

from ._paths import PLUGIN_ROOT


ALIAS_LOCALES = ("en", "es", "pt")


@cache
def processing_reference():
    """Index authored Processing metadata by stable algorithm ID."""
    path = PLUGIN_ROOT / "ui/tool_reference_data.json"
    tools = json.loads(path.read_text(encoding="utf-8"))["tools"]
    return {tool["algorithm_id"]: tool for tool in tools.values() if "algorithm_id" in tool}


def strip_accents(text):
    return "".join(
        char for char in unicodedata.normalize("NFD", text)
        if not unicodedata.combining(char)
    )


def processing_tags(algorithm_id):
    """Return the authored terms and accentless variants for native QGIS search."""
    aliases = processing_reference().get(algorithm_id, {}).get("aliases", {})
    terms = [term for locale in ALIAS_LOCALES for term in aliases.get(locale, ())]
    return list(dict.fromkeys(terms + [strip_accents(term) for term in terms]))


def search_words(text):
    return re.findall(r"[^\W_]+", strip_accents(text.casefold()))


def filter_search_index(algorithm_id, locale, *labels):
    """Index picker labels and aliases in the active language and in English."""
    reference = processing_reference().get(algorithm_id, {})
    aliases = reference.get("aliases", {})
    terms = [algorithm_id, reference.get("en", {}).get("name", ""), *labels]
    for code in dict.fromkeys((locale, "en")):
        terms.extend(aliases.get(code, ()))
    return frozenset(search_words(" ".join(terms)))


def matches_filter(query_words, indexed_words):
    """Match every query word and keep short abbreviations as whole tokens."""
    return all(
        word in indexed_words if len(word) <= 3
        else any(word in token for token in indexed_words)
        for word in query_words
    )
