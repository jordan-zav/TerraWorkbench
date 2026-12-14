"""Independent synthetic controls for layer inversion and spectral separation."""

import numpy as np
import pytest
from terraworkbench_core.spectral import frequency_grid, apply_transfer
from terraworkbench_core.magmap_filters import (
    susceptibility_transfer, decorrugation_transfer, matched_layer_model, matched_transfer,
)


def test_susceptibility_from_analytic_vertical_prism():
    # Solid angles of the top/bottom faces: independent spatial-domain forward model.
    size, ds, field, chi, depth, thickness = 256, 10., 50000., .025, 40., 60.
    xy = (np.arange(size) - size/2) * ds
    x, y = np.meshgrid(xy, xy)

    def face(z):
        out = np.zeros_like(x)
        for i, a in enumerate((-200., 200.)):
            for j, b in enumerate((-200., 200.)):
                xx, yy = x-a, y-b
                out += (-1)**(i+j) * np.arctan2(xx*yy, z*np.sqrt(xx*xx+yy*yy+z*z))
        return out

    anomaly = field * chi / (4*np.pi) * (face(depth)-face(depth+thickness))
    east, north, radial = frequency_grid(anomaly.shape, ds, ds)
    recovered = apply_transfer(anomaly, susceptibility_transfer(
        east, north, radial, field, depth, thickness, max_gain=10.))
    # DC cannot be observed: remove the known prism's area-mean contrast.
    expected = chi * (1 - (400/(size*ds))**2)
    assert recovered[size//2, size//2] == pytest.approx(expected, rel=.08)


@pytest.mark.parametrize('azimuth', [0., 90., 45.])
def test_decorrugation_retains_geology_and_removes_parallel_stripes(azimuth):
    y, x = np.mgrid[:128, :128] * 20.
    angle = np.deg2rad(azimuth)
    across = x*np.cos(angle)-y*np.sin(angle)
    geology = 3*np.cos(2*np.pi*(x+y)/2560)
    wavelength = 2560/(12*np.sqrt(2)) if azimuth == 45 else 160
    stripes = 2*np.cos(2*np.pi*across/wavelength)
    east, north, radial = frequency_grid(x.shape, 20., 20.)
    response = decorrugation_transfer(east, north, radial, azimuth, 500., 4, 20.)
    clean = apply_transfer(geology+stripes, response)
    assert np.corrcoef(clean.ravel(), geology.ravel())[0, 1] > .97
    assert np.mean((clean-geology)**2) < .04*np.mean(stripes**2)
    assert response[0, 0] == 1


def synthetic_layers():
    rng = np.random.default_rng(1970)
    east, north, radial = frequency_grid((256, 256), 50., 50.)
    shallow = apply_transfer(rng.normal(size=radial.shape), np.exp(-radial*80))
    deep = 12*apply_transfer(rng.normal(size=radial.shape), np.exp(-radial*700))
    return shallow, deep, radial


def test_matched_layers_separate_and_recombine():
    shallow, deep, radial = synthetic_layers()
    mixed = shallow + deep
    model = matched_layer_model(mixed, (50., 50.), 80., 700.)
    outputs = [apply_transfer(mixed, matched_transfer(radial, model, j)) for j in (0, 1)]
    assert np.allclose(sum(outputs), mixed)
    for j, component in enumerate((shallow, deep)):
        own = np.corrcoef(outputs[j].ravel(), component.ravel())[0, 1]
        other = np.corrcoef(outputs[1-j].ravel(), component.ravel())[0, 1]
        assert own > other + .15
    estimated = matched_layer_model(mixed, (50., 50.))
    assert 0 <= estimated['depths'][0] < estimated['depths'][1]
    assert estimated['depths'][0] == pytest.approx(80, rel=.5)


def test_invalid_or_unresolved_models_rejected():
    a = np.ones((64, 64))
    with pytest.raises(ValueError):
        matched_layer_model(a, (1., 1.))
    with pytest.raises(ValueError):
        matched_layer_model(a, (1., 1.), 200, 100)
    e, n, k = frequency_grid((16, 16), 1, 1)
    with pytest.raises(ValueError):
        susceptibility_transfer(e, n, k, field_nt=0)
    with pytest.raises(ValueError):
        decorrugation_transfer(e, n, k, angular_width=0)
