"""Service layer for Data Quality Audit & Warehouse Lineage."""

from __future__ import annotations

from backend.app.domain.constants import DATASET_PROVENANCE_NOTE, TEAM_MEDAL_DEDUP_RULE
from backend.app.domain.schemas import (
    ColumnProfileRow,
    DataQualityRuleRow,
    MissingnessDecadeRow,
    QualityAuditResponse,
)
from backend.app.repositories.base import AnalyticsRepository


class QualityService:
    def __init__(self, repo: AnalyticsRepository) -> None:
        self._repo = repo

    def get_audit(self) -> QualityAuditResponse:
        counts = self._repo.get_warehouse_counts()
        raw = self._repo.get_quality_audit()
        rules = [
            DataQualityRuleRow(
                audit_id=int(r["AuditID"]),
                rule_code=str(r["RuleCode"]),
                rule_category=str(r["RuleCategory"]),
                column_name=str(r["ColumnName"]),
                scope_label=str(r["ScopeLabel"]),
                rule_description=str(r["RuleDescription"]),
                affected_row_count=int(r["AffectedRowCount"]),
                scope_total_rows=int(r["ScopeTotalRows"]),
                affected_pct=float(r["AffectedPct"]),
                action_taken=str(r["ActionTaken"]),
            )
            for r in raw["rules"]
        ]
        profiles = [
            ColumnProfileRow(
                scope_label=str(p["ScopeLabel"]),
                column_name=str(p["ColumnName"]),
                data_type_expected=str(p["DataTypeExpected"]),
                total_rows=int(p["TotalRows"]),
                null_count=int(p["NullCount"]),
                null_pct=float(p["NullPct"]),
                distinct_count=int(p["DistinctCount"]),
                min_value=str(p["MinValue"]) if p["MinValue"] is not None else None,
                max_value=str(p["MaxValue"]) if p["MaxValue"] is not None else None,
            )
            for p in raw["column_profiles"]
        ]
        miss = [
            MissingnessDecadeRow(
                sport=str(m["Sport"]),
                decade_label=str(m["DecadeLabel"]),
                decade_start_year=int(m["DecadeStartYear"]),
                in_analysis_scope=bool(m["InAnalysisScope"]),
                total_rows=int(m["TotalRows"]),
                missing_age_pct=float(m["MissingAgePct"]),
                missing_height_pct=float(m["MissingHeightPct"]),
                missing_weight_pct=float(m["MissingWeightPct"]),
            )
            for m in raw["missingness"]
        ]
        return QualityAuditResponse(
            warehouse_counts=counts,
            rules=rules,
            column_profiles=profiles,
            missingness_by_sport_decade=miss,
            provenance_note=DATASET_PROVENANCE_NOTE,
            team_dedup_rule=TEAM_MEDAL_DEDUP_RULE,
        )
