from __future__ import annotations

from functools import lru_cache
import os
from pathlib import Path
from typing import Any

from google.cloud import bigquery
from google.oauth2 import service_account

ACTIVE_PROJECT_ID = os.getenv("GCP_PROJECT_ID", "YOUR_PROJECT_ID")
PUBLIC_DATASET = "bigquery-public-data.thelook_ecommerce"
SERVICE_ACCOUNT_PATH = Path(__file__).with_name("service-account.json")


@lru_cache(maxsize=1)
def _get_bigquery_client() -> bigquery.Client:
    """Builds a BigQuery client using local service account credentials."""
    if not SERVICE_ACCOUNT_PATH.exists():
        raise FileNotFoundError(
            "Missing service-account.json in project root. "
            "Place it next to tools.py."
        )

    credentials = service_account.Credentials.from_service_account_file(
        str(SERVICE_ACCOUNT_PATH)
    )
    return bigquery.Client(credentials=credentials, project=ACTIVE_PROJECT_ID)


def query_bigquery(sql: str) -> list[dict[str, Any]]:
    """
    MCP tool: run SQL against the public TheLook Ecommerce dataset.

    Args:
        sql: SQL query string.

    Returns:
        Query results as a clean list of dictionaries.
    """
    client = _get_bigquery_client()
    job_config = bigquery.QueryJobConfig(
        default_dataset=PUBLIC_DATASET,
        use_legacy_sql=False,
    )

    query_job = client.query(sql, job_config=job_config)
    dataframe = query_job.result().to_dataframe(create_bqstorage_client=False)
    return dataframe.to_dict(orient="records")


def query_bigquery_dataframe(sql: str):
    """Optional helper for callers that prefer a pandas DataFrame."""
    client = _get_bigquery_client()
    job_config = bigquery.QueryJobConfig(
        default_dataset=PUBLIC_DATASET,
        use_legacy_sql=False,
    )
    return client.query(sql, job_config=job_config).result().to_dataframe(
        create_bqstorage_client=False
    )


# Google ADK tool registration (MCP-friendly) when available.
try:
    from google.adk.tools import FunctionTool

    query_bigquery_tool = FunctionTool(query_bigquery)
    TOOLSET = [query_bigquery_tool]
except Exception:
    # Fallback keeps the function directly usable even without ADK runtime.
    TOOLSET = [query_bigquery]

