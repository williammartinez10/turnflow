from getpass import getpass
from time import monotonic

import pytest
import requests

import os


API = "http://127.0.0.1:18000"
FRONTEND = "http://localhost:5173"


@pytest.mark.skipif(
    os.getenv("TURNFLOW_RUN_QUEUE_UPDATE") != "1",
    reason="Requires a running local app and Staff credentials",
)

def test_queue_update_speed():
    from playwright.sync_api import TimeoutError as PlaywrightTimeout
    from playwright.sync_api import sync_playwright

    queue = input("Empty test Queue code: ").strip().upper()
    email = input("Staff email: ").strip()
    password = getpass("Staff password: ")

    with requests.Session() as session, sync_playwright() as playwright:
        def api(method, path, **kwargs):
            response = session.request(method, API + path, timeout=10, **kwargs)
            response.raise_for_status()
            return response.json()

        assert api("GET", "/load-test/sms-status") == {"sms_disabled": True}
        account = api("POST", "/auth/login", json={"email": email, "password": password})
        assert account["role"] == "staff" and account["active"]
        assert not api("GET", f"/database/customer/get_queue_{queue}"), (
            "Use an empty test Queue assigned to this Staff account."
        )

        browser = playwright.chromium.launch(slow_mo=300, headless=False)
        page = browser.new_page()
        on_time = 0

        def check_update(ticket, action, expected, started):
            heading = page.get_by_role("heading", name=expected, exact=True)
            try:
                heading.wait_for(state="visible", timeout=10_000)
            except PlaywrightTimeout:
                print(f"Ticket {ticket} | {action} | FAIL: expected update did not appear")
                return False

            elapsed = monotonic() - started
            passed = elapsed <= 10
            print(f"Ticket {ticket} | {action} | {elapsed:.2f}s | {'PASS' if passed else 'FAIL'}")
            return passed

        for number in range(1, 11):
            ticket = api("POST", "/database/customer/add_customer", json={
                "queue_code": queue,
                "phone_number": f"555-014-{number:04d}",
            })["ticket_id"]

            page.goto(f"{FRONTEND}/find-ticket")
            page.get_by_label("Queue Code", exact=True).fill(queue)
            page.get_by_label("Ticket Number", exact=True).fill(str(ticket))
            page.get_by_role("button", name="View Queue Status").click()
            page.get_by_role("heading", name="Waiting", exact=True).wait_for(timeout=10_000)

            called = api("PUT", f"/database/customer/call_customer/{queue}")
            started = monotonic()
            assert called["ticket_id"] == ticket and called["status"] == "called"
            on_time += check_update(ticket, "Call", "It's Your Turn", started)

            finished = api(
                "DELETE", f"/database/customer/pop_customer_from_{queue}",
                params={"ticket_id": ticket},
            )
            started = monotonic()
            assert finished["ticket_id"] == ticket and finished["status"] == "completed"
            on_time += check_update(ticket, "Finish", "Ticket no longer available", started)

        browser.close()

    print(f"\nOn time: {on_time}/20 ({on_time / 20:.0%})")
    assert on_time >= 19, "At least 19 of 20 updates must appear within 10 seconds."