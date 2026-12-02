"""Response schemas for the learner-progress and learners endpoints.

``LearnerProgress`` is one enrollment row, and is ``LearnerIdentity`` plus
``RunEnrollment``. ``LearnerWithEnrollments`` carries the identity once and
nests a ``LearnerEnrollment``, a ``RunEnrollment`` plus its course, per
course, so both endpoints share one set of field definitions and one consent
validator.

Kept apart from models.py, where every row model declares a ``cohort_policy``.
These rows identify individual learners, so no floor applies and nothing here
imports core/anonymization.py.

Consent gates outcome fields, not the row. The query already projects NULL for
withheld outcomes (learner_queries._outcomes_shared); the validator below is a
second check, so a query change that projects a raw outcome column still can't
disclose it.

Field descriptions are written for an organization's managers, because the
dashboard can show them as help text: plain language, no field names. The
developer detail lives here instead:

- ``learner_id`` is the Keycloak user id (MITx Online's user ``global_id``). It
  is stable across email changes, so join against MITx Online's manager
  enrollment list on it, never on ``email``.
- ``enrollment_is_active`` and the enrollment fields are not consent-gated;
  everything in ``_OUTCOME_FIELDS`` is.
- ``outcomes_consent_status`` is the recorded decision for the contract before
  ``consent_fail_open`` applies, so ``not_recorded`` can sit beside either
  value of ``outcomes_shared``. It is not consent-gated.
- ``completion_status``: an unrevoked certificate is ``certified``. A revoked
  certificate doesn't count, and the status then follows the grade, so it can
  read ``passed``, ``in_progress`` or ``not_started``. ``in_progress`` means a
  nonzero grade or any tracked activity.
- ``last_active_on`` is NULL, whatever ``outcomes_shared`` says, until the
  learner has any tracked activity.
- ``days_active``, ``videos_watched``, ``problems_attempted`` and
  ``chatbot_interactions`` come from the view zero-filled, so NULL means
  withheld, never "none". The three per-type counts sum per-day distinct
  blocks, matching the learner-records tenant and the b2b_analytics totals.
  ``chatbot_interactions`` counts Open edX chat-drawer submits only.
- ``outcomes_withheld_count`` counts the rows in ``total_count`` whose
  ``outcomes_shared`` is false. ``completion_status_counts`` buckets the rest
  by status; the two together add up to ``total_count``, since
  ``CompletionStatus`` is exhaustive and its branches don't overlap.
- ``needs_attention_count`` overlaps ``completion_status_counts`` rather than
  adding to it: a learner needs attention if they never started, or if they
  are still ``in_progress`` and their last recorded activity was at least 30
  days ago, so the same row can be ``in_progress`` and also counted here. It
  is a subset of the ``not_started`` and ``in_progress`` buckets and never
  touches the other two: going quiet while ``passed`` or ``certified`` is the
  expected end of the course rather than a lapse. That is a statement about
  the row's current status, not the learner's history -- revoking a
  certificate re-derives ``completion_status`` from the grade and activity
  that remain, so a learner who once certified can land back in
  ``in_progress`` and be counted here. A grade-only ``in_progress`` row with
  no ``last_active_on`` has no recorded activity to judge stale, so it isn't
  counted either.
- ``needs_attention`` is the per-row form of that same rule, built from the
  one ``learner_queries._needs_attention`` expression the count is built on,
  against the UTC date the router resolves on the cluster once per request. So
  a row and the count it is summarized by apply the same rule on the same
  date, even though they arrive on separate round trips. Read it rather than
  recomputing it client-side: the rule compares against the UTC date, which a
  browser's own "today" can be a day off from. It is consent-gated, so it is
  NULL exactly when the other outcome fields are; it is never NULL otherwise,
  not even on a row with no ``last_active_on``.
- ``is_inactive`` is ``needs_attention`` on an ``in_progress`` row only, from
  the ``learner_queries._Records.inactive`` expression that the
  ``in_progress_inactive`` filter reads, so the two can't disagree
  (mitodl/hq#14648). It is consent-gated in the same way.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Iterable, Mapping
from enum import StrEnum
from typing import Annotated, Any, Self

from pydantic import AfterValidator, BaseModel, Field, model_validator

from ol_analytics_api.core.consent import ConsentStatus


def _assume_utc(value: dt.datetime) -> dt.datetime:
    # StarRocks returns these timestamps as zone-less UTC strings. Without an
    # offset a browser reads them as local time and shifts the displayed dates.
    return value if value.tzinfo is not None else value.replace(tzinfo=dt.UTC)


UtcDatetime = Annotated[dt.datetime, AfterValidator(_assume_utc)]

_OUTCOME_FIELDS = (
    "completion_status",
    "is_passing",
    "grade",
    "letter_grade",
    "content_progress",
    "certificate_issued_on",
    "certificate_is_revoked",
    "last_active_on",
    "days_active",
    "videos_watched",
    "problems_attempted",
    "chatbot_interactions",
    "needs_attention",
    "is_inactive",
)

_HIDDEN = "Hidden if the learner hasn't agreed to share their progress."


class CompletionStatus(StrEnum):
    """``passed`` without ``certified`` is normal: certificates are issued on a
    schedule after grading, and audit-mode enrollments never certify."""

    NOT_STARTED = "not_started"
    IN_PROGRESS = "in_progress"
    PASSED = "passed"
    CERTIFIED = "certified"


class LearnerIdentity(BaseModel):
    """Who the learner is. Shared by a per-enrollment row and a per-learner one."""

    learner_id: str = Field(
        description="The learner's account ID. It stays the same if their email address changes."
    )
    email: str | None = Field(
        description="The learner's email address. It may differ from the one they enrolled with."
    )
    full_name: str | None = Field(description="The learner's name, if they've provided one.")


class RunEnrollment(BaseModel):
    """One enrollment in one course run under the contract.

    Holds the ``_gate_outcomes`` validator, so every model built from it gates
    outcomes the same way.
    """

    courserun_readable_id: str = Field(
        description="The course run's ID, e.g. course-v1:MITxT+14.310x+2T2026."
    )
    courserun_title: str = Field(description="The course's title.")
    courserun_start_on: UtcDatetime | None = Field(
        description="When the course run starts. Empty if no start date is set."
    )
    courserun_end_on: UtcDatetime | None = Field(
        description="When the course run ends. Empty for self-paced courses."
    )
    enrolled_on: UtcDatetime = Field(description="When the learner enrolled in this course run.")
    enrollment_is_active: bool = Field(
        description=(
            "Whether the learner is still enrolled. False if the enrollment was deactivated, "
            "for example after unenrolling."
        )
    )
    enrollment_mode: str | None = Field(
        description=(
            "The enrollment track, for example verified or audit. Audit enrollments don't earn "
            "certificates."
        )
    )
    outcomes_consent_status: ConsentStatus = Field(
        description=(
            "What the learner answered when asked to share their progress: consented, "
            "declined, or not recorded if they haven't answered yet. Always shown."
        )
    )
    outcomes_shared: bool = Field(
        description=(
            "Whether the learner has agreed to share their progress. If not, their status, "
            "grades, certificate and activity are hidden."
        )
    )
    completion_status: CompletionStatus | None = Field(
        description=(
            "Where the learner is in the course: not started, in progress, passed or certified. "
            f"{_HIDDEN}"
        )
    )
    is_passing: bool | None = Field(
        description=(
            "Whether the learner currently has a passing grade. Empty if no grade has been "
            f"calculated yet. {_HIDDEN}"
        )
    )
    grade: float | None = Field(description=f"The learner's current grade, from 0 to 1. {_HIDDEN}")
    letter_grade: str | None = Field(
        description=f"The learner's letter grade, when the course assigns one. {_HIDDEN}"
    )
    content_progress: float | None = Field(
        description=(
            "How much of the course content the learner has completed, from 0 to 1. Times 100 "
            "it is the percent complete on the course's progress page. It isn't the grade, so "
            "a learner can be certified below 1. Empty if the course has no content to count. "
            f"{_HIDDEN}"
        )
    )
    certificate_issued_on: UtcDatetime | None = Field(
        description=(
            f"When the learner's certificate was issued. Empty if they don't have one. {_HIDDEN}"
        )
    )
    certificate_is_revoked: bool | None = Field(
        description=(
            "Whether the learner's certificate was revoked. A revoked certificate doesn't count "
            f"toward completion. Empty if they don't have one. {_HIDDEN}"
        )
    )
    last_active_on: dt.date | None = Field(
        description=(
            f"The last day the learner did anything in the course. Empty if they haven't yet. "
            f"{_HIDDEN}"
        )
    )
    days_active: int | None = Field(
        description=f"How many different days the learner did anything in the course. {_HIDDEN}"
    )
    videos_watched: int | None = Field(
        description=(
            "How many videos the learner played, counted once per day, so a video played on "
            f"two different days counts twice. {_HIDDEN}"
        )
    )
    problems_attempted: int | None = Field(
        description=(
            "How many problems the learner submitted an answer to, counted once per day, so a "
            "problem attempted on two different days counts twice. Viewing the answer isn't an "
            f"attempt. {_HIDDEN}"
        )
    )
    chatbot_interactions: int | None = Field(
        description=(
            "How many times the learner sent the course's chatbot a message, counting each "
            f"conversation at each place in the course once per day. {_HIDDEN}"
        )
    )
    needs_attention: bool | None = Field(
        description=(
            "Whether this learner may need a nudge: they never started the course, or they "
            "are still working through it and their last recorded activity was at least 30 "
            "days ago. False while they are passing or hold an unrevoked certificate, since "
            f"going quiet after finishing is expected. {_HIDDEN}"
        )
    )
    is_inactive: bool | None = Field(
        description=(
            "Whether the learner is still working through the course and their last recorded "
            "activity was at least 30 days ago. False if they haven't started or have finished. "
            f"{_HIDDEN}"
        )
    )

    @model_validator(mode="after")
    def _gate_outcomes(self) -> Self:
        if not self.outcomes_shared:
            for name in _OUTCOME_FIELDS:
                setattr(self, name, None)
        return self


# RunEnrollment is listed first so that, with Pydantic collecting fields in
# reversed MRO order, the identity fields still come first and the published
# schema keeps its field order.
class LearnerProgress(RunEnrollment, LearnerIdentity):
    """One learner's enrollment in one course run under the contract."""


