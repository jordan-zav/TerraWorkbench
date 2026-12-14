# 6. QC, trajectory, timing and acquisition corrections

[English](../en/06_profiles_qc.md) · [Español](../es/06_perfiles_qc.md) · [Português](../pt/06_perfis_qc.md)

## Preserve acquisition order

Profile filters operate in samples, time or distance. Database names a container, not a mathematical domain. Time requires a numeric time axis; distance requires a metric abscissa defined per profile. Cumulative distance follows the trajectory and is not radial distance from the first observation.

Define line and sensor before filtering. Nulls, group changes, non-increasing axes and gaps split runs. The engine does not sort, interpolate gaps or join lines automatically. Inspect speed, heading, spacing and duplicates before assuming uniform sampling.

In the dockable viewer, check two channels and turn on **Compare A/B**. Use **Shared axis** for comparable ranges, **Dual axis (A left / B right)** for different scales or units, and **Centered (remove mean)** to compare variations after removing each channel's mean. The dock shows the paired A − B mean and RMS for matching declared units. The cursor shows original values in every mode. Isolated readings, including 1 Hz readings in a 10 Hz table, and discrete stations appear as markers. Null cells remain gaps.

![Interleaved samples with the cursor on the source row](../assets/en/survey-profile-interleaved.png)

![Comparison on two axes with undeclared units](../assets/en/survey-profile-dual.png)

## Magnetic acquisition corrections

A base station corrects temporal variation under assumptions about synchronisation and representativeness. Review its quality and time support: extrapolation beyond the record can introduce an unsupported correction. Lag shifts the measurement–position relationship; record its sign and verify it using repeat lines or comparable signals.

Heading correction models orientation-dependent effects. Tolles–Lawson needs appropriate vector data, calibration and geometry; a regression that absorbs geology is not demonstrated instrument compensation. Preserve design, coefficients and calibration windows for reproduction.

## Choosing a channel filter

| Process | Decisive parameter | Risk |
| --- | --- | --- |
| Moving mean or median | Odd sample window | Attenuating narrow anomalies |
| Hampel despike | Window and MAD threshold | Treating real signal as spikes |
| Detrend | Degree and axis domain | Removing useful regional content |
| Butterworth | Cutoff, order and sampling rate | Incorrect unit conversion or dominant edges |
| Separate notch API | Rejected frequency and bandwidth | Removing signal with interference |

ChannelFilterOptions accepts odd windows from 3 to 1,001 samples, Butterworth orders from 1 to 10 and at most three million rows per run. Time/distance axes are checked for monotonicity and uniformity within an explicit tolerance. Cutoff frequency is in cycles per axis unit, not the rad/m used by 2D FFT.

Moving filters need complete windows and leave null edges. Butterworth uses forward/backward SOS: phase shift is reduced, but amplitude response reflects two passes. A short run may have no valid output; the original is not silently copied and presented as filtered.

## Mobile-gravity QC

Drift requires consistent times and epochs. Tide, Eötvös and motion corrections need compatible velocity channels and sign conventions; do not apply them merely because a heading field exists. These airborne steps do not automatically transfer to stationary land gravity.

See [standalone acquisition](../../guides/technical/standalone_acquisition.md), [channel rules](../../guides/technical/survey_workspaces.md) and [SciPy forward/backward SOS](https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.sosfiltfilt.html).

## Related implementation

[channel_filters](../../../terraworkbench_core/channel_filters.py), [profile_distance](../../../terraworkbench_core/profile_distance.py), [profile_preparation](../../../terraworkbench_core/profile_preparation.py), [preprocessing](../../../terraworkbench_core/preprocessing.py), [survey_corrections](../../../terraworkbench_core/survey_corrections.py), [survey_correction_pipeline](../../../terraworkbench_core/survey_correction_pipeline.py), [magnetic_compensation](../../../terraworkbench_core/magnetic_compensation.py)

## 1.2.0 operating contract

A Connected survey job includes Flight QC after clock normalization and track segmentation. Its inputs identify original time, line, sensor, geometry and declared height channels. Every threshold and unit requires review before execution. The resulting QC layer provides a bit-combination legend, flag sources, missing-geometry counts and selection. The per-line/per-sensor summary, flagged rows, thresholds and source versions remain part of the review record. A missing flag is not evidence that an unconfigured check passed. Correcting a profile creates a versioned output, never an in-place table edit.

The QC point layer retains the selected time channel, and preparation reports progress. The summary gives counts by check, including speed, clearance, heading, time, spacing and channel. Profile comparison allows two channels with undeclared units and shows a notice. The difference mode shows the subtraction at paired samples. Check units before interpreting the difference.

![QC flags and legend](../assets/en/campaign_qc.png)

![QC summary by line and sensor](../assets/en/qc_summary.png)

## Shared units and frames

| Quantity | Unit and frame |
| --- | --- |
| X/Y, cell size, baseline | m; explicitly declared projected CRS |
| Z and height | m; absolute positive-up elevation, with declared vertical datum; AGL needs matching terrain |
| Time | s; declared GPS/UTC/POSIX reference and explicit normalization; no guessed offset |
| Magnetic field / gradient | nT / nT/m |
| Gravity / inversion density contrast | mGal / g/cm3; explicitly named kg/m3 fields retain kg/m3 |
| Susceptibility / MVI | SI effective susceptibility; explicit _a_m fields are A/m and are not interchangeable |
| Direction | degrees unless explicitly radians; grid azimuth clockwise from grid north; geographic field/heading uses true north and explicit convergence conversion |
| Residual / lag | observed minus predicted; positive lag samples input(t + lag); missing support remains null |

Historical column names are preserved; display aliases and column sidecars carry units. No CRS, time offset or vertical datum is inferred from plausible magnitudes. Model depth is relative to the model top, not variable terrain.

---

[Contents](README.md) · [Previous](05_workspaces_channels.md) · [Next](07_leveling_gridding.md)
