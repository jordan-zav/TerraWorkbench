"""Seeded oblique-source test field sampled along corrected Altiplano lines."""

import numpy as np


def generate(production, output):
    x, y = production.x.to_numpy(), production.y.to_numpy()
    gx = np.arange(436000, 492000, 125.)
    gy = np.arange(8070000, 8110500, 125.)
    xx, yy = np.meshgrid(gx, gy)
    rng = np.random.default_rng(4)
    inc, dec = np.radians([-7.96, -2.2])
    direction = np.array([np.cos(inc) * np.sin(dec), np.cos(inc) * np.cos(dec), -np.sin(inc)])
    sources = []
    for index in range(70):
        cx = rng.normal(457000, 4500) if index < 50 else rng.uniform(440000, 488000)
        cy = rng.uniform(8074000, 8106000)
        strike = rng.uniform(0, np.pi)
        half_length = rng.uniform(500, 3500)
        depth = rng.uniform(700, 1800)
        amplitude = rng.lognormal(0, .6) * (depth / 900)**3
        count = max(int(half_length / 150), 4)
        for along in np.linspace(-half_length, half_length, count):
            sources.append((cx + along * np.sin(strike), cy + along * np.cos(strike),
                            -depth, amplitude / count))

    def field(east, north, elevation=0.):
        out = np.zeros(east.size)
        east, north = east.ravel(), north.ravel()
        for sx, sy, sz, amplitude in sources:
            dx, dy, dz = east - sx, north - sy, elevation - sz
            radius2 = dx*dx + dy*dy + dz*dz
            dot = dx*direction[0] + dy*direction[1] + dz*direction[2]
            out += amplitude * (3 * dot*dot / radius2 - 1) / radius2**1.5
        return out

    observed = field(x, y)
    scale = 60 / observed.std()
    truth = scale * field(xx, yy).reshape(xx.shape)
    derivative = scale * ((field(xx, yy, -5) - field(xx, yy, 5)) / 10).reshape(xx.shape)
    observed = scale * observed + rng.normal(0, .1, observed.size)
    np.savez_compressed(output, gx=gx, gy=gy, tr=truth, d1=derivative, obs=observed)