# The run is picked by learner_queries._run_rank. Named LearnerEnrollment because
# clients generated before courses were added import that schema; the per-run
# fields alone are RunEnrollment. This docstring is published in the spec.
class LearnerEnrollment(RunEnrollment):
    """A learner's enrollment in one course under the contract, in the run
    their own dashboard shows."""

    course_readable_id: str = Field(
        description="The course's ID, e.g. course-v1:MITxT+14.310x. Its runs share it."
    )
    course_title: str = Field(
        description="The course's title, as the learner's dashboard shows it."
    )


class LearnerWithEnrollments(LearnerIdentity):
    """One learner under the contract, with one enrollment per course."""

    enrollments: list[LearnerEnrollment] = Field(
        description=(
            "One per course the learner is enrolled in under the contract, including the ones "
            "that didn't match the filters. When they have more than one run of a course, it's "
            "the one their own dashboard shows: a run they earned a certificate in, else the run "
            "open now, else the next to start, else the one that started most recently. Empty "
            "if they haven't enrolled in any yet."
        )
    )

    @classmethod
    def from_rows(cls, rows: Iterable[Mapping[str, Any]]) -> list[Self]:
        """Nest flat enrollment rows into learners, in the order rows arrive.

        Keyed by ``learner_id`` rather than grouped by adjacency, so a change
        to the query's ordering can't emit one learner twice. The learner's
        name and email come from their first row. A row with no course is a
        member with no active enrollment, or a run of a course the contract
        doesn't list, so it adds the learner only.
        """
        learners: dict[str, Self] = {}
        for row in rows:
            learner = learners.get(row["learner_id"])
            if learner is None:
                learner = learners[row["learner_id"]] = cls(**row, enrollments=[])
            if row["course_readable_id"] is not None:
                learner.enrollments.append(LearnerEnrollment(**row))
        return list(learners.values())


