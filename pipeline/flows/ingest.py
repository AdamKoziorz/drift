from prefect import flow, task


@task
def extract_census() -> None:
    pass


@task
def extract_toronto_open_data() -> None:
    pass


@task
def extract_cmhc() -> None:
    pass


@flow(name="drift-ingest")
def ingest_flow() -> None:
    extract_census()
    extract_toronto_open_data()
    extract_cmhc()
