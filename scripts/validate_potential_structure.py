"""Bounded public-data workflow, with explicit limits on depth interpretation."""
import argparse
import hashlib
import json
import lzma
from pathlib import Path
import sys
from zipfile import ZipFile

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--mirage-wheel', type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    engine_path = args.output/'mirage-engine'
    ZipFile(args.mirage_wheel).extractall(engine_path)
    sys.path.append(str(engine_path))
    import pandas as pd
    from pyproj import Transformer
    from scipy.interpolate import griddata
    from scipy.spatial import cKDTree
    import rasterio
    from rasterio.transform import from_origin
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from terraworkbench_core import lineaments
    from terraworkbench_core.source_depth import interpret_grid
    from terraworkbench_core.worms import connect_worms, write_worms_geojson
    assert lineaments.engine().__version__ == '1.4.1'
    registry = json.loads((args.cache/'discovery-manifest.json').read_text())
    reports = {}
    for name, kind, crs, channel, region in (
            ('bushveld-gravity.csv.xz', 'GRAV', 'EPSG:32735', 'gravity_bouguer_mgal', (26, 29, -26.5, -24)),
            ('britain-magnetic.csv.xz', 'MAG', 'EPSG:32630', 'total_field_anomaly_nt', (-5, -1, 52, 55))):
        path = args.cache/name
        expected = registry[name]
        raw = path.read_bytes()
        assert hashlib.sha256(raw).hexdigest() == expected['sha256']
        with lzma.open(path, 'rt') as stream:
            frame = pd.read_csv(stream)
        selected = frame[(frame.longitude.between(*region[:2])) & (frame.latitude.between(*region[2:]))]
        assert len(selected) > 100
        transformer = Transformer.from_crs('EPSG:4326', crs, always_xy=True)
        east, north = transformer.transform(selected.longitude.to_numpy(), selected.latitude.to_numpy())
        points = np.column_stack([east, north])
        # Square-pixel bounded interior crop. No unsupported cell is filled.
        center = np.median(points, axis=0)
        half = min(np.ptp(east), np.ptp(north))*.22
        x = center[0]+np.linspace(-half, half, 64)
        y = center[1]+np.linspace(-half, half, 64)
        xx, yy = np.meshgrid(x, y)
        values = griddata(points, selected[channel].to_numpy(), (xx, yy), method='linear')
        nearest, _ = cKDTree(points).query(np.column_stack([xx.ravel(), yy.ravel()]))
        assert np.isfinite(values).all(), 'Public crop must have full convex-hull support'
        pixel = float(x[1]-x[0])
        heights = [0., 2*pixel, 4*pixel]
        transform = (pixel, 0., float(x[0]-pixel/2), 0., -pixel, float(y[-1]+pixel/2))
        result, engine = lineaments.extract(values[::-1], pixel_size=pixel, transform=transform,
            method='worming', heights=heights, minimum_cells=3, threshold=.15)
        # MIRAGE public Result: Shapely lines and aligned attribute records.
        rows = []
        for index, (item, attributes) in enumerate(zip(result.lines, result.attributes)):
            rows.append(dict(id=str(index), height=float(attributes['height']),
                             coordinates=np.asarray(item.coords).tolist(), attributes=attributes))
        connected = connect_worms(rows, crs=crs, height_frame='relative_to_interpolated_map_approximation',
            field_kind=kind, distance_tolerance=2*pixel, sampling_step=pixel/2,
            minimum_overlap=.5, maximum_angle=30, continuation_heights=heights)
        write_worms_geojson(args.output/(kind+'-worms.geojson'), connected)
        (args.output/(kind+'-lines.json')).write_text(json.dumps(dict(lines=rows), indent=2))
        raster_path = args.output/(kind+'-grid.tif')
        with rasterio.open(raster_path, 'w', driver='GTiff', height=64, width=64, count=1,
                dtype='float64', crs=crs, transform=from_origin(x[0]-pixel/2, y[-1]+pixel/2, pixel, pixel)) as ds:
            ds.write(values[::-1], 1)
        depth = {}
        for method in ('euler', 'werner', 'spi'):
            options = dict(robustness_runs=([dict(edge_exclusion=2), dict(edge_exclusion=4)] if method == 'spi'
                else [dict(window_size=9), dict(window_size=15)]),
                horizontal_tolerance=2*pixel, vertical_tolerance=4*pixel,
                depth_bounds=(0, 100000))
            if method != 'spi':
                options.update(stride=8, max_condition=1e6, max_relative_residual=.2)
            if method == 'euler':
                options['structural_index'] = 1 if kind == 'MAG' else 0
            interpreted = interpret_grid(method, x, y, 0, values, **options)
            (args.output/(kind+'-'+method+'.json')).write_text(json.dumps(interpreted, indent=2, allow_nan=False))
            depth[method] = dict(accepted=len(interpreted['solutions']), groups=len(interpreted['groups']),
                                 stable=sum(g['stable'] for g in interpreted['groups']), runs=interpreted['runs'])
        fig = plt.figure(figsize=(11, 5))
        ax = fig.add_subplot(121)
        ax.imshow(values, origin='lower', extent=(x[0], x[-1], y[0], y[-1]), cmap='RdBu_r')
        for row in connected['lines']:
            p = np.asarray(row['coordinates'])
            ax.plot(p[:, 0], p[:, 1], lw=.7)
        ax.set_title(kind+' public map and multiscale edges')
        ax.ticklabel_format(useOffset=False, style='plain')
        ax = fig.add_subplot(122, projection='3d')
        for row in connected['lines']:
            p = np.asarray(row['coordinates'])
            ax.plot(p[:, 0], p[:, 1], zs=row['height'], lw=.7)
        for row in connected['candidates']:
            p = np.asarray(row['coordinates'])
            ax.plot(p[:, 0], p[:, 1], p[:, 2], color='red' if row['ambiguous'] else 'black', alpha=.6)
        ax.set_zlabel('Continuation height (m)')
        ax.set_title('3D diagnostic; not source depth')
        fig.tight_layout()
        fig.savefig(args.output/(kind+'-worms-3d.png'), dpi=160)
        plt.close(fig)
        reports[kind] = dict(source=name, doi=expected['doi'], url=expected['url'],
            source_sha256=hashlib.sha256(raw).hexdigest(), observations=len(selected), crs=crs,
            original_horizontal_datum='WGS84 interpretation for Britain; explicit WGS84 assumption for Bushveld (original horizontal datum unspecified)',
            projection=transformer.description, region=region, pixel_m=pixel,
            interpolation='linear_Delaunay_inside_convex_hull_no_filling',
            nearest_station_max_m=float(nearest.max()),
            height_caveat='Original variable observation heights were NOT equalized. Grids at z=0 are processing illustrations, not valid level-field depth observations.',
            engine=engine, worms=connected['summary'], depth=depth)
    (args.output/'public-results.json').write_text(json.dumps(reports, indent=2, allow_nan=False))
    print(json.dumps({key: dict(worms=value['worms'], depth={m: r['accepted'] for m, r in value['depth'].items()})
                      for key, value in reports.items()}))


if __name__ == '__main__':
    main()
