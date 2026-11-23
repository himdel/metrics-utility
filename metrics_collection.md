# Metrics Collection
### Initial host_metric command used raw SQL, replaced by ORM in second commit
- **Repo**: ansible/metrics-utility
- **Commits**: 8ab89cc, 22b3072
- **What happened**: The first commit had a `host_metric` command using raw SQL queries (`SELECT ... FROM main_hostmetric`) with manual cursor management. The second commit replaced this with Django ORM queries using `HostMetric.objects.filter().values()`. It also added `_get_existing_columns()` to gracefully handle columns that don't exist in older Controller versions (using `FieldDoesNotExist` exception).
- **Insight**: Using the ORM with dynamic column detection made the tool forward/backward compatible across Controller versions with different model schemas.

### host_metric command removed when billing feature was introduced
- **Repo**: ansible/metrics-utility
- **Commits**: 755110d (#5)
- **What happened**: The `host_metric` command (the original and only command) was removed as part of the billing feature PR. The commit message explicitly states "Host summary command is no longer relevant, remove." The billing data collection superseded the simple host metric export.
- **Insight**: The initial host_metric command was a prototype/proof-of-concept; the real product requirement was the billing data collection pipeline.

### Billing data collected via PostgreSQL COPY for performance
- **Repo**: ansible/metrics-utility
- **Commits**: 755110d (#5)
- **What happened**: The billing collector uses `COPY (SELECT ...) TO STDOUT WITH CSV HEADER` via psycopg's cursor to stream CSV data from the database. A custom `CsvFileSplitter` (extending the base class from `insights_analytics_collector`) handles writing to files, with logic to remove the `_split0` suffix when only one file is produced.
- **Insight**: PostgreSQL COPY is significantly faster than row-by-row fetching for bulk data export, which matters for billing data that can span millions of job host summaries.

### Dynamic date intervals support both absolute and relative formats
- **Repo**: ansible/metrics-utility
- **Commits**: 755110d (#5), 6357e51 (#8)
- **What happened**: The `--since` and `--until` arguments support ISO dates (`2023-12-21`), relative days (`2d` = 2 days ago), and relative minutes (`10m` = 10 minutes ago). The `10m` format was added in PR #8 to support the recommended cron pattern `--until=10m` which gives fresh records time to be fully inserted. When `--since` is omitted, the collector uses the last-collected timestamp (with a 4-week horizon cap).
- **Insight**: The `--until=10m` pattern (collect up to 10 minutes ago) accounts for database write latency and prevents collecting partially-inserted records.

### Credential validation moved from collector to individual Package classes
- **Repo**: ansible/metrics-utility
- **Commits**: c29ffd3 (#16), eeb35bd (#14)
- **What happened**: The `_is_shipping_configured()` check in the base `Collector` class originally validated CRC credentials (checking `AUTOMATION_ANALYTICS_URL`, `REDHAT_USERNAME`, `REDHAT_PASSWORD`). This was removed in favor of each `Package` subclass implementing `is_shipping_configured()` with validation specific to its shipping mode (service account vs userpass vs directory). The old centralized check was replaced with a comment: "This check is already done in each Package class".
- **Insight**: Shipping configuration validation belongs in the Package classes (strategy pattern) because each shipping target has completely different credential requirements.

### ansible_host variable replaces host_name for billing accuracy
- **Repo**: ansible/metrics-utility
- **Commits**: c29ffd3 (#16)
- **What happened**: The job_host_summary collector was extended to also collect `ansible_host` and `ansible_connection` from `main_host.variables` (joined via `host_id`). In the dataframe engine, if `ansible_host_variable` is present and non-null for a row, it replaces `host_name` for billing purposes. This is because `host_name` in Controller is the inventory hostname (which may be an alias), while `ansible_host` is the actual target being automated.
- **Insight**: For billing (counting unique managed nodes), `ansible_host` is the correct identifier because multiple inventory entries with different names can point to the same actual host.

### jobevent collector added for content usage analysis
- **Repo**: ansible/metrics-utility
- **Commits**: 9272f1d (#17)
- **What happened**: A new `main_jobevent` collector was added that captures per-task event data (task actions, resolved roles/collections, durations). The collector is gated by `METRICS_UTILITY_OPTIONAL_COLLECTORS` and scopes events to job host summaries within the time window using a CTE. The `event_data` JSONB field is accessed after replacing Unicode escape sequences (`\u` -> `\u`) to prevent PostgreSQL JSON parse errors.
- **Insight**: The jobevent collector uses a CTE joining against `main_jobhostsummary` to scope which events to collect, rather than filtering jobevents directly by timestamp -- this ensures consistency with the billing data boundary.

### indirect_nodes collector added for indirectly managed network devices
- **Repo**: ansible/metrics-utility
- **Commits**: 81e93b5 (#75)
- **What happened**: A new `indirect_nodes` collector was registered with `@register('indirect_nodes', '1.0', ...)` querying `main_indirectmanagednodeaudit`. This table tracks nodes managed indirectly (e.g., network devices managed through a jump host). The collector is gated by `INCLUDE_INDIRECT` which checks `'indirect_nodes' in METRICS_UTILITY_OPTIONAL_COLLECTORS`. The query joins against `main_unifiedjob`, `main_inventory`, `main_organization`, and `main_unifiedjobtemplate` to get the same organizational context as direct nodes. The `optional_collectors()` function was moved from `collectors.py` to `metric_utils.py` to make it importable by both collectors and dataframe engines.
- **Insight**: The `optional_collectors()` function was originally local to `collectors.py`, but the indirect nodes feature needed to check it from the dataframe engine too, forcing it into a shared `metric_utils.py` module -- an example of feature work revealing hidden coupling.

### main_host collector added for inventory scope with limit_slicing
- **Repo**: ansible/metrics-utility
- **Commits**: 7a8bea5 (#78)
- **What happened**: A new `main_host` collector was registered with `@register('main_host', '1.0', ..., fnc_slicing=limit_slicing)` querying the `main_host` table joined with `main_inventory`, `main_organization`, and `main_unifiedjob`. Unlike other collectors that use `daily_slicing` (partitioning by modification timestamp), `main_host` uses a new `limit_slicing` function that always yields today's date as both since and until -- because inventory is a point-in-time snapshot, not an event stream. The collector extracts `host_name`, `host_id`, inventory/org context, `last_automation` date, `ansible_host_variable`, `canonical_facts` (product serial, machine UUID), and `facts` (ansible_connection). It reuses the `yaml_and_json_parsing_functions()` helper (extracted from job_host_summary) for parsing host variables that may be JSON or YAML. Gated by `'main_host' in get_optional_collectors()`.
- **Insight**: Inventory data requires fundamentally different slicing than event data -- you can only capture the current state, not historical states, so `limit_slicing` always stores a fresh snapshot into today's partition regardless of collection frequency.

### Unreachable hosts filtered from managed node count
- **Repo**: ansible/metrics-utility
- **Commits**: db4eeea (#79)
- **What happened**: The `DataframeJobhostSummaryUsage` engine was updated to filter out hosts where all tasks were in `unreachable`/`dark` state. A `sum_reachable_columns` function sums `failures`, `ok`, `skipped`, `ignored`, and `rescued` (excluding `dark`), and rows with `reachable_task_runs == 0` are removed. This only applies to `DIRECT` managed nodes (not indirect).
- **Insight**: Ansible's `dark` counter represents hosts that could not be reached at all -- counting them as managed nodes would inflate billing numbers for hosts that were never actually automated.

### MAX_GATHER_PERIOD_WEEKS constant replaces hardcoded 4-week limits
- **Repo**: ansible/metrics-utility
- **Commits**: 2ac3131 (#168)
- **What happened**: The 4-week maximum gather period was hardcoded as `timedelta(weeks=4)` in three places: `_calculate_collection_interval()` (twice), `Collection.since` property, and `daily_slicing()`. All were replaced with `Collector.MAX_GATHER_PERIOD_WEEKS = 4` class constant. The `since-until` difference check now uses this constant. Progress logging was also added: the collector now logs `Progress info: Now gathering {collection.key}` at `WARNING` level whenever it starts collecting a new collector type, and logs the original and final since-until intervals. The gather command was simplified to just log `Analytics collected` on success instead of listing individual tarball paths.
- **Insight**: Centralizing the 4-week maximum as a class constant enables subclasses or future config to adjust it without hunting through multiple files, and the progress logging helps operators monitor long-running collections.

### main_host collector expanded with additional facts for deduplication
- **Repo**: ansible/metrics-utility
- **Commits**: afc880a (#166)
- **What happened**: The `main_host` collector SQL was expanded to collect significantly more ansible facts: `ansible_host` (from host variables), `host_name`, `ansible_port` (with integer validation), `ansible_virtualization_type`, `ansible_virtualization_role`, `ansible_system_vendor`, `ansible_product_name`, `ansible_architecture`, `ansible_processor`, `ansible_form_factor`, `ansible_bios_vendor`, `ansible_bios_version`, and `ansible_board_serial`. The `compute_serial` function was made safer by using `.get()` instead of direct dict access for `ansible_product_serial` and `ansible_machine_id`, preventing `KeyError` when fact keys are missing. A `host_names_before_dedup` column was added to track original hostnames when dedup is enabled.
- **Insight**: Collecting additional hardware and system facts enables more sophisticated deduplication strategies and provides richer infrastructure visibility in reports -- but the collector SQL must use safe access patterns (`.get()`) since any fact key may be absent on any given host.

### Progress logging now skips disabled collectors instead of logging all
- **Repo**: ansible/metrics-utility
- **Commits**: f15bd74 (#185)
- **What happened**: The base `Collector._gather_csv_collections()` previously logged `Progress info: Now gathering {collection.key}` for every registered collector, even disabled ones. The fix checks whether each collector is enabled (via `get_optional_collectors()` and `METRICS_UTILITY_DISABLE_JOB_HOST_SUMMARY_COLLECTOR`) and logs either "Now gathering" or "Skipping {key} because it is not enabled" accordingly. The destination path is now also logged at debug level in `PackageDirectory` and `PackageS3` after successful shipping.
- **Insight**: Progress logging should distinguish between enabled and disabled collectors -- logging "Now gathering X" for a disabled collector is misleading and makes operators think data collection is happening when it is not.

### `total_workers_vcpu` JSON collector switched from Kubernetes API to Prometheus
- **Repo**: ansible/metrics-utility
- **Commits**: 429816e (#165), 0be6cd0 (#198)
- **What happened**: A `total_workers_vcpu` collector was added as the first JSON-format collector for SaaS vCPU counting. It is gated by `'total_workers_vcpu' in get_optional_collectors()` and uses `limit_slicing`. Originally (#165), when `METRICS_UTILITY_USAGE_BASED_BILLING_ENABLED` was `true`, it used the `kubernetes` Python library to query `CoreV1Api.list_node()` and sum CPU capacity across nodes. In #198, this was replaced with Prometheus PromQL queries: the collector now uses a `PrometheusClient` (authenticated via Kubernetes service account token) to query `max_over_time(sum(machine_cpu_cores)[59m59s:5m])` for the previous hour. The env var was also renamed from `METRICS_UTILITY_USAGE_BASED_BILLING_ENABLED` to `METRICS_UTILITY_USAGE_BASED_METERING_ENABLED`. A new `METRICS_UTILITY_PROMETHEUS_URL` env var was added (defaults to the in-cluster OpenShift monitoring endpoint). The collector also now records a CPU timeline (5-minute intervals) for the previous hour in the output JSON. A `KubernetesClient` class was extracted for service account token retrieval and CA cert path handling.
- **Insight**: Prometheus provides historical vCPU data with time-series granularity (previous hour's max), while the Kubernetes API only provides instantaneous values -- Prometheus is the better data source when you need representative billing data that isn't sensitive to momentary fluctuations. **Supersedes** the Kubernetes API approach from #165.

### Service-oriented collectors filter by job.finished instead of jobhostsummary.modified
- **Repo**: ansible/metrics-utility
- **Commits**: 0c851b4 (#214)
- **What happened**: Four new collectors were added for the metrics service: `unified_jobs` (full job data with EE images, content types, installed collections), `job_host_summary_service` (host summaries filtered by `job.finished`), `main_jobevent_service` (events with full event_data), and `execution_environments` (EE inventory snapshot via `limit_slicing`). Unlike the existing `job_host_summary` collector that filters by `jobhostsummary.modified`, the service variant uses `job.finished` as the time boundary -- this ensures jobs, their host summaries, and their events all share the same time window for consistent aggregation. The `main_jobevent_service` collector uses a two-phase approach: first queries finished job IDs, then builds a literal `(job_id, job_created) IN (VALUES ...)` clause to scope the event query, avoiding an expensive join on the large jobevent table.
- **Insight**: When collectors need to feed into cross-entity aggregations (jobs + summaries + events), filtering all by the same field (`job.finished`) ensures consistency -- using different timestamps per entity type (e.g., `jobhostsummary.modified`) would cause entities from the same job run to appear in different time slices.

### collections.json maps Ansible collection names to source types
- **Repo**: ansible/metrics-utility
- **Commits**: cc0788f (#225)
- **What happened**: A `collections.json` file was added under `metrics_utility/anonymized_rollups/` containing ~3750 Ansible collection names mapped to their source type (`community`, `validated`, or `certified`). The data is aggregated from both Ansible Galaxy (community collections) and Automation Hub (certified and validated collections) using shell scripts in `tools/collections/` that paginate through the respective APIs and merge results. The anonymized rollup code uses this mapping to classify module usage by collection source.
- **Insight**: Collection source classification (community vs certified vs validated) requires a static lookup table built from Galaxy/Hub APIs because the source type is not embedded in the collection namespace -- the same `namespace.name` format is used across all sources.

### `job_id` and `host_id` columns added to `main_jobevent_service` collector
- **Repo**: ansible/metrics-utility
- **Commits**: 2a9cdd7 (#235)
- **What happened**: The `main_jobevent_service` collector previously only exposed `e.job_id AS job_remote_id` and `e.host_id AS host_remote_id` (aliased columns). The raw `e.job_id` and `e.host_id` columns were added alongside the aliased versions. This provides both the raw foreign keys and the aliased versions for different consumers: the rollup code can use the raw IDs for joins while the remote service uses the aliased names.
- **Insight**: When a collector's SQL SELECT aliases columns for one consumer (`job_remote_id` for the metrics service), also expose the raw column if other code paths (like rollups joining against job data) need the original name -- aliasing alone hides the column from consumers expecting the original name.

### Config collector decoupled from AWX Python imports via direct DB queries
- **Repo**: ansible/metrics-utility
- **Commits**: d005629 (#242), 0799a24 (#245)
- **What happened**: The `config` collector previously imported `get_license()` from `awx.conf.license`, `get_awx_version()` from `awx.main.utils`, and read `django.conf.settings` attributes (INSTALL_UUID, SYSTEM_UUID, TOWER_URL_BASE, etc.). All were replaced with `get_config_and_settings_from_db()` which reads the `conf_setting` table in one query, `get_controller_version_from_db()` which tries conf_setting keys (AWX_VERSION, TOWER_VERSION, VERSION) then falls back to `main_instance.version`, and a local `datetime_hook()` function. Similarly, `daily_slicing()` and `_get_last_entries()` replaced their `awx.conf.models.Setting` ORM calls with `get_last_entries_from_db()` raw SQL. Mock DB data was updated to include `conf_setting` rows matching the mock license info.
- **Insight**: Reading Controller settings via direct SQL against `conf_setting` rather than Django ORM/settings removes the runtime dependency on AWX Python packages -- the collectors now only need a database connection and the AWX schema, not the AWX codebase itself.

### `main_host_daily` collector added for time-bounded host collection
- **Repo**: ansible/metrics-utility
- **Commits**: 2afe3c7 (#209)
- **What happened**: The existing `main_host` collector uses `limit_slicing` (always collects ALL enabled hosts as a full snapshot). For deployments with very large host inventories, this produces excessive data when run daily. A new `main_host_daily` collector was added alongside `main_host`, using `daily_slicing` and filtering hosts by `created` OR `modified` within the since/until window. The shared SQL was extracted into a `_main_host_query(where)` function that both collectors call with different WHERE clauses (`main_host` uses `enabled='t'`, `main_host_daily` uses date filters). `DataframeInventoryScope` was updated to request both `main_host` and `main_host_daily` collections, using `main_host_daily` as a fallback when `main_host` is empty. A `date_where(field, since, until)` utility was added to `library/collectors/util.py` for building date range SQL clauses. The recommended pattern is: daily cronjob with `main_host_daily` for incremental changes, weekly cronjob with `main_host` (and `DISABLE_JOB_HOST_SUMMARY_COLLECTOR=true`) for full snapshots.
- **Insight**: When a full-table collector becomes too expensive for daily runs, adding a time-filtered variant alongside the original (rather than replacing it) lets operators choose the tradeoff between completeness and performance via `METRICS_UTILITY_OPTIONAL_COLLECTORS`.

### Collector architecture evolved from individual files to registry-based generic functions
- **Repo**: ansible/metrics-service
- **Commits**: 3a58426 (#79), e137d39 (#92), 1580ff2 (#109)
- **What happened**: The collector system went through three iterations: (1) In #79, individual hourly collector tasks were created (collect_job_host_summary_hourly, collect_host_metrics_hourly, collect_main_host_hourly) plus a unified `collect_single_collector`. (2) In #92, the legacy collector system was removed (full_process, full_process_anonymize, send_to_segment_task, etc.) and tasks were reorganized into `apps/tasks/collectors/` subdirectory. (3) In #109, the individual collector files were replaced by two generic functions: `collect_hourly_metrics` (for time-series data like job_host_summary_service, unified_jobs, credentials_service) and `collect_snapshot_metrics` (for point-in-time data like execution_environments, config). Each uses a registry dict mapping `collector_type` to `(collector_func, rollup_processor_class)` with lazy imports.
- **Insight**: The registry-based approach is the right pattern for a system with many collectors that share identical logic. Adding a new collector means adding one entry to the registry dict and one task config in `task_groups.py`. The lazy import pattern (`def _get_hourly_collectors()`) is essential because importing metrics_utility at module level would break task registration for simple tasks that don't need the library.

### MAP-REDUCE pipeline: hourly collect, daily rollup, anonymize, send
- **Repo**: ansible/metrics-service
- **Commits**: 1580ff2 (#109), 05dc0c9 (#112)
- **What happened**: The metrics pipeline follows a MAP-REDUCE pattern: (1) MAP: Hourly collectors run on cron (XX:00, XX:05, XX:10, XX:15) gathering raw metrics into `HourlyMetricsCollection` records. Daily snapshot collectors run once (1:00, 1:30, 1:35, 1:40 AM). (2) REDUCE: `daily_metrics_rollup` (2:00 AM) reads all hourly collections for the day, processes through rollup classes (`prepare(dataframe)->json`, `merge(json,json)->json`), and creates a `DailyMetricsSummary`. (3) ANONYMIZE: `daily_anonymize_and_prepare` (3:00 AM) extracts rollups from the daily summary, passes them to `anonymize_rollups()`, and creates an `AnonymizedMetricsPayload`. (4) SEND: `send_anonymized_to_segment` (4:00 AM) transmits the payload to Segment.
- **Insight**: The staggered cron schedule (hourly collectors at minutes 00/05/10/15, then daily processing at 1:00-4:00 AM) prevents resource contention. Each stage is independent and idempotent -- if one fails, it can be retried without affecting others. The rollup `merge()` function enables incremental daily aggregation.

### Current collector types and their scheduling
- **Repo**: ansible/metrics-service
- **Commits**: 1580ff2 (#109), 05dc0c9 (#112), a125cb4 (#124)
- **What happened**: The collector registry after #112 contains:
  - **Hourly collectors**: `job_host_summary_service` (XX:00), `unified_jobs` (XX:10), `credentials_service` (XX:15). Note: `job_events`/`main_jobevent_service` is available in registry but not scheduled (too slow).
  - **Daily snapshot collectors**: `execution_environments` (1:00 AM), `config` (1:30 AM), `controller_version_service` (1:35 AM), `table_metadata` (1:40 AM).
  - **Removed**: `main_host` (not in anonymized chain), `main_jobevent` (too slow for production), `host_metrics` (renamed to main_jobevent).
  In #124, the `controller_version_service` and `table_metadata` collectors (partially added in #112) were completed by adding them to the `HourlyMetricsCollection.COLLECTOR_TYPE_CHOICES` model field (with a migration), and adding example entries to the `TASK_METADATA` for `collect_snapshot_metrics`.
- **Insight**: The switch from `job_host_summary` to `job_host_summary_service` variant was for partition pruning optimization in the AWX database. The `_service` variants use table partitioning to query only relevant data, significantly reducing query time for large deployments. Adding new collector types requires changes in multiple places: the registry, the model choices (with migration), the task groups schedule, and the task metadata examples. Missing any one of these (as happened with #112 missing the migration and examples) causes partial functionality.

### Anonymization passes 4 rollup types plus empty events_modules
- **Repo**: ansible/metrics-service
- **Commits**: 1580ff2 (#109), 05dc0c9 (#112)
- **What happened**: The `daily_anonymize_and_prepare` task extracts rollups from `DailyMetricsSummary` and passes them to `anonymize_rollups()` as named parameters: `jobs_rollup` (unified_jobs), `job_host_summary_rollup` (job_host_summary_service), `credentials_rollup` (credentials_service), `table_metadata_rollup` (table_metadata), `controller_version_rollup` (controller_version_service), plus `config_data` and a `salt` for anonymization. An empty dict is passed for `events_modules_rollup` since main_jobevent is disabled.
- **Insight**: The anonymization API (`anonymize_rollups()`) comes from the metrics-utility library. The service is responsible for collecting and rolling up the data; the library handles the anonymization logic. Keeping these responsibilities separate means the service doesn't need to know anonymization details, and the library doesn't need to know about scheduling or storage.

### `table_metadata` and `controller_version_service` collectors added for infrastructure telemetry
- **Repo**: ansible/metrics-utility
- **Commits**: 3d86b71 (#328), c225bdf (#329)
- **What happened**: Two new collectors were added for infrastructure-level telemetry: (1) `table_metadata` queries PostgreSQL system catalogs (`pg_class`, `pg_namespace`, `pg_inherits`, `pg_stat_user_tables`) to collect estimated row counts and byte sizes (total, table, indexes) for `main_jobevent` (partitioned), `main_unifiedjob`, and `main_jobhostsummary`. For the partitioned `main_jobevent`, it sums across all partitions via `pg_inherits`. (2) `controller_version_service` queries `main_instance` for distinct controller versions from enabled instances. Both use `limit_slicing` (point-in-time snapshot). PR #329 fixed the row count estimation: `pg_class.reltuples` (updated by ANALYZE, can be stale or -1 for never-analyzed tables) was replaced with `pg_stat_user_tables.n_live_tup` (updated by the statistics collector, more current). Corresponding rollup classes (`TableMetadataAnonymizedRollup`, `ControllerVersionAnonymizedRollup`) were added that use snapshot-style merging (always replace with new data, no accumulation). The `credentials_service` collector was also updated to filter `credential_type__managed = true` only, avoiding exposure of custom credential type names.
- **Insight**: For table metadata collection, `pg_stat_user_tables.n_live_tup` is more reliable than `pg_class.reltuples` for row count estimation -- `reltuples` can be -1 for never-analyzed tables and is only updated by ANALYZE/VACUUM, while `n_live_tup` is maintained by the statistics collector continuously.

### Anonymized rollups support running without events collectors
- **Repo**: ansible/metrics-utility
- **Commits**: 3d86b71 (#328)
- **What happened**: The anonymized rollup pipeline was updated to handle the case where event collectors (`main_jobevent_service`) are disabled or produce no data. When events data is empty, event-related fields (`module_stats`, `collection_name_stats`, `modules_used_per_playbook_total`, warnings/deprecations counts) are omitted from the final JSON rather than being populated with zeros or empty structures. The `flatten_json_report()` function checks for empty events data and conditionally includes event-derived statistics. A `test_all_no_events.py` test validates the complete rollup pipeline with events disabled.
- **Insight**: Supporting the no-events case is important because events collection is the most expensive collector (querying the potentially huge `main_jobevent` table) and some deployments disable it via `METRICS_UTILITY_OPTIONAL_COLLECTORS` -- the rollup pipeline must produce valid output with the remaining data rather than crashing on missing fields.

### Dashboard jobs collector: structured dict output for metrics-service API
- **Repo**: ansible/metrics-utility
- **Commits**: 5b26fc3 (#341)
- **What happened**: A `dashboard_jobs` collector was added under `library/collectors/dashboard/` that returns `{'count': int, 'results': [AWXJobType]}` -- a paginated-style response designed for direct API consumption. Each job result includes nested `labels` (list of label IDs) and `host_summaries` (list of `{id, host_name, host_id}` dicts) collected via separate sub-queries. The SQL WHERE clause filters by `uj.modified` (not `uj.finished`), excludes `sync` jobs, and includes only `failed`/`successful` status. The collector uses `%s` parameterized placeholders (via a shared `get_where_clause` function) rather than f-string interpolation.
- **Insight**: The dashboard collector uses `modified` as the time boundary (not `finished` like service collectors or `created` like indirect nodes) because dashboard consumers want to see the most recently updated jobs, including jobs whose metadata changed after completion.

### `controller_version_service` restricted to control/hybrid nodes
- **Repo**: ansible/metrics-utility
- **Commits**: b7037cf (#350)
- **What happened**: The `controller_version_service` collector query was updated to add `AND node_type IN ('control', 'hybrid')` to the WHERE clause, filtering out execution-only nodes and hop nodes. Previously it selected all enabled instances with non-empty versions, which could include execution nodes running a different version.
- **Insight**: Controller version should only reflect control plane nodes (control/hybrid) -- execution nodes may run different software versions and don't represent the Controller version for reporting purposes.

### `execution_environment_id` added to `unified_jobs` collector for collection caching
- **Repo**: ansible/metrics-utility
- **Commits**: b7037cf (#350)
- **What happened**: The `unified_jobs` collector gained a new `main_unifiedjob.execution_environment_id` column in its SELECT. This integer ID is used downstream by `JobsAnonymizedRollup._get_collection_cache_key()` as a stable cache key for parsed installed collections data -- all jobs sharing the same execution environment have identical installed collections, so the EE ID avoids redundant JSON parsing. The test data was also updated with actual `execution_environment_image` values.
- **Insight**: Adding a foreign key ID column to a collector can dramatically improve downstream processing performance -- using it as a cache key is both faster (integer comparison vs string hashing) and more reliable (stable ID vs non-deterministic JSON serialization order) than hashing the payload.

### Anonymization pipeline fixups: config handling, Segment metadata, debug tooling
- **Repo**: ansible/metrics-service
- **Commits**: 26614c4 (#113)
- **What happened**: Multiple fixes to the anonymization data flow: (1) `config` data was being mixed into the anonymized payload instead of only staying in the DB -- detached so the config collection ID doesn't get associated with the daily rollup. The `daily_anonymize_and_prepare` function no longer adds `config` to the anonymized data (it was already in the daily summary). (2) `daily_metrics_rollup` now pops `config` from `collections_by_type` before merging, handling it separately. (3) `collect_snapshot_metrics` gained an optional `collection_timestamp` parameter for debugging (overrides the default yesterday-23:00). (4) `send_to_segment` was moved from `utils.py` to `send_anonymized_to_segment.py` and enhanced with `segment_meta` parameter for `timestamp` and `message_id` metadata. (5) The date was dropped from the Segment event name (was `"Controller Metrics Daily Rollup 2026-03-18"`, now just `"Controller Metrics Daily Rollup"`). (6) Debug scripts were added under `tools/tasks/`: `run_anon.sh` runs the full anonymized workflow (24x hourly, snapshot, rollup, anonymize, send), `dump_hourly.py` and `dump_daily_anonymized.py` dump data for inspection.
- **Insight**: The config data leak into payloads was a subtle bug -- config was supposed to be stored in the DB for the daily summary but not transmitted in the anonymized payload. The debug tooling (`run_anon.sh` with dump scripts) is valuable for end-to-end pipeline testing without a real deployment. Removing the date from the event name makes Segment event analysis easier (events group by name, not by date).

### Segment integration: send_to_segment moved and enhanced with metadata
- **Repo**: ansible/metrics-service
- **Commits**: 26614c4 (#113), 4b078d3 (#147)
- **What happened**: The `send_to_segment()` function was moved from `apps/tasks/utils.py` to `apps/tasks/collectors/send_anonymized_to_segment.py` (collocated with its only caller). It gained a `segment_meta` parameter that passes `timestamp` and `message_id` to `StorageSegment.put()`. The message_id uses `str(payload.created)` which is hashed on the Segment side with the chunk index. In #147, `SEGMENT_TEST_MODE` was added to conditionally append `"_Test"` to event names.
- **Insight**: Moving `send_to_segment` out of the general utils into the specific module that uses it follows the principle of colocation. The `segment_meta` with timestamp and message_id enables idempotent delivery and deduplication on the analytics side.

### All collectors unified on `date_where()` for SQL date interpolation
- **Repo**: ansible/metrics-utility
- **Commits**: 04e583a (#353)
- **What happened**: Six collectors manually interpolated since/until timestamps into SQL with f-string patterns like `f"field >= '{since.isoformat()}' AND field < '{until.isoformat()}'"`. All were refactored to use the shared `date_where(field, since, until)` utility from `library/collectors/util.py`. The utility was also enhanced with runtime validation that since/until are timezone-aware datetime instances, catching naive datetimes or wrong types early rather than silently generating incorrect SQL. A `utcdt()` test helper was added to `test/util.py` that parses ISO date/datetime strings as UTC, replacing verbose `datetime(..., tzinfo=timezone.utc)` calls across 8 test files.
- **Insight**: When multiple collectors share the same date-filtering SQL pattern, centralizing it into a validated utility function not only reduces duplication but enables adding type checks (timezone-aware datetimes) that prevent subtle bugs across all callers at once.

### `config_django` collector: Django-based fallback for config collection
- **Repo**: ansible/metrics-utility
- **Commits**: 5829c26 (#354)
- **What happened**: The `config` collector (introduced in #242) reads config data via direct SQL against the `conf_setting` table. However, some config fields (like `AUTHENTICATION_BACKENDS`, `LOG_AGGREGATOR_*` settings) are not stored in `conf_setting` and were previously read from `django.conf.settings` in the pre-#242 code. A new `config_django` collector was added that restores the Django-based approach: it imports `get_license()`, `get_awx_version()`, and reads `django.conf.settings` directly, with all AWX/Django imports deferred to runtime. The CLI's `cli_config` now tries `config_django` first and falls back to the DB-based `config` collector on failure. The `config.py` collector also replaced `django.utils.dateparse.parse_datetime` with `datetime.fromisoformat` to drop its Django dependency.
- **Insight**: When a collector was refactored to remove framework dependencies (#242), some fields that only exist as in-memory settings (not persisted to DB) were silently lost -- adding a framework-based fallback collector with try/except ensures completeness when the framework is available while maintaining standalone capability.

### Collection timestamps pinned at dispatch time for retry correctness
- **Repo**: ansible/metrics-service
- **Commits**: da19df3 (#160)
- **What happened**: Hourly and snapshot collectors computed their target time window from `timezone.now()` at execution time. If a task was retried hours later, it would collect data for the wrong time window. A `_inject_dispatch_timestamps()` helper was added to `cron_scheduler.py` that stamps `hour_timestamp` or `collection_timestamp` into `task_data` when the scheduler creates the execution task. Retries use the same `task_data`, so they always operate on the originally intended window. Additionally, `IntegrityError` from duplicate writes is caught and returns success (the data is already there).
- **Insight**: Time-sensitive collection tasks must freeze their target timestamp at dispatch time, not execution time. The pattern: inject the computed timestamp into `task_data` at creation, and have the collector read from `task_data` first, falling back to computing from `now()` only when no timestamp is present.

### `feature_flags_service` collector reads enabled flags from `dab_feature_flags_aapflag`
- **Repo**: ansible/metrics-utility
- **Commits**: 7db682c (#357)
- **What happened**: A `feature_flags_service` collector was added under `library/collectors/controller/` that queries the `dab_feature_flags_aapflag` table for enabled feature flags (where `condition = 'boolean' AND value = 'True'`). The corresponding `FeatureFlagsAnonymizedRollup` is a snapshot-style rollup that returns the list of flag names -- it always replaces with the latest data during merge (no accumulation). The rollup output is included in the flattened anonymized report as `feature_flags: [list of flag names]`. The Docker Compose init scripts were extended with `dab_feature_flags.sql` to provide test data.
- **Insight**: Snapshot-style collectors (feature flags, controller version, table metadata) use a "replace, don't merge" strategy in their rollup's `merge()` method because they capture point-in-time state -- accumulating historical snapshots would be meaningless.

### `task_executions_service` collector: observability for the collector pipeline itself
- **Repo**: ansible/metrics-utility
- **Commits**: 7db682c (#357)
- **What happened**: A new `library/collectors/service/` package was created with `task_executions_service`, the first collector that queries the metrics-service database (not the Controller DB). It reads from `tasks_taskexecution` to track how well the collector pipeline is running: per-collector-type execution counts, durations, and missing execution detection. The `TaskExecutionsAnonymizedRollup` computes expected vs actual executions per collector type (hourly collectors expect 24/day, snapshot collectors expect 1/day) and reports `executions_missing_total` when runs were skipped. This also restructured the rollup pipeline: `compute_anonymized_rollup_from_raw_data()` and `load_anonymized_rollup_data()` were moved out of `anonymized_rollups.py` into separate test helpers, since they were only used by tests -- the production pipeline uses a different entry point.
- **Insight**: Self-observability collectors that monitor the pipeline itself (expected vs actual executions, durations) provide the recipient of anonymized reports with data quality signals -- if `executions_missing_total > 0`, the corresponding collector data for that period may be incomplete.

### Daily collectors added as third collector type
- **Repo**: ansible/metrics-service
- **Commits**: e8ae871 (#165)
- **What happened**: A new `collect_daily_metrics` function was added for collectors that need explicit `since/until` time boundaries covering the previous full day. The first daily collector is `task_executions_service` (pipeline observability from the metrics-service's own DB, not AWX). A `feature_flags_service` snapshot collector was also added. Both use the existing `generic_collect_metrics` infrastructure.
- **Insight**: The collector taxonomy is now three types: hourly (24x/day, 1-hour windows at XX:00/05/10/15), snapshot (1x/day, no time window at 1:00-1:45 AM), and daily (1x/day, full-day window at 1:50 AM). All three feed into the same daily rollup pipeline. The daily type queries the service's own DB rather than AWX, showing the collector framework's flexibility.

### Advisory locks prevent parallel collector execution
- **Repo**: ansible/metrics-service
- **Commits**: ccf9494 (#167)
- **What happened**: Each collector task now acquires a PostgreSQL advisory lock via `run_with_lock()`. `TASK_LOCKS` maps task functions to lock IDs -- currently, any hourly collector blocks any other hourly collector. If the lock cannot be acquired, the task fails and is automatically retried with a delay (default 600 seconds). Locking is applied in `execute_db_task` for tasks listed in `TASK_LOCKS`, so direct invocations (e.g., `run_task.py`) run without contention.
- **Insight**: Advisory locks are the correct tool for preventing logical conflicts between background tasks that operate on shared data. Database-level locking (rather than application-level flags) is robust against process crashes -- if a worker dies, the lock is automatically released.

### Segment send failures made observable with structured results and health checks
- **Repo**: ansible/metrics-service
- **Commits**: 4e2a18e (#175)
- **What happened**: `send_to_segment` was changed from returning bare strings to returning `create_task_result()` dicts. A new `"unavailable"` status distinguishes missing config from actual errors. `_handle_failed_send` now marks payloads as `"failed"` when `retry_count >= max_retries` instead of infinite retries. The health endpoint checks the most recent `AnonymizedMetricsPayload` and returns unhealthy when it's failed. New `AnonymizedMetricsPayload` status choices: `"unavailable"` added; a unique constraint on active payloads per summary was added.
- **Insight**: Every external integration point needs three things: structured error returns (not bare strings), finite retry with escalation to visible failure, and health check integration. Without these, production failures are invisible.

### Segment send changed from fixed cron to jittered one-time task
- **Repo**: ansible/metrics-service
- **Commits**: 8d4ae7e (#183)
- **What happened**: The `send_to_segment_daily` cron entry (3:30 AM) was removed. Instead, `daily_anonymize_and_prepare` now creates a one-time `send_anonymized_to_segment` Task inside the same atomic transaction as the payload, scheduled at `now + jitter` (0-239 minutes, seeded by installation UUID). The jitter is deterministic: same installation always gets the same offset, but different installations spread across 4 hours.
- **Insight**: Fixed cron schedules cause thundering herd when many installations fire simultaneously. Deterministic jitter (seeded by a stable per-installation UUID) spreads load while keeping the schedule predictable for debugging. Creating the send task inside the anonymization transaction ensures sends are only scheduled when anonymization succeeds.
- **Note**: The seeded jitter was replaced by truly random jitter in f7e2265 (#201); see "Segment send jitter changed from deterministic (service_id-seeded) to truly random" above.

### METRICS_COLLECTION feature flag added for local collection control
- **Repo**: ansible/metrics-service
- **Commits**: 68a2039 (#191)
- See [settings_and_configuration.md](settings_and_configuration.md#metrics_collection-feature-flag-added-for-local-collection-control) for the full entry. Summary: `METRICS_COLLECTION_GROUP` changed from always-enabled to gated by `METRICS_COLLECTION` flag (default true). The system now has three flags: `METRICS_COLLECTION`, `ANONYMIZED_DATA_COLLECTION`, `DASHBOARD_COLLECTION`. See `task_system.md` for the full feature flag evolution arc.

### Segment StorageSegment use_bulk parameter removed -- not supported by target Segment instance
- **Repo**: ansible/metrics-service
- **Commits**: e16a862 (#195)
- **What happened**: The `send_to_segment` function was passing `use_bulk=data_size > 24 * 1024` to `StorageSegment()` to enable bulk mode for large payloads (>24KB). This was removed because the target Segment instance does not support bulk mode. The corresponding test (`test_send_to_segment_bulk_mode`) was also deleted.
- **Insight**: Feature flags and conditional behavior for external service capabilities should be validated against the actual target service early. The bulk mode was added speculatively but never worked in practice.

### Segment send jitter changed from deterministic (service_id-seeded) to truly random
- **Repo**: ansible/metrics-service
- **Commits**: f7e2265 (#201)
- **What happened**: The `daily_anonymize_and_prepare` task previously computed the jitter offset for `send_anonymized_to_segment` scheduling using `random.Random(seed)` where the seed was derived from `service_id()` (installation UUID). This meant the same installation always sent data at the same time each day, which leaked identifiable timing information. Changed to `random.randint(1, 240)` (truly random per invocation, offset shifted to 1-240 to prevent scheduling in the past). A `random_offset()` function was extracted for testability, with a test verifying the offset is independent of the installation UUID. The test now freezes `timezone.now()` to avoid flaky scheduled_time assertions.
- **Insight**: Deterministic jitter (seeded by a stable identifier) is good for spreading server load but bad when the timing itself becomes a fingerprint. If the same customer always sends at the same time, that time becomes an identifier. Truly random jitter per invocation eliminates the timing correlation while still achieving the load-spreading goal.

### Anonymization salt parameter removed -- dead code
- **Repo**: ansible/metrics-service
- **Commits**: 5e6c8f6 (#215)
- **What happened**: The `salt` parameter was removed from `daily_anonymize_and_prepare()`. Previously, the function accepted an optional `salt` kwarg (auto-generated via `generate_salt()` if not provided) and passed it to `anonymize_rollups()`. The salt was also removed from the `TASK_METADATA` examples and the test fixture `mock_anonymize_rollups`. The corresponding `generate_salt()` import remained (used elsewhere for `user_id`). The docstring and module-level comment about "salt-based hashing" were updated. Also, `logger.error(f"...")` was changed to `logger.exception(...)` for better traceback capture.
- **Insight**: The salt was removed from the metrics-utility library's `anonymize_rollups()` API first (PR #399 in metrics-utility), and this service-side change followed to clean up the now-dead parameter. When a library removes a parameter, all callers must be updated simultaneously to avoid runtime errors.

### `unified_jobs_dashboard` collector and batched backfill for dashboard_jobs
- **Repo**: ansible/metrics-utility
- **Commits**: b36d893 (#392)
- **What happened**: A `unified_jobs_dashboard` collector was added that extends `unified_jobs` with dashboard-specific fields: `project_id`, `project_name`, `launched_by_id/username` (from `auth_user` join), `label_ids` (via `STRING_AGG` subquery), and `num_hosts` (via `COUNT` subquery). The `dashboard_jobs` collector gained cursor-based pagination support via optional `after_id` and `batch_size` parameters for incremental backfill. New query helpers (`get_min_max_job_id_query`, `get_jobs_batch_query`, `get_job_labels_for_ids_query`, `get_job_host_summaries_for_ids_query`) enable the batched path. A `_JOBS_BASE_SQL` constant was extracted to share the SELECT/JOIN fragment between `get_jobs_query` and `get_jobs_batch_query`, preventing schema drift between the two paths. Partial batch args (`after_id` without `batch_size` or vice versa) now raise `ValueError` instead of silently falling back to full-window queries.
- **Insight**: When adding a batched/paginated variant of an existing query, extract the shared SQL fragment into a constant (`_JOBS_BASE_SQL`) -- otherwise the two paths drift apart when columns are added, causing the dict-building loop to produce different schemas silently.

### Dashboard collection merged into hourly collectors via post_collect_hook
- **Repo**: ansible/metrics-service
- **Commits**: bd760f5 (#210)
- **What happened**: The standalone 6-hourly `daily_dashboard_collection` task was eliminated. Dashboard data now flows through the existing `collect_hourly_metrics` pipeline: `generic_collect_metrics` gained a `post_collect_hook` parameter (and a `post_collect_hook_factory` field in the collector registry). For the `unified_jobs` collector, when `DASHBOARD_COLLECTION` is enabled, the hook serializes job rows and creates a one-off `sync_dashboard_job_records` task via `update_or_create` (safe on retry/concurrent runs). The `unified_jobs_dashboard` collector (from metrics-utility) replaces `unified_jobs` to include dashboard-specific fields (project, launched_by, labels, num_hosts). Initial backfill uses cursor-paginated batches of `BACKFILL_BATCH_SIZE` (default 5,000), with retry resuming from `MAX(job_id)` of already-synced records. Hook exceptions are swallowed (logged + `TaskExecution(status="failed")`) so dashboard failures cannot abort the anonymization rollup pipeline. Records are chunked at 500 per sync task to bound `task_data` blob size. Cleanup retention defaults to `DASHBOARD_COLLECTION.INITIAL_BACKFILL_DAYS`.
- **Insight**: Routing dashboard sync through the existing hourly collector pipeline (via a hook) eliminates a separate DB connection and cron schedule, keeping total Controller DB calls per hour unchanged at 2. The hook pattern is extensible: any collector can register a `post_collect_hook_factory` in the registry to run additional processing on collected data. The key design decision is that hook failures are swallowed, not propagated -- ensuring the primary rollup pipeline is never disrupted by dashboard-specific issues.

### Dashboard test fix: _collect_jobs mocks updated for batch-pagination refactor
- **Repo**: ansible/metrics-service
- **Commits**: 99d80d2 (#244)
- **What happened**: Four tests were still mocking `_collect_jobs` after `_collect_data` was refactored to use `_get_job_id_range` + `_process_batches` (in #210). Without a mock for `_get_job_id_range`, the comparison `while after_id < max_id` raised `TypeError` on `MagicMock` objects. Fixed by patching `_get_job_id_range` to return `(None, None)` instead.
- **Insight**: When refactoring a function's internals (splitting it into sub-functions), all existing mocks for the original function must be audited -- mocks that targeted the old call chain will produce type errors or incorrect behavior on the new sub-function boundaries.

### StorageSegment `host` parameter for mock/test redirection
- **Repo**: ansible/metrics-utility
- **Commits**: df497c3 (#409)
- **What happened**: `StorageSegment` gained a `host` setting that sets `analytics.host` before sending, allowing redirection to a mock Segment server for integration testing. When `host` is `None` (default), the SDK uses its default endpoint (`https://api.segment.io`). The `put()` method now sets `analytics.host = self.host or None` alongside the existing `analytics.sync_mode = True`.
- **Insight**: Adding a `host` override to the Segment storage class is a minimal, non-invasive change that enables full end-to-end testing of the Segment shipping pipeline without modifying the SDK or using monkey-patching.

### Event collector gains job/row limits and partition-density-based job selection
- **Repo**: ansible/metrics-utility
- **Commits**: 66f0441 (#451)
- **What happened**: The `main_jobevent_service` collector was significantly refactored for performance and safety. Two new limits were added: `job_limit` (default 1,000) caps the number of jobs whose events are collected, and `row_limit` (default 200,000) caps the total event rows returned. A `_select_jobs_by_partition_density()` function was added that groups jobs by their `job_created` hour (matching PostgreSQL partition boundaries) and selects from the densest partitions first -- this ensures the event query scans as few partitions as possible. The existing hour-range-based WHERE clause building was extracted into reusable `_build_job_created_ranges()` and `_build_timestamp_where()` helper functions. A `_normalize_limit()` helper validates limit values (non-integer falls back to default, zero means no limit, negative falls back to default). When the job limit is reached, an info log directs operators to increase `METRICS_SERVICE_JOBEVENT_JOB_LIMIT`. The `_RELEVANT_EVENTS` list was also made explicit as a module constant.
- **Insight**: For large deployments with 100K+ jobs per hour, collecting events for ALL jobs is infeasible -- prioritizing dense partitions (where many jobs share the same `job_created` hour) minimizes partition scans while maximizing the number of represented jobs per partition accessed.

### Anonymization of custom items changed from masking to removal
- **Repo**: ansible/metrics-utility
- **Commits**: 66f0441 (#451)
- **What happened**: The anonymization strategy for custom (non-whitelisted) collections, modules, roles, and installed collections was changed from masking to removal. Previously, `_anonymize_custom_items()` replaced field values with the string `"Custom"` for items whose `collection_source` was `"Custom"`. The replacement functions (`_remove_custom_items`, `_remove_unknown_installed_collections`) now filter out these items entirely from the output lists. This means private module/collection/role names never appear in the outbound payload at all, not even as `"Custom"` placeholders. The `anonymize_data()` function was also simplified: instead of calling three separate `_anonymize_custom_items()` calls with different field lists, it loops over `('module_stats', 'collection_stats', 'role_stats')` and applies `_remove_custom_items` uniformly.
- **Insight**: Removing items with custom/unknown sources entirely (rather than masking with "Custom") is a stronger privacy guarantee -- it eliminates the possibility of inferring information from the count or position of "Custom" entries in the payload.

### Event rollup job-level metrics deduplicated per unique job_id
- **Repo**: ansible/metrics-utility
- **Commits**: 66f0441 (#451)
- **What happened**: The `EventModulesAnonymizedRollup._get_common_aggregation()` was refactored to prevent job-level metric inflation. Previously, job-level counters (jobs_total, jobs_successful_total, jobs_failed_total, duration totals, never-started total) were computed by simple aggregation over the task_summary DataFrame, which meant a job running the same module in N tasks would inflate every job-level counter by N. The fix: `jobs_successful_total` and `jobs_failed_total` now use `nunique()` on deduplicated job_ids filtered by `job_failed`, and duration/timing metrics use a `_unique_job_sum()` helper that sums column values only for the first occurrence of each job_id. The method signature was changed to accept `task_summary` as a parameter to access per-row columns for the closure-based aggregation functions.
- **Insight**: When aggregating job-level metrics from task-level data, simple `.sum()` overcounts if a job appears in multiple tasks -- use `nunique()` for counts and index-based deduplication for sums to get correct per-job values.

### Dashboard jobs collector excludes workflow child jobs alongside sync jobs
- **Repo**: ansible/metrics-utility
- **Commits**: 628461f (#525)
- **What happened**: The `get_where_clause()` function in `library/collectors/dashboard/queries.py` previously excluded only `launch_type = 'sync'` from dashboard job collection. Workflow child jobs (`launch_type = 'workflow'`) were included in the Successful/Failed totals but excluded from the Top 5 Users chart because `launched_by_id` is NULL for non-manual/relaunch jobs. This caused a persistent mismatch between dashboard totals (AAP-74848, AAP-85129). The fix changed `uj.launch_type != %s` to `uj.launch_type NOT IN (%s, %s)` and added `'workflow'` to the params list. Tests were updated to match the new parameterized query shape.
- **Insight**: When a SQL WHERE clause excludes certain record types, all exclusion criteria must be applied consistently -- if a record type has NULL in a field that another query uses for grouping (like `launched_by_id` for Top 5 Users), the totals will diverge. Dashboard collectors should only collect records that ALL dashboard views can fully process. See also the companion fix in [metrics_service.md](metrics_service.md#workflow-child-jobs-excluded-from-hourly-dashboard-sync-hook) (m-s #388) which applied the same exclusion to the independent hourly sync hook data path.

### Hourly dashboard sync hook also excludes workflow child jobs (companion to m-u #525)
- **Repo**: ansible/metrics-service
- **Commits**: f2822d33 (#388)
- **What happened**: The batch collector fix above (m-u #525) excluded `launch_type='workflow'` from the `get_where_clause()` SQL, but the hourly incremental sync hook (`_build_dashboard_sync_hook` in `collect_hourly_metrics.py`) is an independent data path with its own pandas filter. It only excluded `launch_type='sync'`, so workflow child jobs still entered `JobData` through the hourly path, causing the same totals mismatch. The fix changed `raw_data["launch_type"] != "sync"` to `~raw_data["launch_type"].isin(["sync", "workflow"])`.
- **Insight**: When two independent data paths (batch SQL collector and hourly pandas hook) write to the same table, both must apply identical exclusion criteria. Fixing one path without auditing the other creates a window where the unfixed path reintroduces the data it was supposed to exclude.

### host_metric SQL parameterized and keyset pagination fixed with multi-column comparison
- **Repo**: ansible/metrics-utility
- **Commits**: 1b48d16 (#530)
- **What happened**: The `ExtractorControllerDB.host_metric_query()` method had two issues: (1) the `since` timestamp and pagination marker were interpolated into the SQL string via f-strings, flagged as a SQL injection risk (AAP-85766); (2) the keyset pagination used `CONCAT(hostname, '___', COALESCE(host_id, 0)) > '{marker}'` string concatenation, which is fragile and prevents index usage. The fix parameterized all caller-influenced values (since, pagination marker hostname/host_id, and LIMIT) as query parameters via `%s` placeholders. The keyset pagination was rewritten to use proper multi-column comparison: `(hostname > %s OR (hostname = %s AND COALESCE(main_host.id, 0) > %s))`, matching the new `ORDER BY hostname ASC, COALESCE(main_host.id, 0) ASC`. The method signature changed from returning a query string to returning `(query, params)` tuple. The previously commented-out multi-column ORDER BY was activated, and the CONCAT-based ordering was removed.
- **Insight**: Multi-column keyset pagination must use expanded `(a > %s OR (a = %s AND b > %s))` comparison rather than CONCAT-based string comparison -- the concatenation approach produces incorrect ordering when values contain the separator character and prevents the database from using composite indexes. Always return `(query, params)` tuples from query-building functions to enforce parameterized execution.

### host_metric SQL moved into a `main_hostmetric` library collector with generic `sql_keyset()` pagination
- **Repo**: ansible/metrics-utility
- **Commits**: 27b8976 (#536)
- **What happened**: The host_metric query (and its custom pg helper functions) was extracted out of `ExtractorControllerDB` into a proper `main_hostmetric` library collector (`library/collectors/controller/main_hostmetric.py`), keeping the parameterized SQL and multi-column keyset pagination from #530. The `since`/`until` window now uses the shared `date_where()` helper (matching all other collectors); only the keyset marker and LIMIT remain bound `%s` params. Pagination was generalized into a new `sql_keyset(db, build_page, next_marker, page_size)` method on the output adapters: `DataframeOutput` loops keyset pages and concatenates them, while `CollectionOutput` streams the whole result set in one COPY (COPY streams server-side, so it ignores the marker/limit -- accepted only for interface parity). `ExtractorControllerDB` became a thin adapter that calls `main_hostmetric(...).gather()` for the Renewal Guidance report, and a new `main_hostmetric` gather collector (csv, daily_slicing) makes the same source data available to metrics-service. Two follow-up fixes in the same PR: (1) the gather collector was registered and added to `run-ccsp2-gather` but missing from `VALID_COLLECTORS`, so any gather including it failed validation -- it was added, plus a test asserting every registered optional collector is allowlisted; (2) `DataframeOutput.sql_keyset` fetched a trailing empty page whenever the row count was an exact multiple of page_size, and concatenating that all-object empty frame downgraded every column's dtype to object -- empty pages are now skipped before concat. Note `ensure_functions(db)` writes to the DB, so the collector cannot run against the read-only service DB.
- **Insight**: Owning the SQL, pg helper functions, and pagination in one library collector lets both the Renewal Guidance report (DataFrame output) and the metrics-service gather (COPY-to-CSV output) share it via the same `sql_keyset()` interface -- but concatenating a trailing empty pandas frame silently downgrades column dtypes, so empty pages must be skipped, and every registered optional collector must also be in `VALID_COLLECTORS` or gather validation rejects it.

### main_host collectors derive last_automation from main_jobhostsummary after AWX dropped the FK columns
- **Repo**: ansible/metrics-utility
- **Commits**: fb75800 (#567)
- **What happened**: AWX migration 0210 (#16529) dropped `main_host.last_job_id` and `main_host.last_job_host_summary_id`, so the `main_host` / `main_host_daily` collectors' `LEFT JOIN main_unifiedjob ON main_unifiedjob.id = main_host.last_job_id` no longer compiles against AWX 0210+ schemas. `_main_host_query()` now reaches `main_unifiedjob` through the latest job host summary per host: a `LEFT JOIN LATERAL (SELECT job_id FROM main_jobhostsummary WHERE host_id = main_host.id ORDER BY id DESC LIMIT 1) AS latest_job_host_summary ON TRUE`, then `LEFT JOIN main_unifiedjob ON main_unifiedjob.id = latest_job_host_summary.job_id`. The `tools/docker/latest.sql` fixture was refreshed to the post-0210 schema (both columns, their indexes, and the FK constraint removed), so the old query cannot silently survive in tests. `docs/collectors-and-partitions.md` was updated to list `main_jobhostsummary` as a read dependency of both collectors.
- **Insight**: `LEFT JOIN LATERAL ... ORDER BY id DESC LIMIT 1` is the portable "latest row per parent" replacement for a dropped denormalized FK, and it matches the `with_latest_summary_id()` pattern AWX itself moved to (backed by the `main_jobhostsumm_host_id_desc` index from migration 0206) -- refreshing the schema fixture in the same PR is what turns the upstream drop from a production surprise into a test failure.

### `main_hostmetric` now returns deleted hosts too; Renewal Guidance re-filters in pandas
- **Repo**: ansible/metrics-utility
- **Commits**: 68876af (#578)
- **What happened**: When `awx.host_metric_table` was merged into `controller.main_hostmetric`, the collector took over its window semantics: rows match if **either** `last_automation` **or** `last_deleted` falls in `[since, until)` (two `date_where()` clauses OR-ed, collapsed to `true` when both are unbounded), and two columns were added, `main_hostmetric.id` and `used_in_inventories`. The CLI gather registration was bumped `main_hostmetric` `1.0` -> `1.1` for the changed CSV shape. Because Renewal Guidance only wants hosts *automated* since the start date, `DBDataframeHostMetric.build_dataframe()` now normalizes `extra_params['opt_since']` to UTC (localize if naive, convert if aware) and drops rows with `last_automation < since` from each batch before the existing tz-stripping -- skipping batches that end up empty. New `test_db_dataframe_host_metric.py` covers a deleted-only host being filtered out and naive `since` treated as UTC.
- **Insight**: Widening a shared collector's filter to serve a second consumer is safe only if each consumer that relied on the narrower filter re-applies it downstream -- and a gather-collector version bump is the signal to downstream CSV readers that rows and columns changed.

### `controller.unified_jobs` window differs from the removed `awx.unified_jobs_table`
- **Repo**: ansible/metrics-utility
- **Commits**: 68876af (#578)
- **What happened**: `awx.unified_jobs_table` selected jobs *created or finished* in the window and excluded `launch_type = 'sync'`; the consolidated `controller.unified_jobs` it was mapped onto keeps its own `date_where('main_unifiedjob.finished', ...)` filter with no launch-type exclusion. Only formatting changed in `unified_jobs` (uppercase `AS`, one join per line) plus removal of an unused, unaliased duplicate `LEFT JOIN main_unifiedjobtemplate` (the query only reads the `mut` alias). So callers that used `unified_jobs_table` now get finished-only jobs, including project/inventory syncs.
- **Insight**: "Consolidating" two collectors over the same table is also a semantic choice -- when one is folded into the other, note which window and exclusion filters survived, since running-but-unfinished jobs and sync jobs silently enter or leave the data.

### Fifteen analytics-only collectors registered in the service with persist_to_hourly=False
- **Repo**: ansible/metrics-service
- **Commits**: 0deb026 (#430)
- **What happened**: The controller collectors consolidated into metrics-utility's `controller/` package (#578) were wired into metrics-service's scheduling registries as raw, analytics-only entries: hourly `events_table`, `workflow_job_node_table`, `query_info`; daily `main_host_daily`, `main_hostmetric`; snapshot `main_host`, `counts`, `cred_type_counts`, `host_metric_summary_monthly_table`, `instance_info`, `inventory_counts`, `org_counts`, `projects_by_scm_type`, `unified_job_template_table`, `workflow_job_template_node_table`. Each has `rollup_processor: None` and a new `persist_to_hourly: False` config key: `generic_collect_metrics()` persists the raw payload to `AnalyticsPayload` and returns success *without* creating an `HourlyMetricsCollection` row, and on failure it also skips the failed-collection audit row. `daily_metrics_rollup` documents in comments that these types intentionally have no rollup processor. `TASK_METADATA` examples were added for each so they can be scheduled through `POST /api/v1/tasks/schedule_recurring/` with `collect_{hourly,daily,snapshot}_metrics` and `{"collector_type": ...}`, where the scheduler supplies the default window.
- **Insight**: A per-collector `persist_to_hourly` switch lets raw-only collectors reuse the scheduling and DB-connection plumbing of the anonymized pipeline without polluting its rollup table.
- **NOTE**: aee327a (#466) added three more raw-only hourly keys (`unified_jobs_base`, `job_host_summary`, `main_jobevent_legacy`) and enabled indirect nodes for analytics -- see architecture.md "Analytics registry collapses to ENABLED / NOT ENABLED". cf15c4a (#462) makes persistence failures fatal for these `persist_to_hourly=False` collectors.
- **NOTE**: 8664c87 (#539) removed the `daily_metrics_rollup` comment lists. The rollup processor maps are now derived from `rollup_processor` + `persist_to_hourly`, so a raw-only entry is excluded automatically (see "Daily rollup processor maps derived from the collector registries...").

### `dashboard_jobs` gains `organization_name` -- backfill path had drifted from the hourly path
- **Repo**: ansible/metrics-utility
- **Commits**: dc14f7d (#602)
- **What happened**: AAP-94822 ("Initial dashboard backfill omits organization_name on JobData"). metrics-service fills `JobData` from two collectors: the hourly `unified_jobs_dashboard` path (which already did `LEFT JOIN main_organization ... AS organization_name`, inherited from `unified_jobs`) and the initial backfill via `dashboard_jobs` (batched with `after_id`/`batch_size`). `dashboard_jobs` only returned `organization_id`, so every job ingested by the backfill landed with a NULL org name while hourly-synced jobs had one. The fix adds `o.name as organization_name` plus `LEFT JOIN main_organization o on o.id = uj.organization_id` to the shared `_JOBS_BASE_SQL` (so both the full-window and batched queries get it), adds `organization_name: str | None` to `AWXJobType`, and maps it in the result dict. LEFT JOIN keeps jobs with no org (tests cover the `None` case). Counterpart in ansible/metrics-service#470 backfills `organization_name` on already-ingested `JobData` rows -- the collector fix alone only helps future backfills.
- **Insight**: `_JOBS_BASE_SQL` (#392) stopped drift between the two `dashboard_jobs` queries but not between `dashboard_jobs` and `unified_jobs_dashboard`, which feed the same model by different routes -- when two collectors populate one target table, diff their column sets, and pair a collector fix with a data backfill for rows already written.

### Daily anonymized payload carries leaderboard_telemetry (SHOW_LEADERBOARD enablement)
- **Repo**: ansible/metrics-service
- **Commits**: 44335a1 (#471)
- **What happened**: AAP-88680. `daily_anonymize_and_prepare` adds `anonymized_data["leaderboard_telemetry"] = {"enabled", "observed_at"}`: the effective `SHOW_LEADERBOARD` from `get_feature_enabled_from_db("SHOW_LEADERBOARD", default=True, raise_errors=True)` -- the same precedence and default as the leaderboard API, so an absent DB setting means `true` -- plus the time of the read, deliberately distinct from `summary_date`. `get_feature_enabled_from_db()` gained a keyword-only `raise_errors` flag because its normal behaviour on a DB error is to fall back to Dynaconf `FEATURE` or the default, which would report a failed read as "enabled"; with it the telemetry records `enabled: null`. Capture is independent of `SHOW_LEADERBOARD` and `DASHBOARD_COLLECTION`, follows `ANONYMIZED_DATA_COLLECTION`, and the saved observation is reused on Segment delivery retries. It rides in `properties.data.leaderboard_telemetry` of the existing `Controller Metrics Daily Rollup` event. docs/anonymization-and-transmission.md lists what is still open: older deployments omit the object (consumers must not read absence as `false`), there is no stable deployment identity (the sender uses a per-payload Segment user id), and downstream Amplitude/Dataverse mapping is unvalidated.
- **Insight**: Adoption telemetry needs on / off / unknown as distinct values, so a settings reader that falls back to defaults on error needs a raise mode -- otherwise read failures are silently counted as the default.

### `main_host` / `main_host_daily` gain `first_automation` from `main_hostmetric` (v1.1)
- **Repo**: ansible/metrics-utility
- **Commits**: f4d89d5 (#617)
- **What happened**: AAP-96706. `_main_host_query()` (shared by both `main_host` and `main_host_daily`) adds `main_hostmetric.first_automation` via `LEFT JOIN main_hostmetric ON main_hostmetric.hostname = main_host.name`. `main_hostmetric.hostname` is unique and indexed, so the join cannot multiply host rows, and because it is a LEFT JOIN, hosts that have never been automated (no host-metric row) stay in the output with NULL `first_automation`. A test mocks such a host to pin that behavior. The join is by name, not id: host metrics are per hostname across all inventories, so a host name that appears in several inventories reports the same `first_automation` for each row. Both registrations were bumped from `'1.0'` to `'1.1'` in `automation_controller_billing/collectors.py` because the CSV gained a column, and the `input_main_host.csv` fixture was regenerated.
- **Insight**: `main_hostmetric` is keyed by hostname, so joining it from per-inventory `main_host` gives a global "first seen" value rather than a per-host-row one. Bump the collector version whenever the output columns change, so consumers can tell the two shapes apart.
- **Downstream**: metrics-service 764a9e1 (#497) added `first_automation` (`datetime`) to its hand-written `MainHostPayload` analytics schema, which `main_host` and `main_host_daily` share, so the two repos now agree. metrics-service still locks metrics-utility 0.8.20260927, which predates this change (api_design.md).

### Daily anonymized payload carries api_usage_telemetry: per-endpoint, per-status-class request counters for the analytics API
- **Repo**: ansible/metrics-service
- **Commits**: 9f6133d (#490)
- **What happened**: ANSTRAT-1587. A new `APIUsageMiddleware` (`apps/analytics/middleware.py`) counts finished requests into a new `APIUsageCounter` table (migration `analytics/0003_apiusagecounter`): one row per `(usage_date, endpoint_name, status_class)` under a unique constraint, incremented with `get_or_create` followed by `filter(pk=..).update(request_count=F(..) + 1)` so concurrent requests don't lose counts. Only the endpoint name (the resolved view name, e.g. `analytics:v1:rows`) and `status_code // 100` are stored, never paths, query parameters or users. The PR first counted all API routes, then was scoped back to view names starting with `analytics:` (`_TRACKED_API_VIEW_NAME_PREFIXES`, the one place to widen it later); `api/v1/metrics` (Prometheus scrapes) and `api/v1/docs` are always excluded. When `request.resolver_match` is missing (a middleware answered before URL resolution), the path is resolved by hand after removing `URL_PREFIX`, or the `/<service-name>` prefix derived from `ROOT_URLCONF`. Recording is wrapped in `try/except` + `logger.exception`, so telemetry can never change a response. `daily_anonymize_and_prepare` adds `anonymized_data["api_usage_telemetry"] = APIUsageCounter.daily_summary(summary_date)`, giving `{available, total_requests, by_endpoint: {name: {"1xx".."5xx"}}}` with every status class zero-filled. On a DB error it sends `{available: false, total_requests: 0, by_endpoint: {}}`, so a failed read is not reported as zero usage. The data rides in `properties.data` of the existing `Controller Metrics Daily Rollup` Segment event, next to `leaderboard_telemetry`. `cleanup_metrics_data` now also deletes counters whose `usage_date` is older than the analytics retention (Controller `cleanup_jobs` schedule, 90-day fallback, manual `analytics_retention_days` override). The cutoff is exclusive, so yesterday's counters are always still there for the daily rollup. The repeated count/delete code was pulled into `_delete_old_rows(queryset, dry_run, label=None)`, which keeps the per-model deleted count (excluding cascades) for daily summaries. Two settings details: `MIDDLEWARE` moved from the string form `"@merge_unique whitenoise..."` to the list form `["dynaconf_merge_unique", "whitenoise...", "apps.analytics.middleware.APIUsageMiddleware"]`, because the string marker takes a single item. And the dev-only `_DevCorsMiddleware` returns its own `HttpResponse` for preflights without calling later middleware, so it calls `record_api_usage()` itself, or dev preflights would go uncounted.
- **Insight**: Usage telemetry can be kept privacy-safe by counting stable view names and status classes rather than requests. Middleware sitting behind short-circuiting middleware (CORS preflight, auth) never sees those requests, so those short-circuits have to record the request themselves or the resolver fallback has to cover them.

### Events collector re-enabled with row and job limits
- **Repo**: ansible/metrics-service
- **Commits**: 8daf1af (#295), 7b16727 (#300)
- **What happened**: The `main_jobevent_service` hourly collector was previously disabled by default (`enabled: False` in task_groups) due to performance concerns. PR #295 re-enabled it (`enabled: True`), un-commented `EventModulesAnonymizedRollup` from the daily rollup processor, and added a `JOBEVENT_ROW_LIMIT` setting (initially 1M rows, configurable via `METRICS_SERVICE_JOBEVENT_ROW_LIMIT`). PR #300 then reduced the default row limit to 200,000 and added a `JOBEVENT_JOB_LIMIT` of 1,000 (max finished jobs processed per hourly window, keeping the SQL `IN` clause manageable). Both limits are injected into `collector_kwargs` only for the `main_jobevent_service` collector type. At ~700-900 bytes/row, 200K rows is ~140-180 MB in memory.
- **Insight**: When re-enabling a previously disabled collector, add configurable resource limits rather than running unbounded. Two dimensions of limiting (rows and jobs) provide independent controls: row limit caps memory usage, job limit caps SQL query complexity. The limits are type-checked at the collector call site (`if collector_type == "main_jobevent_service"`) rather than passed generically, keeping the interface clean for collectors that don't need them.

### Indirect managed nodes collector and anonymization integration
- **Repo**: ansible/metrics-service
- **Commits**: 64e50c6 (#274), 8d85e6f (#296), 69abb56 (#301), f73fd16 (#315), 7db1875 (#331), 0946897 (#332)
- **What happened**: Six PRs built out the indirect managed nodes collection pipeline. (1) #274 added the `indirect_managed_nodes` hourly collector entry (using `main_indirectmanagednodeaudit` from metrics-utility and `IndirectManagedNodesAnonymizedRollup`), scheduled at XX:25. (2) #296 integrated indirect node data into the daily anonymization pipeline. (3) #301 extracted the indirect node collector into its own `INDIRECT_NODE_COLLECTION_GROUP` task group with a separate `INDIRECT_NODE_COLLECTION` feature flag (default: False, customer opt-in -- later flipped to `True` by default at the AAP 2.7 GA in 53b0835 #413, see settings_and_configuration.md). (4) #315 fixed a critical bug: the task was configured with `"function": "collect_indirect_nodes"` which was never registered in `TASK_FUNCTIONS` -- changed to use `collect_hourly_metrics` with `collector_type` arg. (5) #331 moved the collector from hourly to snapshot pipeline (`collect_snapshot_metrics`) since the underlying table scan has no date filter, making hourly scheduling wasteful. (6) #332 moved the collector from snapshot to daily pipeline (`collect_daily_metrics`) with per-collector database routing (`"database": "awx"`) after the metrics-utility side was converted to `daily_slicing` filtered by `job.finished`. The rollup processor was moved from `hourly_rollup_processors` to `daily_rollup_processors` in the daily metrics rollup. Task schedule changed to `"55 1 * * *"` (daily at 1:55 AM).
- **Insight**: The six-PR arc shows the full lifecycle: hourly -> feature-gated group -> fix silent registration bug -> snapshot -> daily with DB routing. The daily pipeline's `_get_daily_collectors()` registry now supports per-collector `"database"` keys, defaulting to `"awx"`, which allows daily collectors to query different databases (metrics-service DB for `task_executions_service`, AWX DB for `indirect_managed_nodes`).

### Dashboard collection telemetry: self-observability for the collection pipeline
- **Repo**: ansible/metrics-service
- **Commits**: 5e0bd10 (#269)
- **What happened**: A new `DashboardTelemetry` model was added to store per-run performance telemetry for dashboard collection tasks: `task_name`, `collection_run_date`, `success`, `collection_duration_ms`, `rows_collected`, `sync_duration_ms`, `rows_synced`. Collection tasks (`sync_dashboard_job_records`, `sync_dashboard_host_summaries`, `collect_dashboard_reports_data`, `collect_dashboard_reports_initial_data`) now record telemetry via `DashboardTelemetry.record()` at the end of each run. A new REST endpoint `GET /api/v1/dashboard_reports/collection_telemetry/` (admin-only) returns the last 30 days of telemetry. Telemetry data is also forwarded to the anonymized Segment payload via `dashboard_collection_telemetry` in the daily rollup.
- **Insight**: Pipeline self-observability (recording how long collection/sync takes, how many rows were processed, whether it succeeded) is essential for diagnosing performance regressions and capacity planning. By storing telemetry in its own model rather than embedding it in task execution logs, it can be queried independently and exposed via API for monitoring dashboards.

### Incremental JobHostSummary sync via post_collect_hook
- **Repo**: ansible/metrics-service
- **Commits**: af738df (#285)
- **What happened**: The hourly dashboard sync (PR #210) preserved existing `JobHostSummary` records but never wrote new ones for jobs arriving after the initial backfill. The `total_number_of_unique_hosts` metric queries `JobHostSummary` directly with cross-job deduplication and cannot be computed from the per-job `num_hosts` count alone, causing it to be silently undercounted. The fix reuses the raw DataFrame from the existing `job_host_summary_service` hourly collector by adding a `post_collect_hook_factory` to its registry entry (mirroring the pattern used for `unified_jobs` in PR #210). The hook groups host summary rows by `job_remote_id`, coerces numpy types to native Python, chunks at 2000 records per task (keeping all records for a single job together), and schedules `sync_dashboard_host_summaries` Tasks. The task remaps `host_remote_id` -> `host_id`, looks up `JobData` by `job_id` (skipping non-terminal jobs), and calls `_sync_host_summaries` per job. Key review-driven improvements: batch DB queries instead of N+1 per-job lookups, stale chunk cleanup after update_or_create loop, record-count chunking instead of job-count chunking, and returning "error" status on partial failure to trigger retry.
- **Insight**: The `post_collect_hook_factory` pattern enables zero-additional-cost data reuse: the dashboard sync piggybacks on the existing hourly collector's raw DataFrame without issuing additional Controller DB queries. Record-count chunking (not job-count) ensures task payloads are bounded in size while keeping all records for a single job together (required by the stale-deletion logic in `_sync_host_summaries`).

### install_type added to anonymized Segment payload
- **Repo**: ansible/metrics-service
- **Commits**: 046e55e (#352)
- **What happened**: An `INSTALL_TYPE` Dynaconf setting was added to `apps/settings/defaults.py` (default: `"containerized"`, overridable via `METRICS_SERVICE_INSTALL_TYPE` env var). The value is included in the `summary_metadata` block of each daily anonymized Segment payload. The automation-metrics-operator injects `METRICS_SERVICE_INSTALL_TYPE=operator` via its env ConfigMap, so operator-managed deployments are distinguishable from containerized installer deployments in analytics.
- **Insight**: Using a Dynaconf setting with a sensible default (containerized) means only one deployment path (operator) needs extra configuration. This "default to the simpler path, override in the more managed path" pattern reduces configuration burden.

### Organization-level `*_org` collectors added alongside the global ones
- **Repo**: ansible/metrics-utility
- **Commits**: aaa3de1 (#603)
- **What happened**: AAP-95739. Five new library collectors in `library/collectors/controller/` group usage by organization without touching their global namesakes: `unified_jobs_org` (windowed on `finished`; job count, failure count, total and average `elapsed` per org/job type/status), `credentials_service_org` (windowed; managed credential types used, attributed to the *job's* org), `projects_by_scm_type_org` (snapshot; org from the project's unified-job-template parent, empty SCM type normalized to `manual`), `cred_type_counts_org` (snapshot; attributed to the credential-*owning* org) and `inventory_counts_org` (snapshot; normal/smart inventories with host and source counts pre-aggregated per inventory to avoid join fan-out). All LEFT JOIN `main_organization` and keep NULL-org rows as their own unassigned group rather than defaulting them. The new `docs/org-aware-collectors.md` lists which existing payloads already carry org identity (`organization_id` vs `organization_remote_id`, `org_counts` keyed by a stringified id), which could only be org-filtered through a join and why that is unsafe (capped `main_jobevent_service`, workflow node tables, `inventory_counts` keyed by inventory), and which must stay global. It also warns that org IDs are local integers, unique only within a `cluster_id`. metrics-service registers the five (its #504) for on-demand collection only: no cron tasks, no anonymized rollups.
- **Insight**: Adding org-grouped sibling collectors keeps existing payload contracts stable and avoids unreliable cross-payload joins. Ownership attribution (`cred_type_counts_org`) and usage attribution (`credentials_service_org`) answer different questions and must not be conflated.
- **Extended**: metrics-service 3118b40 (#504) registers the five as `controller.*_org` analytics entries (`unified_jobs_org` and `credentials_service_org` hourly, the other three snapshot) with typed payload schemas whose column names match the utility SQL. In `_get_hourly_collectors()`/`_get_snapshot_collectors()` they have `rollup_processor: None, persist_to_hourly: False` and no cron task, and `uv.lock` is bumped to metrics-utility 0.8.20261029. Service-side docs: `docs/analytics.md`, `docs/collectors.md`. aac1813 (#506) first relaxed the service's registry drift test so that this utility PR could merge before the service one (testing.md).

### Segment events carry a `properties.version` schema version, default `v1`
- **Repo**: ansible/metrics-utility
- **Commits**: 068906e (#580)
- **What happened**: AAP-98018. `StorageSegment._build_properties()` now adds `version` next to `artifact_name`, `data`, `upload_timestamp` and `chunk_info` in every event's `properties`. The value comes from `segment_meta.get('version') or 'v1'`, so callers can override it for future schema revisions, and it stays out of the Segment envelope/transport fields (it is only a property). Tests cover the default and an explicit version. The companion metrics-service change passes `version: "v1"` explicitly for Controller metrics events.
- **Insight**: Tag analytics payloads with a schema version before the first incompatible change, not after, so downstream consumers can branch on it. Default it in the library so older callers still produce a valid tagged event.

### `unified_jobs_dashboard` gains optional `after_id` / `batch_size` cursor pagination
- **Repo**: ansible/metrics-utility
- **Commits**: 8244e44 (#640)
- **What happened**: AAP-102065, prerequisite for AAP-101700 on the metrics-service side. The hourly sync already reads `unified_jobs_dashboard`, but the initial backfill reads `dashboard_jobs`, which returns only regular `Job` rows (no project syncs, no workflow jobs). To make both paths store the same job definition, the backfill and the update task will switch to `unified_jobs_dashboard`, and since they cover the whole retention window they need batched reads. The collector now takes `after_id` (appends `AND main_unifiedjob.id > <n>` to the `finished`-window `WHERE`) and `batch_size` (appends `LIMIT <n>` after the existing `ORDER BY main_unifiedjob.id ASC`). Defaults are unchanged. Both values are f-string interpolated into the SQL, so they are validated first: `after_id` goes through `operator.index()` (accepts numpy integers taken from a previous page's DataFrame, rejects bools, floats and strings such as `'1; DROP TABLE x'`), and `batch_size` must be a positive non-bool `int`. Unlike `dashboard_jobs` (#392), the two parameters are independent: `after_id` without `batch_size` or `batch_size` without `after_id` is accepted, not a `ValueError`.
- **Insight**: Routing the backfill through the same collector as the hourly sync removes the class of drift described in "Dashboard collection merged into hourly collectors via post_collect_hook" (#602) at the source instead of patching column sets pairwise. Any value interpolated into collector SQL needs type validation, since these queries go through `COPY` rather than parameter binding.

### Daily rollup processor maps derived from the collector registries instead of hand-kept lists
- **Repo**: ansible/metrics-service
- **Commits**: 8664c87 (#539)
- **What happened**: `_merge_hourly_rollups()` had hard-coded processor maps (four hourly and six daily `*AnonymizedRollup` instances) plus comment "negative lists" of raw collectors that intentionally had none, kept by hand in sync with the hourly/snapshot/daily registries. #503 had already had to fix one of those comments. A new `_build_rollup_processors(*registries)` builds the maps from `_get_hourly_collectors()` and from `_get_snapshot_collectors()` + `_get_daily_collectors()`. It includes an entry when it has a `rollup_processor` and `persist_to_hourly` is true or omitted. The matrix: processor + persisted -> local rollup merged daily (`unified_jobs`). No processor + persisted -> raw local data, not merged (only `config`, still handled separately). Processor + not persisted -> bypassed (no current example). Neither -> analytics-only (`events_table`, `main_host`). The tests now get their expectations from the same registries. The raw-collector regression test computes its set instead of listing 15 names. New invariant tests pin the exact hourly and daily processor sets, check that every collector with a processor persists, and check that `config` is the only persisted collector without one. Behaviour is unchanged.
- **Insight**: When a consumer needs "which collectors get X", derive it from the registry fields that already describe X, and pin the result with invariant tests. Hand-kept positive and negative lists let a newly registered collector drift silently.

## Superseded / Semi-Obsolete

### Individual collector files (collect_job_host_summary_hourly.py, etc.)
- **Repo**: ansible/metrics-service
- Replaced in 1580ff2 (#109) by `collect_hourly_metrics` and `collect_snapshot_metrics` with registry-based design. No more individual files per collector type.

### main_host collector (metrics-service)
- **Repo**: ansible/metrics-service
- Removed in 1580ff2 (#109). Not part of the anonymized data chain.

### Inline collection in daily_metrics_rollup (_collect_main_host_data, _collect_config_data, etc.)
- **Repo**: ansible/metrics-service
- Removed in 1580ff2 (#109). All collection now happens via scheduled collector tasks; the rollup only merges pre-collected data.

### _merge_rollup_json and _aggregate_collector_rollups as separate functions
- **Repo**: ansible/metrics-service
- Consolidated into a single `_merge_collects` function in 35c3db5 (#138). The key change was adding the missing `rollup_processor.base()` call after merging.

### Config data included in anonymized payload
- **Repo**: ansible/metrics-service
- The config snapshot was incorrectly mixed into the anonymized data in daily_anonymize_and_prepare. Fixed in 26614c4 (#113) by removing the `anonymized_data["config"] = metrics.get("config", {})` line. Config data stays in the DB (DailyMetricsSummary) but is not transmitted.

### Date included in Segment event name
- **Repo**: ansible/metrics-service
- The event name was `f"Controller Metrics Daily Rollup {todays_date}"` (including the date). Changed to just `"Controller Metrics Daily Rollup"` in 26614c4 (#113).

### Deterministic jitter for send_to_segment (seeded by service_id)
- **Repo**: ansible/metrics-service
- The deterministic jitter from 8d4ae7e (#183) was replaced in f7e2265 (#201) with truly random jitter. The original approach used `random.Random(seed)` where seed came from the installation UUID, meaning the same installation always sent at the same time -- leaking identifiable timing information.

### Salt parameter in anonymize_rollups() / daily_anonymize_and_prepare()
- **Repo**: ansible/metrics-service
- The `salt` parameter was removed in 5e6c8f6 (#215), following the library-side removal in metrics-utility PR #399. The salt was no longer used by the anonymization logic.

### send_to_segment function in apps/tasks/utils.py
- **Repo**: ansible/metrics-service
- Moved to `apps/tasks/collectors/send_anonymized_to_segment.py` in 26614c4 (#113) and enhanced with `segment_meta` parameter for timestamp and message_id.

### Job event collectors emit per-event `collection_name` / `collection_version`, parsed in SQL to match the Python FQCN regex
- **Repo**: ansible/metrics-utility
- **Commits**: 202a4c8 (#606)
- **What happened**: AAP-96707. Both job event collectors (`events_table` and `main_jobevent_service` in `library/collectors/controller/`) gained two columns. `collection_name` is derived in a `CROSS JOIN LATERAL (SELECT CASE ...) AS collection_fields` subquery: if `resolved_action` matches `^(\w+)\.(\w+)\.(\w+)(?:\.\w+)*$` (the same linear pattern as `DataframeContentUsage.collection_regexp()`, with a SQL comment saying to keep them aligned), it is `split_part(.., 1) || '.' || split_part(.., 2)`, otherwise NULL. `collection_version` is looked up in the owning job's `main_unifiedjob.installed_collections` JSONB, guarded by `?` key-existence checks on the collection and on `'version'`, so a missing collection or a versionless entry gives NULL instead of an error. `events_table` previously used an implicit comma join with `jsonb_to_record`; it now has an explicit `LEFT JOIN main_unifiedjob uj` and `CROSS JOIN LATERAL`. `main_jobevent_service` already joined `uj`, but the join was moved above the lateral subqueries. Only `resolved_action` is parsed, not `task_action`, so an event with no `resolved_action` gets NULLs even when `task_action` is an FQCN. Unit tests assert the SQL embeds `collection_regexp()` verbatim, and a parametrized test pins the canonical Python parser's behaviour on edge cases (one/two-part names, empty segments, hyphens, spaces), so the two implementations can't drift without a test failing.
- **Insight**: When a value is parsed both in collector SQL and in Python post-processing, build the SQL from the same regex and assert that string in tests. Otherwise the two parsers drift, which is the duplicated-copy bug #556 already hit with this regex.
- **Reverted** in da9180f (#611), nine days after it merged (2026-10-12 -> 10-21), with no reason given in the PR ("Reverts #606"). `events_table` went back to the implicit comma join with `jsonb_to_record` and no `main_unifiedjob` join. `main_jobevent_service` kept its `uj` join (it needs `job_started` etc.) but lost the lateral `collection_fields` subquery. Neither collector emits `collection_name`/`collection_version` any more; collection names are only derived in Python post-processing (`DataframeContentUsage.collection_regexp()`), and versions are not collected per event.
- **Downstream**: metrics-service #455 had declared both fields in its `events_table` / `main_jobevent_service` analytics payload schemas; 764a9e1 (#497) removed them after the revert, and a registry test now asserts they are absent. The nested `deprecation.collection_name` is a different field and stays.
