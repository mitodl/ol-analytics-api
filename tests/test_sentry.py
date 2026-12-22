"""Tests for Sentry event scrubbing."""

import functools
import json
import logging

import httpx
import pytest
import sentry_sdk
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sentry_sdk.integrations.logging import LoggingIntegration
from sentry_sdk.transport import Transport

from ol_analytics_api.core.observability.sentry import (
    _before_send,
    _scrub_pg_detail,
    _scrub_pg_details,
    init_sentry,
)

# A real MITXONLINE-6PK exception value, with the learner identifiers replaced.
PG_INTEGRITY_ERROR = (
    'null value in column "name" of relation "users_user" violates not-null '
    "constraint\n"
    "DETAIL:  Failing row contains (1863408, , 2026-08-07 18:38:14.503726+00, f, "
    "learner@example.invalid, learner@example.invalid, null, f, t, "
    "12d7dfc5-6f84-46db-9383-2d7079434173, 1863408, learner@example.invalid, f)."
)
PG_PRIMARY_MESSAGE = (
    'null value in column "name" of relation "users_user" violates not-null constraint'
)


class FakeTransport(Transport):
    """Collect outgoing events instead of sending them."""

    def __init__(self):
        super().__init__()
        self.events = []
        self.envelopes = []
        self.types = []

    def capture_envelope(self, envelope):
        self.types.extend(item.type for item in envelope.items)
        self.envelopes.extend(item.payload.get_bytes().decode() for item in envelope.items)
        self.events.extend(item.payload.json for item in envelope.items if item.type == "event")


@pytest.fixture
def sentry_transport():
    """Initialize the real SDK with _before_send, and detach it afterwards."""
    transport = FakeTransport()
    sentry_sdk.init(
        dsn="https://k@o0.ingest.sentry.io/0",
        transport=transport,
        before_send=_before_send,
        default_integrations=False,
        integrations=[LoggingIntegration(level=None, event_level=logging.ERROR)],
    )
    yield transport
    sentry_sdk.get_global_scope().set_client(None)


def test_detail_line_is_truncated():
    """The row echo goes; the primary error that names the failure stays."""
    scrubbed = _scrub_pg_detail(PG_INTEGRITY_ERROR)
    assert scrubbed.startswith(PG_PRIMARY_MESSAGE)
    assert "learner@example.invalid" not in scrubbed
    assert "12d7dfc5-6f84-46db-9383-2d7079434173" not in scrubbed


def test_escaped_detail_line_is_truncated():
    """repr() turns the newline into a literal backslash-n; that form goes too."""
    scrubbed = _scrub_pg_detail(repr(Exception(PG_INTEGRITY_ERROR)))
    assert PG_PRIMARY_MESSAGE in scrubbed
    assert "learner@example.invalid" not in scrubbed


def test_message_without_detail_is_unchanged():
    """A message with no DETAIL line passes through untouched."""
    message = "connection to server failed"
    assert _scrub_pg_detail(message) == message


def test_hint_and_context_after_detail_are_dropped():
    """HINT and CONTEXT follow DETAIL and can quote row data too."""
    text = "boom\nDETAIL:  row data\nHINT:  try again\nCONTEXT:  SQL statement"
    scrubbed = _scrub_pg_detail(text)
    assert "row data" not in scrubbed
    assert "try again" not in scrubbed
    assert "SQL statement" not in scrubbed


def test_scrubs_exception_values_logentry_and_message():
    """Every place the SDK can put an error string is covered."""
    event = {
        "exception": {"values": [{"value": PG_INTEGRITY_ERROR}]},
        "logentry": {
            "message": PG_INTEGRITY_ERROR,
            "formatted": PG_INTEGRITY_ERROR,
        },
        "message": PG_INTEGRITY_ERROR,
    }
    _scrub_pg_details(event)
    assert "learner@example.invalid" not in repr(event)


def test_before_send_scrubs_the_event():
    """The scrub is wired into the before_send hook, not just callable."""
    event = {"exception": {"values": [{"value": PG_INTEGRITY_ERROR}]}}
    assert "learner@example.invalid" not in repr(_before_send(event, {}))


def test_scrubs_breadcrumb_messages():
    """LoggingIntegration records the log message as a breadcrumb."""
    event = {
        "breadcrumbs": {
            "values": [
                {"type": "log", "category": "django_scim.views", "message": PG_INTEGRITY_ERROR}
            ]
        }
    }
    _scrub_pg_details(event)
    assert "learner@example.invalid" not in repr(event)


def test_scrubs_logentry_params():
    """logger.error("...: %s", exc) puts the repr'd exception in logentry.params."""
    event = {
        "logentry": {
            "message": "Unable to complete SCIM call: %s",
            "formatted": "Unable to complete SCIM call: " + PG_INTEGRITY_ERROR,
            "params": [repr(Exception(PG_INTEGRITY_ERROR))],
        }
    }
    _scrub_pg_details(event)
    assert "learner@example.invalid" not in repr(event)


def test_scrubs_captured_frame_locals():
    """include_local_variables defaults to True, so repr'd frame vars carry it."""
    event = {
        "exception": {
            "values": [
                {
                    "value": "boom",
                    "stacktrace": {
                        "frames": [
                            {
                                "function": "save",
                                "vars": {
                                    "exc": repr(Exception(PG_INTEGRITY_ERROR)),
                                    "retries": 3,
                                },
                            }
                        ]
                    },
                }
            ]
        }
    }
    _scrub_pg_details(event)
    assert "learner@example.invalid" not in repr(event)
    frame = event["exception"]["values"][0]["stacktrace"]["frames"][0]
    assert frame["vars"]["retries"] == 3


