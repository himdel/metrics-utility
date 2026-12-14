# Notable Multi-Commit Arcs

Sequences where an approach was tried, revised, and sometimes revised again across multiple PRs — showing the evolution of a decision.

## Cross-repo arcs

### SonarCloud CI (parallel evolution)
- **Files**: ci_cd.md
- **Evolution**: both repos independently hit the same pitfalls with `pull_request_target` and PwnRequest vulnerabilities, arriving at similar `workflow_run`-based solutions. m-u went through 6 PRs (#89 -> #321), m-s through ~8 PRs (ee93077 -> #193).

### Collector architecture (interlocking halves)
- **Files**: architecture.md, metrics_collection.md
- **Evolution**: m-u extracted collectors from monolithic CLI code into `library/` with env-var-free interfaces (#248, #339). m-s independently evolved from individual collector files (#79) through legacy removal (#92) to a registry-based `collect_hourly`/`collect_snapshot` design (#109) that consumes the library collectors.

### Segment delivery pipeline (send side + receive side)
- **Files**: architecture.md, metrics_collection.md, bugs_and_pitfalls.md
- **Evolution**: m-u owns the send side — chunking at 32KB (#249) -> metadata fix (#281) -> trial-serialization sizing (#372) -> `sync_mode=True` (#383). m-s owns the scheduling side — fixed cron -> jittered task (#183) -> `use_bulk` removed (#195) -> truly random jitter (#201). Both repos independently removed `use_bulk` after discovering it didn't work.

### Mirrored workflows guarding themselves downstream (cross-repo)
- **Files**: ci_cd.md
- **Evolution**: the `ansible-automation-platform/*` mirrors inherit every workflow file. m-u: step-level `github.repository` guard on the Sonar push step (#561) -> job-level `github.repository_owner == 'ansible'` on repo-sync after it failed downstream on the missing App key (#586; m-s landed the same fix the same day with `github.repository == 'ansible/metrics-service'`) -> the job-level owner guard extended to all upstream-only workflows (AWX schema, PyPI, Snyk, Sonar), with a `stable-2.` base-ref exception for Jira linking and schema review (#630) -> Sonar also skipped when its token or coverage artifacts are missing, porting m-s's `check_artifacts` pattern (#631).
- **PRs**: 4 in m-u (#561, #586, #630, #631), plus the m-s repo-sync guard
- **Lesson**: Fixing these one failed downstream run at a time took four PRs. Any workflow that uses an upstream-only secret should carry the owner guard from the start, at job level so the mirror doesn't even get a runner.

## metrics-service arcs

### Serializer base classes
- **Files**: api_design.md, architecture.md
- **Evolution**: ModelSerializer (initial) -> HyperlinkedModelSerializer (ad01618) -> custom BaseModelSerializer with auto read-only fields and CountFieldMixin (#9) -> replaced by DAB's NamedCommonModelSerializer/CommonUserSerializer (#73)
- **PRs**: ~4

### Container architecture flip-flop
- **Files**: docker_and_deployment.md
- **Evolution**: separate web + dispatcher containers (initial) -> merged into single container (#45) -> split back into 4 containers (init+web+dispatcher+scheduler) (#117) -> production architecture with Nginx+Gunicorn (#129)
- **PRs**: ~4

### Scheduler evolution
- **Files**: task_system.md
- **Evolution**: polling-based TaskScheduler (141801c) -> APScheduler attempted, rolled back to polling (#25) -> CronTaskScheduler renamed to UnifiedTaskScheduler, simple_scheduler removed (#56) -> moved to separate process (#57) -> management command rewritten from threads to processes (#85)
- **PRs**: ~5

### Docker dependency management
- **Files**: docker_and_deployment.md, dependencies_and_packaging.md
- **Evolution**: pip + requirements.txt (initial) -> uv inside container (#18) -> uv removed, back to plain pip (#45), Konflux uses requirements-build.txt
- **PRs**: 3

### Pytest workflow trigger
- **Files**: ci_cd.md
- **Evolution**: initial with `pull_request_target` (ee93077) -> moved to future-workflow dir to disable (#7) -> restored with `pull_request_target` (#11) -> switched to `pull_request` (#27)
- **PRs**: ~4

### SonarCloud integration saga
- **Files**: ci_cd.md
- **Evolution**: added initially (ee93077) -> removed from pytest (#17) -> re-added via `workflow_run` pattern (#93) -> hardened with PR validation (#101) -> reorganized scan split (#127/#128/#134) -> exclusions expanded (#193) -> `check_artifacts` job skips the `workflow_run` scan when Dependabot/fork PRs leave no coverage artifacts (#514, ported to m-u as #631) -> Sonar-driven code rewrites to reach a B+ rating and clear cognitive-complexity flags (#524, #537)
- **PRs**: ~10

### URL prefix
- **Files**: settings_and_configuration.md
- **Evolution**: env var -> renamed env var -> Django setting -> proper prefix interpretation (4 iterations)

### Validation saga
- **Files**: settings_and_configuration.md
- **Evolution**: added -> broke -> turned off -> re-enabled with proper messages (5 PRs over 3 months)

### Migration history rewrites
- **Files**: database_and_migrations.md
- **Evolution**: tasks migrations rewritten during core-to-tasks extraction (#14) -> rewritten again during retrofit prep (#73) -> squashed for the third time (#140)
- **PRs**: 3

### Dispatcherd DB config
- **Files**: docker_and_deployment.md, bugs_and_pitfalls.md, settings_and_configuration.md
- **Evolution**: hardcoded YAML credentials -> `use_django_db=true` (broke, reverted next day #45/#48) -> back to hardcoded YAML -> runtime injection from Django settings via `_load_config_with_django_db` (#66)
- **PRs**: ~3

### Worker count
- **Files**: task_system.md, docker_and_deployment.md
- **Evolution**: 4 -> 1 (band-aid) -> 4 (real fix with atomic updates and advisory locks)

### Feature flag evolution
- **Files**: task_system.md, settings_and_configuration.md
- **Evolution**: single flag -> overly broad scope -> three independent flags -> FEATURE_ENABLED renamed to FEATURE, DB seeding removed in favor of env-var-driven defaults (#250)

### Settings API lifecycle
- **Files**: api_design.md, settings_and_configuration.md
- **Evolution**: ConfigView with DYNACONF.merge (#26) -> RESTful SettingView with DB persistence (#31) -> SettingSerializer broken after retrofit (#74, fixed) -> entire endpoint removed for security (#185)
- **PRs**: ~4

### Django signals for task routing
- **Files**: task_system.md, bugs_and_pitfalls.md, testing.md
- **Evolution**: post_save signal added for auto-routing (#25) -> caused widespread test failures, `_skip_signals` workaround (#54) -> signals removed entirely because cross-process (#57), replaced by APScheduler polling
- **PRs**: ~3

### Dockerfile labels
- **Files**: docker_and_deployment.md, bugs_and_pitfalls.md
- **Evolution**: copied from metrics-utility with wrong product name -> corrected to metrics-service (#94) -> updated to Konflux tech-preview format but CPE reverted to metrics_utility (#99)
- **PRs**: ~3

### Konflux hermetic builds
- **Files**: docker_and_deployment.md, dependencies_and_packaging.md
- **Evolution**: blanket `--no-binary :all:` in Dockerfile (#95) -> removed to unblock (#98) -> re-added in requirements-build.txt (#100/#102) -> targeted `--no-binary` for only crypto/psycopg with Dockerfile.dev split (#104)
- **PRs**: 7 in 4 days (#98-#104)

### Collector architecture
- **Files**: metrics_collection.md, task_system.md
- **Evolution**: individual collector files per type (#79) -> legacy system removed, tasks reorganized into subdirectory (#92) -> consolidated into two generic functions (collect_hourly/collect_snapshot) with registry-based design (#109) -> daily collector type added for service DB queries (#165) -> post_collect_hook added to registry for dashboard sync (#210)
- **PRs**: 4+

### Dashboard collection scheduling
- **Files**: metrics_collection.md, task_system.md
- **Evolution**: standalone 6-hourly `daily_dashboard_collection` cron task (initial) -> merged into hourly collector pipeline via `post_collect_hook` on unified_jobs (#210), with initial backfill via cursor-paginated batches
- **PRs**: 2+

### Secrets management
- **Files**: settings_and_configuration.md
- **Evolution**: SEGMENT_WRITE_KEY from config -> from file with base64 -> from file without base64

### CodeQL
- **Files**: ci_cd.md
- **Evolution**: created then immediately reverted (wrong file contents, 5 minutes apart)

### Task API permission evolution
- **Files**: api_design.md, settings_and_configuration.md
- **Evolution**: AllowAny (initial, marked "temporary") -> DeveloperModeRequired checking DEVELOPER_MODE_ENABLED (#65) -> DeveloperModeRequired checking settings.MODE (#87) -> IsSystemAdminOrAuditor from DAB RBAC (#253)
- **PRs**: 4 (#65, #87, #253 plus initial)

### Dashboard app lifecycle
- **Files**: architecture.md, settings_and_configuration.md
- **Evolution**: monolithic inline HTML template in apps/dashboard/ (#14) -> enhanced to ~1400 lines (#25) -> URL moved from /dashboard/ to /api/dashboard/ (#184) -> embedded app deleted, production UI externalized (#253) -> standalone tools/tasks/dashboard.html added for dev use with Basic auth and inline CORS middleware (#254)
- **PRs**: 5 (#14, #25, #184, #253, #254)

### DRF Spectacular / OpenAPI
- **Files**: api_design.md, dependencies_and_packaging.md
- **Evolution**: added initially -> removed during DAB retrofit (#73, API docs to be handled by `ansible_base.api_documentation`) -> re-added with comprehensive OpenAPI documentation and auto-sync workflow (#196) -> CI drift check (#430) -> `make generate-openapi-schema` and README switched to the canonical `tools/generate-openapi.sh`, which the old inline spectacular calls bypassed (#519)
- **PRs**: 5

### Segment send scheduling and jitter
- **Files**: metrics_collection.md
- **Evolution**: fixed cron at 3:30 AM -> jittered one-time task with deterministic seed (#183) -> `use_bulk` removed (didn't work) (#195) -> jitter changed from deterministic to truly random (timing fingerprint concern) (#201)
- **PRs**: ~3-4

### Task timeout consolidation
- **Files**: task_system.md
- **Evolution**: per-task `timeout_seconds` DB field + hardcoded `STUCK_TASK_TIMEOUT_SECONDS` constant + CLI `--timeout` flag -> stuck detection added (#211) -> exponential backoff (#220) -> all consolidated into single TASK_TIMEOUT Dynaconf setting (#218/#228)
- **PRs**: ~4

### Task system resilience (connection, retry, locks)
- **Files**: task_system.md, bugs_and_pitfalls.md, database_and_migrations.md
- **Evolution**: stale psycopg3 connections not detected by `ensure_connection()` -- SELECT 1 probe added (#273) -> retry base delay changed from 10 to 8 min (coprime with 5-min task spacing) to avoid retry collisions, SEGMENT_MAX_ATTEMPTS removed from local-only task (#276) -> stale advisory locks from dead workers cleaned up via `pg_terminate_backend()` in scheduler periodic sync (#277) -> argparse None vs empty string for task description fixed (#278)
- **PRs**: 4 (#273, #276, #277, #278)

### Retry timing, location, and coprime intervals
- **Files**: task_system.md, bugs_and_pitfalls.md
- **Evolution**: fixed 10-min retry delay with 3 max attempts (#167) -> exponential backoff with 7 max attempts for Segment tasks (#220) -> base delay changed from 600s to 480s (coprime with 5-min spacing), SEGMENT_MAX_ATTEMPTS removed from wrong task (#276) -> Renovate cron wildcard minute fix (#281, later reverted in #341 -- Renovate requires wildcard minutes, not standard cron) -> retry moved from execution-time to scheduler periodic sync, Task.retry() redesigned as pure atomic state writer, submit_task_to_dispatcher simplified to raise on failure (#355)
- **PRs**: 5 (#167, #220, #276, #281, #355)

### Framework alignment (platform-service-framework compliance)
- **Files**: architecture.md, ci_cd.md, settings_and_configuration.md
- **Evolution**: framework-validation workflow added (#84) -> removed, too strict for custom service (#88) -> settings restructured to single `metrics_service/settings.py` with `apps/settings/` layer (#77) -> framework validation re-added using PSF's own `validate` command, all project-specific code moved out of protected files to Dynaconf post-hooks (#267)
- **PRs**: 4 (#77, #84, #88, #267)

### Gamification -> Leaderboard: a visibility flag, then the leaderboards API, then the cleanup pass, rename and personalisation
- **Files**: api_design.md, architecture.md, settings_and_configuration.md, performance.md, bugs_and_pitfalls.md, testing.md
- **Evolution**: #410 (09dfeaf) landed the *visibility* half first -- `SHOW_GAMIFICATION` (admin-writable at runtime via a new POST on `collection_status`) and `SHOW_DASHBOARD` (flag ANDed with the caller's admin/auditor role), which also meant opening `collection_status` from an admin-only viewset to any authenticated user with per-action permission checks -> #422 (7734e5c) then landed the data half, a single read-only `leaderboard` aggregate endpoint over a shared trailing-30-day window (one day-by-org GROUP BY feeding counts, streaks and the org leaderboard; a separate per-user GROUP BY feeding three activity levels; ten achievements as thresholds over the same data; other users shown as two-letter initials) -> #435 (ac7f79e) came back over it for Sonar maintainability findings and found two real behaviour bugs in passing (NULL-named orgs sorting first on a tie-break; empty-string cron expressions never matching `isnull` filters), while keeping the TODOs that matter (deriving the caller's own organization once membership data is ingested) rather than deleting them -> #437 (f41af61) renamed the feature and flag to leaderboard (`SHOW_LEADERBOARD`, with a reversible data migration for the stored Setting row), flipped the default to on, made the endpoint itself 404 when disabled, and added `collection_status.last_sync` -> #457 (b1f2c51) cashed in that TODO once #443 had synced memberships: `org_streak` is the caller's busiest member org, rows carry `user_organization`, matching is by name because local org pks are not AWX ids -> #470 (4fefa6a) found the initial backfill had left `JobData.organization_name` NULL (fixed at the source by metrics-utility #602), added a one-shot repair task and dropped unnamed orgs from the leaderboard, retiring #435's NULL-name tie-break -> #473 (5bfe0a9) made the nullable org field validate in OpenAPI 3.0 (`allow_null` beside an `allOf` $ref is ignored) -> #471 (44335a1) reports `SHOW_LEADERBOARD` enablement in the daily anonymized payload -> #474 (3586927) evaluates `sustained`/`rising` achievements across all member orgs instead of just #457's busiest one. -> #481 (8e96c2d) re-ordered activity-level ties by masked display name instead of AWX user id (fixtures with alphabetical ids had hidden the bug) -> #484 (2d073db) added `current_user_runs` per activity level so users outside the top 10 see their own score -> #486 (99565f1) restricted all metrics to AWX job templates via a timeout-bounded request-time AWX lookup (503 when unreachable), moving a filter the UI had applied client-side to the server and making the leaderboard's first request-time read of the AWX database. -> #499 (540d559) reversed #486 within a week: `JobData.job_type` is now stored (migration `dashboard_reports/0004` + one-shot backfill task), reports and the leaderboard filter on a repeatable `?job_type=` (default `job`, legacy NULL rows included), and the request-time AWX lookup and its 503 are gone.
- **PRs**: 13 (#410, #422, #435, #437, #457, #470, #473, #471, #474, #481, #484, #486, #499)
- **Lesson**: Shipping the feature flag before the feature let the UI gate itself from day one, and the flag's two halves (persisted operator state vs per-request role) stayed distinct instead of collapsing into one setting. The cleanup pass is the interesting one: a "no runtime behaviour change" refactor PR turned up two genuine bugs, both of the same shape -- a predicate written once and assumed to mean what its comment said.

### PostgreSQL client certificate auth (AAP-91529)
- **Files**: settings_and_configuration.md, bugs_and_pitfalls.md, task_system.md, testing.md
- **Evolution**: #428 (faaf1dd) made the DB password optional per alias when a complete `sslcert`/`sslkey` pair is set, with a strict `sslmode` allowlist of `require`/`verify-ca`/`verify-full` (explicitly rejecting `prefer`), lowercase-OPTIONS enforcement, and TLS options carried into dispatcherd's pg_notify broker; within the PR a Dynaconf `must_exist` bug made the cert-pair check fire for every password-only install -> #444 (115cfea), next day, added `prefer` to the allowlist because the containerized installer emits it and startup failed before migrations.
- **PRs**: 2 (#428, #444)
- **Lesson**: Validate against what the installer actually generates; a "secure by default" validator that blocks the supported installer is reverted within a day.

### Gateway resource sync (one-time backfill -> per-build, snapshot-safe reconciliation)
- **Files**: architecture.md, task_system.md, metrics_service.md, api_design.md
- **Evolution**: #320 (87784a9) added one-shot `initial_resource_sync` wrapping DAB `SyncExecutor` (periodic sync dropped since Gateway pushes assignments) -> #365 (44e30ac) tuned retries to the Gateway's 60s `populate_service_id` cycle -> #333 one-shot preservation in `create_system_tasks()` quietly meant the sync never re-ran after upgrades -> #443 (aa10b0d) started serving `/users/me` organization memberships from the synced tables, raising the stakes on sync freshness -> #445 (4e045b7) re-runs the sync per service/DAB source fingerprint, disables DAB's built-in assignment sync, reconciles assignments only from a complete Gateway snapshot, and serializes the task via `TASK_LOCKS` -> #469 (3bd77e2) fixed two more holes in the one-shot preservation: restarts lost `completed_at`, and task cleanup could delete completed one-shots (making them re-run) -> #516 (32e6cf9) extended the sync to `RoleDefinition` (shared, pull-only), restoring the registration #73/#75 had removed, fixing a 500 on `role_user_assignments/`, and re-running `initial_resource_sync` once on deploy.
- **PRs**: 7 (#320, #365, #333, #443, #445, #469, #516)
- **Lesson**: Generic lifecycle rules (preserve completed one-shots) interact badly with tasks whose job is to track external state across versions; and once an API reads from a synced mirror, sync safety (no destructive diff on partial data) matters as much as sync existence.

### BYO-BI analytics API (ANSTRAT-1587)
- **Files**: api_design.md, architecture.md, metrics_collection.md, task_system.md, database_and_migrations.md, bugs_and_pitfalls.md, ci_cd.md, testing.md
- **Evolution**: metrics-utility first ported 15 AWX analytics collectors into `library/collectors/awx/` (#573), then folded them into `controller/` with a uniform `db=`/`since=`/`until=` signature (#578, #592) -> metrics-service #430 (0deb026) registered them as raw-only collectors (`persist_to_hourly=False`), captured raw `gather()` output for every enabled collector in `generic_collect_metrics()` into an append-only `AnalyticsPayload` table (90-day retention), and exposed a discovery root, window-overlap rows and a claimless 202 collect trigger under `/api/v1/analytics/` -> #458 (e70a84c) added per-collector `last_collect` to the discovery root. Planned follow-ups named in #430: GET-to-collect for auditors (#450), controller-defined retention (#451), duplicate-request handling (#453), telemetry (#454), cluster id, org filter -> hardening once real collectors ran through it: #461 (6d7006d) recursive JSON normalisation of Decimal/NumPy/NaN values, #462 (cf15c4a) analytics tasks fail when payload persistence fails (strict for on-demand and raw-only), #466 (aee327a) registry collapsed to ENABLED/NOT ENABLED with indirect nodes and legacy/base collectors on -> two named follow-ups landed: #451 (8be43b0) retention from the Controller `cleanup_jobs` schedule and #467 (b45b664) `cluster_id` from `INSTALL_UUID`. -> telemetry follow-up landed as #490 (9f6133d): per-day, per-endpoint, per-status-class request counters (`APIUsageCounter`, same retention) shipped as `api_usage_telemetry` in the daily anonymized Segment payload -> the payload contract itself became its own arc (see below). -> #501 (6ea55f9) closed the duplicate-request follow-up (#453): the collect trigger is idempotent per resolved UTC window (created/reused/requeued, 409 for a different in-flight window, 410 for disabled collectors) -> org filter follow-up arrived as new collectors rather than a filter: metrics-utility#603 added five `*_org` collectors, #506 (aac1813) made the registry drift test one-way so utility collectors can land first, and #504 (3118b40) registered them on-demand only.
- **PRs**: 11 in metrics-service (#430, #458, #461, #462, #466, #451, #467, #490, #501, #506, #504), building on metrics-utility #573/#578/#592/#603
- **Lesson**: The utility-side signature unification is what let the service call any whitelisted collector generically from one task function.

### Analytics payload contract: typed schemas, column withholding, keyed objects, resync
- **Files**: api_design.md, architecture.md, bugs_and_pitfalls.md, metrics_collection.md
- **Evolution**: #455 (3fc1cb0) hand-written OpenAPI schemas per collector with a `collector` discriminator, fixing NULL-ridden integer IDs stored as `31.0` and dates as midnight timestamps -> #495 (8983293) `exclude_columns` withholds `launched_by_username` where data leaves the service, guarded off data-keyed objects -> #460 (8e8346c) `payload_shape`/`key_field` in discovery, exclusions applied to keyed objects (e.g. `instance_info` by uuid), guard replaced, test that excluded columns stay out of the schemas -> #497 (764a9e1) schemas resynced by hand with metrics-utility devel (`first_automation` from metrics-utility#617 added, `collection_name`/`collection_version` dropped after the metrics-utility#611 revert) within a day of #455 -> #517 (60fe8db) every payload and rows/discovery/collect serializer field given a description, enforced by a recursive test (descriptions deduplicated into constants by #524) -> #496 (d7b5dc6) declares `launched_by_username` in the schema again and applies `exclude_columns` when the OpenAPI component is built, instead of leaving the field out by hand (generated output byte-identical).
- **PRs**: 6 in metrics-service (#455, #495, #460, #497, #517, #496)
- **Lesson**: Hand-maintained schemas track metrics-utility devel, not the locked PyPI release metrics-service ships (0.8.20260927, which predates #617), and nothing but a docs note keeps them in sync.

### Controller database alias task argument: added, spread, renamed, removed
- **Files**: task_system.md
- **Evolution**: generic `database` task kwarg defaulting to `awx` (#40) -> spread to dashboard collection (#169) -> renamed `awx_database` with backward compatibility (#319) -> reached job-type backfill metadata (#499) -> removed entirely; Controller-backed tasks call `get_db_connection("awx")` and stale kwargs on persisted tasks are logged and ignored (#518).
- **PRs**: 5 (#40, #169, #319, #499, #518)
- **Lesson**: A knob nobody used kept getting renamed and copied to new tasks instead of being questioned. Pointing it at any other alias could only send reads or writes to the wrong database. Removing it needed a tolerant shim, because the kwargs live on in persisted task rows.

## metrics-utility arcs

### Shared library: built out, then pruned back to the metrics-service surface
- **Files**: architecture.md, bugs_and_pitfalls.md
- **Evolution**: `metrics_utility/library/` created as a stub shared layer with collectors, dataframes, extractors, packaging, storage, reports and helpers (#218) -> filled in for real: five storage backends (#246), CLI collectors refactored into `controller/`+`others/` with env-var-free interfaces (#248), advisory lock extracted (#259), dataframe classes moved in with a loading/transform split (#237), `copy_table` switched to returning DataFrames (#327), then `dashboard/` (#341) and `service/` (#357) collector subpackages -> once metrics-service turned out to be the only external consumer, #540 pruned the library to what m-s imports: the reporting pipeline (dataframes, reports, extractors, package, instants, utils, csv_utils, debug), the non-Segment storage backends, `dashboard/filter_options` and the `workers/` examples were deleted, candlepin moved out to `metrics_utility/candlepin/`, and every collector stayed -> the prune exposed drift the duplication had hidden: the reDOS-safe FQCN regex from #342 had only ever been applied to the library copy, so deleting that copy silently reverted the fix and it had to be backported to the live CLI copy (#556) -> the collector surface then grew again with a fifth `awx/` subpackage of 15 ported AWX analytics collectors (#573).
- **PRs**: 9+ (#218, #246, #248, #237, #341, #357, #540, #556, #573)

### Schema validation and schema packaging
- **Files**: ci_cd.md, bugs_and_pitfalls.md, metrics_utility.md, testing.md
- **Evolution**: JSON schema validation tests added with CI workflow (#428) -> schema-review CI enhanced with stricter checks (#434) -> schema-review workflow iterated through three rounds of fixes (#436, #438, #440) -> schemas moved from standalone files into the pip-installable package (#444) -> validator `SCHEMAS_DIR` path broken by the move, fixed (#447)
- **PRs**: 7 (#428, #434, #436, #438, #440, #444, #447)

### psycopg2/psycopg3 compatibility
- **Files**: dependencies_and_packaging.md, architecture.md
- **Evolution**: duck-typing `hasattr(cursor, 'copy_expert')` for COPY operations (#7) -> `UndefinedTable` exception mismatch between psycopg versions (#261) -> library `copy_table` switched to `cursor.fetchall()` + DataFrame return, dropping psycopg2 support entirely (#327)
- **PRs**: 3 (#7, #261, #327)

### Missing `__init__.py` (recurring bug)
- **Files**: bugs_and_pitfalls.md
- **Evolution**: forgot in #9 -> fixed in #10 -> forgot again in #24 -> fixed in #25 -> forgot again in #215/#239/#250 -> fixed in #278
- **PRs**: ~6

### insights-analytics-collector vendoring and cleanup
- **Files**: architecture.md, dependencies_and_packaging.md
- **Evolution**: external dependency (#5) -> vendored into `metrics_utility/base/` (#92) -> unused extension points removed (#111) -> dead code removed from base Collector (#265)
- **PRs**: 4 (#5, #92, #111, #265)

### Dataframe engines: monolith to library
- **Files**: architecture.md
- **Evolution**: monolithic `DataframeSummarizedByOrgAndHost` -> Base class extracted, CCSPv2 engine added (#17) -> deduplication extracted as separate pipeline step (#162) -> dataframes moved to library with loading/transform split (#237)
- **PRs**: 3 (#17, #162, #237)

### Python version bounds
- **Files**: dependencies_and_packaging.md
- **Evolution**: `>=3.12` -> `>=3.11` (match AWX, #45) -> `>=3.11, <3.13` (upper bound, #49) -> `>=3.11` (removed upper bound for 3.13, #96) -> `>=3.12` (for PyPI library, #271)
- **PRs**: 4 (#45, #49, #96, #271)

### SonarCloud CI integration
- **Files**: ci_cd.md
- **Evolution**: added with `pull_request_target` (#89/#93) -> PR head checkout fix (#106) -> dual push/PR conditional scan (#108/#109) -> per-PR dropped, reverted to `pull_request` (#318) -> PwnRequest remediation via `workflow_run` split (#321)
- **PRs**: 6 (#89, #93, #106, #108, #318, #321)

### Indirect nodes collector naming and error handling
- **Files**: settings_and_configuration.md, metrics_collection.md
- **Evolution**: `indirect_nodes` with `INCLUDE_INDIRECT` module constant (#75) -> renamed to `main_indirectmanagednodeaudit`, switched to `get_optional_collectors()` (#78) -> `ProgrammingError` catch for AAP 2.4 (#172) -> `UndefinedTable` also caught for psycopg3 (#261)
- **PRs**: 4 (#75, #78, #172, #261)

### `get_optional_collectors()` location
- **Files**: settings_and_configuration.md
- **Evolution**: local to `collectors.py` (original) -> moved to `metric_utils.py` (#75) -> moved back to `collectors.py` (#153) -> moved to `base/utils.py` (#185)
- **PRs**: 3 (#75, #153, #185)

### Tarball naming and filtering
- **Files**: architecture.md
- **Evolution**: anonymous tarball names -> collection name added to filename (#226) -> extractors filter tarballs and files by collection name (#227) -> build report only extracts needed CSVs (#86/#91)
- **PRs**: 3-4 (#86, #91, #226, #227)

### Advisory lock saga
- **Files**: architecture.md, dependencies_and_packaging.md, bugs_and_pitfalls.md
- **Evolution**: AWX import -> `find_spec` detection for AWX vs ansible_base (#51) -> `find_spec` broke, switched to try/except (#94) -> custom `library/lock.py` with raw PostgreSQL hashtext (#259) -> django-ansible-base dep removed (#395)
- **PRs**: 4 (#51, #94, #259, #395)

### Date parser unification
- **Files**: architecture.md, bugs_and_pitfalls.md
- **Evolution**: bare numbers accepted silently (#114 fix) -> separate parsers for gather vs build (#128) -> `_handle_datelike` extracted (#156) -> three parsers merged into one `parse_date_param` (#157)
- **PRs**: 4 (#114, #128, #156, #157)

### `self.help` shadowing Django's BaseCommand.help
- **Files**: bugs_and_pitfalls.md
- **Evolution**: refactored help text into `self.help = {...}` dict (#128) -> shadowed Django's help string, caused dict repr in `--help` -> fixed by renaming to `self.help_texts` (#141) -> moved from constructor to class-level attributes (#156)
- **PRs**: 3 (#128, #141, #156)

### Env validation ordering
- **Files**: bugs_and_pitfalls.md, settings_and_configuration.md
- **Evolution**: validation placed in `add_arguments()` (#137) -> broke `--help`, moved to `handle()` (#141) -> placed before `init_logging`, errors invisible (#141) -> moved after `init_logging` (#146)
- **PRs**: 3 (#137, #141, #146)

### Gather `--until` inclusive vs exclusive
- **Files**: bugs_and_pitfalls.md
- **Evolution**: exclusive upper bound (original) -> changed to inclusive end-of-day (#175) -> reverted back to exclusive because it broke `since == until` and conflicted with daily_slicing (#192)
- **PRs**: 2 (#175, #192)

### `METRICS_UTILITY_OPTIONAL_COLLECTORS` empty string handling
- **Files**: settings_and_configuration.md, bugs_and_pitfalls.md
- **Evolution**: whitespace caused validation failure (#178) -> added `''` to VALID_COLLECTORS as workaround (#178) -> replaced with `filter(bool, ...)` for clean parsing (#263)
- **PRs**: 2 (#178, #263)

### MAX_GATHER_PERIOD: constant to configurable
- **Files**: metrics_collection.md, settings_and_configuration.md
- **Evolution**: hardcoded `timedelta(weeks=4)` in 3 places -> centralized as `MAX_GATHER_PERIOD_WEEKS = 4` class constant (#168) -> replaced with `METRICS_UTILITY_MAX_GATHER_PERIOD_DAYS` env var defaulting to 28 (#181)
- **PRs**: 2 (#168, #181)

### Anonymization strategy evolution
- **Files**: architecture.md, metrics_collection.md, metrics_utility.md
- **Evolution**: SHA-512 hashing of unknown values (#239) -> SHA-256 for shorter hashes (#250) -> "Unknown" replaced with literal string instead of hash (#319) -> "Unknown" renamed to "Custom" (#343) -> salt parameter and hash function removed entirely (#399)
- **PRs**: 5 (#239, #250, #319, #343, #399)

### Anonymized rollup data structure evolution
- **Files**: architecture.md, metrics_utility.md
- **Evolution**: nested JSON structure (#239) -> flattened with `flatten_json_report()` (#250) -> flat DataFrame changed to dict with totals (#288) -> JSON round-trip verification after each batch (#331) -> field names changed from DB columns to descriptive names (#343)
- **PRs**: 5 (#239, #250, #288, #331, #343)

### `anonymize_rollups()` signature evolution
- **Files**: metrics_utility.md
- **Evolution**: basic positional params (#239) -> `feature_flags_rollup` added as positional (#357) -> changed to keyword-only (#362) -> `salt` removed (#399) -> `task_executions_rollup` added as keyword-only (#399) -> `**kwargs` added for forwards compatibility (#513)
- **PRs**: 5 (#357, #362, #399, #513, plus original #239)

### Library/CLI collector split
- **Files**: architecture.md, metrics_utility.md
- **Evolution**: all collectors in CLI `collectors.py` (original) -> library collectors with env-var-free interfaces (#248) -> CLI collectors replaced with thin wrappers delegating to library (#339) -> `copy_table` returns DataFrame instead of files (#327)
- **PRs**: 3 (#248, #327, #339)

### StorageSegment chunking and delivery reliability
- **Files**: architecture.md, bugs_and_pitfalls.md
- **Evolution**: basic chunking at 32KB limit (#249) -> metadata overhead and dict-vs-list handling fixed, limit reduced to 24KB (#281) -> `use_bulk` removed, trial-serialization sizing (#372) -> `sync_mode=True` as only reliable delivery method after silent event loss (#383)
- **PRs**: 4 (#249, #281, #372, #383)

### AWX imports removal from collectors
- **Files**: architecture.md, metrics_collection.md
- **Evolution**: collectors imported AWX Python modules directly (original) -> replaced with direct SQL against `conf_setting` (#242) -> `config_django` fallback collector added for fields only available via Django settings (#354) -> controller version simplified to `main_instance` only (#257)
- **PRs**: 3-4 (#242, #245, #257, #354)

### Pandas version evolution and NaN compatibility
- **Files**: dependencies_and_packaging.md, bugs_and_pitfalls.md
- **Evolution**: `pandas==2.2.1` exact pin to match AWX (#45) -> relaxed to `>=2.2.3` for Python 3.13 wheels (#96) -> upgraded to `~=3.0` with four breaking-change fixes for NaN-as-float-in-string-columns, plus openpyxl bumped to `~=3.1.5` (#431)
- **PRs**: 3 (#45, #96, #431)

### Cross-repo CI testing
- **Files**: ci_cd.md
- **Evolution**: metrics-utility and metrics-service tested independently in their own CI (original) -> metrics-utility CI now also clones metrics-service@devel and runs its tests with the local metrics-utility checkout installed as editable (#427)
- **PRs**: 1 (#427), likely to be extended

### Docker Compose port flip-flop
- **Files**: bugs_and_pitfalls.md
- **Evolution**: 5432 (original) -> changed to 5433 to avoid local conflicts (#274) -> reverted 15 minutes later because it broke CI (#276)
- **PRs**: 2 (#274, #276)

### pyasn1 pin add/fix/revert cycle
- **Files**: dependencies_and_packaging.md
- **Evolution**: `pyasn1>=0.6.4` added (#368) -> corrected to `~=0.6.4` (#369) -> `~=` reverted to `>=` (#372) -> dependency line removed entirely (#373), all on same day
- **PRs**: 4 (#368, #369, #372, #373)

### Indirect managed nodes: prototype to feature-gated group to collection-grouped daily to GA default-on, then defaults reverted
- **Files**: architecture.md, metrics_collection.md, task_system.md, settings_and_configuration.md, metrics_utility.md, bugs_and_pitfalls.md
- **Evolution**: Collector added to METRICS_COLLECTION_GROUP (#274) -> integrated into daily anonymization pipeline (#296) -> extracted into own INDIRECT_NODE_COLLECTION_GROUP with INDIRECT_NODE_COLLECTION feature flag, default off (#301) -> fix: task function was never registered, silently never ran (#315) -> m-u rollup added with host_remote_id dedup (#446, #453, #457) -> moved hourly->snapshot on service side (#331) -> briefly converted to snapshot/until_slicing on library side (m-u #464) -> converted to daily slicing by job.finished with collection grouping, version bumped to 2.0 (m-u #475) -> moved snapshot->daily on service side with per-collector DB routing (#332). The rollup now groups by (org, collection_name) using events JSON parsing, and base() strips PII by removing host_names and org_name. -> dead code removal: by_organizations and by_collections computed in prepare()/merge() but never read by base() (#479) -> module-level breakdown added as parallel module_groups structure (#482) -> collection_name/module_name renamed to collection/module for Segment compatibility (#484) -> **GA default-on at AAP 2.7 (ANSTRAT-1628)**: coordinated cross-repo default flips -- m-u default-includes `main_indirectmanagednodeaudit` in `METRICS_UTILITY_OPTIONAL_COLLECTORS` (#560), default-enables the `indirectly_managed_nodes` report sheet and defaults `METRICS_UTILITY_REPORT_TYPE` to CCSPv2 (#559), and folds indirect nodes into the 'Usage by collections' report sheet (#558); m-s flips the `INDIRECT_NODE_COLLECTION` feature flag from opt-in `False` to `True` (#413). Disable paths (env var / installer / dynamic setting) preserved on both sides. -> **the m-u half of the GA flip was then fully reverted** over four days in a revert-of-a-revert chain (#579 -> #581 -> #582 + #583, see the dedicated arc below); m-u is back to opt-in defaults while m-s's `INDIRECT_NODE_COLLECTION=True` (#413) and m-u's Usage-by-Collections feature work (#558) both stand.
- **PRs**: 22+ (m-s #274, #296, #301, #315, #331, #332, #413; m-u #446, #453, #457, #464, #475, #479, #482, #484, #558, #559, #560, #579, #581, #582, #583)

### Events collector: disabled, re-enabled with limits
- **Files**: metrics_collection.md, settings_and_configuration.md
- **Evolution**: main_jobevent_service disabled by default (enabled=False) for performance -> re-enabled (enabled=True) with JOBEVENT_ROW_LIMIT=1M (#295) -> row limit reduced to 200K, JOBEVENT_JOB_LIMIT=1K added (#300)
- **PRs**: 2 (#295, #300)

### Dashboard collection feature flag lifecycle
- **Files**: settings_and_configuration.md, architecture.md, metrics_service.md
- **Evolution**: Default-off opt-in with YAML-based AAPFlag seeding (#168, #184) -> five-tier lookup formalized (#189, #191, #199) -> promoted to default-on, YAML seeding machinery deleted (-560 lines) (#275)
- **PRs**: 5+ (#168, #184, #189, #191, #199, #275)

### Dashboard retention window derivation
- **Files**: settings_and_configuration.md, metrics_service.md
- **Evolution**: static `INITIAL_BACKFILL_DAYS` setting (#319 initial) -> dynamic `get_retention_days()` querying Controller's active cleanup_jobs schedules (#319) -> gated behind `DASHBOARD_COLLECTION['USE_CONTROLLER_RETENTION']` (default False), hardcoded to 90-day `DEFAULT_RETENTION_DAYS` until opt-in (#340) -> default flipped to on (#363) -> resolution moved into shared `apps/tasks/retention.py` and reused for analytics payload retention, which follows `cleanup_jobs` without the `USE_CONTROLLER_RETENTION` gate (#451)
- **PRs**: 4 (#319, #340, #363, #451)

### Renovate cron schedule
- **Files**: ci_cd.md, bugs_and_pitfalls.md
- **Evolution**: wildcard minutes `"* */12 * * 1-5"` (runs every minute, #271) -> fixed to `"0 */12 * * 1-5"` with PR check preventing wildcards (#281) -> reverted: Renovate requires wildcard minutes, PR check flipped to enforce wildcards (#341)
- **PRs**: 3 (#271, #281, #341)

### CI fork handling: secrets checks
- **Files**: ci_cd.md, bugs_and_pitfalls.md
- **Evolution**: No fork handling -> secrets context used directly in if: conditions (#303, broke immediately) -> fixed via job-level env var bridge pattern (#305)
- **PRs**: 2 (#303, #305)

### Jira PR linking action: rapid iterative fixes
- **Files**: ci_cd.md
- **Evolution**: Initial action with BOT_GITHUB_TOKEN + pull_request trigger (#304) -> fix: use github.token instead of BOT_GITHUB_TOKEN (#308) -> fix: pull_request_target + marker-based comment management + trailing whitespace (#309) -> fix: remove backticks from ticket name in comment (#310) -> rewrite from curl/API v2 (overwriting) to Python/API v3 with ADF-aware append (m-s #347) -> ported to m-u (#494), now identical between both repos
- **PRs**: 6 (m-u #304, #308, #309, #310, m-s #347, m-u #494)

### Segment payload field naming: "name" keyword filtering
- **Files**: metrics_utility.md, bugs_and_pitfalls.md, testing.md
- **Evolution**: Fields named `collection_name` and `module_name` used in indirect nodes rollup (#475, #482) and events modules rollup (various) -> discovered Segment downstream destinations silently drop properties whose key contains "name" -> indirect nodes rollup renamed to `collection`/`module` (m-u #484) -> events modules rollup renamed to `collection`/`module` via `_normalize_stats_item()` helper (m-u #485). Rename applied at output time in `base()` so internal DataFrame column names are unchanged. -> metrics-service test mock updated to match renamed field (m-s #350)
- **PRs**: 3 (m-u #484, m-u #485, m-s #350) -- cross-repo rename cascade

### External service telemetry ingest POC: pushed and reverted
- **Files**: bugs_and_pitfalls.md, architecture.md
- **Evolution**: Full `service_ingest` Django app pushed directly to devel without PR (3fe5d45) -> immediate fix for ServiceUser/CommonModel runtime issues (eccada7) -> CI workflow fix (#347) accidentally included service_ingest-related changes -> entire app reverted because it bypassed PR review process (#349). The jira-pr-link workflow fix from #347 was carefully preserved during the revert.
- **PRs**: 1 (#349 revert) -- the original commits had no PR numbers, which was the problem

### AWX schema update workflow: CI hardening
- **Files**: ci_cd.md
- **Evolution**: Initial extraction script and weekly cron workflow (#461) -> backports-zstd filtered on Python 3.14+ (#487) -> pg_dump auth fix, empty-dump validation, Slack notifications, PR creation via peter-evans + gh cli fallback (#497) -> PR creation dropped (permissions issues), branch push + Slack compare link, webhook variable fixed (#499)
- **PRs**: 4 (#461, #487, #497, #499)

### Events rollup counting strategy
- **Files**: metrics_utility.md, architecture.md, performance.md
- **Evolution**: inferred task outcomes (success, failed with retries, skipped, ignored) via event sequence analysis (original) -> direct 1-to-1 event type counters (runner_on_ok_total, runner_on_failed_total, etc.) with no task-outcome inference (#480). Old task-level columns removed: task_ok_total, task_ok_with_retries_total, task_failed_total, task_unreachable_total, task_skipped_total, task_failed_and_ignored_total. New columns added: runner_on_async_ok_total, runner_on_async_failed_total, runner_item_on_ok_total, runner_item_on_failed_total, runner_retry_total, ignore_errors_total, event_data_size_total. unique_hosts_total removed for performance. playbook_on_stats removed (high volume, redundant).
- **PRs**: 1 (#480) -- major reshape in single PR

### NULL host_id in job_host_summary: fix and immediate revert
- **Files**: bugs_and_pitfalls.md, metrics_collection.md
- **Evolution**: NULL host_id causes silent JOIN failure on SaaS (#532) -> name-based fallback JOIN added -> reverted 2 days later (#533), likely due to many-to-many match risk or performance concerns
- **PRs**: 2 (#532, #533)

### host_metric SQL parameterization
- **Files**: metrics_collection.md, bugs_and_pitfalls.md
- **Evolution**: f-string SQL interpolation with CONCAT-based keyset pagination (original) -> parameterized queries with multi-column keyset comparison, method returns (query, params) tuple (#530)
- **PRs**: 1 (#530) -- security hardening requested by controller team (AAP-85766)

### S3-compatible dev/CI storage
- **Files**: docker_and_deployment.md
- **Evolution**: MinIO with separate mc init container for bucket/user/key creation (original) -> SeaweedFS with zero-setup env-var-only config (#488)
- **PRs**: 1 (#488)

### AWX label dedup: fix, revert, replace
- **Files**: metrics_service.md, bugs_and_pitfalls.md
- **Evolution**: Labels showed duplicates because AWX labels are org-scoped (unique by name+org). Fix #387 used `GROUP BY name / MIN(id)` to collapse "duplicates" -> reverted next day in #390 because it destroyed legitimate per-org labels -> replacement fix #389 joins main_organization and disambiguates by appending org name only to labels whose name occurs more than once, preserving all distinct labels
- **PRs**: 3 (#387, #390, #389)

### Dashboard data consistency: card counts and workflow child exclusion
- **Files**: metrics_service.md, bugs_and_pitfalls.md, metrics_collection.md
- **Evolution**: Card counts (total/successful/failed) disagreed with job listing because they were computed from `_build_aggregated_queryset()` which filters out jobs without template_metadata -> fixed in #386 by computing card counts directly on filtered_qs. Separately, workflow child jobs (`launch_type='workflow'`) had NULL launched_by_id, inflating card counts without appearing in Top 5 Users -> batch collector fixed in m-u #525, hourly sync hook fixed independently in m-s #388 by extending the `isin` filter. Both fixes part of the same AAP-74848/AAP-85129 cluster.
- **PRs**: 2 m-s (#386, #388) + 1 m-u (#525)

### Dependabot grouping (cross-repo)
- **Files**: ci_cd.md
- **Evolution**: Individual dependabot PRs per dependency bump (original) -> m-u added `groups: monthly-batch: patterns: ['*']` for github-actions, uv, gomod, docker ecosystems (#512) -> m-s added same pattern for github-actions and uv ecosystems (#376)
- **PRs**: 2 (m-u #512, m-s #376)

### sync-openapi-specs workflow (three-iteration fix)
- **Files**: ci_cd.md
- **Evolution**: the cross-repo OpenAPI spec-sync workflow added in #196 never ran. #394 made the generator work headless (correct `metrics_service.settings` module, `METRICS_SERVICE_` Dynaconf env vars, per-db SQLite so no Postgres, flat `metrics.json` output, versioned-branch targeting) and split it into generate + sync jobs -> #396 aligned it to the eng handbook drift-detection standard (artifact `openapi-schema`, `component-spec/` path, `diff -q` instead of `git diff`, `OPENAPI_SPEC_SYNC_TOKEN` secret, short-SHA branches, handbook PR template) and fixed a critical shell-injection by routing all `github.*` context through step `env` vars -> #397 added GPG signing with the shared `aap-api-bot` key for verified downstream commits (matching the Controller pattern) -> #403 reworked it to sync per stable branch (one PR per target branch via force-push + `gh pr list` reuse) with a new `OPENAPI_SPEC_PR_REVIEW_TEAM` secret.
- **PRs**: 4 (#394, #396, #397, #403), following broken #196

### Dependency pins loosened to compatible-release ranges (cross-repo)
- **Files**: dependencies_and_packaging.md
- **Evolution**: exact `==` runtime pins (original) -> m-u relaxed the setuptools build-tool pin `==80.9.0` -> `>=80.9.0` after it collided with Django's `setuptools>=83` build-system requirement in hermetic builds (#550) -> m-u loosened all shared runtime deps to compatible-release `~=major.minor` ranges so exact pins stop fighting the parent's combined `uv pip compile` when m-u is vendored under m-s (#552) -> m-s applied the same loosening (django/urllib3/pyjwt `==` -> `~=`) plus a Dependabot semver-major ignore rule (#406) -> m-s raised the floors for CVEs (pyjwt `~=2.15` #449, urllib3 `~=2.8` #485) -> m-s removed both direct entries, leaving the fixed versions to `uv.lock` and django-ansible-base (m-s #552, 1153464).
- **PRs**: 6 (m-u #550, #552; m-s #406, #449, #485, #552)

### Indirect node GA defaults: land, revert, un-revert, revert again (net zero)
- **Files**: settings_and_configuration.md, metrics_utility.md
- **Evolution**: Three PRs landed the AAP-87148/87149/87150 GA work in m-u -- #558 (c00f979) folded indirect nodes into the `Usage by Collections` report sheet (AAP-89203, pure feature), #559 (902ce04) added `get_report_type()`/`get_optional_ccsp_report_sheets()` to `base/utils.py`, defaulted `METRICS_UTILITY_REPORT_TYPE` to `CCSPv2`, default-enabled `indirectly_managed_nodes` (both report types) and `infrastructure_summary` (CCSPv2 only), and added the CCSP warn-and-skip path, and #560 (76aadfd) added `main_indirectmanagednodeaudit` to the `METRICS_UTILITY_OPTIONAL_COLLECTORS` default while de-duplicating that default into `get_optional_collectors()`. Then: #579 (67220f6) hand-wrote a revert of #559 + #560 to "restore opt-in defaults", explicitly preserving #558 and proving it with a `git diff --exit-code devel...HEAD` check on the three report files -> #581 (c923cbd) reverted #579 wholesale, putting the defaults back -> the same day, #582 (3366d2e) reverted #559 as a clean `git revert` and #583 (a6ba967) reverted #560 the same way. **Net effect at HEAD: the defaults are exactly as they were before #559/#560.** `METRICS_UTILITY_REPORT_TYPE` is required again (`MissingRequiredEnvVar` when unset), `get_optional_collectors()` defaults to `'main_jobevent'` alone, `get_report_type()` and `get_optional_ccsp_report_sheets()` no longer exist, the sheet-list default is hardcoded separately in `build_report.py` and `validation.py` again, and `indirectly_managed_nodes`/`infrastructure_summary` are opt-in. Surviving the chain: #558's Usage-by-Collections feature (untouched throughout) and, re-landed standalone by #584 (574840b), the `VALID_SHEETS['CCSP']` entry plus the `ReportCCSP` warn-and-skip for an explicitly-requested `infrastructure_summary`. All CCSP/CCSPv2 snapshot `report.xlsx` fixtures made the round trip with the code.
- **PRs**: 6 (#559, #560 landed; #579, #581, #582, #583 the revert chain; #584 re-landed the separable half) -- the hand-written revert (#579) was the one that got reverted; the two clean `git revert`s (#582, #583) stuck
- **Lesson**: A hand-written "restore the old defaults" revert is harder to trust than two mechanical `git revert`s of the original PRs, and it got un-reverted before the mechanical ones landed. Also: #559 bundled a policy flip (default-on) with a refactor (de-duplicating the default sheet list) and a graceful-degradation feature (warn-and-skip) -- reverting the policy killed all three, and the feature had to be re-landed separately. Keep the flip in its own PR.

### Segment transport: SDK with bulk mode -> SDK with sync_mode -> hand-rolled HTTP batches
- **Files**: architecture.md, dependencies_and_packaging.md, testing.md
- **Evolution**: `StorageSegment` built on `segment-analytics-python`, with a `use_bulk` flag choosing between a 32KB regular limit and a 500MB bulk limit (#249) -> `use_bulk`/`BULK_MESSAGE_LIMIT` removed and chunk sizing fixed to measure the real wrapped-JSON size (#372) -> per-chunk `message_id = sha256(parent_id + chunk_index)` added via `segment_meta` for idempotent retries (#348) -> `analytics.sync_mode = True` to stop the SDK silently dropping >500KB background batches, with the note that "Segment silently rejects gzip-encoded bodies" (#383) -> the SDK dropped entirely for direct `requests.post` to `/v1/batch` with gzip on by default, self-built track envelopes, a 475,000-byte batch ceiling, pre-send oversized-event rejection, HTTPS-or-loopback host validation behind `allow_insecure_host`, and exceptions propagating to dispatcherd's retry machinery (#574). The `segment-analytics-python` dependency and its transitive packages left `pyproject.toml`/`uv.lock`; the Go mock server learned to decode gzip and record `Content-Encoding`.
- **PRs**: 5 (#249, #348, #372, #383, #574)
- **Lesson**: The gzip finding reversed -- what the SDK "silently rejected" the raw HTTP API accepts, so an SDK-observed limitation is a fact about the SDK, not the service. Each step here was an attempt to regain control the SDK was taking away (batch size, thread lifecycle, error visibility); once three workarounds have accumulated, replacing the SDK is cheaper than the fourth.

### CCSPv2 report memory reduction (AAP-96713): cumulative, not revised
- **Files**: performance.md, bugs_and_pitfalls.md
- **Evolution**: support-case OOM on a 30-day CCSPv2 report -> drop the no-op `.loc[:,]` copies in `Base.merge()` (#608) -> `_LazyDataFrameDict` so frames are built on first access and deleted after their sheet (#618) -> categorical dtypes for six low-cardinality columns plus dropping the always-empty `host_names_before_dedup` in standard mode (#619) -> vectorized composite keys and column-selective copies in the report builder (#609). Peak RSS at 1M rows went from 2724 MB to 2078 MB (-24%) by #619, with byte-identical output at each step.
- **PRs**: 4 (#608, #618, #619, #609)
- **Follow-up**: AAP-1037xx (#654, #658) continued on CPU time rather than memory: row-wise `apply(axis=1)` replaced by column `zip`, facts parsed once, unrendered node-usage columns skipped. A 31-day synthetic report went from 44.2 s to 30.0 s with identical output. Still stacking, not revising (performance.md).
- **Lesson**: Each step stacked on the last rather than revising it, and each kept snapshot output identical, which is what made it safe to land piecemeal. Review still caught two regressions (lazy `items()` skipping frames in #618, `astype(str)` keeping NaN in #609): memory refactors of pandas code break on empty and null edges, not on the happy path.

### Dashboard job definition: two collectors feeding `JobData` -> converge on `unified_jobs_dashboard`
- **Files**: metrics_collection.md, bugs_and_pitfalls.md
- **Evolution**: #392 added `unified_jobs_dashboard` (hourly sync) and batched `after_id`/`batch_size` reads on `dashboard_jobs` (initial backfill), two routes into the same `JobData` table with different SQL -> the routes drifted: backfilled jobs had NULL `organization_name`, fixed by adding the join to `dashboard_jobs` (m-u #602) plus a data backfill (m-s #470) -> AAP-101700 removes the second route: `unified_jobs_dashboard` gets the same `after_id`/`batch_size` pagination (#640) so the backfill and update task can read it too, which also brings in sync and workflow jobs that `dashboard_jobs` never returned. Meanwhile m-s #523 added a third reader (`sync_dashboard_on_demand`) that reads `unified_jobs_dashboard` by `since`/`until` in daily sub-windows -> m-s #543 (17e6d75) made the switch: the backfill and a new one-shot `update_dashboard_job_definition` page through `unified_jobs_dashboard`, and job selection lives in one module (`apps/dashboard_reports/job_definition.py`) used by the hourly hook, the backfill, the update task and `sync_dashboard_on_demand`. The sync/workflow exclusion moved with it: collector SQL (m-u #525) -> hourly-hook mask (m-s #388) -> store every launch type and hide at read time via `JobData.launch_type` (migration 0005) plus `dashboard_visibility_filter()` (m-s #543) -> m-u #661 (09acd8e) adds a `job_ids` filter to `unified_jobs_dashboard` and per-minute reconciliation queries, so a daily check can repair missed jobs through the same collector -> m-s #567 (3550906) merged that daily reconciliation, extended by m-s #577 (6d7a3a1) to clear stale local host summaries and labels. Storing every launch type also exposed m-s #571 (a6948b3): name-only `TemplateMetadata` lookup merged same-named templates of different types, fixed with a #543-style one-shot repair task.
- **PRs**: 4 m-u (#392, #602, #640, #661) + 5 m-s (#470, #543, #567, #571, #577)
- **Lesson**: Sharing a SQL fragment between two paths of one collector (`_JOBS_BASE_SQL`) did not stop drift between two collectors; the durable fix was one collector for both routes. Likewise, a presentation-only exclusion belongs in one read-time filter, not on every write path.

### PyPI publishing: weekly token job -> OIDC trusted publishing (with a one-day fallback flip-flop)
- **Files**: ci_cd.md, architecture.md (superseded), dependencies_and_packaging.md
- **Evolution**: #271 added `pypi-release.yml`, a weekly `uv publish` using the `PYPI_API_TOKEN` secret -> #648 added tag-driven `pypi-publish.yaml` via `pypa/gh-action-pypi-publish` (OIDC trusted publishing; release, schedule and manual dispatch with `tag`/`dry_run`/index inputs; version `MAJOR.MINOR.YYYYMMDD` taken from the tag) -> #649 made `tag` optional (empty builds `devel`), validated requested tags with `git ls-remote`, and dropped the token job -> #650 restored `pypi-release.yml` as manual-only fallback -> #651 deleted it for good since the token is being revoked.
- **PRs**: 4 new (#648, #649, #650, #651) closing out #271
- **Lesson**: Keeping a token fallback only makes sense while the token is still valid; once revocation is planned, the fallback is dead code that looks like a working escape hatch.

### Tarball filename filtering: added, never worked, fixed, removed
- **Files**: performance.md (superseded), bugs_and_pitfalls.md
- **Evolution**: #227 added `filter_tarball_paths()` to skip tarballs whose `-<collector>.tar.gz` suffix named a collection the report did not need -> it never filtered anything, because `if s.find(...)` is truthy when the substring is absent (`-1`) -> #659 (a28e799) fixed the condition so filtering actually happened -> #665 (de64249), merged shortly after, removed name-based skipping entirely, since mixed archives are named after their last collection and skipping by name could drop data. Only `_SUCCESS` markers and `.sha256` checksums are skipped by name now; per-file filtering inside archives via `enabled_set` remains.
- **PRs**: 3 (#227, #659, #665)
- **Lesson**: A filter that has been dead since it landed is a filter whose assumption nobody has tested. Before reviving it, check that the data ever satisfied that assumption - here the filename did not identify the contents, so the dead filter was harmless and the working one was not.

## AWX schema arcs (upstream dependency)

### main_host.last_job / last_job_host_summary FK columns: deprecate across releases, then drop
- **Files**: database_and_migrations.md
- **Evolution**: AWX bulk-updated `last_job_id` / `last_job_host_summary_id` on `main_host` at every job completion, which became a 75s query under scale-lab load (90:1 dead-to-live tuple ratio on `main_host`). #16332 (d1b3ae53ae) stopped all writes to the two FK columns and switched reads to the `with_latest_summary_id()` correlated subquery / `host.latest_summary` (derived from `main_jobhostsummary`), leaving the columns in place as dead weight -> #16530 (migration 0206) added a supporting composite index `main_jobhostsumm_host_id_desc` on `main_jobhostsummary(host_id, id DESC)` so the replacement latest-per-host query is an index-only top-1 scan, signaling AWX's commitment to the new pattern -> #16529 (migration 0210) **dropped** the columns: `RemoveField` for both FKs, `HostSerializer` now exposes them as `SerializerMethodField`s backed by `latest_summary`, the unused `JobHostSummary.latest_for_host`/`latest_job_for_host` classmethods were removed, and the `cleanup_jobs` `UPDATE main_host SET last_job_host_summary_id = NULL` step (which would have crashed on the dropped column) was deleted.
- **PRs**: 3 (#16332, #16530, #16529)
- **Impact on us**: `main_host` is a tracked collector dependency -- any collector still SELECTing `main_host.last_job_id` must derive the latest job from `main_jobhostsummary` (join `host_id`, take latest `id`, read `job_id`) before consuming AWX 2.7/devel schemas. Classic AWX deprecate-then-drop lifecycle: once a denormalized FK is deprecated, expect it to be dropped a release or two later.
- **Resolved in m-u**: fb75800 (#567) rewrote `_main_host_query()` to reach `main_unifiedjob` through a `LEFT JOIN LATERAL (SELECT job_id FROM main_jobhostsummary WHERE host_id = main_host.id ORDER BY id DESC LIMIT 1)`, and refreshed `tools/docker/latest.sql` to the post-0210 schema so the stale join can no longer pass tests. See metrics_collection.md.

### metrics-utility's pl/pgsql helpers: ours to install -> accidentally dumped -> adopted upstream by AWX
- **Files**: database_and_migrations.md, ci_cd.md, architecture.md
- **Evolution**: metrics-utility created `metrics_utility_parse_yaml_field` / `metrics_utility_is_valid_json` at query time via `ensure_functions(db)` (`CREATE OR REPLACE`), which needs write access to the controller database -- so the service (read-only) path had to avoid the collectors that call it, and GitHub CI (no write access) got a hand-maintained `tools/docker/functions.sql` loaded right after `latest.sql` -> e3df6b4 (#565) refreshed `latest.sql` to AWX devel and the diff was *nothing but* these two functions, read at the time as the dump having been taken from a database m-u had already written to -> b336400963 (awx#16458, migration `0211_create_metrics_utility_functions`) shows what really happened: AWX itself now creates both functions and `GRANT EXECUTE ... TO PUBLIC`, so any dump of a migrated AWX contains them, and the dumped bodies are AWX's hardened versions (escaped `field`, `WHEN invalid_text_representation`) rather than our older ones. 1ae5840 (#577) deleted the duplicate `functions.sql` (and made psql import errors visible as non-fatal CI annotations rather than adding `ON_ERROR_STOP`) -> 6fc2c08 (#587) made `ensure_functions()` create-if-missing via `to_regprocedure()`, so AWX's definitions are never overwritten and older Controllers still get the fallback. AWX later renumbered its migration 0211 -> 0212 (awx#16660). awx#16839 (9ebaf14fc1) makes 0212 a no-op on SQL Server, so AWX provides the helpers only on PostgreSQL. -> 4aff004 (m-u #675) falls back to Python-side host-variable extraction when `to_regprocedure` finds no helpers, and 68bed34 (m-u #671) made the CI dump import fatal (`ON_ERROR_STOP=1`), superseding #577's annotate-only approach.
- **PRs**: 7 (m-u #565, awx#16458, m-u #577, m-u #587, awx#16660, m-u #671, m-u #675)
- **Impact on us**: No table, column or index changes -- but the read-only-connection blocker is gone on AWX >= 0212 (`0212_create_metrics_utility_functions`; was 0211 before awx#16660), and `functions.sql` is now dead weight. Resolved: `ensure_functions()` no longer downgrades AWX's escaped/narrow-catch definitions (#587). Since #675 the collectors extract host variables in Python when the helpers are missing, so read-only collection (and SQL Server, where AWX skips them) no longer depends on AWX having installed them.
- **Lesson**: Vendoring a helper upstream eventually adopts is a win only if you then stop installing your own copy. Three copies of the same function (migration, CI fixture, runtime installer) drifting in two directions is the failure mode, and `CREATE OR REPLACE` guarantees the *last* writer wins rather than the newest definition.

### AWX devel migration numbering churn around 0206-0212 (backport-driven renumbers)
- **Repo**: ansible/awx
- **Files**: database_and_migrations.md
- **Evolution**: #16552 skip_tags TextField landed as 0207, #16582 system_auditor fix as 0208 -> d1fdad7 (#16612) re-parented `0206_jobhostsummary_host_id_idx` onto 0203 for a stable-2.6 backport, added the empty `0207_merge_0205_0206`, and pushed skip_tags/auditor to 0208/0209 -> #16529 (`main_host.last_job*` drop) and #16458 (metrics-utility functions) appended as 0210/0211 -> dad4da74b9 (#16660) inserted the data-only `0208_cleanup_orphaned_token_schedules` directly after the merge point and shifted all four to 0209-0212. #16660 first tried the #16612-style pattern (append re-parented 0212 + `0213_merge`) and abandoned it for a linear renumber, so later migrations stay individually backportable.
- **PRs**: 6 (awx#16552, awx#16582, awx#16612, awx#16529, awx#16458, awx#16660)
- **Impact on us**: No DDL from the renumbers themselves, but numbers on devel are not stable until they ship in a release -- the same `main_host` column drop has been "0210" and is now "0211", and the functions migration went 0206 -> 0210 -> 0211 -> 0212. Key any m-u version gate, `latest.sql` provenance note or doc on migration *names* (e.g. `remove_host_last_job_fields`), or on `to_regprocedure`/`information_schema` feature probes, never on numbers.
- **Lesson**: Two backport strategies seen in one month: re-parent + empty merge migration (keeps existing numbers, forks the graph) vs. insert-and-renumber (linear graph, but every unreleased successor changes name). AWX devel is willing to rename unreleased migrations freely.

### Controller collector namespaces: `controller/` + `awx/` -> `controller/` only
- **Files**: architecture.md, metrics_collection.md, testing.md
- **Evolution**: 88f8f70 (#573) ported 15 AWX analytics collectors into a separate `library/collectors/awx/` subpackage alongside `controller/` -> 68876af (#578, ANSTRAT-1587) merged the three overlapping ones into `controller.config` / `controller.main_hostmetric` / `controller.unified_jobs` and moved the other 12 into `controller/` -> e719331 (#592) added `db=None` to `query_info` so every service-facing collector shares one call signature.
- **PRs**: 3 (#573, #578, #592)
- **Lesson**: The merge changed semantics, not just import paths: `main_hostmetric` now includes deleted-in-window hosts (gather version 1.1, Renewal Guidance re-filters), and `awx.unified_jobs_table`'s created-or-finished / no-sync window was dropped in favour of `unified_jobs`' finished-only window.

### SQL Server support (AAP-98734 / AAP-98737): staged rollout, in progress
- **Files**: database_and_migrations.md
- **Evolution**: AWX indexable RBAC text columns became DAB `BoundedTextField` (awx#16785) -> opt-in local SQL Server test tooling (awx#16821) -> portable runtime queries, managers, cleanup and analytics (awx#16824, awx#16825, awx#16826) -> vendor-aware edits to already released migrations so the chain runs on SQL Server (awx#16839), with event partitioning, bigint event IDs, the unique counter index and the metrics-utility helper functions skipped there -> awx#16833 (still open as of 2026-12-14) revises the event-table part with bigint IDs, NOT NULL `job_created` and filtered unique indexes -> 4aff004 (m-u #675, AAP-98737) merged vendor branches in the Controller collectors (T-SQL equivalents, CSV matching COPY output, Python host-variable fallback) plus a live SQL Server 2025 CI job; m-s #569, which consumes it, is still open. awx#16861 (open) replaces COPY for job stdout with a portable query.
- **PRs**: 7 merged (awx#16785, awx#16821, awx#16824, awx#16825, awx#16826, awx#16839, m-u #675), 3 open (awx#16833, awx#16861, m-s #569)
- **Impact on us**: None on PostgreSQL. On SQL Server the m-u collectors now have vendor branches (tech preview, no end-to-end collection run per #675); the metrics-service side still needs m-s #569. SQL Server string equality ignores trailing spaces and case, so ported filters can change meaning (see bugs_and_pitfalls.md).
- **Lesson**: A migration chain that completes on a second database is the start of support, not the end: no-op fallbacks leave a different physical schema that consumers have to handle.
