# Drift — Architectural Decisions

Decisions marked **[Phase 0]** are in effect now. Decisions marked **[Phase 2+]**
are confirmed for future phases but not yet implemented — they are recorded here
so the reasoning is preserved when the time comes.

## Analytics

* **Rates are never stored — only numerators and denominators.** Derived rates (percentages, ratios) cannot be interpolated across tract boundaries during harmonization. Raw additive counts must be harmonized first; rates are computed in intermediate or mart models afterward.
* **Three income measures are maintained in parallel** — absolute dollar brackets (for median derivation via interpolation), LIM-AT prevalence (for low-income rate), and decile groups (for relative position). They answer different questions and are not interchangeable.
* **Shelter cost burden and core housing need are distinct indicators.** They share thematic similarity but use different denominators and measure different things. Conflating them would produce misleading rates.
* **Dwelling value is excluded from the pipeline.** It exists in the Census Profile only as a pre-calculated median and average, neither of which can be harmonized across tract boundaries.

## Data Model

* **[Phase 0] Pipeline scope is controlled by the characteristic catalog, not SQL.** The indicator query joins against `data/reference/characteristic_id_catalog.csv` and filters on `role != 'skip'`. Adding a characteristic requires only a new CSV row — no code changes. (In Phase 2+ this catalog becomes a dbt seed; the principle is unchanged.)
* **[Phase 0] 2021 census tracts are the reference geography for all years.** All earlier census years will be harmonized forward to 2021 boundaries. Cross-year joins on raw tract IDs are prohibited.
* **[Phase 0] Census Profile data is ingested at the DA level and aggregated to CT via SQL.** The Ontario bulk CSV (98-401-X2021006) contains no CT rows. Rather than downloading the national CT product (98-401-X2021007), we load DA-level rows, build a `raw_da_ct_map` via spatial join (DA shapefile within CT shapefile), and aggregate additive counts to CT by summing. This approach reuses data already on disk and produces the DA-level population surface needed for Phase 1 crosswalk weighting.
* **[Phase 0] All Ontario DA rows are loaded into DuckDB raw; Toronto CMA filtering happens at the aggregation step.** This keeps ingestion dumb and filtering in the transformation layer. (In Phase 2+, this filtering moves into dbt staging.)
