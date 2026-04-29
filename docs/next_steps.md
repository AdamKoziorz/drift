# Next Steps — Phase 1 Completion

## What Needs to Be Built

Phase 1 milestone: one Census year can be loaded, staged, tested, and queried.
The data is already on disk. The remaining work is all pipeline and transformation code.

### 1. Fix the seed location

dbt expects seeds in `dbt/seeds/`, not `data/seeds/`. Move the file and update `.gitignore`
so `data/seeds/` is no longer tracked.

```
mv data/seeds/characteristic_id_catalog.csv dbt/seeds/
```

### 2. Implement `validate_raw_files` in `pipeline/flows/census.py`

A simple guard that asserts the expected files exist and the CSV header matches the known
schema before any loading begins. Should raise a clear error if anything is missing.

Files to validate:
- `data/raw/98-401-X2021006_Ontario_eng_CSV/98-401-X2021006_English_CSV_data_Ontario.csv`
- `data/raw/lct_000a21a_e/lct_000a21a_e.shp`
- `data/raw/lda_000a21a_e/lda_000a21a_e.shp`

### 3. Implement `load_raw_to_duckdb` in `pipeline/flows/census.py`

This is the main task. It has three sub-steps:

**3a. Load the census CSV → `raw_census_profile`**

Read `98-401-X2021006_English_CSV_data_Ontario.csv` using DuckDB's native CSV reader
(much faster than pandas for an 8 GB file). Filter to `GEO_LEVEL = 'Dissemination area'`
at read time to avoid loading the country/province/CSD/CD rows.

```python
con.execute("""
    CREATE OR REPLACE TABLE raw_census_profile AS
    SELECT *
    FROM read_csv_auto('data/raw/.../98-401-X2021006_English_CSV_data_Ontario.csv')
    WHERE GEO_LEVEL = 'Dissemination area'
""")
```

**3b. Load CT boundaries → `raw_tract_boundaries`**

Read the CT shapefile with GeoPandas, reproject to EPSG:32617, filter to Toronto CMA
(CTUID prefix `535`), then write to DuckDB using the spatial extension.

**3c. Build the DA→CT mapping → `raw_da_ct_map`**

Read the DA shapefile with GeoPandas, reproject to EPSG:32617, filter to Ontario
(PRUID = '35'). Spatial join (predicate `within`) against the Toronto CT polygons.
Result is a two-column table: `dauid`, `ctuid`. Store in DuckDB.

This table is the bridge that makes the census CSV queryable at the CT level.

### 4. Write `dbt/seeds/` config in `dbt_project.yml`

Set column types for `characteristic_id_catalog`:

```yaml
seeds:
  drift:
    characteristic_id_catalog:
      +column_types:
        characteristic_id: integer
        is_long_form: boolean
```

### 5. Write `dbt/models/staging/stg_census_profile.sql`

Filters and cleans the raw DA-level census data:
- Join `raw_census_profile` to `raw_da_ct_map` (DA is within a Toronto CMA CT)
- Join to `characteristic_id_catalog` seed
- Filter to `role != 'skip'`
- Cast `C1_COUNT_TOTAL` to integer, alias as `count_total`
- Keep `ctuid`, `dauid`, `census_year`, `characteristic_id`, `category`, `role`,
  `is_long_form`, `count_total`

### 6. Write `dbt/models/staging/stg_tract_boundaries.sql`

Selects from `raw_tract_boundaries`:
- Keep `ctuid`, `ctname`, `census_year`, `geometry`
- One row per CT

### 7. Write `dbt/models/intermediate/int_census_ct_counts.sql`

Aggregates the DA-level staging rows up to CT level:

```sql
SELECT
    ctuid,
    census_year,
    characteristic_id,
    SUM(count_total) AS count_total
FROM {{ ref('stg_census_profile') }}
GROUP BY ctuid, census_year, characteristic_id
```

This is where DA rows collapse into one row per CT per characteristic.

### 8. Fill in `schema.yml` column descriptions and tests

Every model needs:
- A description for each column
- `not_null` tests on `ctuid`, `census_year`, `characteristic_id`
- `unique` test on the grain (e.g., `[ctuid, census_year, characteristic_id]` for the
  intermediate model)
- An `accepted_values` test for `role` and `census_year`

