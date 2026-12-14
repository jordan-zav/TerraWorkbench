"""Independent display/export and recorded-fit contracts; no Qt or inversion solve."""
import json
import numpy as np
import pytest
from terraworkbench_core.inversion_viewer import (
    InversionModel, display_statistics, section_coordinates, section_distance,
    section_table, section_quads, fit_diagnostics, load_fit_diagnostics,
    default_thresholds, display_thresholds,
)


def test_histogram_conservation_and_outlier_percentiles():
    values = np.r_[np.arange(100.), 1e9, np.nan]
    before = values.copy()
    result = display_statistics(values)
    assert result["counts"].sum() == 101
    assert result["limits"] == (2., 98.)
    np.testing.assert_equal(values, before)


def test_log_histogram_ignores_undefined_values():
    result = display_statistics([-1, 0, 1, 10, 100, np.nan], logarithmic=True, bins=2)
    np.testing.assert_allclose(result["edges"], [1, 10, 100])
    np.testing.assert_array_equal(result["counts"], [1, 2])
    assert result["count"] == 3


@pytest.mark.parametrize("values,options", [([np.nan], {}), ([0,-1], {"logarithmic":True}),
    ([1], {"bins":0}), ([1], {"percentiles":(98,2)}), ([1], {"bins":1.5})])
def test_histogram_invalid(values, options):
    with pytest.raises(ValueError):
        display_statistics(values, **options)


@pytest.mark.parametrize("plane,expected", [("xy",[1,2,3]),("xz",[1,3,2]),("yz",[3,1,2])])
def test_axis_mapping(plane, expected):
    np.testing.assert_array_equal(section_coordinates(plane,1,2,3),expected)


def test_bent_line_round_trip_and_nearest_segment():
    line = [[0,0],[3,0],[3,4]]
    xyz = section_coordinates("line",[0,2,3,5,7],-10,polyline=line)
    np.testing.assert_allclose(xyz,[[0,0,-10],[2,0,-10],[3,0,-10],[3,2,-10],[3,4,-10]])
    np.testing.assert_allclose(section_distance(xyz[:,:2],"line",polyline=line),[0,2,3,5,7])
    assert section_distance([4,2],"line",polyline=line) == 5
    assert section_distance([2,1],"xz") == 2
    assert section_distance([2,1],"yz") == 1


@pytest.mark.parametrize("plane,u,line", [("line",-1,[[0,0],[1,0]]),("line",2,[[0,0],[1,0]]),
    ("line",0,[[0,0],[0,0]]),("bad",0,None)])
def test_invalid_section_coordinates(plane,u,line):
    with pytest.raises(ValueError):
        section_coordinates(plane,u,0,polyline=line)


def test_csv_table_keeps_values_xyz_and_nodata():
    model = InversionModel([[.5,.5,.5],[1.5,.5,.5]],np.ones((2,3)),[1,0],{"density":[.123456789012345,2]}, {"density":"g/cm3"})
    section = model.section("density","xz",.5)
    table = section_table(section,.5)
    np.testing.assert_equal(table[:,:6],[[.5,.5,.5,.5,.5,0],[1.5,.5,1.5,.5,.5,-1]])
    assert table[0,-1] == .123456789012345
    assert np.isnan(table[1,-1])


def test_fit_sign_shared_scale_and_no_fabricated_uncertainty():
    xyz = [[1,2,3],[4,5,6]]
    result = fit_diagnostics(xyz,[10,20],[12,16],[2,2])
    np.testing.assert_equal(result["residual"],[-2,4])
    np.testing.assert_equal(result["normalized"],[-1,2])
    assert result["wrms"] == pytest.approx(np.sqrt(2.5))
    assert result["limits"] == (10.,20.)
    assert result["residual_limits"] == (-4., 4.)
    counts,edges=result["residual_histogram"]
    assert counts.sum()==2 and counts[0]==counts[-1]==1
    np.testing.assert_allclose(edges,np.linspace(-1,2,25))
    assert fit_diagnostics(xyz,[10,20],[12,16])["normalized"] is None


@pytest.mark.parametrize("sigma",[[0,1],[-1,1],[np.nan,1],[1]])
def test_fit_rejects_invalid_uncertainty(sigma):
    with pytest.raises(ValueError):
        fit_diagnostics(np.ones((2,3)),[1,2],[1,3],sigma)


