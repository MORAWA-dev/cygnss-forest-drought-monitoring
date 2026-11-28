# CYGNSS GNSS-R reflectivity and forest drought indicators in the southern Amazon

Ibrahim Kabore | Independent research pilot | 28 November 2026

## Abstract

This study tests whether CYGNSS Level-1 peak reflectivity adds predictive information for next-month MODIS EVI anomalies beyond conventional optical and meteorological indicators. Across 2019–2024, 2,304 granules from 576 sampled dates yielded 308,920 quality-screened observations out of 1,742,341 in the study region. A 0.5-degree forest grid retained 89 cells. Geometry adjustment and monthly support screening yielded 4,187 valid reflectivity cell-months and 3,998 anomalies. Matched Ridge and Random Forest comparisons used 771 training rows, 284 temporal holdout rows and 136 joint spatial-temporal holdout rows. GNSS-R did not improve temporal RMSE; the Random Forest joint-test improvement was small (0.000272 EVI units). Temporal block-bootstrap intervals included zero. This is a sensitivity pilot, not a validated canopy-water retrieval.

## Methods

The study rectangle spans 62–55°W and 13–7°S. ESA WorldCover 2021 class 10 was sampled at 500 m, retaining cells with at least 80% tree cover. This static mask does not establish uninterrupted forest cover. CYGNSS L1 v3.2 (DOI 10.5067/CYGNS-L1X32) was streamed from NASA PO.DAAC via Earthaccess; days 1, 4, 7, 11, 15, 18, 21 and 25 of each month were scheduled, with four spacecraft per day selected by deterministic rotation. Peak reflectivity was converted from linear power to dB. Radio-frequency interference (131072), land-poor quality (2048), invalid land flags, SNR below 2 dB, incidence beyond 60°, and nearby water contamination were excluded. The water criteria required zero mapped water within 2 km and at most 1% within 5 km. These thresholds are experiment-specific.

Quadratic incidence-angle and spacecraft terms were estimated using within-cell centered regression on pre-2023 training blocks, then subtracted from the observations. Monthly medians required at least five observations and two sampled days. Calendar-month climatologies used 2019–2022 with at least two available annual values per cell. MODIS NDVI/EVI and LAI, CHIRPS precipitation, ERA5-Land temperature and monthly-mean-derived VPD proxy were harmonized in Earth Engine; SMAP recommended-quality observations were absent after screening and excluded. No missing values were replaced by zero. Optional optical features were imputed with training medians only.

The target was next-calendar-month EVI anomaly. Predictor time preceded target time. Fixed 2-degree spatial blocks were held out, and targets dated 2023–2024 formed the temporal and joint tests. Historical held-cell climatology is available, so geographic extrapolation is conditional on historical observations. Ridge and Random Forest models were compared with and without GNSS-R on identical rows, alongside zero-anomaly and persistence baselines.

## Results

| Metric | Value |
|---|---:|
| Scheduled days | 576/576 |
| Granules | 2,304 |
| QA-passing observations | 308,920 (17.73%) |
| Dense forest cells | 89/168 |
| Potential cell-months | 6,408 |
| Valid reflectivity | 4,187 (65.3%) |
| Valid reflectivity anomalies | 3,998 (62.4%) |
| Matched rows | 1,191 |

The expansion from two to eight scheduled days per month increased valid reflectivity cell-months from 565 to 4,187. Original covariate availability was 62.7% for EVI/NDVI, 85.6% for LAI, 100% for climate, and 0% for SMAP. The event maps for August–November 2023 exhibit heterogeneous anomalies; grey cells have insufficient support. The monthly regional medians use changing sets of cells, so spatial-composition effects remain possible.

![Geometry correction](../figures/03_geometry_adjustment.png)

![Regional monthly anomalies and observation support](../figures/03_monthly_anomalies.png)

| Model | Temporal RMSE | Joint RMSE | Temporal R² | Joint R² |
|---|---:|---:|---:|---:|
| Zero anomaly | .029119 | .026679 | -.206348 | -.074505 |
| Persistence | .039100 | .039398 | -1.174971 | -1.343353 |
| Ridge | .028055 | .026479 | -.119748 | -.058476 |
| Ridge + GNSS-R | .028067 | .026487 | -.120739 | -.059144 |
| RF | .028894 | .026937 | -.187770 | -.095383 |
| RF + GNSS-R | .028912 | .026665 | -.189272 | -.073401 |

![Matched model comparison](../figures/04_model_comparison.png)

Positive RMSE gain denotes improvement. Temporal gains were −0.000012 (Ridge, conditional 95% spatial-block bootstrap interval −0.000060 to 0.000052) and −0.000018 (RF, −0.000119 to 0.000149). Joint gains were −0.000008 and +0.000272 respectively. No joint interval was calculated because only three blocks qualify. All R² values are negative; conventional Ridge has the smallest RMSE on both tests. Negative R² compares to the observed test mean, not the seasonal-zero predictor.

![Event-period maps](../figures/05_drought_maps.png)

## Limitations and next research directions

Reflectivity combines effects of vegetation attenuation, soil moisture, roughness, geometry and scattering mechanisms. EVI is an optical response proxy, not independently measured vegetation water content. Optical cloud-related selection and irregular sampling limit representativeness. The simple geometry correction is empirical, not a physical retrieval. The 0.5-degree grid is an aggregation scale, not the sensor footprint. SMAP absence prevents a strict soil-moisture control. Conditional spatial-block bootstrap intervals do not capture all temporal dependencies or model uncertainty; only three held blocks limit geographic inference. Future work should use independent canopy water or vegetation optical depth observations, a physical scattering model, denser temporal coverage and geographically replicated drought events. The pilot does not establish either absence or presence of a physical forest-water sensitivity.

## Reproducibility

See the five notebooks, exact sample-day schedule, QC ledger, covariate panel, model predictions and metrics, and source documentation. The original pilot was expanded without modifying QA thresholds or holdout rules. Results are observational and have not been independently field validated. Dataset references are listed in [sources](../docs/sources.md).
