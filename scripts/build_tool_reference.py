"""Build user tool references from registered entry points and authored content.

No QGIS import is needed for documentation checks. Provider constructor names,
menu registrations, recipe operations and database dispatch branches are read
from the source AST. --check never rewrites files. The optional live-registry
export is produced by capture_workflow_stages.py inside isolated QGIS.
"""

import argparse
import ast
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "ui/tool_reference_data.json"
LOCALES = ("en", "es", "pt")
REGISTRY = ROOT / "docs/guides/tool_registry.json"


def registry_sources():
    """Fingerprint registry definitions so cached QGIS introspection fails closed."""
    paths = list((ROOT / "algorithms").glob("*.py")) + [
        ROOT / p for p in ("qgis_plugin/provider.py", "qgis_plugin/plugin.py",
                          "ui/workflow_dock.py", "ui/quick_plot.py", "ui/i18n.py", "ui/filter_search.py",
                          "ui/database_tools_dialog.py", "ui/database_structure_dialog.py",
                          "ui/survey_job_dialog.py", "ui/survey_job_radiometry.py",
                          "terraworkbench_core/survey_jobs.py", "terraworkbench_core/survey_job_radiometry.py",
                          "terraworkbench_core/database_operations.py")]
    def digest(path):
        parsed = ast.parse(path.read_text(encoding="utf-8"))
        # Python 3.12 adds an empty type_params field to these nodes. Make the
        # introspection record portable between QGIS 3.12 and test Python 3.11.
        for node in ast.walk(parsed):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and "type_params" not in node._fields:
                node._fields = (*node._fields, "type_params")
                node.type_params = []
        return hashlib.sha256(ast.dump(parsed).encode()).hexdigest()

    return {p.relative_to(ROOT).as_posix(): digest(p) for p in sorted(paths)}


def tree(relative):
    return ast.parse((ROOT / relative).read_text(encoding="utf-8"))


def registered_tools():
    """Return source identities, including loop-based provider registration."""
    provider = tree("qgis_plugin/provider.py")
    method = next(n for n in ast.walk(provider)
                  if isinstance(n, ast.FunctionDef) and n.name == "loadAlgorithms")
    names = set()
    names.add('database:survey_properties')
    if any(isinstance(node, ast.FunctionDef) and node.name == "open_survey_advice"
           for node in ast.walk(tree("ui/survey_job_dialog.py"))):
        names.add("database:survey_advice")
    for node in ast.walk(method):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "addAlgorithm":
            call = node.args[0]
            if isinstance(call, ast.Call) and isinstance(call.func, ast.Name) and call.func.id != "algorithm":
                names.add("processing:" + call.func.id)
        if isinstance(node, ast.For) and isinstance(node.iter, (ast.Tuple, ast.List)):
            for item in node.iter.elts:
                if isinstance(item, ast.Name):
                    names.add("processing:" + item.id)
    menu_arguments = {"addPluginToRasterMenu": 1, "addCustomActionForLayerType": 0}
    for node in ast.walk(tree("qgis_plugin/plugin.py")):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in menu_arguments:
            names.add("menu:" + node.args[menu_arguments[node.func.attr]].attr)
    for node in tree("terraworkbench_core/survey_jobs.py").body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "OPERATIONS" for t in node.targets):
            rad_steps = next(
                entry.value for entry in tree("terraworkbench_core/survey_job_radiometry.py").body
                if isinstance(entry, ast.Assign)
                and any(isinstance(t, ast.Name) and t.id == "RADIOMETRY_STEPS" for t in entry.targets)
            )
            for entry in node.value.elts:
                if isinstance(entry, ast.Starred) and entry.value.id == "RADIOMETRY_STEPS":
                    names.update("recipe:" + ast.literal_eval(key) for key in rad_steps.keys)
                else:
                    names.add("recipe:" + ast.literal_eval(entry))
    for node in ast.walk(tree("terraworkbench_core/database_operations.py")):
        if isinstance(node, ast.Compare) and isinstance(node.left, ast.Name) and node.left.id == "operation":
            for other in node.comparators:
                if isinstance(other, ast.Constant) and isinstance(other.value, str):
                    names.add("database:" + other.value)
    # These editors publish through the calculator/line APIs rather than the
    # whole-database dispatcher. Read their registered dialog titles.
    for node in tree("ui/database_tools_dialog.py").body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "TITLES" for t in node.targets):
            names.update("database:" + name for name in ast.literal_eval(node.value))
    return names