### 9. Run and verify

```bash
just install          # uv sync + npm install
uv run python -m pipeline.flows.census   # loads DuckDB
uv run dbt seed       # loads characteristic_id_catalog
uv run dbt run        # builds staging and intermediate models
uv run dbt test       # runs schema tests
```

Spot-checks after running:
- `SELECT COUNT(DISTINCT ctuid) FROM int_census_ct_counts` should be ~531 (city of
  Toronto CTs; more if you include full CMA)
- `SELECT count_total FROM int_census_ct_counts WHERE characteristic_id = 8` should
  show population totals that sum to roughly Toronto's 2021 population (~2.8M for city,
  ~6.2M for CMA)
- Verify a known tract: CT 5350001.00 (downtown) should have high renter rates

---

## What to Learn Before Advancing

These are the topics you need to be able to speak to fluently in an interview. Each one
connects directly to a design decision in this project.

### 1. The Statistics Canada Census — structure and limitations

**What to know:**
- The Census Profile is released at multiple geographic levels; you need to know which
  product to download for which geography
- 2011 used the National Household Survey (voluntary replacement for the long-form) —
  response rates were lower and uneven across neighbourhoods; estimates are less reliable
  and must be flagged wherever they appear
- Long-form (25% sample) variables carry larger margins of error in small tracts than
  short-form (100%) variables
- Medians and averages in the profile are pre-computed by StatCan and cannot be
  area-weighted across tract boundaries — you must use the underlying count distributions

**Why it matters here:** Every design decision about what goes in `characteristic_id_catalog`
traces back to these constraints. You should be able to explain why dwelling value is
excluded, why medians are skipped, and why 2011 gets a UI flag.

### 2. Census geography hierarchy and why boundaries change

**What to know:**
- Geographic hierarchy: Country → Province → Census Division → Census Subdivision →
  Census Tract → Dissemination Area → Dissemination Block
- Census tracts are defined within Census Metropolitan Areas (CMAs) and Census
  Agglomerations (CAs) only — rural areas have no CTs
- Tract boundaries are redrawn between census cycles when population thresholds are
  crossed (target: 2,500–8,000 people); a single 2016 tract may be split into two 2021
  tracts or merged with a neighbour
- This means you cannot compare `CTUID = '5350001.00'` in 2016 to the same ID in 2021
  without verifying they refer to the same geography

**Why it matters here:** This is the reason Phase 3 (harmonization) is the hardest part
of the project and why the crosswalk table is the most important intermediate artifact.
Being able to explain "why you can't just join on tract ID" is a core competency question.

### 3. Area-weighted vs. population-weighted interpolation

**What to know:**
- When a 2016 tract splits into two 2021 tracts, you need to allocate the 2016 population
  counts across the two 2021 pieces
- Area-weighted: allocate proportionally to the share of the 2016 polygon's area that
  falls in each 2021 polygon. Simple but wrong — population is not evenly distributed
- Population-weighted: use dissemination area population as a finer-grain surface.
  Find which DAs fall in the overlap zone, sum their populations, allocate proportionally.
  More correct because it reflects where people actually live
- Drift uses population-weighted interpolation via DA population surfaces

**Why it matters here:** This is the methodological justification for why we load DA-level
data at all — DAs are the weighting surface, not just the finest available census grain.
If an interviewer asks "why DAs and not just CTs?", this is the answer.

### 4. Additive vs. non-additive statistics

**What to know:**
- Additive: counts, totals, numerators — can be summed across geographies safely
- Non-additive: percentages, rates, averages, medians — summing or averaging across
  geographies produces wrong answers
- Example of the error: if tract A has 40% renters and tract B has 60% renters, the
  merged area is not 50% renters — you must go back to the raw counts
- Medians are especially tricky: to aggregate medians from DA to CT you need the
  underlying distribution (histogram), not the median value itself

**Why it matters here:** The `role` column in `characteristic_id_catalog` is the
enforcement mechanism. Characteristics marked `numerator` or `denominator` are additive.
Rates are never stored — only computed after harmonization. This is stated in CLAUDE.md
and every dbt model must respect it.

### 5. Dissemination areas and their role in this pipeline