def test_loader_prefers_total_prediction_and_does_not_touch_sources(tmp_path):
    path=tmp_path/"fit.npz"
    np.savez(path,xyz=np.ones((2,3)),observed=[10,20],predicted_total=[11,18],predicted=[0,0],sigma=[1,2])
    before=path.read_bytes()
    result=load_fit_diagnostics(tmp_path)
    np.testing.assert_equal(result["normalized"],[-1,1])
    assert before == path.read_bytes()


def test_csv_fit_and_missing_fit(tmp_path):
    (tmp_path/"viewer_manifest.json").write_text(json.dumps({"kind":"gravity"}))
    assert load_fit_diagnostics(tmp_path) is None
    (tmp_path/"fit.csv").write_text("x,y,z,observed,predicted_total,sigma\n1,2,3,4,3,2\n")
    assert load_fit_diagnostics(tmp_path)["normalized"][0] == .5


def test_fit_frame_requires_hash_and_preserves_values(tmp_path):
    import hashlib
    path = tmp_path / "fit.npz"
    np.savez(path, xyz=[[1,2,3]], observed=[4], predicted=[3], sigma=[2])
    original = path.read_bytes()
    assert not load_fit_diagnostics(tmp_path, model_crs="EPSG:26910")["frame_declared"]
    frame = dict(schema_version=1, source_file=path.name, source_sha256=hashlib.sha256(original).hexdigest(),
                 units="m", translation_m=[545508,5878048,0], crs="EPSG:26910")
    sidecar = tmp_path / "fit_frame.json"
    sidecar.write_text(json.dumps(frame))
    result = load_fit_diagnostics(tmp_path)
    np.testing.assert_array_equal(result["xyz"], [[545509,5878050,3]])
    assert result["frame_declared"] and result["crs"] == "EPSG:26910"
    assert result["normalized"][0] == .5 and path.read_bytes() == original
    frame["source_sha256"] = "0"*64
    sidecar.write_text(json.dumps(frame))
    with pytest.raises(ValueError, match="does not match"):
        load_fit_diagnostics(tmp_path)


@pytest.mark.parametrize("change", [{"units":"feet"}, {"translation_m":[1,2]}, {"crs":""}])
def test_fit_frame_rejects_invalid_units_translation_or_crs(tmp_path, change):
    import hashlib
    path = tmp_path / "fit.npz"
    np.savez(path, xyz=[[1,2,3]], observed=[4], predicted=[3])
    frame = dict(schema_version=1, source_file=path.name, source_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                 units="m", translation_m=[0,0,0], crs="EPSG:26910")
    (tmp_path/"fit_frame.json").write_text(json.dumps(dict(frame, **change)))
    with pytest.raises(ValueError):
        load_fit_diagnostics(tmp_path)


@pytest.mark.parametrize("axis",[0,1,2])
def test_moving_plane_quads_use_survey_xyz(axis):
    centers=np.array([[x+.5,y+.5,z+.5] for x in range(2) for y in range(3) for z in range(4)])
    values=np.arange(len(centers),dtype=float)
    model=InversionModel(centers,np.ones_like(centers),np.ones(len(centers)),{"density":values},{"density":"g/cm3"})
    points,sampled,indices=section_quads(model,"density",axis,.5)
    np.testing.assert_equal(points[:,:,axis],.5)
    np.testing.assert_equal(sampled,values[indices])
    np.testing.assert_equal(model.centers,centers)


def test_physical_thresholds_and_readable_defaults():
    values=np.r_[np.linspace(-.012345,.012345,101),np.nan]
    levels=default_thresholds(values,"x")
    assert len(levels)==4 and levels[0]==-levels[-1] and levels[1]==-levels[-2]
    assert all(float(f"{v:.2g}")==v for v in levels)
    np.testing.assert_allclose(display_thresholds([-10,-2,0,4],50),[-1])
    np.testing.assert_allclose(display_thresholds([-10,-2,0,4],50,surfaces=True),[-3,3])
    assert display_thresholds([-2,0,0,0],0,surfaces=True)==[0.]
    assert default_thresholds([np.nan],"density")==[]


@pytest.mark.parametrize("values,percentile",[([1],-1),([1],101),([1],np.nan),([np.nan],50)])
def test_invalid_threshold(values,percentile):
    with pytest.raises(ValueError):
        display_thresholds(values,percentile)
