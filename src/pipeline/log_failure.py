"""Write a FAILED row to the pipeline run log when the workflow fails."""
import os
import uuid

from src.load.load_navall import log_step
from src.load.sf_conn import get_connection


def main() -> None:
    url = os.environ.get("RUN_URL", "")
    with get_connection() as conn:
        log_step(conn.cursor(), uuid.uuid4().hex[:12], "github_actions_pipeline",
                 "FAILED", message=f"Workflow failed: {url}"[:500])


if __name__ == "__main__":
    main()
