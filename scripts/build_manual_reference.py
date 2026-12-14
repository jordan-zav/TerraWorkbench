"""Build the trilingual manual's source inventory without importing engines.

Use --check in CI. Chapter coverage, public syntactic definitions, registered
operations and source hashes are derived from AST, not guessed from old counts.
The inventory is documentation, not a stability or validation certificate.
"""

import argparse
import ast
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def clean(text):
    return text.replace(chr(96), "").replace(chr(180), "")


def definition(node, module, notes, prefix=""):
    name = prefix + node.name
    if isinstance(node, ast.FunctionDef):
        signature = name + "(" + ast.unparse(node.args) + ")"
    else:
        signature = "class " + name
    source_description = ast.get_docstring(node)
    description = source_description or notes.get(module + "." + name)
    if not description:
        raise ValueError("Missing API documentation: " + module + "." + name)
    description = clean(description)
    return {
        "name": name,
        "line": node.lineno,
        "signature": signature,
        "description": description,
        "description_origin": "source_docstring"
        if source_description
        else "authored_manual_note",
        "fields": [
            clean(ast.unparse(field))
            for field in node.body
            if isinstance(field, ast.AnnAssign)
        ]
        if isinstance(node, ast.ClassDef)
        else [],
        "summary": description.split("\n\n")[0].replace("\n", " "),
    }


def products():
    from scripts.documentation_layout import API, API_SOURCE_LOCALE, LOCALES, MANUALS, META, relative

    chapters = json.loads((META / "coverage.json").read_text(encoding="utf-8"))
    notes_by_locale = {
        locale: json.loads(
            (API / "notes" / (locale + ".json")).read_text(encoding="utf-8")
        )
        for locale in LOCALES
    }
    if any(
        set(value) != set(notes_by_locale[API_SOURCE_LOCALE]) for value in notes_by_locale.values()
    ):
        raise ValueError("API note keys differ between languages")
    notes = notes_by_locale[API_SOURCE_LOCALE]
    mapping = {}
    chapter_files = {}
    for chapter in chapters:
        filenames = {locale: chapter.get("localized_files", {}).get(locale, chapter["file"])
                     for locale in LOCALES}
        chapter_files[chapter["file"]] = filenames
        if not all(
            (MANUALS / locale / filename).is_file()
            for locale, filename in filenames.items()
        ):
            raise ValueError("Missing chapter: " + chapter["file"])
        for module in chapter["modules"]:
            if module in mapping:
                raise ValueError("Duplicate module ownership: " + module)
            mapping[module] = chapter
    paths = sorted((ROOT / "terraworkbench_core").glob("*.py"))
    if set(mapping) != {p.stem for p in paths}:
        raise ValueError(
            "Chapter/module coverage differs: "
            + str(set(mapping) ^ {p.stem for p in paths})
        )
    tree = ast.parse(
        (ROOT / "terraworkbench_core/operations.py").read_text(encoding="utf-8")
    )
    registry = next(
        ast.literal_eval(n.value)
        for n in tree.body
        if isinstance(n, ast.Assign)
        and any(isinstance(t, ast.Name) and t.id == "_OPERATIONS" for t in n.targets)
    )
    modules = []
    for path in paths:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        members = []
        for node in tree.body:
            if isinstance(
                node, (ast.FunctionDef, ast.ClassDef)
            ) and not node.name.startswith("_"):
                members.append(definition(node, path.stem, notes))
                if isinstance(node, ast.ClassDef):
                    for method in node.body:
                        if isinstance(method, ast.FunctionDef) and (
                            not method.name.startswith("_") or method.name == "__init__"
                        ):
                            members.append(
                                definition(method, path.stem, notes, node.name + ".")
                            )
        operations = [
            {"id": key, "function": value[1], "domain": value[2], "extra": value[4]}
            for key, value in sorted(registry.items())
            if value[0] == path.stem
        ]
        available = {item["name"] for item in members}
        if any(op["function"] not in available for op in operations):
            raise ValueError("Registered function absent from AST: " + path.stem)
        modules.append(
            {
                "module": path.stem,
                "chapter": mapping[path.stem]["file"],
                "source_sha256": hashlib.sha256(
                    path.read_bytes().replace(b"\r\n", b"\n")
                ).hexdigest(),
                "description": clean(
                    ast.get_docstring(tree) or "Infraestructura del paquete."
                ),
                "summary": clean(
                    (ast.get_docstring(tree) or "Infraestructura del paquete.")
                    .split("\n\n")[0]
                    .replace("\n", " ")
                ),
                "definitions": members,
                "operations": operations,
            }
        )
    used_notes = {
        m["module"] + "." + d["name"]
        for m in modules
        for d in m["definitions"]
        if d["description_origin"] == "authored_manual_note"
    }
    if used_notes != set(notes):
        raise ValueError(
            "Unused or missing authored API notes: " + str(used_notes ^ set(notes))
        )
    inventory = {
        "schema_version": 2,
        "scope": "AST inventory; not all definitions are stable user API or registered GUI processes",
        "source_hash_scheme": "sha256 UTF-8 source with LF newlines",
        "module_count": len(modules),
        "registered_operation_count": len(registry),
        "definition_count": sum(len(m["definitions"]) for m in modules),
        "modules": modules,
        "editorial_note_language": API_SOURCE_LOCALE,
    }
    results = {
        (API / "core_inventory.json").relative_to(ROOT).as_posix(): json.dumps(
            inventory, ensure_ascii=False, indent=2
        )
        + "\n"
    }
    pages = {
        "es": (
            "Referencia de API",
            "Índice del manual",
            "Firmas, operaciones y docstrings en inglés",
            "Notas editoriales basadas en la implementación.",
        ),
        "en": (
            "API reference and verifiable inventory",
            "Manual contents",
            "",
            "Generated from source. Signatures, IDs and original docstrings retain their technical language; editorial notes and navigation are localised. Dataclasses may generate constructors: annotated fields are not necessarily constructor arguments. Defaults are not recommended physical parameters. Definitions are not independent scientific-method counts or stable-API guarantees.",
        ),
        "pt": (
            "Referência de API",
            "Índice do manual",
            "Assinaturas, operações e docstrings em inglês",
            "Notas editoriais baseadas na implementação.",
        ),
    }
    for locale in LOCALES:
        title, contents_label, source_label, introduction = pages[locale]
        manual = MANUALS / locale
        workflow = chapter_files["25_api_workflows.md"][locale]
        lines = [
            "# " + title,
            "",
            "[English](en.md) · [Español](es.md) · [Português](pt.md)",
            "",
            f"[{contents_label}]({relative(manual / 'README.md', API)})",
            "",
        ]
        if source_label:
            lines += [f"[{source_label}]({API_SOURCE_LOCALE}.md)", ""]
        lines += [
            introduction,
            "",
            f"[API / CLI]({relative(manual / workflow, API)}#package-api)",
            "",
        ]
        if locale == API_SOURCE_LOCALE:
            lines.extend(source_reference(modules, inventory, manual, chapter_files))
        else:
            lines.extend(editorial_reference(modules, notes_by_locale[locale], API_SOURCE_LOCALE))
        results[(API / f"{locale}.md").relative_to(ROOT).as_posix()] = (
            "\n".join(lines).rstrip() + "\n"
        )
    return results


