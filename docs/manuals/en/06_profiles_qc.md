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

## Magnetics from raw channels

The steps are under **Tools > Connected survey job**. The compensation fit is under **Tools > UAV sensor compensation**. Import the file with time in seconds and fields in nT.

1. **Flight QC.** Review speed, gaps and clearance before any correction.
2. **Remove sensor spikes.** Run it once per sensor on the raw channel. With two sensors on the same platform, geology nearly cancels in their difference and the healthy sensor guides the repair. Flag 1 marks repaired rows. Flag 2 marks level shifts, long events and line ends, which keep their values. A single sensor leaves more events to review in the profile.
3. **Estimate the compensation.** With a calibration flight, use **Scalar TL (18 terms)**. Without one, **Scalar TL from production lines** fits the same terms in a manoeuvre band, on the quietest quarter of the lines. Fit one sensor on one aircraft at a time. An empty date uses every date and saves one model per date.
4. **Apply UAV sensor models.** The form selects the newest model for each date fitted on the chosen channel.
5. **Base, lag and heading.** Enter a lag measured in a test under **Known lag**, with the test or report that supports it. The value applies to every row of the step.
6. **Base, IGRF, leveling and gridding.** Continue with chapter 07 and the [Kemess](../../guides/en/search_iii_kemess.md) walkthrough.

![Form that removes spikes with the second sensor as a guide.](../assets/en/raw-survey-despike.png)

![Compensation fit from production lines, with the manoeuvre band and withheld lines.](../assets/en/raw-survey-compensation.png)

Estimate the lower band limit as speed / (1.4 × height above ground). At 26.5 m/s and 94 m it gives 0.2 Hz. Below that value the fit starts to absorb geology. The withheld lines check the band and do not validate the heading offset. Compare opposing lines and crossings before accepting the model.

When a survey has several aircraft, create the identifier in the calculator, for example **where(c('flight') < 55000, 51, 55)**. Enter that numeric channel as **51.0** in the sensor ID.

### Base-station change

When the base moves, its record jumps by the field difference between the two sites. With a single reference, that jump passes to the lines flown afterwards. The **Combine channels** and **Base, lag and heading** forms warn when the record has levels more than 100 nT apart.

- If the base is a survey channel, choose **Observed − base variation, one reference per station** in **Combine channels**.
- If the base is a separate record, choose **One median per detected station** in **Base, lag and heading**.

Each level uses the median of its own samples. If the base returns to the first site, it recovers the same reference. Continuous drift, such as a magnetic storm, stays in one level. A change below 100 nT raises no warning, so check the base-station log. Leveling with tie lines removes the remaining offset between stations.

![Warning about two base levels when subtracting the diurnal channel.](../assets/en/raw-survey-base-levels.png)

On the raw Kemess channels, the production-line estimate reduced the spread against the published compensated channel from 3.45 to 0.86 nT on the port sensor and from 2.40 to 0.80 nT on the starboard sensor. The 30 samples with spikes above 50 nT were repaired. The band and thresholds were tested on that single survey. Lag correction trims both ends of each line, so plan a few extra seconds of flight beyond the block.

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