**What to know:**
- DAs are the finest geographic level for which full Census Profile data is released
- Population target: 400–700 people per DA
- DA boundaries respect CT boundaries — a DA is never split across two CTs
- This makes the DA→CT spatial join deterministic: every DA has exactly one parent CT

**Why it matters here:** The entire Phase 1 ingestion strategy rests on this fact.
If a DA could straddle two CTs, the spatial join would produce ambiguous results and
you would need a different strategy (like downloading the national CT product directly).

### 6. Coordinate reference systems (CRS)

**What to know:**
- WGS84 / EPSG:4326: latitude/longitude in degrees; used for GPS, web maps, GeoJSON.
  Distances and areas computed in degrees are meaningless
- UTM Zone 17N / EPSG:32617: a projected system where units are metres. Toronto falls
  in this zone. Distances and areas are accurate
- All internal spatial joins must be done in EPSG:32617; if you compute area or distance
  in 4326 you will get wrong answers
- API output converts back to 4326 because browsers and MapLibre expect it

**Why it matters here:** The CLAUDE.md hard rule "CRS validation before every spatial join"
exists because CRS mismatches produce silently wrong results — the join completes but
matches the wrong geometries. This is a common real-world spatial data bug.

### 7. dbt layers and why they exist

**What to know:**
- Staging (`stg_`): one model per source, one-to-one with raw tables. Only cleaning,
  casting, and renaming — no business logic. Staging models are the contract between
  raw data and the rest of the pipeline
- Intermediate (`int_`): joins, aggregations, and transformations that don't belong in
  staging but aren't final mart outputs. The DA→CT rollup lives here
- Marts (`mart_`): final tables shaped for consumption by the API or analytics scripts.
  Contain rates and derived indicators computed from harmonized counts

**Why it matters here:** The layered approach means any source change (e.g., StatCan
reformats the CSV) is isolated to one staging model. The intermediate and mart models
don't need to change. This is the "separation of concerns" argument for dbt.

### 8. Geographically Weighted Regression vs. OLS

**What to know:**
- OLS (Ordinary Least Squares): one set of coefficients for the whole study area.
  Assumes the relationship between X and Y is the same everywhere
- GWR (Geographically Weighted Regression): fits a separate local regression at each
  location, weighted by proximity to neighbours. Produces a coefficient surface — the
  relationship between X and Y can vary across space
- GWR outputs (local R², local coefficients, residuals) are exploratory, not causal.
  You can see where a predictor is more or less associated with the outcome, but you
  cannot claim it causes displacement
- Required diagnostics: OLS baseline, VIFs (collinearity), Moran's I on residuals
  (spatial autocorrelation), bandwidth sensitivity

**Why it matters here:** The Zhong thesis methodology (which Drift replicates) uses GWR
to show that the relationship between income change and other indicators varies across
Toronto neighbourhoods. If an interviewer asks about the analytics layer, you need to
explain why GWR is used instead of OLS and what the outputs mean.

### 9. The project's stance on gentrification

**What to know:**
- Drift does not label tracts as "gentrifying" — it exposes indicators and lets users
  draw conclusions
- This is a deliberate methodological and ethical choice: "gentrification" classifications
  are contested, sensitive, and depend on value judgments about which indicators matter
  and at what thresholds
- The dashboard shows change in income distribution, tenure, shelter cost burden,
  visible minority share, etc. — it does not aggregate these into a single score

**Why it matters here:** This will almost certainly come up in an interview. "Why don't
you just classify tracts as gentrifying?" is the obvious question. The answer is about
analytical humility, avoiding misuse of contested labels, and respecting that different
stakeholders (tenants, planners, researchers, journalists) have legitimately different
frames for interpreting the same data.

### 10. Shelter cost burden and core housing need — the distinction

**What to know:**
- Shelter cost burden: spending 30%+ of gross income on housing costs. Denominator is
  all households with income > 0. Simple ratio
- Core housing need (StatCan definition): a household is in core need if it fails at
  least one of three adequacy standards (affordability, suitability, condition) AND
  could not afford suitable housing in the local market even by spending 30% of income
- The pipeline tracks both separately because they have different denominators, different
  policy relevance, and are not interchangeable

**Why it matters here:** Housing policy interviewers will probe whether you understand the
difference. If you conflate them, it signals shallow engagement with the domain.
