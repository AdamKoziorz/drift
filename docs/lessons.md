# Drift — Lessons

## Geography
* Toronto CMA code is 535; 3520 is the Census Subdivision (city boundary) — wrong scope
* The Ontario bulk CSV (98-401-X2021006) contains NO Census Tract rows — GEO_LEVEL values are Country, Province, Census division, Census subdivision, and Dissemination area only
* CT-level profile data is available as a separate national product: 98-401-X2021007 ("Census Metropolitan Areas, Tracted Census Agglomerations and Census Tracts")
* Alternative to downloading the CT product: aggregate DA-level rows → CT via spatial join (DAs respect CT boundaries; polygon join is safer than centroid-based join)
* Filter Toronto CMA CTs by CTUID prefix `535` in the CT shapefile (`lct_000a21a_e`)
* Use DBF boundary files, not CBF — CBF clips at coastlines and breaks area calculations
* Use Shapefile format — GeoPandas reads it natively, no extra GDAL setup needed
* Census tracts are our unit of analysis — not social planning neighbourhoods or dissemination areas
* Geographic attribute file (92-151-X) is not needed until Phase 3 crosswalk building

## Census Profile
* Download without confidence intervals for 2021; download with CIs for 2011 NHS specifically
* Tenure (owner/renter, IDs 1414–1416) is 25% sample data — not 100% short-form
* Period of construction (1440–1448) is 25% sample data — not 100% short-form
* "Bachelor's degree or higher" subtotal is characteristic ID 2024, not 2021
* Dwelling value only exists as median/average in the profile — not harmonizable, known gap
* Characteristic 297 ($100k+ income) is a subtotal of 298–300 — skip it to avoid double-counting
* Decile group subtotals 366 (bottom half) and 372 (top half) are similarly skipped
* LIM-AT chosen over LICO because LICO varies by community size class (inconsistent cross-tract)
* Shelter cost: 1465–1467 is the combined shelter-cost-to-income ratio; 1469–1478 is the separate "core housing need" composite — different denominators, different metrics

## Spatial Joins and DA→CT Linkage
* The DA shapefile (`lda_000a21a_e`) has no CTUID column; the CT shapefile (`lct_000a21a_e`) has no DAUID column — the only link between them is geometry
* StatCan defines DA boundaries to never cross CT boundaries, so every DA falls cleanly inside exactly one CT; the spatial join (`predicate='within'`) is deterministic, not an approximation
* The DAUID in the census CSV `ALT_GEO_CODE` column is the join key to the DA→CT mapping table; CT-level totals are produced by `SUM` over additive DA counts grouped by CTUID
* This is categorically different from Phase 3 crosswalk building, where 2016 CT polygons straddle 2021 CT polygons and require population-weighted apportionment — that is the hard spatial math; the DA→CT join within a single census year is exact

## Pipeline Rules
* Rates cannot be interpolated across tract boundaries — only additive counts can be harmonized
* Always store numerator and denominator separately; compute rates only after harmonization
* `characteristic_id_catalog.csv` lives in `data/reference/` (Phase 0); will move to `dbt/seeds/` when dbt is introduced in Phase 2
* Adding a characteristic to the pipeline = one new row in `characteristic_id_catalog.csv`, no SQL changes
* `characteristic_id_catalog.csv` must use proper CSV quoting — income bracket names like `$5,000 to $9,999` contain commas that break naive parsers; always use `csv.writer` with `QUOTE_MINIMAL` when editing programmatically
