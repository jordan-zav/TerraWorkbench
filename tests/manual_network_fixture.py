"""URL expectations for the manual reader's simulated network."""


def raw_docs_base(public_docs_base_url):
    ref = public_docs_base_url.rstrip("/").rsplit("/", 1)[1]
    return f"https://raw.githubusercontent.com/jordan-zav/TerraWorkbench/{ref}/docs/"