class CompletionStatusCounts(BaseModel):
    """Matches ``LearnerProgressResponse.total_count``'s own filters, not the
    contract as a whole, so it narrows along with the table it summarizes.

    Each field counts a disjoint slice of the matching enrollments: every
    enrollment falls into exactly one, in the order below (certificate beats
    grade beats activity beats neither), so summing the four plus
    ``outcomes_withheld_count`` always equals ``total_count``. An unrevoked
    certificate always wins even when the same enrollment also carries a
    passing or in-progress grade, which is why each field's own description
    calls out what it excludes.

    These counts are never suppressed for small cohorts, unlike the
    ``cohort_policy``-gated aggregates elsewhere in b2b_analytics (e.g.
    ``ContractUtilization``, ``EnrollmentCompletionFunnel``): this endpoint's
    ``data`` already exposes the individual matching rows, so there's nothing
    left to hide by suppressing the summary.
    """

    certified: int = Field(
        description="Matching enrollments with an unrevoked certificate, whatever their grade."
    )
    passed: int = Field(
        description=(
            "Matching enrollments with a currently passing grade, other than those already "
            "counted as certified above."
        )
    )
    in_progress: int = Field(
        description=(
            "Matching enrollments with a nonzero grade that isn't yet passing, or with no grade "
            "yet but some activity in the course, other than those already counted as certified "
            "or passed above."
        )
    )
    not_started: int = Field(
        description=(
            "Matching enrollments with no certificate, no grade, and no activity in the course yet."
        )
    )


