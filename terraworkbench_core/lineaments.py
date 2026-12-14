"""Thin installed-MIRAGE adapter; no extraction implementations are vendored."""
from importlib import import_module
import re
import sys

import numpy as np


class MirageUnavailable(ImportError):
    """Optional engine is absent or incompatible; the host supplies translations."""


def engine():
    """Require the independently installed >=1.3,<2 public API without GUI imports."""
    try:
        if sys.version_info < (3, 11):
            raise ImportError('MIRAGE requires Python >= 3.11.')
        module = import_module('mirage')
        import_module('mirage.engine')  # Force real engine/transitive imports.
        if not all(callable(getattr(module, name, None)) for name in ('extract', 'recommend', 'preview', 'routes', 'provenance')):
            raise ImportError('The mirage namespace does not expose the expected API.')
        version = re.match(r'^(\d+)\.(\d+)\.', str(getattr(module, '__version__', '')))
        if version is None or int(version[1]) != 1 or int(version[2]) < 3:
            raise ImportError('MIRAGE >=1.3,<2 is required.')
        return module
    except Exception as error:
        raise MirageUnavailable(
            'MIRAGE >=1.3,<2 is required on Python >=3.11; '
            'install terraworkbench[lineaments].'
        ) from error


def provenance():
    """Record installed version, build revision, dirty marker and source hashes."""
    return engine().provenance()


def profile_defaults(profile='geophysics'):
    """Use the installed engine's versioned calibration, without host copies."""
    module = engine()
    if not callable(getattr(module, 'profiles', None)):
        raise MirageUnavailable('Install the updated local MIRAGE 1.3 with scientific profiles.')
    return module.profiles()[profile]


def prepare(values, pixel_size, operation='none', *, inclination=55., declination=0.):
    """Prepare finite north-up grids with existing TerraWorkbench kernels."""
    values = np.asarray(values, dtype=np.float64)
    if values.ndim != 2 or not np.isfinite(values).all() or not np.isfinite(pixel_size) or pixel_size <= 0:
        raise ValueError('A finite regular grid and positive pixel size are required.')
    if operation == 'none':
        return values.copy()
    from .harmonica_filters import harmonica_grid_filter
    operations = {'rtp': 'reduction_to_pole', 'tilt': 'tilt_angle',
                  'thdr': 'total_gradient_amplitude', 'dx': 'derivative_easting',
                  'dy': 'derivative_northing', 'dz': 'derivative_upward'}
    if operation not in operations:
        raise ValueError('Unknown preparation operation.')
    ascending = values[::-1]
    northing = np.arange(values.shape[0])*pixel_size
    easting = np.arange(values.shape[1])*pixel_size
    if operation == 'thdr':
        from .harmonica_filters import gradient_product
        dx = harmonica_grid_filter(ascending, easting, northing, 'derivative_easting')
        dy = harmonica_grid_filter(ascending, easting, northing, 'derivative_northing')
        return gradient_product(dx, dy, 'thdr')[::-1]
    settings = {'inclination': inclination, 'declination': declination} if operation == 'rtp' else {}
    return harmonica_grid_filter(ascending, easting, northing, operations[operation], **settings)[::-1]


def extract(values, *, pixel_size, preparation='none', preview=False,
            inclination=55., declination=0., **parameters):
    """Delegate preparation to Core and extraction/preview to installed MIRAGE."""
    module = engine()
    parameters = dict(parameters)
    requested_method = parameters.get('method')
    if requested_method in ('calibrated', 'legacy-array'):
        parameters['profile'] = 'geophysics' if requested_method == 'calibrated' else 'legacy-array'
        parameters['method'] = None
        parameters.pop('heights', None)
        parameters.pop('scales', None)
    prepared = prepare(values, pixel_size, preparation,
                       inclination=inclination, declination=declination)
    function = module.preview if preview else module.extract
    result = function(prepared, pixel_size=pixel_size, **parameters)
    record = provenance()
    effective_method = parameters.get('method')
    selected_profile = None
    if effective_method is None and parameters.get('route', 'geomatic') == 'geomatic':
        selected_profile = profile_defaults(parameters.get('profile', 'geophysics'))
        effective_method = selected_profile['method']
    record.update(preparation=preparation, inclination=inclination,
                  declination=declination, route=parameters.get('route','geomatic'),
                  method=effective_method, profile=parameters.get('profile', 'geophysics') if selected_profile else 'manual',
                  scientific_profile=selected_profile)
    record['effective_threshold'] = parameters.get('threshold')
    if record['effective_threshold'] is None:
        record['effective_threshold'] = selected_profile['threshold'] if selected_profile else (.5 if parameters.get('route') == 'neural' else .2)
    return result, record