def test_walk_preserves_non_string_leaves():
    """The walk must not coerce timestamps, ints or None into strings."""
    event = {
        "timestamp": 1757345533.179,
        "level": "error",
        "extra": {"count": 42, "missing": None, "flag": True},
        "message": PG_INTEGRITY_ERROR,
    }
    _scrub_pg_details(event)
    assert event["timestamp"] == 1757345533.179
    assert event["extra"] == {"count": 42, "missing": None, "flag": True}
    assert "learner@example.invalid" not in event["message"]


def test_real_sdk_scrubs_params_and_local_variables(sentry_transport):
    """Go through the real SDK, which repr()s params and locals before before_send."""

    def save():
        exc = Exception(PG_INTEGRITY_ERROR)
        raise exc

    try:
        save()
    except Exception as e:  # noqa: BLE001
        logging.getLogger("x").error("Unable to save: %s", e)  # noqa: TRY400
        sentry_sdk.capture_exception(e)
    sentry_sdk.flush()

    assert len(sentry_transport.events) == 2
    for event in sentry_transport.events:
        assert "learner@example.invalid" not in json.dumps(event)


def test_init_sentry_keeps_request_and_user_data_out(monkeypatch):
    """Errors, spans and logs all leave through the configured data collection."""
    transport = FakeTransport()
    monkeypatch.setattr(sentry_sdk, "init", functools.partial(sentry_sdk.init, transport=transport))
    init_sentry(
        dsn="https://k@o0.ingest.sentry.io/0",
        environment="test",
        version="test",
        log_level="ERROR",
        traces_sample_rate=1.0,
        profiles_sample_rate=0.0,
    )
    app = FastAPI()

    @app.get("/boom")
    def boom():
        logging.getLogger("x").warning("searching")
        msg = "boom"
        raise RuntimeError(msg)

    try:
        TestClient(app, raise_server_exceptions=False).get(
            "/boom?search=learner%40example.invalid",
            headers={"Cookie": "session=do-not-send-cookie", "X-Forwarded-For": "203.0.113.9"},
        )
        sentry_sdk.flush()
    finally:
        sentry_sdk.get_global_scope().set_client(None)

    frames = [
        frame
        for event in transport.events
        for value in event.get("exception", {}).get("values", [])
        for frame in value["stacktrace"]["frames"]
    ]
    assert not any("vars" in frame for frame in frames)

    # Source context quotes this test's own literals.
    for frame in frames:
        for key in ("pre_context", "context_line", "post_context"):
            frame.pop(key, None)
    # Error events carry a trace_id too, so pick spans out by item type.
    spans = [
        payload
        for item_type, payload in zip(transport.types, transport.envelopes, strict=True)
        if item_type == "span"
    ]
    assert transport.events
    assert spans
    assert "log" not in transport.types
    sent = json.dumps(transport.events) + "".join(spans)
    for secret in ("do-not-send-cookie", "203.0.113.9", "learner%40example.invalid"):
        assert secret not in sent


def test_init_sentry_does_not_send_credential_headers(monkeypatch):
    """Frame locals hold the raw ASGI scope, so they must not be captured."""
    transport = FakeTransport()
    monkeypatch.setattr(sentry_sdk, "init", functools.partial(sentry_sdk.init, transport=transport))
    init_sentry(
        dsn="https://k@o0.ingest.sentry.io/0",
        environment="test",
        version="test",
        log_level="ERROR",
        traces_sample_rate=0.0,
        profiles_sample_rate=0.0,
    )
    app = FastAPI()

    @app.get("/boom")
    def boom():
        msg = "boom"
        raise RuntimeError(msg)

    headers = {
        name: f"sent-{name}"
        for name in (
            "Authorization",
            "Cookie",
            "X-Userinfo",
            "X-Access-Token",
            "X-ID-Token",
            "X-Forwarded-For",
        )
    }
    try:
        # A cookie with an innocuous name, which a name-based filter would keep.
        TestClient(app, raise_server_exceptions=False).get(
            "/boom", headers=headers | {"Cookie": f"theme={headers['Cookie']}"}
        )
        sentry_sdk.flush()
    finally:
        sentry_sdk.get_global_scope().set_client(None)

    assert transport.events
    sent = json.dumps(transport.events)
    assert [value for value in headers.values() if value in sent] == []


def test_init_sentry_does_not_send_the_caller_id(monkeypatch, caplog):
    """httpx logs the manager check URL and repeats it in status errors."""
    caplog.set_level(logging.INFO, logger="httpx")
    transport = FakeTransport()
    monkeypatch.setattr(sentry_sdk, "init", functools.partial(sentry_sdk.init, transport=transport))
    init_sentry(
        dsn="https://k@o0.ingest.sentry.io/0",
        environment="test",
        version="test",
        log_level="ERROR",
        traces_sample_rate=1.0,
        profiles_sample_rate=0.0,
    )
    caller_id = "caller-id"
    upstream = httpx.MockTransport(lambda _: httpx.Response(500))

    try:
        with sentry_sdk.start_span(name="manager-check"):
            try:
                with httpx.Client(transport=upstream) as client:
                    client.get(
                        "https://mitxonline.invalid/check/", params={"user_global_id": caller_id}
                    ).raise_for_status()
            except httpx.HTTPStatusError as exc:
                sentry_sdk.capture_exception(exc)
        sentry_sdk.flush()
    finally:
        sentry_sdk.get_global_scope().set_client(None)

    sent = "".join(transport.envelopes)
    assert "user_global_id=[Filtered]" in sent
    assert caller_id not in sent
