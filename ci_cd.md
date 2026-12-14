# CI/CD
### PR checks workflow validates uv.lock is up-to-date
- **Repo**: ansible/metrics-utility
- **Commits**: 3cfd69d (#46)
- **What happened**: A `pr-checks.yml` workflow was added that runs `uv sync` then `git diff --exit-code uv.lock` to fail the PR if `uv.lock` is out of date with `pyproject.toml`. This catches cases where a developer adds a dependency but forgets to commit the updated lock file.
- **Insight**: Lock file drift checks in CI prevent "works on my machine" dependency issues when `pyproject.toml` changes are not reflected in the committed lock file.

### CI migrated from super-linter to uv+ruff, jscpd removed in favor of SonarCloud
- **Repo**: ansible/metrics-utility
- **Commits**: 243428e (#49), 599fb17 (#59)
- **What happened**: The super-linter (v4) based CI and the `.jscpd.json` copy-paste detection config were removed. The static analysis workflow was replaced with `astral-sh/setup-uv` + `uvx ruff check --output-format=github .`, which provides inline GitHub annotations. SonarCloud was added as a separate workflow for code quality and duplication analysis (`sonar-project.properties` configured with `sonar.cpd.exclusions=**/migrations/*.py`). The Python version was also set to use `python-version-file: "pyproject.toml"` instead of hardcoding.
- **Insight**: Replacing super-linter with ruff eliminated the overhead of many disabled validators and gave faster, more focused Python linting; SonarCloud replaced jscpd for copy-paste detection with richer analysis.

### Ruff configured with project-specific settings
- **Repo**: ansible/metrics-utility
- **Commits**: 0400c94 (#53)
- **What happened**: Ruff configuration in `pyproject.toml` was expanded beyond just `line-length = 150` to include: `indent-width = 4`, `quote-style = "single"`, `indent-style = "space"`, isort with `lines-between-types = 1` and `order-by-type = true`, and lint rules `E` (PEP 8 errors) and `W` (PEP 8 warnings). The `--fix` flag was also run, converting `.format()` calls to f-strings, removing empty parentheses on class definitions (`class Foo():` to `class Foo:`), and replacing `datetime.timezone.utc` with `datetime.UTC`.
- **Insight**: Adding ruff's auto-fix rules (`E`, `W`) and running `--fix` modernized the codebase in a single pass (f-strings, class syntax, UTC constant) while establishing consistent formatting conventions.

### Pytest CI workflow with native PostgreSQL and MinIO services
- **Repo**: ansible/metrics-utility
- **Commits**: e37e7c2 (#72), edfe31c (#74)
- **What happened**: A `pytest.yml` GitHub Actions workflow was added that provisions PostgreSQL and MinIO (S3-compatible) directly on the runner using native packages (not Docker services). PostgreSQL is initialized with the AWX schema dump from `tools/docker/latest.sql`. MinIO is installed via binary download, started as a background process, then configured with `mc` CLI to create buckets and users with static access keys. The workflow uses `timeout-minutes: 1` on wait steps to prevent hanging if services fail. PR #72 set up the infrastructure but left pytest commented out (`env # pytest`); PR #74 enabled it (`uv run pytest -s -v`). SonarCloud was also switched from `pull_request` to `pull_request_target` trigger to access repository secrets.
- **Insight**: Using native services (apt install postgres, download minio binary) instead of Docker service containers in GitHub Actions is simpler and faster for test infrastructure -- no DIND complications, and services share the runner's network directly.

### SonarCloud coverage reporting added with pytest-cov
- **Repo**: ansible/metrics-utility
- **Commits**: 511c1ac (#89), e5d8a7d (#93)
- **What happened**: Code coverage reporting was added to the CI pipeline. The pytest step was updated to use `--cov=. --cov-report=xml` to generate a `coverage.xml` file. A `SonarSource/sonarqube-scan-action@v4` step was added after pytest to upload coverage to SonarCloud. The `.sonarcloud.properties` file was renamed to `sonar-project.properties` (SonarCloud's default file name) and updated: `sonar.sources` was narrowed from `.` to `metrics_utility`, coverage exclusions were added for test files and `debug_utils.py`, and code duplication thresholds were raised (`minimumTokens=150`, `minimumLines=300`) to reduce noise. The workflow trigger had to be changed to `pull_request_target` so the SonarCloud token secret would be accessible. `pytest-cov>=6.0.0` was added as a dev dependency.
- **Insight**: SonarCloud requires `pull_request_target` (not `pull_request`) to access repository secrets for token authentication, but this introduces the checkout-ref pitfall fixed in #106.

### pull_request_target requires explicit PR head checkout
- **Repo**: ansible/metrics-utility
- **Commits**: aefaebb (#106)
- **What happened**: After switching the pytest workflow to `pull_request_target` trigger for SonarCloud access (#89/#93), tests were silently running against the base branch code instead of the PR's changes. The fix added `ref: ${{ github.event.pull_request.head.ref }}` and `repository: ${{ github.event.pull_request.head.repo.full_name }}` to the `actions/checkout@v4` step.
- **Insight**: `pull_request_target` is a common gotcha -- it runs in the context of the base branch for security, so the checkout step must explicitly specify the PR head ref to actually test the PR's code.

### SonarCloud on push (devel branch) requires different args than on PR
- **Repo**: ansible/metrics-utility
- **Commits**: 4cedc6c (#108), 412517a (#109)
- **What happened**: Running pytest on `push` to `devel` was added to collect baseline coverage for SonarCloud. However, SonarCloud's scan action requires different `-D` arguments for push vs PR: PRs need `-Dsonar.pullrequest.key`, `-Dsonar.pullrequest.branch`, `-Dsonar.pullrequest.base`, and `-Dsonar.pullrequest.provider`, while push scans must omit all of these. The solution uses two separate SonarCloud scan steps with `if: ${{ github.base_ref }}` (PR) and `if: ${{ ! github.base_ref }}` (push) conditions. The checkout step also needed conditional logic: on push, check out `github.ref` directly; on PR, check out the PR head ref. The pytest env vars (S3 credentials, DB host) were also moved from the SonarCloud step to the pytest step where they actually belong.
- **Insight**: SonarCloud treats push-to-default-branch as "new code" analysis and PR as "PR decoration" analysis -- they require different scan parameters, so a single workflow supporting both triggers needs two conditional scan steps.

### CI lint check enforces single logger module
- **Repo**: ansible/metrics-utility
- **Commits**: 35194fb (#173)
- **What happened**: A new `pr-checks.yml` step named "One logger to rule them all" was added that greps for `logging.getLogger` calls anywhere in `metrics_utility/` except `logger.py`. If found, the build fails with a message directing developers to use `from metrics_utility.logger import logger` instead. This enforces the unified logger pattern introduced alongside the `metrics_utility/logger.py` module.
- **Insight**: Architectural conventions (like "use the shared logger") that aren't enforced by CI will eventually be violated -- a simple `rgrep` check in PR validation is cheap insurance against logger sprawl.

### CI pipeline established with two workflows: pr-checks and pytest
- **Repo**: ansible/metrics-service
- **Commits**: ee93077
- **What happened**: Two GitHub Actions workflows were added. `pr-checks.yml` runs on PRs and does: uv.lock freshness check (fails if `uv sync` would change it), `ruff check` with GitHub output format, and `ruff format --check`. `pytest.yml` runs on push to main and `pull_request_target`, sets up PostgreSQL, runs `uv run pytest` with coverage, and sends coverage to SonarCloud.
- **Insight**: The `uv.lock` freshness check is a good pattern -- it ensures developers run `uv sync` locally and commit the lockfile, preventing "works on my machine" dependency issues.

### pytest workflow uses pull_request_target (security consideration)
- **Repo**: ansible/metrics-service
- **Commits**: ee93077
- **What happened**: The pytest workflow triggers on `pull_request_target` rather than `pull_request`. This runs the workflow in the context of the base branch, which has access to secrets (needed for SonarCloud token), but means it runs the base branch's workflow file against the PR's code.
- **Insight**: `pull_request_target` is needed when workflows require secrets (like `CICD_ORG_SONAR_TOKEN_CICD_BOT`), but it's a security risk for public repos because it runs potentially untrusted PR code with access to secrets. The workflow mitigates this by checking out the PR branch explicitly.

### SonarCloud integration with custom exclusions
- **Repo**: ansible/metrics-service
- **Commits**: ee93077
- **What happened**: `sonar-project.properties` was added with: coverage exclusions for test directories, code duplication sensitivity tuned high (150 tokens, 300 lines), string literal duplication rule (S1192) ignored in migrations and tests, and Python version set to 3.11/3.12.
- **Insight**: The high duplication thresholds (150 tokens, 300 lines) indicate the team expected significant structural similarity in the codebase and didn't want false positives. This is reasonable for a Django project where models/serializers/views follow repetitive patterns.

### One-logger enforcement rule in pr-checks
- **Repo**: ansible/metrics-service
- **Commits**: ee93077
- **What happened**: The `pr-checks.yml` workflow includes a step called "One logger to rule them all" that greps for `logging.getLogger(` in `metrics_utility/` and fails if any file other than `logger.py` creates its own logger.
- **Insight**: This check references `metrics_utility` (a different package), suggesting it was copied from the metrics-utility repo's CI config. It would be a no-op in this repo since the directory doesn't exist, but reveals the team's pattern of enforcing a single logger factory.

### pytest workflow moved to "future-workflow" directory
- **Repo**: ansible/metrics-service
- **Commits**: 5b12d74 (#7)
- **What happened**: The pytest workflow was moved from `.github/workflows/pytest.yml` to `.github/workflows/future-workflow/pytest.yml`, effectively disabling it. The PR comment says "Moving pytest workflow into future folder as it isn't required right now."
- **Insight**: The pytest CI wasn't ready for prime time (likely due to database/migration dependencies not being fully set up in CI). Rather than deleting it, it was parked in a subdirectory. GitHub Actions only runs workflows directly in `.github/workflows/`, so subdirectories effectively disable them.

### pytest workflow restored and SonarCloud integration removed
- **Repo**: ansible/metrics-service
- **Commits**: cb58dc0 (#11), 8481170 (#17)
- **What happened**: In cb58dc0, the pytest workflow was moved back from the `future-workflow/` directory to `.github/workflows/pytest.yml`, with PostgreSQL as a CI service. In 8481170 (same day as the CodeQL revert), the SonarCloud reporting steps were removed from the pytest workflow, keeping only the test execution. This simplified the workflow from ~90 lines to ~55 lines.
- **Insight**: Removing SonarCloud from the pytest workflow decoupled testing from code quality reporting. SonarCloud was likely failing or requiring secrets that weren't available in all PR contexts, making the workflow unreliable. Keeping CI green is more important than having integrated code quality metrics.

### CodeQL workflow created and immediately reverted (5 minutes apart)
- **Repo**: ansible/metrics-service
- **Commits**: 7e90a26 (#15), cc53a70 (#16)
- **What happened**: A `codeql.yml` workflow was created in commit 7e90a26, then reverted just 5 minutes later in cc53a70. The file named `codeql.yml` actually contained a copy of the pytest workflow (name: "Pytest tests", running pytest, not CodeQL analysis). It was likely created by mistake -- either the wrong file was committed, or the intention was to add CodeQL but the template was wrong.
- **Insight**: This is a cautionary tale about premature CI tooling adoption and not verifying file contents before merging. The file was named `codeql.yml` but contained pytest configuration, suggesting a copy-paste error. The immediate revert (same day, same author) indicates it was caught quickly, possibly because CI started running duplicate pytest jobs or because the incorrect content was noticed in review.

### Konflux Tekton pipelines added for Red Hat CI/CD
- **Repo**: ansible/metrics-service
- **Commits**: c31e746 (#21)
- **What happened**: Two large Tekton PipelineRun YAML files (~640 lines each) were added under `.tekton/` for pull-request and push pipelines. These pipelines use hermetic builds, multi-platform support (x86_64 + arm64), source image building, and prefetch dependencies from `requirements-build.txt`. The pipelines target the `konflux-configs` branch specifically.
- **Insight**: Konflux pipelines are significantly more complex than GitHub Actions workflows, with explicit task chaining, OCI artifact storage, and enterprise scanning (SAST, SBOMs). The `prefetch-input` parameter requires pip-format requirements files, driving the need for the sync-requirements system.

### pytest workflow switched from pull_request_target to pull_request
- **Repo**: ansible/metrics-service
- **Commits**: e9ff8c9 (#27)
- **What happened**: The pytest workflow trigger was changed from `pull_request_target` to `pull_request`, the complex dual-checkout logic (with conditional `if: ${{ ! github.base_ref }}` steps) was simplified to a single `actions/checkout@v5` step, and explicit read-only `permissions: contents: read` was added. The PostgreSQL port was also normalized from 55432 to 5432.
- **Insight**: The switch from `pull_request_target` to `pull_request` eliminated the security risk of running untrusted PR code with access to secrets. This was possible because SonarCloud integration (which needed secrets) had been removed earlier in 8481170. Adding explicit permissions follows the principle of least privilege for GitHub Actions.

### Batch of GitHub Actions dependency bumps (node20 to node24)
- **Repo**: ansible/metrics-service
- **Commits**: 3a68583 (#32), d2f46f6 (#34), 9b9da8c (#33)
- **What happened**: Three dependabot PRs bumped `astral-sh/setup-uv` from 6 to 7, `actions/github-script` from 7 to 8, and `actions/setup-python` from 5 to 6, all on the same day. All three were major version bumps driven by the Node.js 20 to 24 transition in GitHub Actions.
- **Insight**: Major version bumps in GitHub Actions are often trivial (just the node runtime upgrade) but can break self-hosted runners that aren't updated. The team merges dependabot PRs promptly, which is good practice for staying current with CI infrastructure.

### CI test database name changed and --reuse-db added
- **Repo**: ansible/metrics-service
- **Commits**: c8e5f0d (#36)
- **What happened**: The CI pytest workflow changed `POSTGRES_DB` from `test_metrics_service` to `metrics_service` and added `--reuse-db` to pytest options. This aligned with the broader switch from SQLite in-memory tests to PostgreSQL tests.
- **Insight**: The database name change was necessary because `--reuse-db` reuses the actual database between test runs, and the name needed to match what Django's test runner expects. This speeds up CI significantly by avoiding database recreation on every run.

### actions/checkout bumped from v5 to v6
- **Repo**: ansible/metrics-service
- **Commits**: a939642 (#58)
- **What happened**: Dependabot bumped `actions/checkout` from v5 to v6 across all three workflows (`pr-checks.yml`, `pytest.yml`, `sync-requirements.yml`). This is part of the ongoing Node.js runtime upgrades in GitHub Actions.
- **Insight**: Keeping checkout action current avoids eventual deprecation warnings. The v5->v6 bump (like v4->v5 before it) is typically transparent with no breaking changes for standard usage.

### Framework automation workflows added
- **Repo**: ansible/metrics-service
- **Commits**: 00e68ad (#84), 5be118c (#88)
- **What happened**: Two framework workflows were added in #84: `framework-update.yml` (for automated template updates from platform-service-framework) and `framework-validation.yml` (for validating files match the template). A branch protection ruleset was also added. The validation workflow was removed in #88 because it compared files like `.gitignore`, `manage.py`, and `pyproject.toml` against the template and failed on legitimate customizations.
- **Insight**: The framework-update workflow enables automated template syncing, which is valuable for keeping the service aligned with the platform. The validation workflow was too strict -- it assumed files would be identical to the template, which isn't realistic for a service that needs project-specific configuration.

### Per-PR SonarCloud coverage dropped, workflow reverted from pull_request_target to pull_request
- **Repo**: ansible/metrics-utility
- **Commits**: ea98ff2 (#318)
- **What happened**: The pytest CI workflow was changed back from `pull_request_target` to `pull_request` trigger, and the per-PR SonarCloud coverage reporting step was removed. Coverage reporting is now only done on push to `devel` (merge). The `pull_request_target` trigger had been needed solely for accessing the `CICD_ORG_SONAR_TOKEN_CICD_BOT` secret for SonarCloud PR decoration, but this came with the ongoing maintenance burden of explicit PR head ref checkout (#106) and security concerns. The push-to-devel step was retained for baseline coverage tracking.
- **Insight**: If the only reason for using `pull_request_target` is accessing a secret for a non-critical reporting tool (like SonarCloud PR decoration), it may be simpler to drop the PR-level reporting and only report on merge -- this avoids the `pull_request_target` checkout pitfalls and simplifies the workflow. **Supersedes** the `pull_request_target` approach from #89/#93/#106.

### PwnRequest vulnerability remediated: SonarCloud scan split into separate workflow_run job
- **Repo**: ansible/metrics-utility
- **Commits**: 5654222 (#321)
- **What happened**: The `pull_request` trigger in `pytest.yml` was found vulnerable to PwnRequest attacks -- a malicious PR could inject code via branch names interpolated into `${{ github.event.pull_request.head.ref }}` expressions. The fix separated the SonarCloud PR scan into a new `sonar_checks.yml` workflow triggered by `workflow_run` (runs after the pytest workflow completes). This workflow: (1) downloads the coverage report and PR number as artifacts from the pytest run, (2) validates the PR number with `grep -E '^[0-9]+$'` to prevent injection, (3) uses `gh pr checkout` to check out the PR code safely, and (4) single-quotes all GitHub context references in shell expressions to prevent script injection via branch names. The pytest workflow itself was simplified to a plain `actions/checkout` without conditional PR head ref logic.
- **Insight**: Using `workflow_run` to separate secret-requiring steps (SonarCloud) from untrusted PR code avoids the PwnRequest vulnerability class entirely -- the SonarCloud workflow runs in the context of the base branch with access to secrets, but only processes validated artifacts (coverage XML, numeric PR number) from the PR workflow. **Supersedes** the conditional PR/push checkout logic from #108/#109.

### SonarCloud re-integrated via workflow_run pattern
- **Repo**: ansible/metrics-service
- **Commits**: d4996ef (#93)
- **What happened**: SonarCloud scanning was re-added (it had been removed in 8481170 #17) using a two-workflow pattern. The `pytest.yml` workflow now uploads `coverage.xml` as an artifact and saves the PR number to a text file artifact. A new `sonar_checks.yml` workflow triggers on `workflow_run` completion of the pytest workflow, downloads the coverage artifact, validates the PR number against the workflow run's commit (preventing artifact substitution attacks), and runs the SonarCloud scan with PR-specific parameters. For push events (non-PR), SonarCloud runs directly in the pytest workflow. The checkout now uses `fetch-depth: 0` for full git history (required by SonarCloud for blame analysis).
- **Insight**: The `workflow_run` pattern solves the secrets-in-PRs problem: the pytest workflow runs on `pull_request` (no secrets), uploads artifacts, then the Sonar workflow runs on `workflow_run` (has secrets) and downloads them. The PR number validation step (checking that the artifact's PR number matches the actual PR for the commit) is a security measure against malicious artifact substitution.

### SonarCloud workflow hardened with PR state validation and HTTP error checking
- **Repo**: ansible/metrics-service
- **Commits**: 8ba3c14 (#101)
- **What happened**: The `sonar_checks.yml` workflow was updated to add PR state validation (checks if the PR is still `open` before running SonarCloud scan), HTTP status code checking for GitHub API calls (failing on non-200 responses instead of silently proceeding), and early exit if the commit-to-PR association list is empty. Redundant Sonar parameters (`sonar.host.url`, `sonar.organization`, `sonar.projectKey`) were removed from `pytest.yml` since they're set via env vars. All subsequent steps are gated with `if: steps.pr_state_check.outputs.state == 'open'`.
- **Insight**: The original workflow would silently succeed on closed PRs or when the GitHub API returned errors, potentially missing legitimate scan failures. This hardening prevents wasted CI resources on closed PRs and ensures API errors are caught rather than producing confusing downstream failures.
- **Partially superseded**: The `commits/{sha}/pulls` lookup was replaced by direct branch/SHA/repo matching in c4add8a (#134).

### Makemigrations check added to PR CI
- **Repo**: ansible/metrics-service
- **Commits**: e137d39 (#92)
- **What happened**: A `python manage.py makemigrations --check` step was added to the `pr-checks.yml` workflow. This detects when model changes are committed without corresponding migrations.
- **Insight**: Without this check, developers could merge model changes without migrations, which would only be discovered when someone tries to run `migrate`. The `--check` flag makes `makemigrations` exit with non-zero if any new migrations would be created, catching the oversight early.

### Coverage config moved from pytest addopts to declarative pyproject sections
- **Repo**: ansible/metrics-service
- **Commits**: e137d39 (#92)
- **What happened**: Coverage options (`--cov`, `--cov-report`, etc.) were removed from `[tool.pytest.ini_options].addopts` and moved to `[tool.coverage.run]` and `[tool.coverage.report]` sections in pyproject.toml. CI was updated to explicitly pass `--cov` to pytest.
- **Insight**: Having `--cov` in addopts forces coverage measurement on every pytest run, including when running a single test file during development. This is slow and can cause failures when individual tests are run (the coverage threshold won't be met). Moving to declarative config means `pytest` runs fast by default, and `pytest --cov` explicitly enables coverage when needed (CI).

### CodeRabbit configured to not edit PR descriptions
- **Repo**: ansible/metrics-service
- **Commits**: 80a2ce6 (#116)
- **What happened**: A `.coderabbit.yaml` was added with `inheritance: true` (inherits org-level config), `reviews.high_level_summary: false` (don't put summary in PR description), and `reviews.high_level_summary_in_walkthrough: true` (put it in the walkthrough comment instead).
- **Insight**: CodeRabbit's default behavior of editing PR descriptions overwrites manually-written context. Moving the auto-generated summary to a comment preserves the author's original PR description while still providing the AI-generated overview. The `inheritance: true` means most config comes from the org level, with this repo only overriding the summary placement.

### CodeRabbit configured for additional feature branches
- **Repo**: ansible/metrics-service
- **Commits**: e6fff2c (#125)
- **What happened**: The `.coderabbit.yaml` was updated to add `auto_review.base_branches: [FB-Automation-Dashboard]`, enabling CodeRabbit auto-reviews on PRs targeting the `FB-Automation-Dashboard` feature branch (in addition to the default main/devel branches).
- **Insight**: For long-lived feature branches with their own PR flow, CodeRabbit needs explicit branch configuration. The `auto_review.base_branches` setting controls which target branches trigger automated code review.

### SonarCloud workflow reorganized: scan removed from pytest, dedicated to sonar_checks
- **Repo**: ansible/metrics-service
- **Commits**: 24681be (#127), 1dedd90 (#128), c4add8a (#134)
- **What happened**: Three related changes reorganized SonarCloud integration. #127 expanded `sonar.sources` from just `metrics_service` to `metrics_service,apps` (so the `apps/` directory is scanned too) and simplified the coverage exclusion pattern from `metrics_service/tests/**, tests/**` to `**/tests/**`. #128 removed the on-push SonarCloud scan step from `pytest.yml` entirely -- push-based SonarCloud was duplicating the PR-based scan. #134 re-added the push-based SonarCloud scan to `pytest.yml` (gated with `if: github.event_name == 'push'`) because devel branch pushes need coverage published without the PR workflow. The PR SonarCloud workflow (`sonar_checks.yml`) was also hardened: the unreliable `commits/{sha}/pulls` API validation was replaced with direct branch/SHA/repo matching against the triggering workflow_run, and all downstream steps now gate on a `should_scan` output instead of checking PR state separately. The `octokit/request-action` dependency was removed in favor of direct curl/jq.
- **Insight**: The SonarCloud setup settled on a clear split: push events (devel/main) get scanned inline in `pytest.yml`, while PR events use the two-workflow `workflow_run` pattern in `sonar_checks.yml`. The PR validation was fragile because the `commits/{sha}/pulls` API can return empty results for recently pushed commits due to GitHub's eventual consistency -- validating branch name + SHA + repo is more reliable.

### pr-checks workflow gained PostgreSQL service for makemigrations check
- **Repo**: ansible/metrics-service
- **Commits**: e941270 (#126)
- **What happened**: The `pr-checks.yml` workflow was updated to include a PostgreSQL service container (same pattern as the pytest workflow) with Dynaconf-style database env vars (`METRICS_SERVICE_DATABASES__default__HOST`, etc.) on the "Check for missing migrations" step. Previously, `makemigrations --check` ran without a database, which would fail for any migration that references database-specific features.
- **Insight**: Django's `makemigrations` needs a database connection when using PostgreSQL-specific features (like `JSONField` default validation). Adding PostgreSQL to `pr-checks` mirrors the `pytest.yml` setup and ensures the migration check runs against the same database engine as production.

### Ruff pre-commit hooks added for auto-fixing lint and format
- **Repo**: ansible/metrics-service
- **Commits**: 284f919 (#151)
- **What happened**: The `.pre-commit-config.yaml` was updated to add ruff pre-commit hooks for both linting (`ruff check --fix`) and formatting (`ruff format`). The old requirements sync hook was removed. CLAUDE.md and README.md were heavily streamlined to standardize commands around `uv` and `poe`. The `CONTRIBUTING.md` governance model reference was corrected.
- **Insight**: Adding `--fix` to the ruff pre-commit hook means formatting and fixable lint issues are auto-corrected on commit, reducing CI failures from trivial style issues. Removing the requirements sync hook reflects the earlier deletion of the sync-requirements system in #129.

### SonarCloud exclusions expanded to include settings directories
- **Repo**: ansible/metrics-service
- **Commits**: 956923d (#193)
- **What happened**: `sonar-project.properties` was updated to add `**/settings/**` to both `sonar.exclusions` (source scan) and `sonar.coverage.exclusions` (coverage). This excludes `apps/settings/` and `metrics_service/settings.py` from SonarCloud analysis.
- **Insight**: Settings files contain Dynaconf validators, environment-specific overrides, and configuration constants that are inherently difficult to unit test directly (they run at import time and depend on specific environment state). Excluding them from coverage requirements avoids inflating coverage targets while keeping the coverage signal meaningful for business logic.

### MinIO download links changed from direct to GitHub redirect
- **Repo**: ansible/metrics-utility
- **Commits**: 280b5f5 (#373)
- **What happened**: The MinIO binary download URLs (`dl.min.io`) changed from returning HTTP redirects to returning HTML redirect pages, breaking the CI workflow's `curl` commands. The fix added `-L` flag (follow redirects) and manual URL following for the HTML redirect case. MD5 checksum verification was also added for both `minio` and `mc` binaries, and `-f` was added to `curl` to fail on 4xx/5xx responses instead of silently downloading error pages.
- **Insight**: CI workflows that download external binaries should always verify checksums and use `curl -fL` -- download URLs can change their redirect behavior without notice, and silently downloading an HTML error page instead of a binary causes confusing test failures.

### PR target branch validation added to pr-checks
- **Repo**: ansible/metrics-service
- **Commits**: 590ccc9 (#249)
- **What happened**: A "Check PR target" step was added to `pr-checks.yml` that validates the PR's base branch before running any other checks. On upstream (`ansible/metrics-service`), PRs must target `devel`; downstream forks may target `stable-2.*` branches. The check uses shell conditionals against `github.event.pull_request.base.repo.full_name` and `github.event.pull_request.base.ref`, failing with a descriptive `::error::` message if the target is invalid.
- **Insight**: Target branch validation in CI prevents accidental PRs to `main` or other non-standard branches, which is especially useful when the default branch is `devel` (not `main`) and contributors may not know the convention.

### SonarCloud exclusions expanded for boilerplate files
- **Repo**: ansible/metrics-service
- **Commits**: 651db2b (#217)
- **What happened**: `sonar-project.properties` coverage exclusions were expanded to include `metrics_service/asgi.py`, `metrics_service/wsgi.py`, `metrics_service/test_urls.py`, and `metrics_service/settings.py`. These are boilerplate/configuration files that are inherently difficult to unit test (ASGI/WSGI entrypoints, Dynaconf constants, test-only URL config).
- **Insight**: Excluding genuinely untestable boilerplate from Sonar coverage analysis prevents the coverage metric from being diluted by files that can never realistically reach high coverage. This is complementary to the earlier `**/settings/**` exclusion (956923d #193) which covered settings directories.

### Codecov integration added alongside SonarCloud
- **Repo**: ansible/metrics-service
- **Commits**: 527ca15 (#221), b2ac31f (#222)
- **What happened**: Codecov was added to the pytest workflow in two steps. #221 added `--cov-branch` to the pytest command (for branch coverage) and the `codecov/codecov-action` step to upload `coverage.xml`. #222 enhanced the integration: added `flags: unit-tests` to the upload (for flag-based coverage tracking), `fail_ci_if_error: false` (so Codecov outages don't break CI), and `verbose: true`. A `codecov.yml` configuration file was added with: coverage precision (2 decimal), auto target with 1% threshold for both project and patch coverage, comprehensive ignore patterns (migrations, tests, settings, tools, scripts, .venv), a `unit-tests` flag with `carryforward: true` scoped to `apps/` and `metrics_service/`, and a comment layout with reach/diff/flags/files.
- **Insight**: Running both Codecov and SonarCloud provides redundancy (different coverage visualization and PR comment styles) and serves different audiences (Codecov for developers via PR comments, SonarCloud for quality gate enforcement). The `carryforward: true` flag means partial test runs still show coverage for untouched files from previous uploads, preventing misleading drops. The 1% threshold prevents CI from failing on minor coverage fluctuations.

### Codecov integration added alongside SonarCloud
- **Repo**: ansible/metrics-utility
- **Commits**: b67aa1e (#407)
- **What happened**: Codecov was added as a second coverage reporting tool alongside SonarCloud. The pytest step was updated with `--cov-branch` for branch coverage (in addition to line coverage). The `codecov/codecov-action` step uploads `coverage.xml` with `flags: unit-tests` and `fail_ci_if_error: false` (non-blocking). A `codecov.yml` config file was added with: `target: auto` (track coverage changes against the default branch baseline), `threshold: 1%` (allow up to 1% coverage decrease), `carryforward: true` (use previous coverage data when not all flags are reported), and ignore patterns for test files. The comment layout includes reach, diff, flags, and files sections.
- **Insight**: Adding `--cov-branch` to pytest-cov captures branch coverage (whether both sides of conditionals are exercised), which is more meaningful than line coverage alone for code with many conditional paths like the report builders and validation logic.

### OpenAPI schema generation, validation, and auto-sync to downstream repo
- **Repo**: ansible/metrics-service
- **Commits**: 6ee2d93 (#196)
- **What happened**: Three CI additions: (1) `pr-checks.yml` gained "Generate OpenAPI schema" and "Validate OpenAPI schema" steps that regenerate the spec via `drf-spectacular`, diff against committed files, and validate with `openapi-spec-validator`. (2) A new `sync-openapi-specs.yml` workflow triggers on push to devel (when `apps/**/*.py` files change) and auto-creates a PR in `ansible-automation-platform/aap-openapi-specs` with the updated spec. Uses `AAP_OPENAPI_SPECS_PAT` secret for cross-repo push. (3) Makefile targets `generate-openapi-schema` and `validate-openapi-schema` for local dev.
- **Insight**: The two-tier CI approach (PR validation + push-triggered sync) ensures the committed spec stays current while automating downstream publication. The PR validation catches schema drift (developer changes an endpoint but forgets to regenerate), while the push workflow ensures the central specs repo is always in sync with devel.
- **NOTE**: The original `sync-openapi-specs.yml` in this entry never worked as written; it was reworked three times (#394/#396/#397) — see the next entry. Details here (`AAP_OPENAPI_SPECS_PAT` secret, `metrics-service/openapi-schema.json` output, hardcoded `main` target, single job) are superseded.

### sync-openapi-specs workflow reworked to match the handbook drift-detection standard (three iterations)
- **Repo**: ansible/metrics-service
- **Commits**: 7a99030e (#394), dfc0502f (#396), 502534c3 (#397)
- **What happened**: The `sync-openapi-specs.yml` workflow from #196 was broken and iterated three times. (1) **#394 (make it run)**: fixed `DJANGO_SETTINGS_MODULE` from the nonexistent `apps.core.settings` to `metrics_service.settings` (the `manage.py` entry point); switched env vars to the `METRICS_SERVICE_` Dynaconf prefix; replaced `DATABASE_URL` with per-database SQLite overrides so `manage.py spectacular` runs without a real Postgres; output the spec as a flat `metrics.json` at repo root (matching the aap-openapi-specs flat-file convention) instead of `metrics-service/openapi-schema.json`; targeted the matching versioned branch in aap-openapi-specs instead of hardcoded `main`; added `stable-2.6`/`stable-2.7` triggers; and split into a **generate** job (runs upstream + downstream, validating the schema on every push) and a **sync** job (runs only downstream, guarded by `github.repository`, consuming the generated artifact). Also added workflow `permissions` per a CodeQL finding. (2) **#396 (align to handbook)**: complied with the [OpenAPI drift-detection handbook standard](https://handbook.eng.ansible.com/Quality/openapi-drift-detection) — `LC_ALL=C.UTF-8` at workflow level; `stable-*` glob trigger; artifact renamed to `openapi-schema` downloaded to `./component-spec/`; added verify/branch-exists/fail-if-missing steps; replaced `git diff` (wrong — file not in index until after copy) with `diff -q` comparing the component spec directly against the spec-repo file, handling new-file vs update via an `is_new_file` output; secret renamed `AAP_OPENAPI_SPECS_PAT` -> `OPENAPI_SPEC_SYNC_TOKEN`; branch naming switched from timestamp to 7-char short SHA; PR title/body aligned to the handbook template. Also fixed a **critical shell-injection**: `github.ref_name/sha/repository` and `head_commit.message` were interpolated directly into shell source, now passed exclusively through step `env` vars (`SOURCE_BRANCH`, `SOURCE_SHA`, `SOURCE_REPO`, `HEAD_COMMIT_MSG`, `IS_NEW_FILE`). (3) **#397 (verified commits)**: imported `OPENAPI_SPEC_SYNC_GPG_PRIVATE_KEY` and configured git to GPG-sign commits as `aap-api-bot`, matching the ansible/tower (Controller) spec-sync pattern.
- **Insight**: A cross-repo spec-sync workflow has three separable concerns that were each gotten wrong once — (a) making the generator actually run headless (correct settings module, Dynaconf-prefixed env vars, SQLite so no Postgres is needed), (b) conforming to the shared aap-openapi-specs conventions (flat-file naming, versioned-branch targeting, handbook artifact/PR/secret names, `diff -q` not `git diff` for a not-yet-indexed file), and (c) trust/security (never interpolate `github.*` context into shell — route through `env` — and GPG-sign with the shared bot key for verified downstream commits). Split generate/sync jobs so schema validation runs on every push in both repos while the actual downstream PR only fires from the canonical repo.

### Cross-repo CI: metrics-service tests run against local metrics-utility checkout
- **Repo**: ansible/metrics-utility
- **Commits**: 6b6a2d8 (#427)
- **What happened**: A new `pytest-service` job was added to the `pytest.yml` workflow that clones `ansible/metrics-service@devel` and runs its test suite with the current checkout of metrics-utility installed via `uv add --editable "${GITHUB_WORKSPACE}"`. This catches utility changes that break the service before they are merged. The job reuses the same SQL dump setup as the utility test job (the `roles.sql` script already creates the `metrics_service` role and database). The job runs migrations via `uv run python manage.py migrate --noinput` and then `uv run pytest -s -v` with Dynaconf-style env vars for both the `default` and `awx` database connections.
- **Insight**: Running a downstream consumer's test suite against the current PR's code (via editable install) is a lightweight way to detect API-breaking changes before merge -- it requires no coordination between repos and uses existing CI infrastructure (same SQL dump, same PostgreSQL setup).

### Go build step added to CI for mock Segment server
- **Repo**: ansible/metrics-utility
- **Commits**: df497c3 (#409)
- **What happened**: The `pytest.yml` workflow gained `actions/setup-go@v5` (with `go-version-file: tools/mock-segment-server/go.mod`) and a "Start mock Segment server" step that builds the Go binary, runs it in the background, and waits (with a 1-minute timeout) for the `/requests` endpoint to become available before running pytest. This is the first use of Go in the metrics-utility CI pipeline.
- **Insight**: Using a compiled Go binary as a test fixture server avoids Python dependency conflicts (no need to install a mock HTTP framework) and starts faster than a Python HTTP server. The `timeout-minutes: 1` on the wait step prevents CI from hanging if the server fails to start.

### Tekton PipelineRun added for tier-1 ATF tests as PR check
- **Repo**: ansible/metrics-service
- **Commits**: c37c4c2 (#255)
- **What happened**: A Tekton PipelineRun manifest (`.tekton/run-atf-tests-pull-request.yaml`) was added to run marked tier-1 tests from the AAP test framework (ATF) as a PR check. The pipeline triggers on PR comments matching `^/run-atf-tests$` (via `pipelinesascode.tekton.dev/on-comment`), runs in the `ansible-ci-tenant` namespace, and references the `aap-api-tests` pipeline bundle from `quay.io/aap-ci/tekton-catalog`. It has generous timeouts (8h pipeline, 7h tasks, 1h finally) for the integration test suite. The pipeline passes the PR's source URL, org, repo, branch, revision, and PR number as parameters. A `renovate.json` was also added with `enabledManagers: ["tekton"]` and `automerge: true` on a twice-daily weekday schedule, so Tekton bundle digest updates are automatically applied.
- **Insight**: This is a separate Tekton pipeline from the earlier Konflux build pipelines (which were deleted in #129). Unlike those, this pipeline runs integration tests (not container builds) and is triggered on-demand via PR comments rather than automatically on every PR. The Renovate config specifically targets Tekton bundle references (OCI image digests in PipelineRun YAML), auto-merging these updates because they are low-risk and frequent.

### JSON schema validation and tarball validator tool added
- **Repo**: ansible/metrics-utility
- **Commits**: eb4bcfd (#428), e0e7e8a (#434)
- **What happened**: Two complementary schema validation capabilities were added. (1) PR #428 added versioned JSON schemas under `schemas/` for config (v1.0 and v2.0), data_collection_status, job_host_summary (v1.2), total_workers_vcpu (v1.0), and manifest files. Integration tests in `test_json_schema.py` run `gather` to produce tarballs, extract each file, and validate against the corresponding schema using `jsonschema.validate()`. A custom `validate_with_datetime` function extends the JSON Schema validator with a `datetime` type check via `fromisoformat()`. The `jsonschema>=4.26.0` dev dependency was added. (2) PR #434 added a standalone `tools/validator/validate.py` script that validates tarballs against schemas with checks for: required files, manifest version format, DCS row status, schema validation per file type, unknown file warnings, and a `--strict-billing-files` flag that fails on files not accepted by the backend billing pipeline. Schema types for config fields were corrected based on actual AWX output (`automated_since` is int not string, `date_expired`/`date_warning` are bool not string, `license_date` is int not string).
- **Insight**: Versioned JSON schemas serve as a machine-readable contract between metrics-utility (producer) and the billing backend (consumer) -- schema mismatches that would previously only surface in production can now be caught by CI tests and the standalone validator tool.

### Schema-review workflow: pull_request_target for fork write permissions
- **Repo**: ansible/metrics-utility
- **Commits**: 4d8487d (#436), 7039a5e (#438), 96ec277 (#440)
- **What happened**: A `schema-review.yml` GitHub Actions workflow was added to auto-request reviewers and post a warning comment when PRs modify files in `schemas/` (later `metrics_utility/schemas/`). Three quick iterations refined it: (1) #436 consolidated split triggers (pull_request_target + pull_request) into a single `pull_request_target` trigger because `pull_request` on forks has a read-only token, making `pulls.requestReviewers()` and `issues.createComment()` API calls fail. (2) #438 added `synchronize` and `edited` event types, and filtered out the PR author from the reviewer list to avoid the GitHub API error of requesting review from the PR creator. (3) #440 removed HCC Analytics team members from the reviewer assignment list (kept them in the comment @-mention) because they aren't direct GitHub collaborators and the `requestReviewers` API would fail for non-collaborators.
- **Insight**: Workflows that need write permissions (requesting reviewers, posting comments) must use `pull_request_target` to work on fork PRs -- but filter out the PR author from reviewer requests (GitHub rejects self-review requests) and only assign reviewers who are actual repository collaborators.

### GitHub Actions pinned to commit SHAs with version comments
- **Repo**: ansible/metrics-utility
- **Commits**: 1c53c4b (#449)
- **What happened**: All GitHub Actions references across 6 workflow files were changed from tag-based versions (e.g., `actions/checkout@v6`) to commit SHA pins with version comments (e.g., `actions/checkout@df4cb1c069e1874edd31b4311f1884172cec0e10 # v6`). This covers `actions/checkout`, `astral-sh/setup-uv`, `actions/setup-python`, `actions/setup-go`, `actions/upload-artifact`, `actions/download-artifact`, `SonarSource/sonarqube-scan-action`, `codecov/codecov-action`, `actions/github-script`, and `snyk/actions/setup`. Dependabot will continue proposing updates in the same SHA+comment format.
- **Insight**: Pinning GitHub Actions to commit SHAs prevents supply chain attacks where a tag is moved to point to malicious code -- the version comment preserves human readability while the SHA ensures immutability. Dependabot understands this format and proposes updates with both the new SHA and version comment.

### Jira ticket tagging GitHub Action auto-links PRs to Jira issues
- **Repo**: ansible/metrics-utility
- **Commits**: b73d38a (#462)
- **What happened**: A `jira-pr-link.yml` workflow was added that runs on `pull_request_target` (opened, edited, reopened). It searches for `AAP-\d+` ticket numbers in three places in order: (1) PR title, (2) PR body, (3) commit messages (via `gh pr view --json commits`). When found, it updates the Jira ticket's custom field `customfield_10875` (Git Pull Request) with the PR URL via the Jira REST API (`PUT /rest/api/2/issue/{ticket}`). The workflow posts a comment on the PR with idempotent marker (`<!-- jira-pr-link-bot -->`) -- either confirming the link or warning about a missing ticket. Comments are updated (not duplicated) on subsequent PR edits via the marker-based comment lookup pattern. Uses `JIRA_BASE_URL` (vars), `BOT_JIRA_EMAIL` and `BOT_JIRA_API_TOKEN` (secrets). All API failures emit `::warning::` instead of failing the workflow.
- **Insight**: Auto-linking PRs to Jira via a custom field update (rather than just commenting) creates bidirectional traceability -- the Jira ticket shows the PR link without manual effort. Using `::warning::` instead of `exit 1` for API failures ensures the workflow degrades gracefully when Jira credentials aren't configured (e.g., on forks).

### AWX schema extraction automated with weekly CI workflow and local script
- **Repo**: ansible/metrics-utility
- **Commits**: a33aadc (#461)
- **What happened**: A weekly GitHub Actions workflow (`awx-schema.yml`) and a local script (`tools/docker/extract-awx-schema.sh`) were added to automate AWX schema extraction. The workflow clones `ansible/awx@devel`, installs AWX dependencies with `uv` (filtering out `uwsgi` which needs `crypt.h`), runs Django migrations against a fresh PostgreSQL, dumps the schema with `pg_dump -s`, and strips pg-version-dependent output (version comments, `\restrict`/`\unrestrict` directives, `SET transaction_timeout`, named NOT NULL constraints) for stable diffs. The workflow is split into two jobs for security: `extract-schema` (no write perms, runs untrusted AWX migration code) and `create-pr` (write perms, only runs trusted actions like `peter-evans/create-pull-request`). The schema artifact is passed between jobs via `actions/upload-artifact`/`actions/download-artifact`. The local script uses the existing Docker Compose postgres and validates the AWX repo is on `devel` and up to date with `origin/devel` (overridable with `--force`). AWX settings are overridden via `AWX_SETTINGS_DIR` pointing to a temp `database.py`, and `AWX_LOGGING_MODE=stdout` avoids file logging to `/var/log/tower/`.
- **Insight**: Splitting CI workflows into a low-privilege job (that runs untrusted code like AWX migrations) and a high-privilege job (that only runs trusted actions for PR creation) is a security best practice -- the untrusted code never has write access to the repository, and the trusted job only processes validated artifacts.

### SonarCloud scan action bumped from 7.2.1 to 8.2.0
- **Repo**: ansible/metrics-utility
- **Commits**: 6a34a05 (#393)
- **What happened**: Dependabot bumped `SonarSource/sonarqube-scan-action` from 7.2.1 to 8.2.0 across both `pytest.yml` and `sonar_checks.yml`. This is a major version bump (7 to 8).
- **Insight**: SonarCloud action major version bumps are generally transparent for projects that don't use advanced scanner configuration -- the action's interface (env vars, inputs) has remained stable across major versions.

### AWX schema CI: backports-zstd filtered on Python 3.14+
- **Repo**: ansible/metrics-utility
- **Commits**: def6086 (#487)
- **What happened**: The `awx-schema.yml` workflow installs AWX's Python requirements to run migrations and dump the schema. The `backports-zstd` package (in AWX's requirements) is a backport of Python 3.14's `compression.zstd` module and cannot be installed on Python 3.14+ (namespace conflict with stdlib). Since the CI matrix allows Python 3.12-3.14, a conditional `sed` filter was added: `python -c 'import sys; sys.exit(0 if sys.version_info >= (3,14) else 1)' && sed -i '/^backports-zstd/d' /tmp/awx-requirements-filtered.txt`.
- **Insight**: When installing upstream dependencies in CI, backport packages (backports-zstd, typing-extensions, etc.) may conflict with newer Python stdlib versions. A version-conditional filter avoids the conflict without forking the requirements file.

### AWX schema CI: pg_dump auth fix, validation gate, and Slack notifications
- **Repo**: ansible/metrics-utility
- **Commits**: b77528e (#497), 554c73f (#499)
- **What happened**: The AWX schema update workflow (#461) had three issues on its first production run: (1) `pg_dump` failed silently because the GHA runner's bash runs `-e` without `-o pipefail`, so the failure was masked by the trailing `sed` exiting 0. Fix: added a validation step that fails the job if the dump doesn't contain `CREATE TABLE`. (2) `pg_dump` auth was switched from `-U awx -h localhost` (password-based) to `sudo -u postgres pg_dump -s awx` (peer auth via unix socket), consistent with how the DB setup steps work. (3) PR creation via `peter-evans/create-pull-request` and `gh pr create` fallback both failed due to GITHUB_TOKEN permissions. After trying both approaches in #497, PR creation was dropped entirely in #499 -- the workflow now just pushes the `awx-schema-update` branch and notifies Slack with a compare link. Slack notifications also had to be fixed: the initial webhook variable (`SLACK_CLOUD_WEBHOOK_URL`) was wrong, corrected to `SLACK_ESBN_WEBHOOK_URL` in #499.
- **Insight**: For automated schema update workflows, pushing a branch + Slack notification is more robust than automated PR creation (which requires repo-level "Allow GitHub Actions to create PRs" setting). Always validate the output of pipeline-critical commands (like pg_dump) before proceeding -- bash's default error handling silently masks failures in pipelines.

### Jira PR link workflow ported from metrics-service (append mode with ADF)
- **Repo**: ansible/metrics-utility
- **Commits**: c6b16a5 (#494)
- **What happened**: The jira-pr-link workflow was ported from metrics-service (state as of ansible/metrics-service#362) to replace the bash/curl version that blindly overwrote the Jira `Git Pull Request` field. The new Python-based workflow uses Jira API v3 to: (1) GET the current field value as ADF, (2) deep-search the ADF tree for duplicate URLs via `find_urls()`, (3) append a new link paragraph or upgrade plain-string values from the old API v2 format to ADF, (4) PUT the updated ADF back. After this change, the workflow files are identical between metrics-utility and metrics-service.
- **Insight**: Cross-repo workflow synchronization (keeping identical workflow files in both repos) is a maintenance strategy that makes future updates easier -- changes can be made in one repo and copied to the other. The Python/API v3 approach handles edge cases the bash/curl version missed: null fields, plain-string legacy values, human-edited ADF content, and substring false positives in URL duplicate detection.

### Mock Segment server added to pytest-service CI job
- **Repo**: ansible/metrics-utility
- **Commits**: c7f6c6c (#500)
- **What happened**: The metrics-utility CI runs metrics-service tests against the local metrics-utility checkout (cross-repo testing from #427). After metrics-service gained integration tests that use a mock Segment server (#366), the metrics-utility `pytest-service` CI job needed the same mock. The Go-based mock server is built and started as a background process before running metrics-service tests, and `MOCK_SEGMENT_URL` is added to the compose env anchor. This duplicates some setup from the main pytest job until the two jobs are unified.
- **Insight**: Cross-repo CI testing requires keeping both repos' test environments in sync. When the downstream repo (metrics-service) adds a new test dependency (mock Segment server), the upstream repo's cross-repo CI job must be updated to match. Env-var-based service URLs (`MOCK_SEGMENT_URL`) make the mock server location configurable between native process and Docker container networking.

### Tekton pipeline bundle digest updated for ATF auto-detection fix
- **Repo**: ansible/metrics-service
- **Commits**: 6644336 (#367)
- **What happened**: The Tekton pipeline bundle digest SHA in `.tekton/run-atf-tests-pull-request.yaml` was updated to pick up a fix from `aap-konflux-pipelines#2006` that auto-detects `ansible-metrics-service` as the test target. Previously, the pipeline required manual configuration to identify the correct service under test. The digest update is a single-line change to the OCI image reference.
- **Insight**: Tekton pipeline bundle digests are OCI image references pinned by SHA. When the upstream pipeline image is fixed (e.g., adding auto-detection for a service), the downstream repo must update the digest to pick up the fix. This is a manual process until mint maker automation handles it, and Renovate can be configured to auto-propose these updates.

### Mock Segment server added to metrics-service CI
- **Repo**: ansible/metrics-service
- **Commits**: a2ee264 (#366)
- **What happened**: The `.github/workflows/pytest.yml` workflow gained steps to: (1) clone `ansible/metrics-utility` at `HEAD`, (2) build the Go-based mock Segment server from `metrics-utility/tools/mock-segment-server/`, (3) start it as a background process, and (4) set `MOCK_SEGMENT_URL=http://localhost:8765` as an environment variable for the test run. The mock server receives Segment `track()` calls and stores them in memory for assertion. AWX database credentials in the workflow were also fixed from `127.0.0.1/mypassword` to `localhost/awx/awx` to match the actual test database configuration.
- **Insight**: Hosting the mock server source in the upstream repo (metrics-utility) and building it at CI time in the downstream repo (metrics-service) keeps the mock implementation in one place while making it available to both repos' CI. The Go binary builds fast enough (~2s) that the CI overhead is minimal. Environment-variable-based service URL injection (`MOCK_SEGMENT_URL`) decouples the test code from the mock's network location.

### sync-openapi-specs reworked to a stable branch (one PR per target) with a review-team notify
- **Repo**: ansible/metrics-service
- **Commits**: a2a05e7 (#403)
- **What happened**: Following the three earlier iterations (#394/#396/#397), the `sync-openapi-specs.yml` "create PR in spec repo" step was reworked again. Instead of a fresh per-commit branch (`update-metrics-${SOURCE_BRANCH}-${SHORT_SHA}`) that opened a new PR every run, it now uses a **stable branch name** `auto/update-metrics-service-${SPEC_BRANCH}` and updates it in place (`git push --force`), checking for an existing open PR via `gh pr list --head ... --base ... --state open` and reusing it — so at most one open PR exists per target branch (stale branches from previously merged PRs are cleaned up with `git push origin --delete`). A new secret `OPENAPI_SPEC_PR_REVIEW_TEAM` names the GitHub team to request review from. Env vars were consolidated (`SPEC_REPO`, `SPEC_BRANCH`, `SOURCE_COMMIT_MESSAGE`) and the PR body built via a heredoc; the commit co-author changed from `aap-api-bot` to `github-actions[bot]`.
- **Insight**: For a recurring cross-repo auto-sync PR, use a stable per-target-branch head branch updated in place (force-push) rather than a per-commit branch, so reviewers see one continuously-updated PR instead of a pile of stale ones; wire in a review-team secret so the auto-PRs actually get looked at.

### Renovate Tekton postUpgradeTasks disabled so pipeline-migration-tool doesn't block bumps
- **Repo**: ansible/metrics-service
- **Commits**: 1ba34f9 (#402)
- **What happened**: When Renovate/Mintmaker bumped Tekton bundle resources, its post-upgrade `pipeline-migration-tool` task ran against the tekton bundles and failed, blocking CI so the updated pipeline bundles could not merge. The `tekton` block in `renovate.json` was given an empty `postUpgradeTasks: { commands: [] }` to disable that post-upgrade step, letting the bundle-digest updates pass checks and merge.
- **Insight**: When a Renovate/Mintmaker post-upgrade task (pipeline-migration-tool) fails against Tekton bundles and blocks otherwise-valid digest bumps, override `postUpgradeTasks.commands` to `[]` for the tekton manager to unblock the automated bundle updates.

### Dependabot configured to never propose major version bumps for Python deps
- **Repo**: ansible/metrics-service
- **Commits**: 9801c81 (#406)
- **What happened**: An `ignore` rule (`dependency-name: '*'`, `update-types: ['version-update:semver-major']`) was added to the uv ecosystem in `.github/dependabot.yml`, so Dependabot never opens PRs for semver-major bumps of Python deps. This complements the same PR's move of runtime pins to compatible-release (`~=`) ranges — see the dependencies_and_packaging.md entry.
- **Insight**: Pair compatible-release runtime pins with a Dependabot semver-major ignore rule so major upgrades (e.g. Django LTS jumps) stay deliberate, human-driven changes rather than automatic monthly-batch PRs.

### SonarCloud reported 0% new-code coverage because the two workflows analysed different commits
- **Repo**: ansible/metrics-utility
- **Commits**: 2200b51 (#557)
- **What happened**: SonarCloud showed 0% coverage on new-code lines for PRs even though pytest measured them as fully covered and `coverage.xml` was correct -- but only once `devel` had moved on from the branch point. Root cause: `pytest.yml` runs on `pull_request`, so `actions/checkout` gives it the *fake merge commit* and `coverage.xml` line numbers are relative to that tree; `sonar_checks.yml` runs on `workflow_run` and used `gh pr checkout`, analysing the *PR head* instead. Once a file's length differed between the two trees, `coverage.xml` referenced a line past the end of the file as Sonar saw it (`Line 124 is out of range in the file .../s3_handler.py (lines: 122)`), and the Cobertura sensor treats that as fatal -- discarding the **entire** coverage report, so every new-code line reads 0%, not just the file that grew. Fix: `pytest.yml` records `git rev-parse HEAD` into `coverage_sha.txt` and uploads it alongside `pr_number.txt`; `sonar_checks.yml` does `git fetch origin "$COVERAGE_SHA" && git checkout "$COVERAGE_SHA"` instead of `gh pr checkout`. The merge commit is ephemeral, so a much-later manual re-run can fail the fetch -- deliberately accepted, since a loud failure beats a silent 0%. The same PR replaced `permissions: read-all` in `sonar_checks.yml` with least-privilege `actions: read` / `contents: read` / `pull-requests: read`, and added `permissions: contents: read` to `pytest.yml`.
- **Insight**: When coverage is measured in one workflow and analysed in another, the SHA the coverage was generated against must travel with the artifact -- on a `pull_request` event that is the ephemeral merge commit, not the PR head, and a single out-of-range line number makes the Cobertura sensor drop the whole report rather than just that file.

### SonarCloud push scan gated on the canonical repo so the downstream mirror doesn't fail
- **Repo**: ansible/metrics-utility
- **Commits**: 1ce563b (#561)
- **What happened**: The push-to-`devel` SonarCloud step in `pytest.yml` was guarded only by `if: ${{ ! github.base_ref }}`. The downstream mirror also pushes to `devel` but has no `CICD_ORG_SONAR_TOKEN_CICD_BOT` secret, so the step failed there on every push. The condition became `if: ${{ ! github.base_ref && github.repository == 'ansible/metrics-utility' }}`, so the mirror skips the step entirely instead of failing it.
- **Insight**: Any workflow step that depends on an org-scoped secret needs a `github.repository == '<canonical>'` guard, otherwise forks and downstream mirrors running the same workflow file fail on a secret they can never have -- skipping is the correct behaviour, not erroring.

### repo-sync workflow gated on `github.repository_owner` so the mirror doesn't sync itself
- **Repo**: ansible/metrics-utility
- **Commits**: 745babe (#586)
- **What happened**: The push-triggered `repo-sync.yaml` (#548) is itself part of the content mirrored into `ansible-automation-platform/metrics-utility`, so it also fired on pushes there -- and failed in `actions/create-github-app-token@v2` with `privateKey option is required`, because the GitHub App private key is an upstream-org secret (observed in mirror run 35706442562). The fix adds `if: github.repository_owner == 'ansible'` at the **job** level, with a comment explaining why, so the mirrored copy never allocates a runner or reaches any credential-consuming step.
- **Insight**: This is the same class of bug as the SonarCloud guard (#561), one level up: a sync workflow is copied downstream by the very sync it performs, so it must guard itself. Guard at the job level rather than the step level when the whole job is credential-dependent -- that skips runner allocation too -- and prefer `github.repository_owner` over `github.repository` when the workflow file is deliberately repo-name-agnostic.

### metrics-service repo-sync gated on `github.repository` -- the same mirror-runs-the-sync bug as m-u #586
- **Repo**: ansible/metrics-service
- **Commits**: 1e5a735 (#433)
- **What happened**: Exactly the failure described in "repo-sync workflow gated on `github.repository_owner`..." above, in the other repo and on the same day: the push-triggered `repo-sync.yaml` added in cb101c6 (#416) is itself mirrored into `ansible-automation-platform/metrics-service`, so it fired there too and failed with an empty `private-key` (downstream run 35706566414 failed, the matching upstream run 35706550921 succeeded). The fix adds `if: github.repository == 'ansible/metrics-service'` at the job level. Note the guard differs from metrics-utility's, which used `github.repository_owner == 'ansible'`; the m-s workflow is otherwise the same repo-name-agnostic file, and the monthly dependabot batch dcbd1a1 (#419) had already moved it to `actions/create-github-app-token@v3` (alongside `actions/checkout` v6->v7 and `astral-sh/setup-uv` v7->v10).
- **Insight**: A mirrored workflow that performs the mirroring will always need a self-guard, and the two repos landing the identical fix within hours of each other is the giveaway that this belongs in the org-standard template rather than in each caller. Either guard works; `github.repository_owner` is the better fit for a file that is deliberately repo-name-agnostic, `github.repository` the safer one if the same org ever hosts a second copy.

### Ruff 0.16.0 with the locked version in CI; black and isort removed as vestigial
- **Repo**: ansible/metrics-service
- **Commits**: 0fa139d (#370)
- **What happened**: The metrics-service counterpart of m-u #506 (see "Ruff switched from extend-select to explicit select, CI uses locked version" below). `pyproject.toml`/`uv.lock` moved ruff 0.15.18 -> 0.16.0, the pre-commit hook v0.11.2 -> v0.16.0 with the hook id renamed `ruff` -> `ruff-check` and its `args: [--fix]` dropped, and `pr-checks.yml` switched from `uvx ruff` (whatever is latest on PyPI) to `uv run ruff` so CI lints with the version in the lockfile. The `black` and `isort` dev dependencies and their `[tool.black]` / `[tool.isort]` config blocks were deleted outright -- ruff's `I` rules already do the import sorting and `ruff format` the formatting, so both had been dead config; the `E501` ignore comment was updated from "handled by black" to "handled by formatter".
- **Insight**: `uvx <tool>` in CI silently floats to the newest release, so a lint job can start failing on a commit that changed nothing -- `uv run` keeps CI, pre-commit and developers on the same pinned version. And once ruff owns both linting and formatting, leftover black/isort entries are worse than harmless: they advertise a toolchain that is not actually running.

### Standardised SECURITY.md adopted from the ansible-community project template
- **Repo**: ansible/metrics-service
- **Commits**: 8ae2ccb (#418)
- **What happened**: The repo's short `SECURITY.md` was replaced with the canonical 44-line version from `ansible-community/project-template`, so vulnerability-reporting instructions read the same across every Ansible repo. Motivated by EU CRA compliance work (per the linked forum thread), and rolled out org-wide rather than authored per repo.
- **Insight**: Security-reporting policy is org-level metadata, not project documentation -- take the canonical file verbatim so a reporter sees identical instructions whichever repo they land on, and so a future policy change is one template update rather than N.

### PR target check narrowed to `stable-2.*`, matching metrics-service
- **Repo**: ansible/metrics-utility
- **Commits**: af2d1ac (#594)
- **What happened**: The "Check PR target" step in `pr-checks.yml` now accepts `stable-2.*` instead of `stable-*` (error message: "devel on ansible/metrics-utility or a stable-2.x branch"), so PRs targeting the old `stable-0.*` branches are rejected. Mostly for completeness -- the check only runs from the base branch's own workflow -- but it now matches metrics-service's pattern.
- **Insight**: metrics-utility's release branches are now `stable-2.x` like metrics-service's, so the two repos' target-branch globs converged (supersedes the earlier "patterns must differ per repo" note).

### Codecov thresholds silently ignored because `status:` sat at the YAML root
- **Repo**: ansible/metrics-utility
- **Commits**: 7d0e8f0 (#595)
- **What happened**: `codecov.yml` had the `status: project/patch: default: {target: auto, threshold: 1%}` block at the top level instead of nested under `coverage:`. Codecov does not validate unknown root keys, so the 1% tolerance was never applied and trivial drops (e.g. -0.03%) failed the status check. The block was re-indented under `coverage.status`.
- **Insight**: Codecov silently ignores misplaced keys -- if a small coverage dip fails despite a configured threshold, check that `status` is nested under `coverage` (and validate with `curl --data-binary @codecov.yml https://codecov.io/validate`).

### CI OpenAPI drift check now runs the same tools/generate-openapi.sh as developers
- **Repo**: ansible/metrics-service
- **Commits**: 0deb026 (#430)
- **What happened**: The `pr-checks.yml` OpenAPI step used to call `manage.py spectacular` twice (YAML and JSON) inline, while developers were told to use `tools/generate-openapi.sh`, which regenerates both files *and* applies known manual patches to reconcile macOS/Linux differences for untyped path params and some DAB endpoints. CI now runs `bash tools/generate-openapi.sh` before the `git diff --exit-code` checks, so both sides produce the schema the same way.
- **Insight**: If a schema-drift gate regenerates artifacts differently from the documented local command, contributors chase phantom diffs -- make CI invoke the exact script developers run.

### GitHub workflow Postgres service containers pulled from mirror.gcr.io to dodge Docker Hub limits
- **Repo**: ansible/metrics-service
- **Commits**: 26545f2 (#476)
- **What happened**: `pr-checks.yml` and `pytest.yml` still declared their Postgres service as the unqualified `postgres:15`, i.e. Docker Hub, and CI runs started failing during service-container initialisation with Docker Hub auth timeouts and unauthenticated pull rate limits. Both switched to `mirror.gcr.io/postgres:15`, matching the repo's Compose files (changed back in #45, see docker_and_deployment.md "PostgreSQL image switched to GCR mirror") and metrics-utility's `tools/docker/docker-compose.yaml`.
- **Insight**: Moving the Compose files to a mirror doesn't cover GitHub Actions `services:` images, which are a separate pull path -- grep every workflow for bare Docker Hub image names when adopting a mirror.

### Tekton pipeline bundle digest update and Renovate config fix
- **Repo**: ansible/metrics-service
- **Commits**: 8f78a44 (#271)
- **What happened**: Updated the Tekton pipeline bundle digest in `.tekton/run-atf-tests-pull-request.yaml` to unblock pipeline runs failing in `report-test-results-to-pr` task. Also fixed a Renovate configuration error and removed AWS spot instance usage from the pipeline. This was a manual update ahead of mint maker automation.
- **Insight**: Tekton pipeline bundle digests are OCI image references that must be updated when the upstream pipeline image changes. Renovate is configured to auto-merge these updates, but manual intervention is needed when the pipeline is broken and blocking.

### UV ecosystem added to Dependabot config
- **Repo**: ansible/metrics-service
- **Commits**: 76f179e (#284)
- **What happened**: Added `package-ecosystem: 'uv'` to `.github/dependabot.yml` alongside the existing `github-actions` ecosystem. Both use monthly schedule. This enables Dependabot to track Python dependencies in `pyproject.toml` / `uv.lock` and propose version bumps as PRs (the first batch produced PRs #288-#294).
- **Insight**: With the project using uv for dependency management, Dependabot's `uv` ecosystem support (relatively new) provides automated dependency update PRs for Python packages, complementing the existing `github-actions` ecosystem for CI action version bumps.

### Framework validation workflow re-added using PSF validate command
- **Repo**: ansible/metrics-service
- **Commits**: 6c01004 (#267)
- **What happened**: A `framework-validation.yml` workflow was re-added (previously added in #84 and removed in #88 for being too strict). The new version uses the PSF's own validate command (`uvx --refresh git+https://github.com/${ORG}/platform-service-framework@${BRANCH} validate`) instead of a custom template-comparison approach. It runs on PRs and pushes to devel/main/stable/release branches, dynamically determining the org and branch from the PR context.
- **Insight**: Framework validation is back, but now uses the framework's own validation tool rather than a rigid file-comparison approach. This is more maintainable because the framework team controls what passes validation.

### GitHub Actions SHA pinning with version comments
- **Repo**: ansible/metrics-service
- **Commits**: 9e5f887 (#283), 958edf8 (#287)
- **What happened**: All GitHub Actions `uses:` references in project-owned workflows (pr-checks, pytest, sonar_checks, sync-openapi-specs) were changed from tag references (e.g., `actions/checkout@v6`) to commit SHA references with version comments (e.g., `actions/checkout@9c091bb21b7c1c1d1991bb908d89e4e9dddfe3e0 # v7.0.0`). Framework-managed workflows (framework-*.yml) were left unchanged since they're validated by the PSF and pinning there causes validation conflicts. Dependabot continues to propose updates in the same SHA+comment format.
- **Insight**: SHA pinning prevents supply-chain attacks where a malicious actor could re-tag a GitHub Action to inject code. The `# vX.Y.Z` comment preserves human readability. Framework-managed workflow files must NOT be modified with SHA pins since they need to match the PSF template exactly -- pin only project-owned workflows.

### Fork PRs: skip SonarCloud/Codecov when secrets are missing
- **Repo**: ansible/metrics-service
- **Commits**: b583841 (#303), 395916f (#305)
- **What happened**: Fork PRs in public repos don't have access to org secrets (`CICD_ORG_SONAR_TOKEN_CICD_BOT`, `CODECOV_TOKEN`). Previously, SonarCloud and Codecov steps would fail silently or with confusing errors on fork PRs. The fix uses job-level env vars (`HAS_SONAR_TOKEN: ${{ secrets.CICD_ORG_SONAR_TOKEN_CICD_BOT != '' }}`) to detect secret availability, then skips affected steps with `if: env.HAS_SONAR_TOKEN == 'true'`. The sonar_checks workflow also adds the token check at the scan step level. This makes fork PRs work cleanly -- tests run, but code quality reporting is skipped.
- **Insight**: For open-source repos that accept fork PRs, every workflow step that uses org secrets must have a guard. The `secrets` -> `env` -> `if` bridge pattern is the canonical GitHub Actions approach. Apply it to: artifact uploads (coverage reports), external service integrations (SonarCloud, Codecov), and any step using bot tokens.

### Jira PR linking GitHub Action with iterative fixes
- **Repo**: ansible/metrics-service
- **Commits**: 8fa4253 (#304), dc017f0 (#308), 5120327 (#309), 45ee4c5 (#310)
- **What happened**: A `jira-pr-link.yml` workflow was added to automatically extract Jira ticket numbers (AAP-NNNNN) from PR titles, descriptions, and commit messages, then update the Jira issue's "Git Pull Request" custom field (`customfield_10875`) via the Jira REST API. Four rapid-fire follow-up PRs fixed issues: #308 replaced `secrets.BOT_GITHUB_TOKEN` with `github.token` for `gh` CLI calls (commit checking and PR commenting don't need a bot PAT); #309 switched from `pull_request` to `pull_request_target` trigger (allows writing comments on fork PRs), replaced `gh pr comment --edit-last` with explicit marker-based comment management (`<!-- jira-pr-link-bot -->` prefix + API-based find-and-update), and fixed a trailing whitespace in a shell heredoc; #310 removed backticks from the Jira ticket name in the success comment.
- **Insight**: (1) Use `pull_request_target` (not `pull_request`) for workflows that need write access to fork PRs -- `pull_request` events from forks run with read-only permissions. (2) For idempotent bot comments, use an HTML comment marker (`<!-- bot-name -->`) at the start of the comment body, then find existing comments by that marker via the API and update them rather than posting duplicates. (3) `github.token` is sufficient for reading PR commit data and posting comments -- don't use a bot PAT unless you need cross-repo or elevated permissions. (4) Jira REST API for custom fields uses `PUT /rest/api/2/issue/{key}` with `{"fields": {"customfield_XXXXX": "value"}}`.

### Jira PR link action: append mode with ADF (API v3)
- **Repo**: ansible/metrics-service
- **Commits**: f0b4e2f (#347)
- **What happened**: The jira-pr-link workflow was rewritten from a simple `curl PUT` (API v2, overwriting the field) to a Python script using Jira API v3 (ADF-aware). The new flow: (1) GET the current field value as ADF, (2) check if the PR URL is already linked (skip if so), (3) append a new `hardBreak` + link node to the existing ADF paragraph (or create a new ADF doc if empty), (4) PUT the updated ADF back. This preserves previously-linked PRs instead of overwriting them. The script uses `urllib.request` (no external deps) and gracefully warns on failure instead of failing the workflow.
- **Insight**: Jira API v2 `PUT /rest/api/2/issue/{key}` treats text fields as simple strings and overwrites them. To append to rich-text fields (which Jira Cloud stores as ADF), use API v3 to read/modify/write the ADF document structure. The ADF append pattern is: access `content[0]["content"]`, append a `hardBreak` node, then append the new text/link node.

### Jira PR link: improved ADF append logic and deep duplicate detection
- **Repo**: ansible/metrics-service
- **Commits**: beefc12 (#362)
- **What happened**: The jira-pr-link ADF append logic from #347 had two issues: (1) Duplicate detection was shallow -- it only checked `content[0]["content"]` items for matching `text` properties, missing URLs stored in `marks[].attrs.href` or in deeply nested ADF structures (e.g., after human editing in Jira). (2) Appending to the first paragraph's inline content (via `hardBreak` + text node) didn't handle edge cases: plain-string field values from the old API v2, or ADF docs where the first content block was not a paragraph. Fixes: a recursive `find_urls(node)` function deep-searches the entire ADF tree for URLs in `href`, `url`, and text-starting-with-http fields. Each new PR link gets its own paragraph node (via `make_link_paragraph()`) appended to `content[]` rather than inlined in the first paragraph. Plain-string legacy values are upgraded to a proper ADF doc with two paragraphs. Error response bodies are now logged for debugging failed PUT requests.
- **Insight**: When appending to Jira ADF fields: (1) use per-link paragraphs instead of inline hardBreak nodes -- paragraphs are more resilient to manual editing in the Jira UI; (2) duplicate detection must deep-search the entire ADF tree, not just the first paragraph, because users may edit the field structure; (3) handle the plain-string legacy case (from API v2 writes) by wrapping it in a new ADF doc.

### Dependabot updates grouped into single PRs (both repos)
- **Repo**: ansible/metrics-utility, ansible/metrics-service
- **Commits**: 0f273ad (m-u #512), bc9beb54 (m-s #376)
- **What happened**: Both repos added `groups: monthly-batch: patterns: ['*']` to all package ecosystems in `.github/dependabot.yml`, batching updates into single PRs instead of individual PRs per dependency. In metrics-utility (m-u #512), the config was also expanded from two ecosystems (github-actions, uv) to four (adding gomod and docker) to cover the Go mock servers and their Dockerfiles. The Dockerfiles were updated to use `mirror.gcr.io/` prefix for Docker Hub images. In metrics-service (m-s #376), the same grouping pattern was applied to the existing github-actions and uv ecosystems. No explicit cooldown block was added in either repo because dependabot's built-in 3-day default is sufficient.
- **Insight**: Grouping dependabot updates into batches (`groups: monthly-batch: patterns: ['*']`) reduces PR noise and review burden. When adding Go-based test tooling (mock servers), remember to add gomod and docker ecosystems to dependabot -- these are easy to forget since they live in `tools/` subdirectories, not the project root.

### Ruff switched from extend-select to explicit select, CI uses locked version
- **Repo**: ansible/metrics-utility
- **Commits**: fe82be1 (#506)
- **What happened**: The ruff lint configuration in `pyproject.toml` was changed from `extend-select` (which adds rules on top of ruff's built-in defaults) to explicit `select` with 20 rule groups (B, C4, C90, E, EXE, F, FLY, FURB, I, ISC, PERF, PIE, PLR, RUF, S, SIM, T10, UP, W), aligned with metrics-service. This prevents ruff's default rule set changes across versions from silently adding new lint failures. The CI workflow was changed from `uvx ruff` (latest version from PyPI) to `uv run ruff` (locked version from uv.lock), ensuring CI uses the same ruff version as development. The ruff pre-commit hook was bumped from v0.15.4 to v0.16.0. A large batch of auto-fixes was applied (UP017/UP006/UP035, SIM118, RUF100, PIE790, ISC004, SIM113, etc.), with manual fixes for B023 (loop variable capture in closures) and DTZ005/DTZ011 (timezone-aware now()). Several auto-fixes were then reverted as overzealous: FLY002 (.join -> f-string), RUF010 (str() -> !s), RUF015 (list()[0] -> next(iter())), PLR1714/FURB171 (in {x} -> ==), SIM103 (if/return -> return not), SIM105 (try/except -> suppress), B006 (mutable default args), DTZ (naive -> aware datetimes), C417/C420/C402 (dict comprehension -> dict.fromkeys). Per-file ignores were configured for `metrics_utility/test/**` (PERF, S106, S310, S311, S603), `metrics_utility/management/commands/*` (E501), and `tools/**` (C901, EXE001, PERF, S104, S311, S602, S603, S607). McCabe max-complexity set to 20, pylint max-statements to 50.
- **Insight**: Use explicit `select` instead of `extend-select` for ruff lint rules -- `extend-select` inherits ruff's default rule set, which changes across ruff versions and can introduce unexpected lint failures after a version bump. When bulk-applying auto-fixes, review each rule category carefully: some "improvements" (like .join() -> f-string, list()[0] -> next(iter()), try/except -> contextlib.suppress) reduce readability in data-processing codebases. Revert them and add to the global ignore list rather than leaving the codebase in a less readable state.

### OpenAPI schema CI must apply Django migrations before drf-spectacular generation
- **Repo**: ansible/metrics-service
- **Commits**: 412bfe6 (#361)
- **What happened**: The `pr-checks.yml` workflow ran `manage.py spectacular` against PostgreSQL without applying migrations first. Some model and serializer code paths hit the DB during schema introspection (e.g., querying for field metadata, resolving FK relationships), producing "relation does not exist" errors. The schema generated against an empty DB differed from the locally-generated committed version (e.g., path parameter types resolved as `string` instead of `integer`). Fix: added "Wait for Postgres" and "Apply Django migrations" steps before the schema generation step, with full Dynaconf database env vars.
- **Insight**: drf-spectacular's schema generation is not purely static -- it can trigger DB queries during introspection (model meta, serializer field resolution). CI workflows that validate the generated schema against committed files must apply migrations first to ensure the database schema matches what the serializer expects. Schema differences between CI and local generation often indicate a missing migration step, not an actual code change.

### Dependabot updates grouped into single monthly PRs (metrics-service)
- See [Dependabot updates grouped into single PRs (both repos)](#dependabot-updates-grouped-into-single-prs-both-repos) above -- m-s #376 consolidated with m-u #512.

### Push-triggered downstream repo sync workflow to ansible-automation-platform
- **Repo**: ansible/metrics-utility
- **Commits**: 82d25fe (#563)
- **Also**: ansible/metrics-service — cb101c6 (#416), an essentially identical `.github/workflows/repo-sync.yaml` mirroring `devel` to `ansible-automation-platform/metrics-service`. Same org-standard template, same org secret/variable, same generic `TARGET_REPO: ${{ github.event.repository.name }}` parameterization (so the file is repo-agnostic), same hardening.
- **What happened**: A new `.github/workflows/repo-sync.yaml` mirrors `devel` from `ansible/metrics-utility` to `ansible-automation-platform/metrics-utility` on every push to `devel`, supplementing (not replacing) the existing hourly scheduled sync in `ansible-automation-platform/cicd-ops` so merges mirror downstream immediately. It follows the org-standard caller template from `ansible/ansible-cicd`'s `i-want-it-now.yaml`: it mints a scoped GitHub App token via `actions/create-github-app-token@v2` (using org secret `ANSIBLE_CICD_BOT_ORG_RW_TOKEN_PRIVATE_KEY` and org var `ANSIBLE_CICD_BOT_ORG_RW_TOKEN_APP_ID`, restricted to the target org/repo), derives the bot's git identity from the app slug + user id, then clones the source single-branch with the run's `github.token` and pushes `HEAD:devel` downstream with the app token. Hardened with `permissions: contents: read`, a `concurrency` group per ref with `cancel-in-progress`, a 10-minute timeout, and an `always()` cleanup step.
- **Insight**: A push-triggered mirror gives immediate downstream propagation on top of a slower scheduled fallback; using a scoped GitHub App token (minted per-run, restricted to the single target repo) rather than a broad PAT is the org-standard way to grant cross-org write, and separating the read (source clone with `github.token`) from the write (downstream push with the app token) keeps each credential minimally scoped. Because the workflow parameterizes the target off `github.event.repository.name`, the same file drops into both metrics-utility and metrics-service unchanged.

### AWX schema workflow pinned to Python 3.14 because AWX's hiredis breaks on 3.15
- **Repo**: ansible/metrics-utility
- **Commits**: 53df431 (#629)
- **What happened**: The scheduled `awx-schema.yml` run failed installing AWX's requirements once `python-version-file: "pyproject.toml"` resolved to Python 3.15.1: `hiredis==3.2.1` still calls `SourceFileLoader.load_module()`, which 3.15 removed. The `setup-python` step now uses `python-version: "3.14"`, with a comment marking it as a temporary override to drop once AWX ships a compatible hiredis.
- **Insight**: A workflow that installs another project's pinned requirements should not float on our own `requires-python`. Their pins lag new Python releases, so pin the interpreter there and leave a comment saying when to remove the pin. This is the same class of problem as the backports-zstd filter above.

### Upstream-only workflows skipped in the downstream mirror, stable-2.x PR automation kept
- **Repo**: ansible/metrics-utility
- **Commits**: f1ca333 (#630)
- **What happened**: The `ansible-automation-platform/metrics-utility` mirror inherits every workflow file. #630 adds a job-level `if: github.repository_owner == 'ansible'` to AWX schema extraction (both `extract-schema` and `push-branch`), PyPI publishing, Snyk security scans and SonarCloud. `jira-pr-link.yml` and `schema-review.yml` instead use `github.repository_owner == 'ansible' || startsWith(github.event.pull_request.base.ref, 'stable-2.')`. Downstream maintenance PRs against `stable-2.x` still get Jira linking and schema review, and PRs against the mirrored `devel` are skipped. `pr-checks` was left alone: it already fails loudly on downstream `devel` PRs, which is intentional.
- **Insight**: This extends the per-workflow guards (#561, #586) to every workflow in one pass. Sort workflows by where they are meaningful: canonical-only (publish, schema refresh, secret-backed scans) or also needed on downstream maintenance branches. Gate the second group on the PR base ref, not only on the owner.

### SonarCloud skipped when the token or the coverage artifacts are missing (metrics-utility)
- **Repo**: ansible/metrics-utility
- **Commits**: df2eda3 (#631)
- **What happened**: Port of the metrics-service pattern (m-s #514, earlier #303/#305 above) for fork and downstream PRs, which do not get `CICD_ORG_SONAR_TOKEN_CICD_BOT`. `pytest.yml` sets job env `HAS_SONAR_TOKEN: ${{ secrets.CICD_ORG_SONAR_TOKEN_CICD_BOT != '' }}` and uploads `coverage-report` and `pr_number` only when it is `'true'`. `sonar_checks.yml` (triggered by `workflow_run`) gains a `check_artifacts` job. It lists the triggering run's non-expired artifacts with `gh api repos/.../actions/runs/$RUN_ID/artifacts` and outputs `artifacts_available` only if both names are present. `sonarcloud` `needs:` it and runs only when that output is true, and the scan step itself is also guarded by `HAS_SONAR_TOKEN`. Landed after #630 because both edit `sonar_checks.yml`.
- **Insight**: In a split producer/consumer workflow pair, guarding the producer is not enough. The `workflow_run` consumer fires anyway, so it must check that the artifacts actually exist before it tries to download them, or it fails on every tokenless PR.

### SonarCloud `workflow_run` job skipped when coverage artifacts are missing (metrics-service origin)
- **Repo**: ansible/metrics-service
- **Commits**: 2c23eaf (#514)
- **What happened**: Successful pytest runs from Dependabot and fork PRs cannot read the Sonar secret, so they upload neither `coverage-report` nor `pr_number` (#303/#305). The `workflow_run`-triggered `sonar_checks.yml` still started and failed while downloading the coverage artifact. A `check_artifacts` job now carries the old `conclusion == 'success' && event == 'pull_request'` condition, lists the triggering run's non-expired artifacts via `gh api .../actions/runs/$RUN_ID/artifacts`, and outputs `artifacts_available`. `sonarcloud` `needs:` it and runs only when the output is `'true'`. The mechanics are identical to the metrics-utility port, see "SonarCloud skipped when the token or the coverage artifacts are missing (metrics-utility)" above.
- **Insight**: See the metrics-utility entry: the `workflow_run` consumer must check for the producer's artifacts itself.

### Makefile and README switched to the canonical tools/generate-openapi.sh
- **Repo**: ansible/metrics-service
- **Commits**: 42a7f3c (#519)
- **What happened**: Follow-up to "CI OpenAPI drift check now runs the same tools/generate-openapi.sh as developers" (#430). `make generate-openapi-schema` still ran the two `manage.py spectacular` calls inline and skipped the script's manual patches (path-param type fixes, DAB endpoint tweaks), and the README pointed at the make target. The target now runs `bash tools/generate-openapi.sh`, and the README calls the script directly. CI, Make and the docs now use one generator.
- **Insight**: When a generator gains post-processing, every entry point (CI, Makefile, README) must call it, otherwise the one that doesn't produces schema diffs that look like drift.

### Snyk Code scan removed for failing auth, then restored with an explicit missing-token skip
- **Repo**: ansible/metrics-utility
- **Commits**: 18e93f5 (#641), 6034083 (#644)
- **What happened**: `security_scans.yml` (weekly `snyk code test` SAST scan plus `workflow_dispatch`, `continue-on-error: true`) had been failing authentication for a while, so #641 deleted it. A day later #644 put it back: `SNYK_TOKEN` is now an org-level secret for the `ansible` org. The restored workflow is the same scan with some hardening. It sets `permissions: contents: read`, a `concurrency` group and `timeout-minutes: 30`, and computes `HAS_SNYK_TOKEN: ${{ secrets.SNYK_TOKEN != '' }}` at workflow level. When the token is missing, a step emits a `::warning::` and writes a "Snyk Code scan skipped" note to `$GITHUB_STEP_SUMMARY`, and the setup and scan steps are skipped. The job keeps the `github.repository_owner == 'ansible'` guard from #630, so the downstream mirror does not run it.
- **Insight**: A secret-backed scan that has `continue-on-error: true` and a missing or expired token fails quietly on every run until someone deletes it. Check for the secret up front and turn its absence into a visible warning and skip, so the cause shows in the summary rather than as a repeated auth error. This is the same `HAS_*_TOKEN` pattern the SonarCloud workflows use.

### PyPI publishing moved to tag-driven OIDC trusted publishing; token-based weekly job removed
- **Repo**: ansible/metrics-utility
- **Commits**: 693480f (#648), 4099807 (#649), 79f3000 (#650), a58fad6 (#651)
- **What happened**: The old `pypi-release.yml` (#271) built `devel` every Sunday as `MAJOR.MINOR.<today>` and ran `uv publish` with the long-lived `PYPI_API_TOKEN` secret. Four PRs in one day replaced it with `pypi-publish.yaml`. It runs on `release: published`, on the same weekly cron (`0 2 * * 0`), and on `workflow_dispatch` with `tag`, `dry_run` and `environment` (`pypi`/`testpypi`) inputs. (1) #648 added it. The build job takes MAJOR.MINOR from `setup.cfg` (`0.8.0dev` -> `0.8`). The date comes from the tag's `YYYYMMDD` segment, so rebuilding a tag always gives the same version. A tag without a date falls back to the tagged commit's date with a warning, and a scheduled run with no tag builds the default branch with today's UTC date. The job fails if the result is not `^\d+\.\d+\.\d{8}$`, rewrites `setup.cfg`, runs `python -m build`, and checks that both an sdist and a wheel exist. A separate publish job with `id-token: write` uses `pypa/gh-action-pypi-publish` against an environment-scoped `vars.PYPI_INDEX_URL` and fails early if that is unset. Both jobs keep the `repository_owner == 'ansible'` guard, and a non-cancelling `concurrency` group keyed on the tag prevents two publishes of one version. The old workflow was left in place, so the two weekly crons would race for the same version. (2) #649 fixed dispatch: `tag` was required, so a manual run meant to reproduce the weekly build had to name a tag. Passing the would-be version `0.8.20261118` pointed checkout at a nonexistent `refs/tags/...` and failed after three git retries. `tag` is now optional, and leaving it empty builds the default branch through the same code path as the schedule. A new "Resolve target ref" step validates the tag with `git ls-remote --exit-code` before checkout and fails once, listing the five most recent tags. The ref and tag reach checkout and the version step as step outputs. #649 also deleted `pypi-release.yml`. (3) #650 restored it as a manual-only "PyPI Release (manual fallback)" without the cron, as an escape hatch in case trusted publishing had to be bypassed. (4) #651 deleted it again a few hours later: `PYPI_API_TOKEN` is being revoked, so the fallback would just fail at `uv publish` the first time anyone used it. Nothing under `.github/` references the token now. One-time setup outside the repo: `pypi` and `testpypi` GitHub environments, each with `PYPI_INDEX_URL`, and a trusted publisher registered on PyPI for `ansible/metrics-utility` / `pypi-publish.yaml`.
- **Insight**: Derive a release version from its input (the tag's date), not from the day the job runs, so rebuilds are reproducible. Give the scheduled run and the manual run one code path, and validate a requested ref before `actions/checkout` so a typo gives one readable error. When moving to OIDC, retire the token job outright, because a fallback that depends on a secret being revoked is not a fallback.

### Approval-label authorization caller workflow added (pull_request_target, pinned ansible/actions reusable workflow)
- **Repo**: ansible/metrics-service
- **Commits**: f9cc898 (#544)
- **What happened**: AAP-91965, part of the org-wide API change approval process (ANSTRAT-2346). A new `.github/workflows/approval-label-authorization.yml` runs on `pull_request_target` (`opened`, `synchronize`, `reopened`, `labeled`, `unlabeled`). It calls the reusable `ansible/actions/.github/workflows/approval-label-authorization.yml`, pinned to a commit SHA, which checks that whoever applied the `breaking-change-approved` label is authorized. The workflow passes the org GitHub App's `ANSIBLE_ORG_MEMBERS_READ_ONLY_APP_CLIENT_ID` var and `..._PRIVATE_KEY` secret, with permissions `contents: read`, `issues: read`, `pull-requests: write`. It is modelled on AWX #16762. The label/unlabel triggers make the check re-run when the label changes, not only on pushes. `pull_request_target` is what gives fork PRs access to the app secret, so the caller must never check out PR code. m-s #545 (an open test PR) exercises it. This is intentionally service-only: metrics-utility has no REST API and does not use the `breaking-change-approved` label, so it needs no matching caller. metrics-utility #652 is unrelated (splitting privileged PR workflows from PR events) and will not proceed now that the `pull_request_target` exception is enabled.
- **Insight**: Keep the approval-label authorization check in repos that use the label; a missing counterpart in a repo without a REST API is intentional, not cross-repo drift. For repos that do need a check using an org secret on fork PRs, a thin `pull_request_target` caller of a SHA-pinned central workflow keeps privileged logic out of the repo. Label events must be triggers too, or removing the label never re-evaluates.

### CI SQL dump import made fatal with `ON_ERROR_STOP=1`
- **Repo**: ansible/metrics-utility
- **Commits**: 68bed34 (#671)
- **What happened**: Both "Import SQL dump" steps in `pytest.yml` now run `sudo su - postgres -c 'psql -v ON_ERROR_STOP=1'`. The `::error` annotation filter from #577 stays. The trigger was the dump refresh that added the 0215 counter indexes: the seed's `DO $$` block failed on the new unique index and was rolled back, and with a non-fatal import that showed up only as later test failures that pointed elsewhere.
- **Insight**: #577 annotated errors first and left the build green. Once the known errors were fixed, making the import fatal was the next step, and it turns a silent seed rollback into a failure at the step that caused it.

### Live SQL Server CI job runs the generated T-SQL against a real SQL Server 2025 container
- **Repo**: ansible/metrics-utility
- **Commits**: 4aff004 (#675)
- **What happened**: The new `pytest-mssql.yml` runs on push to devel and on PRs. A `setup` job generates a throwaway SA password (`Aa1!` plus `openssl rand -hex 16`) and passes it as a job output. The test job starts `mcr.microsoft.com/mssql/server:2025-latest` as a service, installs `msodbcsql18`/`mssql-tools18` from Microsoft's apt repo, polls `sqlcmd ... 'SELECT 1'` for up to 5 minutes, then runs `uv run --group dev --group mssql pytest test_mssql_live.py`, configured through `MU_MSSQL_LIVE_*` env vars (trusting the self-signed certificate, and creating the database). The test database is created at compatibility level 130, so the SQL Server 2019 technical floor is tested on a 2025 engine (2025 is the supported tech-preview floor). `pyodbc~=5.4` lives in a new `mssql` dependency group. It is test-only, because library consumers pin their own backend (metrics-service pins `mssql-django`). Most of the other new SQL Server tests check query text and CSV output without a database.
- **Insight**: Running at a lower compatibility level covers the older SQL Server floor without a second container, and a per-run generated password means the workflow needs no stored secret.

### API contract CI: oasdiff breaking-change detection (non-blocking) and changelog fragments; spec renamed to openapi.yaml
- **Repo**: ansible/metrics-service
- **Commits**: 24d9053 (#546)
- **What happened**: AAP-97533, follow-on to the approval-label workflow (#544). Four caller workflows use reusable workflows from `ansible/actions`, pinned to commit SHAs: "API: Breaking Change Detection" (`oasdiff-detect-breaking-changes.yml`, on PRs to `devel`/`stable-*` that touch `tools/openapi-schema/openapi.yaml`, also on `labeled`/`unlabeled`, with `fail-on-breaking: false`, so breaking changes are reported but don't fail the PR) and "API: Changelog Fragment Enforcement" (`spec-paths: tools/openapi-schema/openapi.yaml`, `fragment-dir: api_changelog/fragments`, new directory with `.gitkeep`), each with a companion `workflow_run` comment workflow that holds `pull-requests: write` (the fork-safe split: the PR-triggered half only gets read permissions). The generated spec files were renamed `metrics-service.{yaml,json}` -> `openapi.{yaml,json}` per the shared naming convention, and `Makefile`, `tools/generate-openapi.sh`, `pr-checks.yml` (drift check, still running the patch script) and the README were updated. The PR history shows the rename was dropped once (baseline detection compares against the base branch file, which still had the old name) and then put back before merge.
- **Insight**: A breaking-change diff needs the spec at the same path on the base branch; renaming the spec in the same PR leaves this PR, and backports to `stable-*` branches that still use the old name, with no baseline to compare against.

### PR lifecycle label automation ported from ansible/jewel
- **Repo**: ansible/metrics-service
- **Commits**: ea5dbe9 (#578)
- **What happened**: `.github/workflows/pr-labels.yml` (~450 lines of `github-script`) manages the `WIP`, `Ready-for-review`, `fix-ci`, `blocked`, `Review-provided`, `Community` and `Ready-to-merge` labels (Debuggernaut was dropped during review). It runs on PR changes, reviews and CI completion, and only in `ansible/metrics-service` (mirrors skip it). Reviews arrive via a small `pr-review-trigger.yml` stub (`contents: read`), whose `workflow_run` gives the labeler write access even for fork PRs. Review fixes: reviews are paginated before deciding readiness; a DISMISSED review clears an earlier approval; CI counts as passed only when the expected checks (`pr-checks`, `validate`, plus `pytest` on `devel` and the Sonar quality gate when expected) have all reported, so a partial set can't mark a PR ready; when `workflow_run.pull_requests` is empty (e.g. Sonar's nested `workflow_run` on a devel SHA) the PR is looked up by `head_sha`; `Ready-to-merge` also needs GitHub's review decision and no `blocked`/`do-not-merge` label; and org membership uses `getOctokit` from `@actions/github` because `@octokit/rest` is not bundled in `github-script`. `sonar_checks.yml` gets a `run-name: SonarCloud for Pytest run ${{ github.event.workflow_run.id }}`, so the labeler can tell which Pytest run (and so which PR) a Sonar run belongs to instead of guessing from the default branch. Ready-to-merge can notify Slack via `SLACK_WEBHOOK_URL`, falling back to `SLACK_BOT_TOKEN` + `SLACK_CHANNEL`. It only labels and never merges.
- **Insight**: Label automation driven by CI must wait for a known set of required checks, not just "everything reported so far is green". `workflow_run` events from nested or fork runs often have an empty `pull_requests`, so resolve the PR from the head SHA.

### PR label membership lookup moved to the read-only org-members App; a wildcard CODEOWNERS rule lasted one day
- **Repo**: ansible/metrics-service
- **Commits**: 5cbe0eb (#656), 821546a (#658), abbf2e6 (#662)
- **What happened**: Follow-ups to the jewel-style label automation (#578). #656: `pr-labels.yml` failed on #655 because the CI/CD App installation (`ANSIBLE_CICD_BOT_ORG_RW_TOKEN_*`) rejected the `permission-members: read` request. The org-membership lookup now mints its token from the dedicated `ANSIBLE_ORG_MEMBERS_READ_ONLY_APP_CLIENT_ID` / `..._PRIVATE_KEY` App, the one the approval-label authorization workflow (#544) already used, with `actions/create-github-app-token` bumped to the SHA-pinned v3.2.0 that takes `client-id` instead of `app-id`. Label writes still use the repository token. The PR notes that rerunning the failed job does not test the fix, because a rerun uses the workflow file from the original run; it needs a fresh PR event. #658 added a one-line `.github/CODEOWNERS` (`* @ansible/aap-metrics-write`) so GitHub requests the team on every ready-for-review PR, without requiring code-owner approval. #662 deleted it the next day: a team-wide wildcard pings every member on every PR push, not only the PRs they review. Narrower path rules for a smaller group were left as a possible follow-up.
- **Insight**: Request a GitHub App token from the App whose installation actually grants the permission you need, and reuse a least-privilege App another workflow already proves works. A `*` CODEOWNERS rule pointing at a whole team turns every push into notifications for everyone.

### OpenAPI generator no longer synthesizes `/api/v1/feature_flags_state/`
- **Repo**: ansible/metrics-service
- **Commits**: ddca16a (#663)
- **What happened**: `tools/generate-openapi.sh` had post-processing blocks (one for JSON, one for YAML) that inserted a hand-written `feature_flags_state_retrieve` operation when the route was missing, because older DAB versions did not expose it on every environment. The YAML block inserted it at a text anchor (`/api/v1/organizations/`) and only printed a warning if the anchor was missing. DAB on devel, 2.6 and 2.7 now documents the legacy route itself, so both blocks were removed and the remaining fixes renumbered. Regenerating produced no schema diff.
- **Insight**: Hand-written schema patches for upstream gaps should check whether the gap still exists and be deleted once upstream fills it. If regeneration is byte-identical without the patch, it was dead.

## Superseded / Semi-Obsolete

### CI surfaces psql import errors as GitHub annotations without failing the job  [SUPERSEDED by #671: import is now fatal with ON_ERROR_STOP=1]
- **Repo**: ansible/metrics-utility
- **Commits**: 1ae5840 (#577)
- **What happened**: Both "Import SQL dump" steps in `pytest.yml` pipe `cat tools/docker/{roles,latest,...}.sql | sudo su - postgres -c psql`, which never set `ON_ERROR_STOP`, so errors (like the duplicate `CREATE FUNCTION ... already exists` from `functions.sql` after the AWX-dumped helpers landed in `latest.sql`) scrolled past invisibly. psql's stderr is now routed through a process substitution, `2> >(while IFS= read -r line; do if [[ "$line" == ERROR:* ]]; then echo "::error title=PostgreSQL import::$line"; else echo "$line" >&2; fi; done)`, turning each `ERROR:` line into a workflow annotation while everything else passes through. Explicitly "without making them fatal". The first CI run of the PR showed the duplicate-function errors; the second commit deleted `functions.sql` to fix them (see database_and_migrations.md).
- **Insight**: For a fixture import that has historically tolerated errors, annotate rather than fail first -- `::error` workflow commands make the errors visible on the PR summary without turning a long-silent problem into a red build before you have fixed it.
- **Superseded**: 68bed34 (#671) added `-v ON_ERROR_STOP=1` to both import steps, so import errors now fail the job. The annotation filter is kept.

### Automated dependency sync system with GitHub Actions + pre-commit
- **Repo**: ansible/metrics-service
- **Commits**: f848024 (#24), e5eba36 (#30)
- **What happened**: A `sync-requirements.sh` script was added that uses `uv export` and `uv pip compile` to generate `requirements-pinned.txt`, `dev-requirements.txt`, and `requirements-build.txt` from `uv.lock`. A GitHub Actions workflow (`sync-requirements.yml`) runs this on push to devel (auto-committing changes) and on PRs (failing if files are out of sync). A pre-commit hook was also added to auto-sync locally. In e5eba36, the workflow needed `permissions: contents: write` and `pull-requests: write` added because the default permissions were insufficient.
- **Insight**: The sync-requirements system bridges the gap between uv (development) and Konflux (pip-based builds). The CI workflow has two modes: on push it auto-commits updated requirements, on PRs it fails if they're out of sync. The follow-up permissions fix (e5eba36) is a common pattern -- GitHub Actions workflows with write operations need explicit permissions that aren't obvious until the workflow fails.
- **Superseded**: The script, workflow and pre-commit hook were deleted in 531b608 (#129) when the Dockerfile switched to installing from `pyproject.toml`.

### Super-linter DEFAULT_BRANCH changed from main to devel, VALIDATE_ALL_CODEBASE set to false
- **Repo**: ansible/metrics-utility
- **Commits**: 6163cae (#38)
- **What happened**: `DEFAULT_BRANCH` was changed from `"main"` to `"devel"` in the super-linter config to match the actual default branch. `VALIDATE_ALL_CODEBASE` was hardcoded to `false` (previously it used `${{ inputs.validate-all }}`), so the linter only checks changed files in PRs rather than the entire codebase.
- **Insight**: The repo's default branch is `devel`, not `main` -- the super-linter must be told this so it only diffs against the correct base. Validating only changed files (not the full codebase) avoids CI failures from pre-existing lint issues in untouched code.
- **Superseded**: super-linter was replaced by uv+ruff in 243428e (#49) / 599fb17 (#59).

### Initial CI: super-linter with many validators disabled
- **Repo**: ansible/metrics-utility
- **Commits**: fe07c0e (#21)
- **What happened**: The first CI workflow added GitHub's super-linter (v4) for static analysis, but disabled many validators: `VALIDATE_GITHUB_ACTIONS`, `VALIDATE_MARKDOWN`, `VALIDATE_PYTHON_MYPY`, `VALIDATE_PYTHON_FLAKE8`, `VALIDATE_NATURAL_LANGUAGE`. A pytest step was added but commented out (`# pytest -s -v tests/`). The workflow also uses jscpd for copy-paste detection with a 5% threshold.
- **Insight**: The initial CI was scaffolding -- disabled validators and commented-out tests indicate the codebase was not yet lint-clean, but the workflow was set up early for incremental adoption.
- **Superseded**: super-linter was replaced by uv+ruff in 243428e (#49) / 599fb17 (#59); see "CI migrated from super-linter to uv+ruff" above.

### PR target glob `stable-*` for metrics-utility
- **Repo**: ansible/metrics-utility
- **Commits**: ba7ad32 (#458)
- The original check accepted any `stable-*` base branch, reasoning that m-u's branch naming differed from metrics-service's `stable-2.*`. Narrowed to `stable-2.*` in af2d1ac (#594), so the repos now use the same glob.

### CI SQL schema requires pre-created functions (`functions.sql`)
- **Repo**: ansible/metrics-utility
- **Commits**: 7d148b9 (#300)
- `tools/docker/functions.sql` was added to pre-create `metrics_utility_is_valid_json` / `metrics_utility_parse_yaml_field` for the no-write-access CI DB after a fresh `latest.sql` dump lacked them. Deleted in 1ae5840 (#577): AWX now creates these functions in its own migration (awx#16458), so any post-migration dump already contains them and the extra file only caused "already exists" errors. The general lesson (runtime-created objects must be in schema init for read-only CI) still holds.

### pytest workflow was disabled in this batch (m-s)
- **Repo**: ansible/metrics-service
- Moved to `future-workflow/` directory in commit 5b12d74, then restored in cb58dc0 (#11). It is now actively running in `.github/workflows/pytest.yml`.

### SonarCloud integration in pytest workflow (m-s)
- **Repo**: ansible/metrics-service
- SonarCloud reporting was removed from the pytest workflow in 8481170 (#17), then partially re-added in c4add8a (#134) for push events only. The full PR-based scan now lives in `sonar_checks.yml` via `workflow_run`.

### SonarCloud PR validation via commits/{sha}/pulls API (m-s)
- **Repo**: ansible/metrics-service
- The `commits/{sha}/pulls` approach from 8ba3c14 (#101) was replaced in c4add8a (#134) with direct branch/SHA/repo matching. The old API was unreliable due to GitHub's eventual consistency -- recently pushed commits sometimes returned empty PR lists, causing false validation failures.

### Renovate cron wildcard-minute prevention PR check (reverted)
- **Repo**: ansible/metrics-service
- **Commits**: 7e78597 (#281), reverted by 425138c (#341)
- **What happened**: The Renovate config's Tekton schedule had `"* */12 * * 1-5"` -- wildcard minute was treated as "every minute during matching hours" by standard cron rules. PR #281 fixed to `"0 */12 * * 1-5"` and added a PR check to prevent wildcard minutes. However, Renovate's cron format is non-standard: it requires `*` for the minutes field and doesn't support minute granularity. The specific-minute fix broke the config entirely, causing Renovate to reject the schedule. PR #341 reverted the schedule to `"* */12 * * 1-5"` and flipped the PR check to enforce wildcard minutes instead (the opposite direction). **Lesson**: Renovate cron != system cron; always check the tool's own cron documentation.
- **Insight**: The PR check itself survived the revert (now enforcing the correct constraint), but the original insight was wrong -- Renovate intentionally requires wildcard minutes.