def source_reference(modules, inventory, manual, chapter_files):
    from scripts.documentation_layout import API, API_SOURCE_LOCALE, relative

    lines = [
        f"{inventory['module_count']} module · {inventory['definition_count']} definitions"
        f" · {inventory['registered_operation_count']} registered operations.",
        "",
        "| Module | Chapter | Definitions | Registered operations |",
        "| --- | --- | ---: | ---: |",
    ]
    for m in modules:
        lines.append(
            f"| {m['module']} | [{m['chapter'].split('_', 1)[0]}]({relative(manual / chapter_files[m['chapter']][API_SOURCE_LOCALE], API)}) | {len(m['definitions'])} | {len(m['operations'])} |"
        )
    for m in modules:
        lines += [
            "",
            "## " + m["module"],
            "",
            m["description"],
            "",
            f"[Source]({relative(ROOT / 'terraworkbench_core' / (m['module'] + '.py'), API)}) · [Chapter]({relative(manual / chapter_files[m['chapter']][API_SOURCE_LOCALE], API)})",
            "",
        ]
        if m["operations"]:
            lines += [
                "| Operation | Function | Domain | Optional extra |",
                "| --- | --- | --- | --- |",
            ]
            lines += [
                f"| {op['id']} | {op['function']} | {op['domain']} | {op['extra'] or 'base'} |"
                for op in m["operations"]
            ]
            lines.append("")
        for item in m["definitions"]:
            lines += [
                "### " + item["name"],
                "",
                "    " + clean(item["signature"]),
                "",
                item["description"],
                "",
            ]
            if item["description_origin"] == "authored_manual_note":
                lines += ["Editorial implementation note; not a new scientific validation.", ""]
            if item["fields"]:
                lines += (
                    ["Annotated class fields:", ""]
                    + ["    " + field for field in item["fields"]]
                    + [""]
                )
    return lines


def editorial_reference(modules, notes, source_locale):
    lines = []
    for module in modules:
        name = module["module"]
        entries = [
            (item["name"], clean(notes[f"{name}.{item['name']}"]))
            for item in module["definitions"]
            if item["description_origin"] == "authored_manual_note"
        ]
        if entries:
            lines += [f"## {name}", "", f"[{name}]({source_locale}.md#{name})", ""]
            for member, note in entries:
                lines += [f"**{member}**", "", note, ""]
    return lines


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    import sys

    sys.path.insert(0, str(ROOT))
    for name, expected in products().items():
        path = ROOT / name
        if args.check:
            if not path.is_file() or path.read_text(encoding="utf-8") != expected:
                raise SystemExit("Stale manual reference: " + name)
        else:
            path.write_text(expected, encoding="utf-8")
    print("Manual reference and complete Core chapter coverage verified")


if __name__ == "__main__":
    main()
