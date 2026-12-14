from _common import main


def run(output):
    """Inspect and import text, and verify the bundled open Geosoft GRD route."""
    import guide_geosoft_grd
    import guide_quick_start

    text_output = output / "text"
    grd_output = output / "grd"
    text_output.mkdir()
    result = {"text": guide_quick_start.run(text_output)}
    if guide_geosoft_grd.HYDRAULIC.is_file():
        grd_output.mkdir()
        result["grd"] = guide_geosoft_grd.run(grd_output)
    else:
        result["grd"] = {"status": "skipped", "reason": "Hydraulic DEM unavailable"}
    return result


if __name__ == "__main__":
    main(run)
