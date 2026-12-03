from app.exceptions import REIQError
from app.schemas import MaintenanceRequestAnalysis
from app.services.triage_analyzer import analyze_maintenance_request
from maintenance_analyser import (
    AnalysisError,
    MaintenanceAnalysis,
    analyze_maintenance_request as legacy_analyzer,
)


def test_legacy_module_reexports_shared_implementation() -> None:
    assert AnalysisError is REIQError
    assert MaintenanceAnalysis is MaintenanceRequestAnalysis
    assert legacy_analyzer is analyze_maintenance_request
