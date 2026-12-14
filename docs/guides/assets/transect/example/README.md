# Synthetic transect example · Ejemplo sintético · Exemplo sintético

Copy A and B together to a writable location. Open A/model.npz in the inversion viewer and choose B/model.npz for the comparison.

Copia A y B juntas a una ubicación con permiso de escritura. Abre A/model.npz en el visor de inversión y elige B/model.npz para comparar.

Copie A e B juntas para um local com permissão de escrita. Abra A/model.npz no visualizador de inversão e escolha B/model.npz para comparar.

| File | Content |
| --- | --- |
| [A/model.npz](A/model.npz) | Reference density mesh |
| [A/viewer_manifest.json](A/viewer_manifest.json) | CRS and vertical reference |
| [A/fit.npz](A/fit.npz) | Recorded synthetic observations, predictions, sigma and station IDs |
| [B/model.npz](B/model.npz) | Variant with inactive cells after 650 m |
| [B/viewer_manifest.json](B/viewer_manifest.json) | Matching CRS and vertical reference |

The coordinates use EPSG:32718 in metres and a shared synthetic vertical plane. The model and fit arrays are authored examples. They do not represent field measurements or the output of a numerical inversion. The repository script scripts/capture_transect_guide.py can regenerate them with its example mode.

[English tutorial](../../../en/inversion_transect.md) · [Guía en español](../../../es/inversion_transect.md) · [Guia em português](../../../pt/inversion_transect.md)
