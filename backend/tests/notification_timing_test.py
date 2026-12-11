"""Measure approaching-turn SMS timing, optionally sending live Twilio texts."""

import asyncio
from contextlib import contextmanager
import os
import re
from time import monotonic
from types import SimpleNamespace

import pytest
from dotenv import load_dotenv


def test_approaching_turn_sms_submitted_within_ten_seconds(monkeypatch):
    live = os.getenv("TURNFLOW_LIVE_SMS") == "1"
    recipient_phone = None
    if live:
        load_dotenv("backend/.env")
        if not all(os.getenv(key, "").strip() for key in (
            "TWILIO_ACCOUNT_SID", "TWILIO_AUTH_TOKEN", "TWILIO_PHONE_NUMBER"
        )):
            pytest.fail("Configure Twilio in backend/.env before running the live test.")
        number = input("Enter your phone number to receive 20 live test texts: ")
        recipient_phone = re.sub(r"\D", "", number)
        if not re.fullmatch(r"(?:1)?[0-9]{10}", recipient_phone):
            pytest.fail("Enter a 10-digit phone number, optionally prefixed with +1.")

    monkeypatch.setenv("SESSION_SECRET_KEY", "notification-timing-test")
    monkeypatch.setenv("SMS_ENABLED", "true")

    from backend.REST_API import main as api

    monkeypatch.setattr(api.app.state, "disable_approaching_sms", False, raising=False)

    case_count = 20
    deadline_seconds = 10
    threshold = api.APPROACHING_TURN_SECONDS
    phones = {ticket: f"555-015-{ticket:04d}" for ticket in range(1, case_count + 1)}
    crossed_at = {}
    submitted_at = {}
    accepted_at = {}
    finished = set()
    claimed = set()
    send_sms = api.send_sms

    def candidates():
        return [(ticket, "SMS-TEST", ticket) for ticket in crossed_at if ticket not in claimed]

    def get_ticket(_, _queue_code, ticket_id):
        # Each crossing follows the test clock, independently of the worker's polling.
        estimate = threshold + 1 if monotonic() < crossed_at[ticket_id] else threshold
        return {"status": "waiting", "estimated_wait_seconds": estimate}

    @contextmanager
    def database_cursor(**_kwargs):
        recipient = None

        def execute(_query, params):
            nonlocal recipient
            ticket_id, = params
            if ticket_id not in claimed:
                claimed.add(ticket_id)
                recipient = {"phone_number": phones[ticket_id]}

        yield SimpleNamespace(commit=lambda: None), SimpleNamespace(
            execute=execute, fetchone=lambda: recipient
        )

    def submit_sms(phone, body):
        assert "coming up" in body
        submitted_at[phone] = monotonic()
        if live:
            # Only the number entered for this run reaches the real provider.
            sid = send_sms(recipient_phone, body)
            if sid:
                accepted_at[phone] = monotonic()
            finished.add(phone)
            return sid
        return "test-message"

    monkeypatch.setattr(api, "approaching_sms_candidates", candidates)
    monkeypatch.setattr(api.customerHandler, "get_ticket2", get_ticket)
    monkeypatch.setattr(api, "database_cursor", database_cursor)
    monkeypatch.setattr(api, "send_sms", submit_sms)

    async def run():
        if live:
            # Space cases out so provider delays from one send do not block the next case.
            async with api.app.router.lifespan_context(api.app):
                for ticket, phone in phones.items():
                    crossed_at[ticket] = monotonic() + 1 + (ticket % 5) * 0.75
                    stop_at = crossed_at[ticket] + 30
                    while phone not in finished and monotonic() < stop_at:
                        await asyncio.sleep(0.05)
                    assert phone in finished, f"Live case {ticket} did not finish within 30 seconds."
            return
        
        started = monotonic()
        crossed_at.update({ticket: started + ticket * 0.24 for ticket in phones})
        stop_at = max(crossed_at.values()) + deadline_seconds

        async with api.app.router.lifespan_context(api.app):
            while len(submitted_at) < case_count and monotonic() < stop_at:
                await asyncio.sleep(0.05)

    asyncio.run(run())

    delays = [
        submitted_at[phone] - crossed_at[ticket]
        for ticket, phone in phones.items()
        if phone in submitted_at
    ]

    on_time = sum(0 <= delay <= deadline_seconds for delay in delays)
    print(f"Threshold: {threshold}s | On time: {on_time}/{case_count} | Missing: {case_count - len(delays)}")
    
    if delays:
        print(f"Slowest submission: {max(delays):.2f}s after crossing the threshold.")
    assert all(delay >= 0 for delay in delays), "An SMS was submitted before its threshold."

    if live:
        accepted_in_time = sum(
            0 <= accepted_at[phone] - crossed_at[ticket] <= deadline_seconds
            for ticket, phone in phones.items()
            if phone in accepted_at
        )
        print(f"Twilio acknowledged within 10s: {accepted_in_time}/{case_count} "
              f"({accepted_in_time / case_count:.0%}) | No acknowledgment: {case_count - len(accepted_at)}")
        assert accepted_in_time / case_count >= 0.95

    assert on_time / case_count >= 0.95, (
        f"{on_time}/{case_count} approaching-turn SMS submissions were within 10 seconds."
    )
