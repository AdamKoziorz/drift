# Next Steps — Phase 0

## What Phase 0 Accomplishes

Load 2021 census data into DuckDB, calculate 3–5 indicators at the tract level,
export them as GeoJSON, and render a working choropleth on a static HTML page.
No orchestration, no dbt, no API — just raw data → SQL → map.

---

## Step 1: Run the census ingest

The raw files are already on disk. This will populate `data/drift.duckdb` with
three tables: `raw_census_profile`, `raw_tract_boundaries`, `raw_da_ct_map`.

```bash
just census
```

Spot-check after it runs:

```python
import duckdb
con = duckdb.connect("data/drift.duckdb")
con.execute("SELECT COUNT(*) FROM raw_census_profile").fetchone()   # ~4M rows
con.execute("SELECT COUNT(*) FROM raw_tract_boundaries").fetchone() # ~531 Toronto CTs
con.execute("SELECT COUNT(*) FROM raw_da_ct_map").fetchone()        # ~3500 DAs
```

---

## Step 2: Aggregate DA counts to CT level

The census CSV is at the Dissemination Area level. Use the DA→CT map to roll up
additive counts to Census Tracts. Do this directly in DuckDB SQL.

```sql
CREATE OR REPLACE TABLE ct_counts AS
SELECT
    m.ctuid,
    p.census_year,
    p.characteristic_id,
    SUM(p.count_total) AS count_total
FROM raw_census_profile p
JOIN raw_da_ct_map m ON p.dauid = m.dauid
GROUP BY m.ctuid, p.census_year, p.characteristic_id;
```

Cross-check: `SELECT SUM(count_total) FROM ct_counts WHERE characteristic_id = 8`
should be roughly Toronto CMA's 2021 population (~6.2M).

---

## Step 3: Calculate indicators

Use `data/reference/characteristic_id_catalog.csv` to look up which
`characteristic_id` values correspond to which variables. For Phase 0, start with
these five (all are additive counts, no medians or rates):

| Indicator | IDs needed |
|---|---|
| Renter share | denominator: 1414, numerator: 1416 |
| LIM-AT (low income) share | denominator: 335, numerator: 340 |
| Shelter cost burden (30%+) | denominator: 1465, numerator: 1467 |
| Share 25–44 years old | denominator: 8, numerator: sum(16–19) |
| Bachelor's degree or higher | denominator: 2014, numerator: 2024 |

Example for renter share — always store numerator and denominator, compute the
rate after:

```sql
CREATE OR REPLACE TABLE ct_indicators AS
SELECT
    ctuid,
    census_year,
    SUM(CASE WHEN characteristic_id = 1414 THEN count_total END) AS tenure_total,
    SUM(CASE WHEN characteristic_id = 1416 THEN count_total END) AS renter_count,
    ROUND(
        SUM(CASE WHEN characteristic_id = 1416 THEN count_total END) * 1.0 /
        NULLIF(SUM(CASE WHEN characteristic_id = 1414 THEN count_total END), 0),
        4
    ) AS renter_share
FROM ct_counts
WHERE characteristic_id IN (1414, 1416)
GROUP BY ctuid, census_year;
```

---

## Step 4: Export as GeoJSON

Join indicators to tract geometry and export. Keep WGS84 (EPSG:4326) for the browser.

```python
import duckdb
import geopandas as gpd
from shapely import wkt

con = duckdb.connect("data/drift.duckdb")

df = con.execute("""
    SELECT b.ctuid, b.ctname, b.geom_wkt, i.renter_share
    FROM raw_tract_boundaries b
    JOIN ct_indicators i ON b.ctuid = i.ctuid
""").df()

df["geometry"] = df["geom_wkt"].apply(wkt.loads)
gdf = gpd.GeoDataFrame(df, geometry="geometry", crs="EPSG:32617")
gdf = gdf.to_crs("EPSG:4326").drop(columns="geom_wkt")
gdf.to_file("data/processed/indicators_2021.geojson", driver="GeoJSON")
```

---

## Step 5: Build a static HTML map

Create `frontend/index.html` with MapLibre GL loaded from CDN. Load the GeoJSON
file locally (use a dev server or Python's `http.server`). Colour tracts by
`renter_share` using a sequential colour scale.

Minimum working example:

```html
<!DOCTYPE html>
<html>
<head>
  <link href="https://unpkg.com/maplibre-gl/dist/maplibre-gl.css" rel="stylesheet" />
  <script src="https://unpkg.com/maplibre-gl/dist/maplibre-gl.js"></script>
  <style> body, #map { margin: 0; height: 100vh; } </style>
</head>
<body>
  <div id="map"></div>
  <script>
    const map = new maplibregl.Map({
      container: 'map',
      style: 'https://demotiles.maplibre.org/style.json',
      center: [-79.38, 43.70],
      zoom: 10
    });

    map.on('load', () => {
      fetch('data/processed/indicators_2021.geojson')
        .then(r => r.json())
        .then(data => {
          map.addSource('tracts', { type: 'geojson', data });
          map.addLayer({
            id: 'tracts-fill',
            type: 'fill',
            source: 'tracts',
            paint: {
              'fill-color': [
                'interpolate', ['linear'],
                ['get', 'renter_share'],
                0, '#fff7ec', 0.3, '#fc8d59', 0.7, '#7f0000'
              ],
              'fill-opacity': 0.75
            }
          });
        });
    });
  </script>
</body>
</html>
```

Serve it:
```bash
python -m http.server 8080
# open http://localhost:8080/frontend/index.html
```

---

## What to Learn Before Advancing to Phase 1

Before moving on to harmonization (Phase 1), you should be able to answer these
from memory:

1. Why is census data at the DA level and not the CT level in the bulk CSV?
2. Why do we sum counts before computing the rate (not average the rates)?
3. Why does the spatial join use `predicate='within'` and why is that safe here?
4. What does EPSG:32617 give you that EPSG:4326 does not, and why does it matter?
5. What would break if you tried to compare a 2016 CT directly to a 2021 CT?
6. Which of the Phase 0 indicators are 100% short-form data vs. 25% sample data,
   and why does that matter for how confident you can be in small-tract estimates?

If you can answer all six fluently, Phase 1 (boundary harmonization) is the right
next challenge.