class CourseRun(BaseModel):
    """One course run under the contract, for the learner-progress module filter."""

    courserun_id: str = Field(
        description="The course run's ID, e.g. course-v1:MITxT+14.310x+2T2026."
    )
    courserun_title: str = Field(description="The course's title.")
    courserun_start_on: UtcDatetime | None = Field(
        description="When the course run starts. Empty if no start date is set."
    )
    courserun_end_on: UtcDatetime | None = Field(
        description="When the course run ends. Empty for self-paced courses."
    )


class CourseRunsResponse(BaseModel):
    """The org envelope (``organization_id``, ``as_of``, ``total_count``, ``data``),
    matching ``LearnerProgressResponse``'s shape."""

    organization_id: str = Field(description="The organization's ID.")
    as_of: UtcDatetime | None = Field(
        description="When the data was last updated. Empty before the first update."
    )
    total_count: int = Field(description="Course runs under the contract, across all pages.")
    data: list[CourseRun] = Field(description="This page of course runs.")


class Course(BaseModel):
    """One course under the contract, for the Learners page's columns."""

    course_readable_id: str = Field(
        description="The course's ID, e.g. course-v1:MITxT+14.310x. Its runs share it."
    )
    course_title: str = Field(
        description="The course's title, as the learner's dashboard shows it."
    )


class CoursesResponse(BaseModel):
    """The org envelope (``organization_id``, ``as_of``, ``total_count``, ``data``),
    matching ``CourseRunsResponse``'s shape."""

    organization_id: str = Field(description="The organization's ID.")
    as_of: UtcDatetime | None = Field(
        description="When the data was last updated. Empty before the first update."
    )
    total_count: int = Field(description="Courses under the contract, across all pages.")
    data: list[Course] = Field(
        description=(
            "This page of courses, in the order the learner's dashboard lists them: by "
            "program, then by each course's place in its program."
        )
    )


class LearnerProgressResponse(BaseModel):
    """The org envelope (``organization_id``, ``as_of``, ``total_count``,
    ``data``) plus ``outcomes_withheld_count``, so a client can show how many
    rows carry withheld outcomes without paging through all of them."""

    organization_id: str = Field(description="The organization's ID.")
    as_of: UtcDatetime | None = Field(
        description="When the data was last updated. Empty before the first update."
    )
    total_count: int = Field(
        description="Matching enrollments across all pages, not just this one."
    )
    outcomes_withheld_count: int = Field(
        description=(
            "How many of those enrollments have progress hidden because the learner hasn't "
            "agreed to share it."
        )
    )
    completion_status_counts: CompletionStatusCounts = Field(
        description=(
            "How many of those enrollments are in each stage of completion. Enrollments with "
            "hidden progress aren't counted in any stage."
        )
    )
    needs_attention_count: int = Field(
        description=(
            "How many of those enrollments need attention: the learner never started, or they "
            "are still working through the course and their last recorded activity was at "
            "least 30 days ago. Learners who are passing or hold an unrevoked certificate "
            "aren't counted, nor are enrollments with hidden progress."
        )
    )
    data: list[LearnerProgress] = Field(description="This page of enrollments.")


class LearnersResponse(BaseModel):
    """The org envelope (``organization_id``, ``as_of``, ``total_count``,
    ``data``), paged by learner, plus ``outcomes_withheld_count``. Both counts
    count learners, not enrollments."""

    organization_id: str = Field(description="The organization's ID.")
    as_of: UtcDatetime | None = Field(
        description="When the data was last updated. Empty before the first update."
    )
    total_count: int = Field(
        description="Learners on the contract who match the filters, across all pages."
    )
    outcomes_withheld_count: int = Field(
        description=(
            "How many of those learners haven't agreed to share their progress. Always 0, "
            "because this endpoint doesn't list them."
        )
    )
    data: list[LearnerWithEnrollments] = Field(description="This page of learners.")
