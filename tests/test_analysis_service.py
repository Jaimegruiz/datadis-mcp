"""Tests for services/analysis_service.py."""
from __future__ import annotations

from unittest.mock import AsyncMock

import pytest

from exceptions import DatadisNotFoundError
from models.consumption import ConsumptionRecord, ConsumptionResponse
from models.contract import Contract, ContractResponse
from models.distributors import DistributorExistence, DistributorsResponse
from models.max_power import MaxPowerRecord, MaxPowerResponse
from models.supply import SuppliesResponse, Supply
from services.analysis_service import AnalysisService, _trend_label
from services.energy_service import EnergyService

# ── Shared fixtures ───────────────────────────────────────────────────────────

_CUPS = "ES0021000123456789AB"
_DIST = "0023"


def _make_supply(cups: str = _CUPS, distributor_code: str = _DIST) -> Supply:
    return Supply.model_validate(
        {
            "cups": cups,
            "address": "Calle Mayor 1",
            "postalCode": "28001",
            "province": "Madrid",
            "municipality": "Madrid",
            "distributor": "ENDESA",
            "distributorCode": distributor_code,
            "pointType": 5,
        }
    )


def _make_contract() -> ContractResponse:
    c = Contract.model_validate(
        {
            "cups": _CUPS,
            "distributor": "ENDESA",
            "marketer": "Comercializadora Test",
            "accessFare": "2.0TD",
            "contractedPowerkW": [4.6, 4.6, 4.6],
            "startDate": "2020/01/01",
        }
    )
    return ContractResponse(contract=[c])


def _make_consumption_response(values: list[float]) -> ConsumptionResponse:
    records = [
        ConsumptionRecord.model_validate(
            {"date": f"2024/01/{i+1:02d}", "time": "01:00", "consumptionKWh": v}
        )
        for i, v in enumerate(values)
    ]
    return ConsumptionResponse(time_curve=records)


def _make_max_power_response(peak: float) -> MaxPowerResponse:
    r = MaxPowerRecord.model_validate(
        {"date": "2024/01", "time": "10:00", "maxPower": peak, "period": "P1"}
    )
    return MaxPowerResponse(max_power=[r])


@pytest.fixture
def mock_energy(monkeypatch: pytest.MonkeyPatch) -> AsyncMock:
    energy = AsyncMock(spec=EnergyService)
    energy.get_supplies.return_value = SuppliesResponse(supplies=[_make_supply()])
    energy.get_contract.return_value = _make_contract()
    energy.get_consumption.return_value = _make_consumption_response(
        [1.0, 2.0, 3.0, 4.0, 5.0, 100.0]  # last value is an anomaly
    )
    energy.get_max_power.return_value = _make_max_power_response(peak=3.5)
    energy.get_distributors.return_value = DistributorsResponse(
        dist_existence_user=DistributorExistence(distributor_codes=[_DIST])
    )
    return energy


@pytest.fixture
def analysis(mock_energy: AsyncMock) -> AnalysisService:
    return AnalysisService(mock_energy)


# ── get_supply_overview ───────────────────────────────────────────────────────

class TestGetSupplyOverview:
    async def test_returns_overview_dict(self, analysis: AnalysisService) -> None:
        result = await analysis.get_supply_overview(cups=_CUPS)
        assert result["cups"] == _CUPS
        assert result["distributor_code"] == _DIST
        assert result["contract"]["marketer"] == "Comercializadora Test"

    async def test_raises_when_cups_not_found(self, analysis: AnalysisService) -> None:
        with pytest.raises(DatadisNotFoundError):
            await analysis.get_supply_overview(cups="ES_NONEXISTENT")

    async def test_contract_has_self_consumption_false(
        self, analysis: AnalysisService
    ) -> None:
        result = await analysis.get_supply_overview(cups=_CUPS)
        assert result["contract"]["has_self_consumption"] is False


# ── get_energy_profile ────────────────────────────────────────────────────────

class TestGetEnergyProfile:
    async def test_returns_stats(self, analysis: AnalysisService) -> None:
        result = await analysis.get_energy_profile(
            cups=_CUPS, distributor_code=_DIST,
            start_date="2024/01", end_date="2024/01",
        )
        assert result["total_kwh"] == pytest.approx(115.0)
        assert result["record_count"] == 6
        assert result["max_kwh"] == 100.0
        assert result["min_kwh"] == 1.0

    async def test_empty_consumption_returns_zeros(
        self, analysis: AnalysisService, mock_energy: AsyncMock
    ) -> None:
        mock_energy.get_consumption.return_value = ConsumptionResponse(time_curve=[])
        result = await analysis.get_energy_profile(
            cups=_CUPS, distributor_code=_DIST,
            start_date="2024/01", end_date="2024/01",
        )
        assert result["total_kwh"] == 0.0
        assert result["record_count"] == 0

    async def test_std_dev_is_positive_for_varying_data(
        self, analysis: AnalysisService
    ) -> None:
        result = await analysis.get_energy_profile(
            cups=_CUPS, distributor_code=_DIST,
            start_date="2024/01", end_date="2024/01",
        )
        assert result["std_dev_kwh"] > 0


# ── compare_periods ───────────────────────────────────────────────────────────

