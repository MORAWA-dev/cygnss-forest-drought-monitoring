# GNSS-R satellite monitoring of forest drought stress in the southern Amazon

Ibrahim Kabore | Independent research pilot

**Status:** analysis pending. Fill this report only after observing and validating the actual output files.

## Abstract

State the research question, sampling schedule, actual valid observations, held-out model comparison, uncertainty and limitations. Do not present a canopy-water retrieval or claim predictive gains without measured evidence.

## Introduction

Explain why L-band GNSS-R may be responsive to vegetation attenuation and soil moisture. Define the competing effects of roughness, water contamination and observation geometry.

## Study area and datasets

- Southern Amazon pilot bounds: 62–55°W, 13–7°S.
- Study period: 2019–2024; August–November 2023 is a candidate drought comparison window, not a prevalidated classification.
- CYGNSS L1 v3.2, MODIS MOD13Q1/MOD15A2H, SMAP L3 v005/v006, CHIRPS, ERA5-Land, WorldCover 2021.
- Report actual forest-grid count, sampling dates, selected spacecraft, QA masks and physical ranges.

## Methods

Document all QA choices, native reflectivity conversion to dB, angle/spacecraft correction and fit scope, 0.5° grid, cell-month coverage threshold, optical/SMAP quality, historical baseline, next-month EVI target and exact spatial/temporal evaluation design.

## Results

### Acquisition and coverage

[Report available granules, raw AOI points, rejected points, valid cell-months, missingness and maps. Include geometry diagnostics before and after adjustment.]

### Drought anomalies

[Report candidate drought-window precipitation and VPD departures, EVI and reflectivity anomalies, observed sample support, and limitations. Avoid attributing reflectivity change to a single mechanism.]

### Predictive comparison

[Include seasonal-zero and persistence baselines; paired Ridge and RF test RMSE/MAE/R², sample size, block count and conditional bootstrap gain. Report negative or uncertain gains.]

## Discussion

Explain sensitivity versus retrieval. Address coarse and irregular footprints, cloud gaps, confounding surface moisture and roughness, static tree cover, and no independent field validation.

## Conclusion

[Answer the research question using the actual evidence only.]

## References

Use the dataset DOI and the primary sources in docs/sources.md, and cite dataset-specific acknowledgments.
