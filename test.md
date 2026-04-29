flowchart TD
    subgraph Sources["External Data Sources"]
        direction LR
        SC_C["Stats Canada\nCensus Profile"]
        SC_B["Stats Canada\nBoundary Files"]
        TP["Toronto\nBuilding Permits"]
        TAP["Toronto Address\nPoints"]
        AH["Affordable Housing\nPipeline"]
    end

    subgraph Cadence["Trigger Cadence"]
        direction LR
        T1["Manual\nevery 5 yrs"]
        T2["Monthly\nautomated"]
        T3["Quarterly\nautomated"]
    end

    subgraph Prefect["Prefect — Orchestration Layer"]
        direction LR
        FC["census.py\n+ harmonize.py"]
        FP["permits.py"]
        FA["affordable_housing.py"]
        FT["transform.py\ndbt run + test"]
        FAN["analytics.py\nOLS + GWR"]
    end

    subgraph DB["DuckDB — Storage"]
        Raw["Raw tables\ndata/raw/"]
    end

    subgraph DBT["dbt — Transformation Layers"]
        direction TB
        STG["Staging\nraw → cleaned\none model per source"]
        INT["Intermediate\ntract harmonization\ngeocoded permits\nareal interpolation"]
        MRT["Marts\ntract-level indicators\nper census year"]
    end

    subgraph Analytics["Analytics"]
        OLS["OLS Regression\nglobal relationships"]
        GWR["GWR\nspatially-varying\nrelationships"]
    end

    API["FastAPI\nWGS84 output\nEPSG 4326"]
    FE["MapLibre GL\nInteractive Map\nDashboard"]

    %% Cadence → Flows
    T1 --> FC
    T2 --> FP
    T3 --> FA

    %% Sources → Flows
    SC_C & SC_B --> FC
    TP & TAP --> FP
    AH --> FA

    %% Flows → Storage
    FC --> Raw
    FP --> Raw
    FA --> Raw

    %% Storage → Transform
    Raw --> FT

    %% dbt layers
    FT --> STG --> INT --> MRT

    %% Analytics
    MRT --> FAN --> OLS & GWR

    %% API
    MRT --> API --> FE

    %% Notes
    note1["All internal spatial ops\nEPSG:32617 UTM Zone 17N"]
    note2["2011 = NHS voluntary survey\nflagged throughout"]