class TestComparePeriods:
    async def test_returns_comparison_dict(
        self, analysis: AnalysisService, mock_energy: AsyncMock
    ) -> None:
        # current: 115 kWh, previous: 10 kWh
        mock_energy.get_consumption.side_effect = [
            _make_consumption_response([115.0]),
            _make_consumption_response([10.0]),
        ]
        result = await analysis.compare_periods(
            cups=_CUPS, distributor_code=_DIST,
            current_start="2025/01", current_end="2025/01",
            previous_start="2024/01", previous_end="2024/01",
        )
        assert result["current_period"]["total_kwh"] == pytest.approx(115.0)
        assert result["previous_period"]["total_kwh"] == pytest.approx(10.0)
        assert result["delta_kwh"] == pytest.approx(105.0)
        assert result["variation_pct"] == pytest.approx(1050.0)

    async def test_variation_none_when_previous_zero(
        self, analysis: AnalysisService, mock_energy: AsyncMock
    ) -> None:
        mock_energy.get_consumption.side_effect = [
            _make_consumption_response([50.0]),
            _make_consumption_response([0.0]),
        ]
        result = await analysis.compare_periods(
            cups=_CUPS, distributor_code=_DIST,
            current_start="2025/01", current_end="2025/01",
            previous_start="2024/01", previous_end="2024/01",
        )
        assert result["variation_pct"] is None
        assert result["trend"] == "unknown"


# ── detect_anomalies ──────────────────────────────────────────────────────────

class TestDetectAnomalies:
    async def test_detects_spike(self, analysis: AnalysisService) -> None:
        # values: [1,2,3,4,5,100] — 100 is a clear spike
        result = await analysis.detect_anomalies(
            cups=_CUPS, distributor_code=_DIST,
            start_date="2024/01", end_date="2024/01",
            threshold_sigma=1.5,
        )
        assert result["anomaly_count"] >= 1
        top = result["anomalies"][0]
        assert top["consumption_kwh"] == pytest.approx(100.0)
        assert top["z_score"] > 1.5

    async def test_returns_message_when_too_few_records(
        self, analysis: AnalysisService, mock_energy: AsyncMock
    ) -> None:
        mock_energy.get_consumption.return_value = _make_consumption_response([1.0])
        result = await analysis.detect_anomalies(
            cups=_CUPS, distributor_code=_DIST,
            start_date="2024/01", end_date="2024/01",
        )
        assert result["anomaly_count"] == 0
        assert "message" in result

    async def test_anomaly_pct_computed_correctly(
        self, analysis: AnalysisService
    ) -> None:
        result = await analysis.detect_anomalies(
            cups=_CUPS, distributor_code=_DIST,
            start_date="2024/01", end_date="2024/01",
            threshold_sigma=1.5,
        )
        expected_pct = result["anomaly_count"] / 6 * 100
        assert result["anomaly_pct"] == pytest.approx(expected_pct, abs=0.1)


# ── self-consumption ──────────────────────────────────────────────────────────

class TestGetSelfConsumptionAnalysis:
    async def test_no_data_flag_when_no_generation(
        self, analysis: AnalysisService
    ) -> None:
        result = await analysis.get_self_consumption_analysis(
            cups=_CUPS, distributor_code=_DIST,
            start_date="2024/01", end_date="2024/01",
        )
        assert result["has_self_consumption_data"] is False
        assert result["self_consumption_ratio_pct"] is None

    async def test_computes_ratios_when_data_present(
        self, analysis: AnalysisService, mock_energy: AsyncMock
    ) -> None:
        records = [
            ConsumptionRecord.model_validate({
                "date": "2024/01/01",
                "time": "01:00",
                "consumptionKWh": 1.0,
                "generationEnergyKWh": 4.0,
                "selfConsumptionEnergyKWh": 3.0,
                "surplusEnergyKWh": 1.0,
            })
        ]
        mock_energy.get_consumption.return_value = ConsumptionResponse(time_curve=records)
        result = await analysis.get_self_consumption_analysis(
            cups=_CUPS, distributor_code=_DIST,
            start_date="2024/01", end_date="2024/01",
        )
        assert result["has_self_consumption_data"] is True
        assert result["self_consumption_ratio_pct"] == pytest.approx(75.0)


# ── executive_energy_report ───────────────────────────────────────────────────

class TestExecutiveEnergyReport:
    async def test_returns_full_report_structure(
        self, analysis: AnalysisService
    ) -> None:
        result = await analysis.executive_energy_report(cups=_CUPS, year="2024")
        assert "cups" in result
        assert "year" in result
        assert "overview" in result
        assert "energy_profile" in result
        assert "max_power" in result
        assert "recommendations" in result
        assert isinstance(result["recommendations"], list)
        assert len(result["recommendations"]) >= 1

    async def test_year_field_matches_input(
        self, analysis: AnalysisService
    ) -> None:
        result = await analysis.executive_energy_report(cups=_CUPS, year="2023")
        assert result["year"] == "2023"


# ── Helpers ───────────────────────────────────────────────────────────────────

class TestTrendLabel:
    def test_significant_increase(self) -> None:
        assert _trend_label(15.0) == "significant_increase"

    def test_slight_increase(self) -> None:
        assert _trend_label(5.0) == "slight_increase"

    def test_slight_decrease(self) -> None:
        assert _trend_label(-5.0) == "slight_decrease"

    def test_significant_decrease(self) -> None:
        assert _trend_label(-15.0) == "significant_decrease"

    def test_unknown_when_none(self) -> None:
        assert _trend_label(None) == "unknown"
