"""Keep optional parameter annotations owned by QGIS, preserving fallback notes."""

import json
import re


FILTER_LINEAGE = "TerraWorkbench/filterLineage"


def filter_result_name(source_name, steps, previous=None):
    """Return a compact layer name and the complete filter lineage."""
    previous = previous or {}
    # A source that still has its generated name extends the visible chain; a renamed
    # source becomes the new base. Every operator applied since the base is shown.
    automatic = previous.get("generated_name") == source_name
    base = previous["base"] if automatic else source_name
    shown = [*(previous.get("shown", previous.get("steps", [])) if automatic else []), *steps]
    name = " > ".join([base, *(step["label"] for step in shown)])
    history = {
        "base": base,
        "generated_name": name,
        "steps": [*previous.get("steps", []), *steps],
        "shown": shown,
    }
    return name, history


def layer_filter_lineage(layer):
    try:
        previous = json.loads(layer.customProperty(FILTER_LINEAGE, "{}"))
        if (isinstance(previous, dict) and isinstance(previous.get("steps"), list)
                and isinstance(previous.get("base"), str)
                and isinstance(previous.get("generated_name"), str)):
            return previous
    except (TypeError, ValueError):
        pass
    return {}


def store_filter_lineage(layer, lineage):
    layer.setCustomProperty(FILTER_LINEAGE, json.dumps(lineage, ensure_ascii=False))


def short_operator_name(display_name):
    """Read the short name from a registered operator's title."""
    label = re.sub(r"^(?:\d+\s+)?(?:\[[^]]+\]\s*)+", "", display_name)
    return label.split(" — ", 1)[0].replace(" / ", "/")


def optional_description(description, locale="en"):
    value = str(description)
    replacement = {"en": "may be blank if", "es": "puede quedar vacío si",
                   "pt": "pode ficar vazio se"}[locale]
    value = re.sub(r"\b(?:optional if|opcional si|opcional se)\b", replacement, value, flags=re.I)
    value = re.sub(r"\(\s*(?:optional|opcional)\s*\)", "", value, flags=re.I)
    value = re.sub(r"\b(?:optional|opcional)\s*[;,]\s*", "", value, flags=re.I)
    value = re.sub(r"[,;]\s*(?:optional|opcional)\b", "", value, flags=re.I)
    value = re.sub(r"\b(?:optional|opcional)\b", "", value, flags=re.I)
    return re.sub(r" {2,}", " ", value).strip()
