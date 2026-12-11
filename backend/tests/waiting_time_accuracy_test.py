"""Opt-in, real-time API test for the report's Waiting-Time Accuracy metric."""

import os
import pytest
from backend.test_helpers.waiting_time_scenario import MAX_MEDIAN_ERROR_SECONDS, run


@pytest.mark.integration
def test_waiting_time_accuracy():
    if os.getenv("TURNFLOW_RUN_WAIT_ACCURACY") != "1":
        pytest.skip("Set TURNFLOW_RUN_WAIT_ACCURACY=1 to run the 12-minute scenario.")

    settings = ("TURNFLOW_TEST_QUEUE", "TURNFLOW_TEST_STAFF_EMAIL", "TURNFLOW_TEST_STAFF_PASSWORD")
    missing = [name for name in settings if not os.getenv(name)]
    if missing:
        pytest.fail(f"Missing test settings: {', '.join(missing)}", pytrace=False)

    median_error = run(*(os.environ[name] for name in settings))
    assert median_error <= MAX_MEDIAN_ERROR_SECONDS, (
        f"Median absolute error was {median_error:.1f}s, "
        f"above the {MAX_MEDIAN_ERROR_SECONDS}s target."
    )
