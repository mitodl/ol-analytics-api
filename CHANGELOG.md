# Changelog

Entries are collected from the fragments in `changelog.d/` by
[scriv](https://scriv.readthedocs.io/) when a release is cut. Entries before
the switch to scriv were reconstructed from the git history.

<!-- scriv-insert-here -->

<a id='changelog-2026.12.22.2'></a>
## 2026.12.22.2 (2026-12-22)

### Changed

- `b2b_learner_records`: reworded the `include_inactive` query parameter's description.

- `b2b_learner_records`: reworded the `courserun_starts_before` query parameter's description.

<a id='changelog-2026.12.22.1'></a>
## 2026.12.22.1 (2026-12-22)

### Changed

- `b2b_learner_records`: the `learner_id` query parameter's description says what it filters on.

<a id='changelog-2026.12.3.1'></a>
## 2026.12.3.1 (2026-12-03)

### Added

- `b2b_dashboard`: `/learners`' `completion_status` accepts three more values, for the dashboard's Completed all courses and Inactive in all courses tiles and the Learners page's In progress, inactive 30+ days option (mitodl/hq#14648). `in_progress_inactive` selects an `in_progress` enrollment that needs attention, so unlike `needs_attention` it never selects one that hasn't started. `completed_in_all` selects learners who passed or certified in every selected course that has started, or in every one of the contract's courses when none is selected, and nobody when none has started. A course has started when one of its runs on the contract starts by today's UTC date or has no start date. `inactive_in_all` selects learners with an `in_progress_inactive` enrollment in those courses and no other `in_progress` one, so their not-started and completed courses don't count. As with `not_enrolled_in_any`, `needs_attention` never matches the two per-learner values, and `/learner-progress` doesn't accept any of the three.
- `b2b_dashboard`: `/learners` and `/learner-progress` enrollments have `is_inactive`, which is `needs_attention` on an `in_progress` enrollment only. It reads the same rule as `in_progress_inactive`, and it's hidden when the learner hasn't agreed to share their progress.

<a id='changelog-2026.11.30.1'></a>
## 2026.11.30.1 (2026-11-30)

### Added

- `b2b_dashboard`: `/learners`' `completion_status` accepts `not_enrolled_in_any`, which selects learners with no entry for any of the selected courses, or for any of the contract's courses when none is selected, so the dashboard's Not enrolled tile can count and link to members with no enrollment (mitodl/hq#14470). It is the counterpart of `not_enrolled`, which selects learners missing at least one. A learner enrolled only in courses `/courses` doesn't list has no entry, so it selects them too. As with `not_enrolled`, a selected course that isn't on the contract selects nobody, and `needs_attention` never matches it. With no course selected, it selects every member of a contract for which `/courses` lists no course, since none of them has an entry.

<a id='changelog-2026.11.23.1'></a>
## 2026.11.23.1 (2026-11-23)

### Added

- `b2b_dashboard`: `/learners` lists every current member of the contract, including members with no active enrollment, whose `enrollments` is empty, and `total_count` counts them. `completion_status` accepts `not_enrolled`, which selects learners missing an active enrollment in at least one of the selected `courserun_readable_id` modules, or in at least one of the contract's modules when none is selected, as the other statuses match a learner who has them in any selected module. `/learners` now reads `mv_b2b_contract_member_enrollment` instead of `mv_b2b_learner_enrollment`, so a learner whose contract membership ended drops off, and a learner with an enrollment under the contract who hasn't agreed to share their progress isn't listed, which leaves `unknown` and `outcomes_withheld_count` with nothing to match. `/learner-progress` and the dashboard counts don't change. Requires `mv_b2b_contract_member_enrollment` from ol-data-platform#3368 in the target environment; until it is built, `/learners` fails.

- `b2b_dashboard`: `/courses` lists a contract's courses in the learner dashboard's order, the courses with a run on the contract that are in one of its programs, for the Learners page's columns and module filter. `/learners` accepts a repeatable `course_readable_id` filter, and each of its `enrollments` carries `course_readable_id` and `course_title`. Requires `course_readable_id` and `course_title` on `mv_b2b_contract_courserun` and `mv_b2b_contract_member_enrollment` from ol-data-platform#3425 in the target environment; until both views are rebuilt with them, `/learners` and `/courses` fail.

### Changed

- `b2b_dashboard`: `/course-runs` lists a contract's modules in the learner dashboard's order, by the contract's program order and then by each course's place in its program's requirement tree, and by start date after that, instead of by start date alone. Modules in a program MITx Online never ordered come after the ordered programs, and modules in none of the contract's programs, or reached only through a nested program, come last. Requires `program_sort_order` and `course_order_in_program` on `mv_b2b_contract_courserun` from ol-data-platform#3360 in the target environment; until the view is rebuilt with them, `/course-runs` fails.

- `b2b_dashboard`: `/learners` returns one entry per course in `/courses` instead of one per course run, so the Learners page agrees with the learner's own dashboard (mitodl/hq#14464). When a learner has more than one run of a course, the entry is the run the dashboard shows: a certified run, else the run open now, else the next to start, else the one that started most recently. Its status, progress, last activity and needs attention, and every filter, read that run. `courserun_readable_id` matches the run an entry shows. A run of a course `/courses` doesn't list has no entry, though its learner is still listed. `not_enrolled` counts missing courses rather than missing runs. `/course-runs` and `/learner-progress` don't change.

### Fixed

- `b2b_dashboard`: the organization `/content-engagement` now guards what the contract `/content-engagement` withholds. A course run offered under two of an organization's contracts has contract rows that sum to its organization row, so a withheld contract row was recoverable as the organization row minus the published one. This was latent: as of 2026-10-15, no organization's run spanned two contracts (measured on production, 0 of 1,379 organization x course-run pairs had learners under more than one contract). When a contract row for a run is withheld whole, the organization row for that run is left out too, and `total_count` counts only the rows returned. When every contract row is published but one withholds a count, the organization row withholds that count and the totals and rates computed from it (e.g. `chatbot_users`, `total_chatbot_interactions` and `chatbot_adoption_pct`). A rate or average is also withheld when the total in its numerator is withheld. A run offered under one contract is unchanged. The response schema is unchanged, and `total_enrolled_learners` is still always an integer.

<a id='changelog-2026.11.12.1'></a>
## 2026.11.12.1 (2026-11-12)

### Changed

- `b2b_dashboard`: `/learners` accepts `limit` up to 100 learners, up from 25, so MIT Learn's learner CSV export can fetch a large contract in a quarter of the requests. The default page size stays 25.

<a id='changelog-2026.11.5.1'></a>
## 2026.11.5.1 (2026-11-05)

### Added

- `b2b_dashboard`: the organization and contract `/contract-utilization`, `/enrollment-funnel` and `/content-engagement` endpoints and `/admin/contract-health` return `actively_enrolled_learners`, the learners whose enrollment is still active, and `/enrollment-funnel` returns `actively_enrolled_rate_pct`. `active_learners` read as course activity, which is `monthly_active_learners`, so the enrollment measure gets its own name. Requires `mv_b2b_enrollment_completion_funnel`, `mv_b2b_contract_utilization`, `mv_b2b_mit_admin_contract_health`, `mv_b2b_content_engagement_depth` and `mv_b2b_contract_content_engagement_depth` built from ol-data-platform#3222 or later.

### Changed

- `b2b_dashboard`: the `EnrollmentCompletionFunnel` schema description now says why withholding `active_learners` by the complement rule protects nothing from an organization's managers, and that the rule still matters for the consent-gated `passing_learners` and `certified_learners`. Responses are unchanged.

- `b2b_dashboard`: `/admin/contract-health` turns `health_status` to `at_risk` per request from the view's `at_risk_since`, so the status no longer stays as it was at the view's last refresh. The response shape does not change. Requires a `mv_b2b_mit_admin_contract_health` with `at_risk_since`; before that the SELECT names a column the view does not have.

- `b2b_learner_records`: Breaking: `/learners` and `/enrollments` return removed records under `updated_since`, so `data` items are a `Learner` or `RemovedLearner` (an `Enrollment` or `RemovedEnrollment`), told apart by `removed`. A removed record carries only its identity fields and `removed: true`; a client drops the record it names. Full records gain `removed: false`. A client generated from the previous spec rejects the removed shape.
- `b2b_learner_records`: `updated_since` and `updated_before` compare each record's change time from the MV change logs (`mv_b2b_learner_changes`, `mv_b2b_learner_enrollment_changes`) instead of `record_updated_on`, so any change to a record's fields returns it, activity and `content_progress` included. Requires the change logs from ol-data-platform#2862 in the target environment; the first incremental read after they are created returns every record once.
- `b2b_learner_records`: an `updated_since` more than 90 days old, earlier than the oldest `changed_on` in a change log the request reads, or sent while that log is empty, is a 400 (`invalid_parameter`): either could miss a removal, so the client reloads in full. Removed records are served for 90 days. Both cursor bounds are compared to the whole second, rounded toward re-sending a record.

### Deprecated

- `b2b_dashboard`: `active_learners` on `/contract-utilization`, `/enrollment-funnel` and `/admin/contract-health`, `active_rate_pct` on `/enrollment-funnel`, and `total_enrolled_learners` on `/content-engagement`. Each always equals its replacement and is withheld with it; they will be removed once MIT Learn reads the new names.

### Removed

- `b2b_learner_records` contract (`docs/openapi/b2b-learner-records-v1.yaml`): `Learner.is_current`, which was never implemented. A learner no longer in the organization arrives as a `RemovedLearner`.

<a id='changelog-2026.10.28.1'></a>
## 2026.10.28.1 (2026-10-28)

### Added

- `b2b_dashboard`: `/engagement-trend` and `/contracts/{contract_id}/engagement-trend` return `newly_certified_learners`, the learners who earned a certificate in the month. Every other dashboard endpoint uses `certified_learners` for learners holding an unrevoked certificate, so the trend count gets its own name. Requires `mv_b2b_monthly_engagement_trend` and `mv_b2b_contract_monthly_engagement_trend` built from ol-data-platform#3076 or later.

- `OL_ANALYTICS_API_STARROCKS_TLS_SERVER_NAME` turns on TLS to the StarRocks FE and verifies its certificate against that name instead of the in-cluster host the pool dials. A pooled connection that comes up without TLS is refused with `PlaintextConnectionError` before any query runs on it. Unset, the pool connects in plaintext as before.

### Changed

- `b2b_learner_records` reads `certificates_earned` from `mv_b2b_learner` instead of adding `courses_certified` and `program_certificates_earned` here, and both tenants read `full_name` as `mv_b2b_learner` and `mv_b2b_learner_enrollment` publish it, with blank names already null, instead of applying `NULLIF(TRIM(full_name), '')`. The `contract_id` and `include_inactive` recompute still adds the program certificates to the course certificates it counts from `mv_b2b_learner_enrollment`. Responses are unchanged. Requires the views from ol-data-platform#3068. Deployed before that build, the default `b2b_learner_records` `/learners` returns a 500 on the unknown `certificates_earned` column, and every other learner read (`/enrollments`, `/learners` with `contract_id` or `include_inactive`, and `b2b_dashboard`'s `/learner-progress` and `/learners`) returns untrimmed names and a blank name for nameless learners, which sorts before every name. Check first that `DESC b2b_learner_records.mv_b2b_learner` in production lists `certificates_earned`.

### Deprecated

- `b2b_dashboard`: `certified_learners` on `/engagement-trend` and `/contracts/{contract_id}/engagement-trend`. It always equals `newly_certified_learners` and is withheld with it; it will be removed once MIT Learn reads `newly_certified_learners`.

<a id='changelog-2026.10.20.1'></a>
## 2026.10.20.1 (2026-10-20)

### Added

- `b2b_dashboard`: `/contract-utilization` returns `certified_learners`, the name every other dashboard endpoint uses for learners holding an unrevoked certificate. Requires a `mv_b2b_contract_utilization` built from ol-data-platform#3011 or later.

### Changed

- `b2b_dashboard`: engagement-trend rows are withheld on `contributing_learners` (learners who were active, enrolled or were certified in the month) instead of `monthly_active_learners`. A month with enough certified or enrolling learners and too few active ones is returned with `monthly_active_learners` set to `null`. Both engagement-trend endpoints need the views from [ol-data-platform #2881](https://github.com/mitodl/ol-data-platform/pull/2881) ([#95](https://github.com/mitodl/ol-analytics-api/pull/95))

- `b2b_dashboard` and `b2b_learner_records` read `completion_status`, `needs_attention_since`, `is_certified` and `is_in_progress` from `mv_b2b_learner_enrollment` instead of deriving them in SQL here. The rules are defined once in ol-data-platform's `afact_learner_courserun_progress` (ol-data-platform#2855, #2904). Needs attention now compares `needs_attention_since` with the cluster's UTC date. Responses are unchanged. Requires a `mv_b2b_learner_enrollment` built from ol-data-platform#2904 or later.

### Deprecated

- `b2b_dashboard`: `learners_certified` on `/contract-utilization`. It always equals `certified_learners` and is withheld with it; it will be removed once MIT Learn reads `certified_learners`.

### Fixed

- `b2b_dashboard`: content-engagement withholds `certificates_earned` when the enrolled learners without a certificate are fewer than the floor ([#95](https://github.com/mitodl/ol-analytics-api/pull/95))
- `b2b_dashboard`: the organization engagement trend withholds `monthly_active_learners` for a month in which a contract's count is withheld, so it cannot be recovered by subtracting the visible contracts ([#95](https://github.com/mitodl/ol-analytics-api/pull/95))

- `b2b_dashboard`: the `ContentEngagementDepth` schema description no longer says `certificates_earned` is a subset of `total_enrolled_learners` or that a run offered under two contracts double-counts it. Since [ol-data-platform #2913](https://github.com/mitodl/ol-data-platform/pull/2913) it counts certificate holders whatever their enrollment status, and since [ol-data-platform #2982](https://github.com/mitodl/ol-data-platform/pull/2982) each learner is attributed to one contract. It now describes what the containment declaration from [#95](https://github.com/mitodl/ol-analytics-api/pull/95) withholds and publishes. Responses are unchanged.

<a id='changelog-2026.10.14.1'></a>
## 2026.10.14.1 (2026-10-14)

### Added

- `b2b_dashboard`: `GET /organizations/{org}/contracts/{id}/learners` lists learners paged by learner, each with all of their active enrollments, for the mit-learn progress grid ([#107](https://github.com/mitodl/ol-analytics-api/pull/107)). A learner is listed when one of their enrollments matches every filter (`search`, `completion_status`, `needs_attention`). `limit` and `offset` count learners, with a default and maximum of 25, since each learner expands to one row per enrollment.

<a id='changelog-2026.10.8.1'></a>
## 2026.10.8.1 (2026-10-08)

### Added

- Changelog fragments with scriv. A change worth noting adds a fragment under `changelog.d/`, and the release job collects whatever fragments are present into `CHANGELOG.md` during the version bump.

<a id='changelog-2026.10.7.1'></a>
## 2026.10.7.1 (2026-10-07)

### Added

- `b2b_dashboard`: distinct-learner needs-attention count per contract, at `/organizations/{org}/needs-attention` and `/organizations/{org}/contracts/{id}/needs-attention` ([#89](https://github.com/mitodl/ol-analytics-api/pull/89))

### Changed

- CI runs the prek hooks through autofix.ci, with prek pinned in a `prek` dependency group ([#88](https://github.com/mitodl/ol-analytics-api/pull/88))
- Lockfile maintenance ([#90](https://github.com/mitodl/ol-analytics-api/pull/90))

### Fixed

- `b2b_dashboard`: `needs_attention` no longer flags learners who have passed or been certified ([#87](https://github.com/mitodl/ol-analytics-api/pull/87))

### Security

- `b2b_learner_records`: the tenant verifies the bearer JWT against the realm JWKS and no longer reads `X-Userinfo` ([#69](https://github.com/mitodl/ol-analytics-api/pull/69))

<a id='changelog-2026.10.1.1'></a>
## 2026.10.1.1 (2026-10-01)

### Added

- `b2b_dashboard`: `needs_attention` query param and per-row field on learner-progress ([#84](https://github.com/mitodl/ol-analytics-api/pull/84))

### Changed

- `astral-sh/setup-uv` action updated to v10.1.0 ([#76](https://github.com/mitodl/ol-analytics-api/pull/76))

<a id='changelog-2026.9.30.1'></a>
## 2026.9.30.1 (2026-09-30)

### Added

- `b2b_learner_records`: serve `/courses` from `mv_b2b_contract_courserun` ([#60](https://github.com/mitodl/ol-analytics-api/pull/60))
- `b2b_learner_records`: serve activity from the learner-records materialized views ([#62](https://github.com/mitodl/ol-analytics-api/pull/62))
- `b2b_learner_records`: bounded date-range filters for partitioned backfills ([#72](https://github.com/mitodl/ol-analytics-api/pull/72))
- `b2b_dashboard`: per-status counts on the learner-progress envelope ([#68](https://github.com/mitodl/ol-analytics-api/pull/68))
- `b2b_dashboard`: learner-progress serves activity and carries a needs-attention count ([#78](https://github.com/mitodl/ol-analytics-api/pull/78))
- `b2b_dashboard`: filter learner-progress by course run ([#79](https://github.com/mitodl/ol-analytics-api/pull/79))
- A per-tenant OpenAPI spec committed under `openapi/specs/`, regenerated by `bin/generate-openapi-spec` and diffed in CI ([#70](https://github.com/mitodl/ol-analytics-api/pull/70))

### Changed

- Dependency and lockfile updates ([#75](https://github.com/mitodl/ol-analytics-api/pull/75), [#77](https://github.com/mitodl/ol-analytics-api/pull/77))

### Fixed

- `b2b`: blank learner names are returned as `null` ([#71](https://github.com/mitodl/ol-analytics-api/pull/71))

<a id='changelog-2026.9.17.1'></a>
## 2026.9.17.1 (2026-09-17)

### Added

- `b2b_learner_records` tenant, a machine-to-machine per-learner progress API ([#56](https://github.com/mitodl/ol-analytics-api/pull/56))
- `b2b_dashboard`: contract-scoped learner-progress endpoint ([#59](https://github.com/mitodl/ol-analytics-api/pull/59))
- Descriptions on analytics response fields ([#57](https://github.com/mitodl/ol-analytics-api/pull/57))
- B2B learner records spec and provider-access decision record ([#55](https://github.com/mitodl/ol-analytics-api/pull/55))

### Changed

- Python base image updated to 3.14 ([#48](https://github.com/mitodl/ol-analytics-api/pull/48))
- Dependencies pinned and updated ([#46](https://github.com/mitodl/ol-analytics-api/pull/46), [#47](https://github.com/mitodl/ol-analytics-api/pull/47), [#49](https://github.com/mitodl/ol-analytics-api/pull/49), [#50](https://github.com/mitodl/ol-analytics-api/pull/50), [#51](https://github.com/mitodl/ol-analytics-api/pull/51), [#61](https://github.com/mitodl/ol-analytics-api/pull/61))

### Security

- Sentry events cap request bodies at 1KB and scrub Postgres `DETAIL` rows ([#54](https://github.com/mitodl/ol-analytics-api/pull/54))

<a id='changelog-2026.9.3.1'></a>
## 2026.9.3.1 (2026-09-03)

### Changed

- Renovate configuration ([#44](https://github.com/mitodl/ol-analytics-api/pull/44))

### Fixed

- OpenTelemetry instruments the FastAPI instance rather than the module attribute ([#52](https://github.com/mitodl/ol-analytics-api/pull/52))

<a id='changelog-2026.8.28.2'></a>
## 2026.8.28.2 (2026-08-28)

### Fixed

- `b2b_dashboard`: `contract_id` is typed as an integer ([#39](https://github.com/mitodl/ol-analytics-api/pull/39))

<a id='changelog-2026.8.28.1'></a>
## 2026.8.28.1 (2026-08-28)

### Added

- `b2b_dashboard`: contract-scoped endpoints mirroring mitxonline's manager dashboard ([#34](https://github.com/mitodl/ol-analytics-api/pull/34))

### Changed

- The reference Kubernetes manifest mirrors the deployed pod hardening ([#32](https://github.com/mitodl/ol-analytics-api/pull/32))

### Fixed

- Stop overriding the OpenTelemetry SDK's OTLP endpoint resolution ([#35](https://github.com/mitodl/ol-analytics-api/pull/35))

### Security

- `b2b_dashboard`: every activity aggregate is floored through the cohort that produced it ([#33](https://github.com/mitodl/ol-analytics-api/pull/33))

<a id='changelog-2026.8.12.1'></a>
## 2026.8.12.1 (2026-08-12)

### Fixed

- `b2b_dashboard`: contract, program, and course run primary key fields are typed as strings ([#29](https://github.com/mitodl/ol-analytics-api/pull/29))

<a id='changelog-2026.8.3.1'></a>
## 2026.8.3.1 (2026-08-03)

### Changed

- Granian is the application server ([#21](https://github.com/mitodl/ol-analytics-api/pull/21))

### Fixed

- `b2b`: the org-manager check authenticates to MITx Online with OAuth2 client credentials ([#22](https://github.com/mitodl/ol-analytics-api/pull/22))
- `b2b`: two `cohort_policy` docstrings that overstated their safety guarantees ([#23](https://github.com/mitodl/ol-analytics-api/pull/23))

### Security

- zizmor analysis of GitHub Actions workflows, SHA-pinned actions, and a 7-day `exclude-newer` window on dependency resolution ([#24](https://github.com/mitodl/ol-analytics-api/pull/24))

<a id='changelog-2026.7.30.1'></a>
## 2026.7.30.1 (2026-07-30)

### Added

- `b2b`: total row count in the analytics envelopes ([#15](https://github.com/mitodl/ol-analytics-api/pull/15))

### Changed

- CI: a dropped `pull_request` run can be recovered without an empty commit ([#17](https://github.com/mitodl/ol-analytics-api/pull/17))

### Fixed

- `b2b`: org endpoints are keyed on the Keycloak org UUID (`sso_organization_id`) ([#13](https://github.com/mitodl/ol-analytics-api/pull/13))

<a id='changelog-2026.7.22.1'></a>
## 2026.7.22.1 (2026-07-22)

First release.

### Added

- Multi-tenant FastAPI service serving aggregated B2B analytics from StarRocks materialized views ([#1](https://github.com/mitodl/ol-analytics-api/pull/1))
- `as_of` + `data` envelope on analytics responses ([#7](https://github.com/mitodl/ol-analytics-api/pull/7))
- Test coverage at 100% with coverage reporting in CI ([#8](https://github.com/mitodl/ol-analytics-api/pull/8))
- `bump-my-version` configuration for the ol-concourse release resource

### Changed

- Endpoint table, tenant contract, and per-view `as_of` from the architecture review ([#6](https://github.com/mitodl/ol-analytics-api/pull/6))

### Fixed

- Tenant readiness is scoped so one tenant's upstream can't fail the whole pod ([#3](https://github.com/mitodl/ol-analytics-api/pull/3))

### Security

- The k-anonymity floor applies across every cohort column ([#5](https://github.com/mitodl/ol-analytics-api/pull/5))
- StarRocks queries are bounded by `LIMIT`/pagination and query and pool timeouts ([#4](https://github.com/mitodl/ol-analytics-api/pull/4))
