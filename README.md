# GNSS-R satellite monitoring of forest drought stress

Independent research pilot targeting the FROND doctoral research theme at Aalborg University.

**Status:** completed independent pilot, 28 November 2026. The expanded acquisition and model evaluation are complete; the main finding is no consistent incremental predictive value from CYGNSS for next-month EVI anomalies.

## Research question

Does CYGNSS Level 1 peak reflectivity provide additional information about subsequent optical vegetation anomalies in the southern Amazon, beyond observed climate and vegetation indicators?

The pilot uses the rectangle 62–55°W, 13–7°S, a 0.5° grid and calendar months from 2019 through 2024. Dense-tree-cover cells are selected using WorldCover 2021. A candidate drought window is August–November 2023; its hydroclimatic departures must be checked against the actual data rather than assumed.

## Run order in Colab (CPU)

| Notebook | Output/checkpoint |
|---|---|
| 01_cygnss_acquisition | Earthdata login; inspect a real NetCDF; verify flag definitions, pilot observations and then process sampled days. |
| 02_multisensor_grid | Earth Engine tree-cover grid, MODIS, SMAP, CHIRPS and ERA5-Land monthly cell means and valid spatial sampling counts. |
| 03_geometry_anomalies | Training-only angle/spacecraft correction, cell-month reflectivity and support diagnostics, fixed historical seasonal anomalies. |
| 04_model_evaluation | Predict next-month EVI anomaly; baseline, Ridge and Random Forest; matched tests with and without GNSS-R. |
| 05_maps_and_report | GeoPackage/GeoTIFF coverage and reflectivity maps; final audit and QGIS inputs. |

In Colab, use the project folder `/content/drive/MyDrive/CYGNSS_Forest_Drought_Monitoring`. Version 3 resumes the verified two-day pilot using the existing `data/cygnss_chunks_v2` cache, adds six days per month, and writes expanded outputs to `expanded_v3/` without overwriting the initial results. Run notebook 01 to completion, reuse the completed notebook 02 covariate table (`data/covariates.csv`), then run notebooks 03, 04 and 05 in order. Notebook 04 must pass the paired-coverage gate before model metrics can be reported.

## Scientific design

- Native CYGNSS L1 v3.2 `reflectivity_peak` in linear power units is converted to dB using 10 log10. Only scalar variables are streamed; no full DDM arrays are required. Expanded schedule: eight fixed days per month and up to four spacecraft/day (576 scheduled days, including 144 original days). Each granule is cached after spatial filtering. This is subsampled, not continuous, observation coverage.
- Remove RFI (quality_flags mask 131072) and land-poor-overall-quality (quality_flags_2 mask 2048); require land validity=1. These encodings were verified from the actual v3.2 NetCDF metadata. Apply SNR, incidence angle and Pekel water-proximity criteria; preserve original flags and counts. No blanket all-zero flag criterion.
- Regress reflectivity on incidence angle (quadratic), spacecraft and cell fixed effects in pre-2023 training blocks only. Remove angle and spacecraft terms; retain cell levels. Use a monthly median and require at least five valid observations across two sampled days.
- MODIS NDVI/EVI and LAI are QA screened. SMAP radiometer soil moisture v005 and v006 cover consecutive periods; dense forest often lacks acceptable retrievals, so SMAP is a separately documented complete-case experiment. VPD is an approximation based on monthly mean temperature and dewpoint, not true monthly mean instantaneous VPD. No temporal interpolation.
- Optical and climate variables are aggregated on the same coarse grid, with spatial valid-sample coverage checks. Baseline 2019–2022 cell/month means require at least two annual values. Historical held-cell data define their climatologies; this is not zero-shot prediction.
- Model target: next-month EVI anomaly. Inputs use month t only, including current optical indices. Train 2019–2022 (excluding fixed 2° held blocks). Evaluate separately on 2023–2024 seen blocks and 2023–2024 held blocks, using identical paired rows requiring current EVI, climate, CYGNSS and future EVI; optional NDVI/LAI predictors are median-imputed using training rows only. No test-based tuning. Paired block bootstrap is conditional on sampled months and reported only with at least four blocks.

## Limits

Peak reflectivity is affected by vegetation attenuation, soil moisture, roughness, coherent/incoherent scattering, viewing geometry and open water. The analysis does not retrieve or validate canopy water content. EVI is an optical-response proxy, not field-measured drought stress. MODIS clouds, SMAP forest limitations, static WorldCover and irregular orbital sampling constrain representativeness. A negative or uncertain model comparison is a valid result.

## Sources

See [official product references and implementation details](docs/sources.md). The NASA CYGNSS dataset DOI is [10.5067/CYGNS-L1X32](https://doi.org/10.5067/CYGNS-L1X32).

## Results

2,304 sampled granules, 1,742,341 AOI observations and 308,920 QA-passing observations (17.73%). Of 6,408 forest cell-months, 4,187 have valid adjusted reflectivity and 3,998 have valid anomalies. The matched evaluation contains 771 training, 284 temporal-test and 136 joint-test rows. SMAP supplied no qualifying retrievals.

| Model | Temporal RMSE | Joint RMSE |
|---|---:|---:|
| Seasonal zero | 0.029119 | 0.026679 |
| Persistence | 0.039100 | 0.039398 |
| Ridge | 0.028055 | 0.026479 |
| Ridge + GNSS-R | 0.028067 | 0.026487 |
| Random Forest | 0.028894 | 0.026937 |
| Random Forest + GNSS-R | 0.028912 | 0.026665 |

All R² values are negative. The temporal spatial-block bootstrap intervals for GNSS-R gains include zero; there are only three joint-test blocks, so no interval is reported for that split. No canopy-water retrieval accuracy is established.

![Acquisition diagnostics](figures/01_expanded_geometry.png)

![Model comparison](figures/04_model_comparison.png)

See [technical report](report/Technical_Report.md), the CSV tables in `data/`, and the QGIS outputs in `qgis/`.
