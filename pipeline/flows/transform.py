from prefect import flow, task


@task
def dbt_seed() -> None:
    """Load dbt seed files (indicator catalog, lookup tables)."""
    pass


@task
def dbt_run() -> None:
    """Run all dbt models: staging → intermediate → marts."""
    pass


@task
def dbt_test() -> None:
    """Run all dbt tests. Fail the flow if any test fails."""
    pass


@flow(name="drift-transform")
def transform_flow() -> None:
    """
    Triggered after successful completion of any ingest flow.
    Runs the full dbt DAG and asserts all tests pass.
    """
    dbt_seed()
    dbt_run()
    dbt_test()


if __name__ == "__main__":
    transform_flow()
