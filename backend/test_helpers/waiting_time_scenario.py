"""Run the waiting-time scenario for a Queue serving one Customer at a time."""

from datetime import datetime
from getpass import getpass
from math import ceil
from statistics import median
from time import monotonic, sleep

import requests


BASE_URL = "http://127.0.0.1:18000"
MAX_MEDIAN_ERROR_SECONDS = 300
WARMUP_SERVICE_SECONDS = 150
FIRST_SERVICE_SECONDS = 180
TEST_SERVICE_SECONDS = (150, 120, 90)


def run(queue_code: str, staff_email: str, staff_password: str) -> float:
    with requests.Session() as session:
        def request(method, path, **kwargs):
            response = session.request(
                method, f"{BASE_URL}{path}", timeout=10, **kwargs
            )
            response.raise_for_status()
            return response.json()

        if request("GET", "/load-test/sms-status") != {"sms_disabled": True}:
            raise SystemExit("Use the local test server with SMS disabled.")

        account = request(
            "POST",
            "/auth/login",
            json={"email": staff_email, "password": staff_password},
        )
        if account.get("role") != "staff" or not account.get("active"):
            raise SystemExit("Sign in with an active Staff account.")

        customers = request("GET", f"/database/customer/get_queue_{queue_code}")
        if customers:
            raise SystemExit("Use a fresh, empty test Queue assigned to this Staff account.")

        def join(number):
            return request(
                "POST",
                "/database/customer/add_customer",
                json={
                    "queue_code": queue_code,
                    "phone_number": f"555-014-{number:04d}",
                },
            )

        def call(customer):
            called = request("PUT", f"/database/customer/call_customer/{queue_code}")
            if called["ticket_id"] != customer["ticket_id"] or called["status"] != "called":
                raise SystemExit("Staff called a different ticket than expected.")
            return called

        def finish(customer, service_seconds, started):
            sleep(max(0, service_seconds - (monotonic() - started)))
            result = request(
                "DELETE",
                f"/database/customer/pop_customer_from_{queue_code}",
                params={"ticket_id": customer["ticket_id"]},
            )
            if result["status"] != "completed":
                raise SystemExit("Staff could not finish the expected ticket.")

        print("Staff setup: one active, assigned Staff account.", flush=True)
        print("Creating a 150-second service sample through the API.", flush=True)
        warmup = join(1)
        call(warmup)
        finish(warmup, WARMUP_SERVICE_SECONDS, monotonic())

        current = join(2)
        call(current)
        current_started = monotonic()

        # All three Customers join while Staff is still serving the same ticket.
        cases = []
        for position in range(1, 4):
            customer = join(position + 2)
            ticket = request(
                "GET",
                "/database/customer/get_ticket",
                params={
                    "queue_code": queue_code,
                    "ticket_number": customer["ticket_id"],
                },
            )
            seconds = ticket["estimated_wait_seconds"]

            if (
                ticket["status"] != "waiting"
                or ticket["position"] != position
                or ticket["now_serving"] != [current["ticket_id"]]
            ):
                raise SystemExit("The Queue did not match the predefined test case.")

            # These cases should show a numeric minute estimate on the page.
            if not isinstance(seconds, (int, float)) or seconds < 60:
                raise SystemExit(
                    f"FAIL: ticket {customer['ticket_id']} did not receive "
                    f"a numeric minute estimate at join (API value: {seconds})."
                )

            displayed_seconds = ceil(seconds / 60) * 60
            cases.append((customer, displayed_seconds))
            print(
                f"Ticket {customer['ticket_id']} joined at position {position}. "
                f"Displayed estimate: {displayed_seconds // 60} min.",
                flush=True,
            )

        finish(current, FIRST_SERVICE_SECONDS, current_started)

        errors = []
        for (customer, estimated), service_seconds in zip(cases, TEST_SERVICE_SECONDS):
            called = call(customer)
            started = monotonic()

            joined_at = datetime.fromisoformat(customer["time"])
            called_at = datetime.fromisoformat(called["called_time"])
            actual = (called_at - joined_at).total_seconds()
            error = abs(estimated - actual)
            errors.append(error)

            print(
                f"Ticket {customer['ticket_id']}: estimate {estimated}s, "
                f"actual {actual:.1f}s, absolute error {error:.1f}s.",
                flush=True,
            )
            finish(customer, service_seconds, started)

        median_error = median(errors)
        print(f"\nMedian absolute error: {median_error:.1f}s across {len(errors)} tickets.")
        return median_error


if __name__ == "__main__":
    median_error = run(
        input("Fresh test Queue code: ").strip(),
        input("Staff email: ").strip(),
        getpass("Staff password: "),
    )
    if median_error > MAX_MEDIAN_ERROR_SECONDS:
        raise SystemExit("FAIL: median absolute error exceeded 300 seconds.")
    print("PASS: median absolute error was at most 300 seconds.")
