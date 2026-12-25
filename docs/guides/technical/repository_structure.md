# Repository structure

The repository provides a QGIS plugin and the independent terraworkbench package. The root contains metadata, README files, license, public_manifest.txt and the QGIS bootstrap.

| Location | Responsibility |
| --- | --- |
| terraworkbench_core | Numerical kernels and data contracts, independent of QGIS and Qt |
| qgis_plugin | QGIS lifecycle, provider, raster and coordinate adapters |
| algorithms | Processing adapters delegating to Core |
| ui | Widgets, translated presentation and installed resource lookup |
| compat | Lazy historical imports; explicitly enable standalone aliases when needed |
| requirements | Runtime and optional scientific dependencies |
| assets | Runtime PNG branding and historical icons |
| embedded_qpip | GPL dependency-management integration with upstream notices |
| sample_data/synthetic | CC0 artificial examples |
| docs | Public methods, manuals, references and scoped validation summaries |
| scripts | Development, packaging, export and reproducible benchmarks |
| tests | Scientific regressions, manifest guards and explicit QGIS smoke scripts |

Independent applications use canonical terraworkbench_core imports. UI resources resolve through ui/_paths.py. QGIS loads classFactory from the root __init__.py. If SciPy is unavailable, it returns the small plugin in qgis_plugin/bootstrap.py, which opens the dependency manager and then starts the complete plugin; legacy qualified imports remain lazy aliases to canonical modules.

Development can run in any suitable isolated Python environment. Command arguments and documented environment variables configure caches, outputs and profiles. The plugin version is declared in metadata.txt and the Core version in pyproject.toml; both are maintained separately. No workstation-specific launcher is needed.

The public manifest is the explicit source allowlist; the packager only includes its declared public runtime subset. The exporter creates a new directory and validates links, imports, privacy, tests and the extracted ZIP. The development archive keeps editorial documents, original execution records, third-party data and private workflows outside that boundary. See [the documentation index](../../README.md), [scripts](../../../scripts/README.md) and [tests](../../../tests/README.md).

## Documentation in QGIS releases

The ZIP carries plugin code, interface resources, redistributable sample data,
the three scientific references used by the Knowledge Base, and the complete
manual text in English, Spanish and Portuguese. The small architecture and
lineage SVG diagrams stay available offline. All guides and raster screenshots
stay in the public repository. The manual opens omitted documents and figures
in the browser when selected and identifies those links as requiring internet.

For a version-specific release, change the branch segment of
PUBLIC_DOCS_BASE_URL in ui/_paths.py from main to the public tag, for example
v1.2.0. Document, directory and raw-image URLs all use that setting. Verify the
export and ZIP against that same public snapshot before distributing the ZIP.