def content():
    data = json.loads(DATA.read_text(encoding="utf-8"))
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    if registry["sources"] != registry_sources():
        raise ValueError("Registry source changed: refresh live QGIS introspection with capture_workflow_stages.export_registry")
    actual, authored = registered_tools(), set(data["tools"])
    if actual != authored:
        raise ValueError(f"Missing entries: {sorted(actual-authored)}; retired entries: {sorted(authored-actual)}")
    for key, item in data["tools"].items():
        if item["stage"] not in range(1, 10):
            raise ValueError("Invalid stage: " + key)
        aliases = item.get("aliases")
        if item.get("filter_stack") or aliases is not None:
            if (not isinstance(aliases, dict) or set(aliases) != set(LOCALES)
                    or any(not isinstance(terms, list) or not terms
                           or any(not isinstance(term, str) or not term.strip() for term in terms)
                           for terms in aliases.values())):
                raise ValueError("Missing or invalid EN/ES/PT aliases: " + key)
        for locale in LOCALES:
            for field in ("name", "path", "description", "inputs", "outputs", "when", "risk"):
                if not item[locale].get(field):
                    raise ValueError(f"Missing {locale}/{field}: {key}")
    for locale in LOCALES:
        for row in registry[locale]["algorithms"]:
            item = data["tools"][row["key"]]
            if item[locale]["name"] != row["name"] or item["filter_stack"] != row["catalog"]:
                raise ValueError("Live algorithm metadata differs: " + row["key"])
            if row["catalog"] and (not row.get("domain") or row["group"] not in item[locale]["path"]):
                raise ValueError("Filter group or domain differs: " + row["key"])
            if row["key"] == "processing:AnalyticSignalAlgorithm":
                if item["algorithm_id"] != "terraworkbench:total_gradient_amplitude" or "TGA — " not in row["name"]:
                    raise ValueError("TGA must use the unified total gradient amplitude identity")
        for row in registry[locale]["actions"]:
            if data["tools"][row["key"]][locale]["name"] != row["name"]:
                raise ValueError("Live menu metadata differs: " + row["key"])
    return data


def alias_table(data, locale):
    """Render a trilingual table with names in the reader's language."""
    labels = {
        "en": ("Filter search aliases", "Filter", "TerraWorkbench Workflow accepts names, aliases, abbreviations, groups and domains in the active language and English. Use the domain selector to narrow the results. QGIS Processing indexes the three alias lists."),
        "es": ("Alias de búsqueda de filtros", "Filtro", "El Flujo de trabajo TerraWorkbench acepta nombres, alias, abreviaturas, grupos y dominios en el idioma activo y en inglés. Usa el selector de dominio para limitar los resultados. Processing de QGIS indexa las tres listas de alias."),
        "pt": ("Aliases de busca de filtros", "Filtro", "O Fluxo de trabalho TerraWorkbench aceita nomes, aliases, abreviações, grupos e domínios no idioma ativo e em inglês. Use o seletor de domínio para limitar os resultados. O Processing do QGIS indexa as três listas de aliases."),
    }
    heading, column, note = labels[locale]
    lines = [f"## {heading}", "", note, "", f"| {column} | EN | ES | PT |", "|---|---|---|---|"]
    filters = (item for item in data["tools"].values() if item.get("filter_stack"))
    for item in sorted(filters, key=lambda item: item[locale]["name"].casefold()):
        columns = [item[locale]["name"], *(", ".join(item["aliases"][code]) for code in LOCALES)]
        lines.append("| " + " | ".join(value.replace("|", r"\|") for value in columns) + " |")
    return lines


def products():
    data = content()
    result = {}
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    for locale in LOCALES:
        words = data["labels"][locale]
        domains = {a["key"]: a["domain"] for a in registry[locale]["algorithms"] if a["catalog"]}
        domain_label = {"en": "Numerical domain", "es": "Dominio numérico", "pt": "Domínio numérico"}[locale]
        lines = ["# " + words["title"], "", words["intro"], "",
                 "[" + words["index"] + "](README.md) · " + " · ".join(
                     f"[{loc.upper()}](../{loc}/tool_reference.md)" for loc in LOCALES), "",
                 f'![{words["title"]}](../images/{locale}-workflow-overview.svg)', "",
                 words["count"].format(count=len(data["tools"]), filters=sum(bool(t.get("filter_stack")) for t in data["tools"].values())), ""]
        for stage in range(1, 10):
            lines += [f'## {stage}. {data["stages"][locale][stage-1]}', "",
                      f'![{data["stages"][locale][stage-1]}](../images/{locale}-stage-{stage:02}.png)', ""]
            for key, item in sorted(data["tools"].items(), key=lambda pair: pair[1][locale]["name"]):
                if item["stage"] != stage:
                    continue
                row = item[locale]
                lines += ["### " + row["name"], "", row["description"], "", "| " + words["field"] + " | " + words["detail"] + " |", "|---|---|"]
                if key in domains:
                    lines.append(f"| {domain_label} | {domains[key]} |")
                for field in ("path", "inputs", "outputs", "when", "risk"):
                    lines.append("| " + words[field] + " | " + row[field].replace("|", "\\|").replace("\n", " ") + " |")
                lines += [""]
        lines.extend(alias_table(data, locale))
        result[f"docs/guides/{locale}/tool_reference.md"] = "\n".join(lines).rstrip() + "\n"
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    for relative, text in products().items():
        path = ROOT / relative
        if args.check:
            if not path.exists() or path.read_text(encoding="utf-8") != text:
                raise SystemExit("Outdated reference: " + relative)
        else:
            path.write_text(text, encoding="utf-8")
    print(f"{len(registered_tools())} tools documented")


if __name__ == "__main__":
    main()
