"""Tests for per-incarnation ephemeral classification and with_deleted handling.

Covers the AAP-88193 report-layer defects fixed alongside the mapping-model
deduplicator:

* Defect 1 - a recycled fleet (one canonical host with many short-lived
  incarnations) reports a long total automation span but must be billed as
  ephemeral, not as a single long-lived standard host.
* Defect 4 - deleted ephemeral hosts must be counted consistently: the
  ``with_deleted`` flag governs whether soft-deleted records are included, and
  the ephemeral total / sheet now align with the high-water calculation.

The classification is deliberately frame-agnostic (it only reads columns
present on both raw and deduped frames), so these tests build a minimal frame
directly and call the query method.
"""

import datetime as dt_actual

from unittest.mock import MagicMock, patch

import pandas as pd
import pytest

from metrics_utility.automation_controller_billing.report.report_renewal_guidance import ReportRenewalGuidance


EXTRA_PARAMS = {
    'ephemeral_days': 30,
    'price_per_node': 0.1,
    'report_period': '2025-01-01,2025-06-03',
    'since_date': '2025-01-01',
    'until_date': '2025-06-03',
}


@pytest.fixture
def report_instance(fixed_now):
    """Report instance with datetime.now() pinned to ``fixed_now`` (2025-06-03)."""
    patch_target = 'metrics_utility.automation_controller_billing.report.report_renewal_guidance.datetime'
    with patch(patch_target) as mock_datetime_module:
        mock_datetime_module.datetime.now.return_value = fixed_now
        mock_datetime_module.timedelta = dt_actual.timedelta
        mock_datetime_module.timezone = MagicMock(spec=dt_actual.timezone)
        mock_datetime_module.timezone.utc = dt_actual.UTC

        yield ReportRenewalGuidance(dataframes={'host_metric': pd.DataFrame()}, extra_params=EXTRA_PARAMS)


def _frame(rows):
    """Build a frame with just the columns the classifier reads."""
    df = pd.DataFrame(rows)
    df['first_automation'] = pd.to_datetime(df['first_automation'])
    return df


# All hosts start well before the ephemeral threshold (now - 29 days = 2025-05-05),
# so classification is driven purely by span / incarnations.
SAMPLE_ROWS = [
    # Genuinely long-lived standard host: one incarnation, long span.
    {'hostname': 'stable-prod', 'first_automation': '2025-01-01', 'days_automated': 150, 'deleted_counter': 0, 'deleted': False},
    # Recycled fleet: long total span but 150 short-lived incarnations -> ephemeral (defect 1).
    {'hostname': 'recycled-fleet', 'first_automation': '2025-01-01', 'days_automated': 150, 'deleted_counter': 149, 'deleted': False},
    # Plainly short-lived host: ephemeral the simple way.
    {'hostname': 'short-dev', 'first_automation': '2025-01-01', 'days_automated': 5, 'deleted_counter': 0, 'deleted': False},
    # Deleted short-lived ephemeral host: only counted when with_deleted=True (defect 4).
    {'hostname': 'deleted-ephemeral', 'first_automation': '2025-01-01', 'days_automated': 5, 'deleted_counter': 1, 'deleted': True},
]


def test_recycled_fleet_classified_ephemeral(report_instance):
    """A recycled fleet must not be billed as a long-lived standard host."""
    df = _frame(SAMPLE_ROWS)

    ephemeral = report_instance.df_managed_nodes_query(df, ephemeral=True)
    non_ephemeral = report_instance.df_managed_nodes_query(df, ephemeral=False)

    assert 'recycled-fleet' in ephemeral['hostname'].values
    assert 'recycled-fleet' not in non_ephemeral['hostname'].values
    # The genuinely long-lived host stays standard.
    assert 'stable-prod' in non_ephemeral['hostname'].values
    assert 'stable-prod' not in ephemeral['hostname'].values


def test_ephemeral_and_non_ephemeral_partition_non_deleted(report_instance):
    """ephemeral True/False must partition the non-deleted hosts exactly."""
    df = _frame(SAMPLE_ROWS)

    ephemeral = report_instance.df_managed_nodes_query(df, ephemeral=True)
    non_ephemeral = report_instance.df_managed_nodes_query(df, ephemeral=False)

    assert set(ephemeral['hostname']) == {'recycled-fleet', 'short-dev'}
    assert set(non_ephemeral['hostname']) == {'stable-prod'}
    # Deleted host excluded from both by default.
    assert 'deleted-ephemeral' not in ephemeral['hostname'].values


def test_with_deleted_includes_deleted_ephemeral(report_instance):
    """with_deleted=True brings soft-deleted ephemeral hosts into the count (defect 4)."""
    df = _frame(SAMPLE_ROWS)

    without_deleted = report_instance.df_managed_nodes_query(df, ephemeral=True, with_deleted=False)
    with_deleted = report_instance.df_managed_nodes_query(df, ephemeral=True, with_deleted=True)

    assert 'deleted-ephemeral' not in without_deleted['hostname'].values
    assert 'deleted-ephemeral' in with_deleted['hostname'].values
