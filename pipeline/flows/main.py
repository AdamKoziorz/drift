from prefect import flow

from pipeline.flows.affordable_housing import affordable_housing_flow
from pipeline.flows.analytics import analytics_flow
from pipeline.flows.census import census_flow
from pipeline.flows.harmonize import harmonize_flow
from pipeline.flows.permits import permits_flow
from pipeline.flows.transform import transform_flow


@flow(name="drift-pipeline-full")
def full_pipeline_flow() -> None:
    """
    Full rebuild: census + harmonization + all current-activity sources +
    transform + analytics. Use for initial setup or after a reference year
    update. Individual flows are normally run on their own schedules.
    """
    census_flow(year=2021)
    harmonize_flow(source_year=2016, target_year=2021)
    permits_flow()
    affordable_housing_flow()
    transform_flow()
    analytics_flow()


if __name__ == "__main__":
    full_pipeline_flow()
