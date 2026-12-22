"""Sentry setup, modeled on mitxonline/learn-ai's main/sentry.py — same
before_send shutdown-error filter and init() shape, swapping the Django/Celery/
Redis integrations for Starlette/FastAPI equivalents.
"""

from __future__ import annotations

import logging
import re
from typing import TYPE_CHECKING, Any, cast

import sentry_sdk
from sentry_sdk.integrations.fastapi import FastApiIntegration
from sentry_sdk.integrations.logging import LoggingIntegration
from sentry_sdk.integrations.starlette import StarletteIntegration
from sentry_sdk.types import Event, Hint

if TYPE_CHECKING:
    # Only declared for type checkers.
    from sentry_sdk._types import DataCollectionUserOptions, KeyValueCollectionBehaviour

log = logging.getLogger(__name__)

# These occur when a shutdown is happening (usually caused by a SIGTERM) —
# expected, not worth reporting to Sentry.
_SHUTDOWN_ERRORS = (SystemExit,)

# This service serves aggregated-only analytics, so keep request, user and query
# data out of Sentry.  The SDK collects all of it unless told otherwise.
_DENYLIST: KeyValueCollectionBehaviour = {
    "mode": "denylist",
    # "search" matches learners by email or name, "learner_id" names one, and
    # "user_global_id" is sent to MITx Online.  "userinfo" is the gateway's identity
    # header; its token headers match the SDK's built-in "token".  The rest cover
    # client addresses and proxy headers.
    "terms": [
        "search",
        "learner_id",
        "user_global_id",
        "userinfo",
        "forwarded",
        "-ip",
        "remote-",
        "via",
        "-user",
    ],
}
_DATA_COLLECTION: DataCollectionUserOptions = {
    "user_info": False,
    "http_bodies": [],
    "database_query_data": False,
    "http_headers": {"request": _DENYLIST},
    "cookies": {"mode": "off"},
    "url_query_params": _DENYLIST,
    # Frame locals include the ASGI scope and request objects, whose raw headers
    # carry credentials that no filter reaches.
    "stack_frame_variables": False,
}


# Postgres appends a DETAIL line to constraint violations that echoes the whole
# offending row verbatim.  psycopg puts it in str(exc), so it ships inside the
# exception value, where no SDK privacy setting reaches it: data_collection
# governs request and user capture and none of it touches exception text.
#
# The newline is matched both raw and as a literal backslash-n: the SDK repr()s
# frame locals and non-string logging params during serialization, so there the
# DETAIL line arrives as "...constraint\\nDETAIL: ..." inside a repr string.
_PG_DETAIL_RE = re.compile(r"(\n|\\n)DETAIL:.*", re.DOTALL)


# The caller's ID, which the MITx Online manager check sends as a query
# parameter.  httpx puts the URL in its log line and in status error messages.
_USER_ID_RE = re.compile(r"(user_global_id=)[^&\s'\"]+")


def _scrub_pg_detail(text: str) -> str:
    """Truncate a Postgres error string at its DETAIL line.

    Keeps the primary message, which is what identifies the failure, and drops
    the row echo plus any HINT/CONTEXT Postgres appends after it.
    """
    return _PG_DETAIL_RE.sub(lambda match: match.group(1) + "DETAIL:  [scrubbed]", text, count=1)


def _scrub_pg_details(event: Event) -> Event:
    """Truncate Postgres DETAIL lines everywhere in a Sentry event.

    The row echo reaches Sentry through more fields than the exception value:
    LoggingIntegration puts the log message in a breadcrumb
    (BreadcrumbHandler._breadcrumb_from_record), logger.error("...: %s", exc)
    puts it in logentry.params (EventHandler._emit).  Walking the whole event
    covers those without enumerating them, and does not go stale when the SDK
    adds another.

    Safe to walk naively because Client._prepare_event serializes the event
    before calling before_send, so every leaf here is already a JSON
    primitive -- no live exception objects to coerce.
    """
    return cast("Event", _scrub_node(event))


def _scrub_node(node: Any) -> Any:  # noqa: ANN401 -- walks arbitrary JSON
    """Recurse through the serialized event, rewriting strings in place."""
    if isinstance(node, str):
        return _USER_ID_RE.sub(r"\1[Filtered]", _scrub_pg_detail(node))
    if isinstance(node, dict):
        for key, value in node.items():
            node[key] = _scrub_node(value)
        return node
    if isinstance(node, list):
        node[:] = [_scrub_node(item) for item in node]
        return node
    return node


def _before_send(event: Event, hint: Hint) -> Event | None:
    if "exc_info" in hint:
        _, exc_value, _ = hint["exc_info"]
        if isinstance(exc_value, _SHUTDOWN_ERRORS):
            return None
    return _scrub_pg_details(event)


def init_sentry(  # noqa: PLR0913 -- matches the org's established init_sentry() shape
    *,
    dsn: str,
    environment: str,
    version: str,
    log_level: str,
    traces_sample_rate: float,
    profiles_sample_rate: float,
) -> None:
    if not 0 <= traces_sample_rate <= 1:
        log.error("SENTRY_TRACES_SAMPLE_RATE should be 0 <= x <= 1, defaulting to 0")
        traces_sample_rate = 0

    if not 0 <= profiles_sample_rate <= 1:
        log.error("SENTRY_PROFILES_SAMPLE_RATE should be 0 <= x <= 1, defaulting to 0")
        profiles_sample_rate = 0

    sentry_sdk.init(
        dsn=dsn,
        environment=environment,
        release=version,
        before_send=_before_send,
        data_collection=_DATA_COLLECTION,
        traces_sample_rate=traces_sample_rate,
        # Profile while a sampled span is running, in this share of processes.
        profile_session_sample_rate=profiles_sample_rate,
        profile_lifecycle="trace",
        integrations=[
            StarletteIntegration(),
            FastApiIntegration(),
            # SENTRY_LOG_LEVEL sets `event_level` (creates a Sentry issue);
            # breadcrumbs stay at the library default of INFO.  `level=None`
            # keeps log records from shipping as Sentry Logs, which would
            # bypass before_send's scrubbing.
            LoggingIntegration(
                level=None,
                event_level=getattr(logging, log_level.upper(), logging.ERROR),
            ),
        ],
    )
