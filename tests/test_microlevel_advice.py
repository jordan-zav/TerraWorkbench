from terraworkbench_core.microlevel_advice import microlevel_advice


def test_negligible_against_both_scales():
    assert microlevel_advice([.013, -.013], [-3, 3], .196)["negligible"]
    assert not microlevel_advice([.013], [-.02, .02], .196)["negligible"]
    assert not microlevel_advice([.03], [-3, 3], .196)["negligible"]
    assert microlevel_advice([0], [-3, 3])["missing"] == ["crossover_rms"]
