from prefect import flow

from pipeline.flows.ingest import ingest_flow


@flow(name="drift-pipeline")
def main_flow() -> None:
    ingest_flow()


if __name__ == "__main__":
    main_flow()
