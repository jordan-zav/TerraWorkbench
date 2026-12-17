"""Three aligned diagnostic maps for the grid review."""

import numpy as np


def review_figure(result, titles):
    """Create a Matplotlib figure using the same extent and neutral shade scale."""
    from matplotlib.collections import LineCollection
    from matplotlib.figure import Figure
    from matplotlib.ticker import MaxNLocator

    gx, gy = result["x_axis"], result["y_axis"]
    dx, dy = gx[1] - gx[0], gy[1] - gy[0]
    extent = [gx[0] - dx/2, gx[-1] + dx/2, gy[0] - dy/2, gy[-1] + dy/2]
    figure = Figure(figsize=(12, 4.8), layout="constrained")
    axes = figure.subplots(1, 3, sharex=True, sharey=True)
    valid = np.isfinite(result["vertical"])
    limit = max(np.percentile(np.abs(result["vertical"][valid]), 98), np.finfo(float).eps)
    for ax, key, title in zip(axes, ("along", "across", "vertical"), titles):
        is_derivative = key == "vertical"
        image = ax.imshow(result[key], extent=extent, origin="lower", interpolation="nearest",
                          cmap="RdBu_r" if is_derivative else "gray",
                          vmin=-limit if is_derivative else 0, vmax=limit if is_derivative else 1)
        if result["traces"]:
            ax.add_collection(LineCollection(result["traces"], colors="black", linewidths=.35, alpha=.35))
        ax.set_title(title)
        ax.set_xlabel("E (m)")
        ax.xaxis.set_major_locator(MaxNLocator(3))
        ax.ticklabel_format(style="plain", useOffset=False)
        ax.set_xlim(*extent[:2])
        ax.set_ylim(*extent[2:])
        if is_derivative:
            figure.colorbar(image, ax=axes.tolist(), shrink=.68, label=f'{result["unit"]}/m')
    axes[0].set_ylabel("N (m)")
    return figure
