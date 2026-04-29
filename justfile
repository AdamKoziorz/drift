install:
    uv sync

census:
    uv run python -m pipeline.flows.census

test:
    uv run pytest
