"""Tests for Pydantic v2 domain models — validation and computed properties."""
from __future__ import annotations

import pytest

from models import (
    ConsumptionRecord,
    ConsumptionResponse,
    Contract,
    ContractResponse,
    DistributorsResponse,
    Group,
    MaxPowerRecord,
    MaxPowerResponse,
    MeasurementType,
    ReactiveEnergyData,
    ReactiveEnergyRecord,
    ReactiveResponse,
    SuppliesResponse,
    Supply,
)

# ── Supply ─────────────────────────────────────────────────────────────────────

class TestSupplyModel:
    def test_validates_from_camel_case_api_response(self) -> None:
        data = {
            "cups": "ES0021000000000000AA",
            "address": "Calle Mayor 1",
            "postalCode": "28001",
            "province": "Madrid",
            "municipality": "Madrid",
            "distributor": "Iberdrola",
            "distributorCode": "0021",
            "pointType": 5,
        }
        supply = Supply.model_validate(data)
        assert supply.cups == "ES0021000000000000AA"
        assert supply.distributor_code == "0021"
        assert supply.point_type == 5

    def test_validates_using_python_names(self) -> None:
        supply = Supply(
            cups="ES0021000000000000AA",
            distributor_code="0021",
            point_type=5,
        )
        assert supply.cups == "ES0021000000000000AA"

    def test_optional_dates_default_to_none(self) -> None:
        supply = Supply(cups="ES0021000000000000AA")
        assert supply.valid_date_from is None
        assert supply.valid_date_to is None

    def test_supplies_response_has_errors_property(self) -> None:
        response = SuppliesResponse.model_validate(
            {
                "supplies": [],
                "distributorError": [{"distributorCode": "0021", "error": "Timeout"}],
            }
        )
        assert response.has_errors is True

    def test_supplies_response_no_errors(self) -> None:
        response = SuppliesResponse.model_validate(
            {"supplies": [], "distributorError": []}
        )
        assert response.has_errors is False


# ── Contract ───────────────────────────────────────────────────────────────────

class TestContractModel:
    def test_validates_from_api_response(self) -> None:
        data = {
            "contract": [
                {
                    "cups": "ES0021000000000000AA",
                    "distributor": "Iberdrola",
                    "marketer": "Holaluz",
                    "accessFare": "2.0TD",
                    "contractedPowerkW": [3.45, 3.45],
                    "startDate": "2020/01/01",
                }
            ],
            "distributorError": [],
        }
        response = ContractResponse.model_validate(data)
        assert response.first is not None
        assert response.first.marketer == "Holaluz"
        assert response.first.contracted_power_kw == [3.45, 3.45]

    def test_first_returns_none_on_empty_list(self) -> None:
        response = ContractResponse.model_validate(
            {"contract": [], "distributorError": []}
        )
        assert response.first is None

    def test_has_self_consumption_false_without_cau(self) -> None:
        contract = Contract(cups="ES0021000000000000AA")
        assert contract.has_self_consumption is False

    def test_has_self_consumption_true_with_cau(self) -> None:
        contract = Contract(cups="ES0021000000000000AA", cau="ES0021CAU0001")
        assert contract.has_self_consumption is True


# ── Consumption ────────────────────────────────────────────────────────────────

class TestConsumptionModel:
    def test_validates_record_from_api(self) -> None:
        record = ConsumptionRecord.model_validate(
            {
                "date": "2024/01/15",
                "time": "01:00",
                "consumptionKWh": 0.350,
                "obtainMethod": "R",
            }
        )
        assert record.consumption_kwh == pytest.approx(0.350)
        assert record.is_real is True
        assert record.datetime_str == "2024/01/15 01:00"

    def test_estimated_record_is_not_real(self) -> None:
        record = ConsumptionRecord.model_validate(
            {"date": "2024/01/15", "time": "01:00", "consumptionKWh": 0.0, "obtainMethod": "E"}
        )
        assert record.is_real is False

    def test_total_kwh_sums_all_records(self) -> None:
        response = ConsumptionResponse.model_validate(
            {
                "timeCurve": [
                    {"date": "2024/01/01", "time": "01:00", "consumptionKWh": 1.0},
                    {"date": "2024/01/01", "time": "02:00", "consumptionKWh": 2.0},
                ],
                "distributorError": [],
            }
        )
        assert response.total_kwh == pytest.approx(3.0)
        assert response.record_count == 2

    def test_measurement_type_enum(self) -> None:
        assert MeasurementType.HOURLY == 0
        assert MeasurementType.QUARTER_HOURLY == 1


# ── MaxPower ───────────────────────────────────────────────────────────────────

class TestMaxPowerModel:
    def test_validates_record_from_api(self) -> None:
        record = MaxPowerRecord.model_validate(
            {"date": "2024/01/01", "time": "12:00", "maxPower": 5.5, "period": "P1"}
        )
        assert record.max_power == pytest.approx(5.5)
        assert record.period == "P1"

    def test_peak_power_returns_max(self) -> None:
        response = MaxPowerResponse.model_validate(
            {
                "maxPower": [
                    {"date": "2024/01/01", "time": "12:00", "maxPower": 3.2},
                    {"date": "2024/01/02", "time": "11:00", "maxPower": 5.5},
                    {"date": "2024/01/03", "time": "13:00", "maxPower": 4.1},
                ],
                "distributorError": [],
            }
        )
        assert response.peak_power == pytest.approx(5.5)

    def test_peak_power_none_on_empty(self) -> None:
        response = MaxPowerResponse.model_validate(
            {"maxPower": [], "distributorError": []}
        )
        assert response.peak_power is None


# ── Reactive ───────────────────────────────────────────────────────────────────

class TestReactiveModel:
    def test_record_total_sums_non_null_periods(self) -> None:
        record = ReactiveEnergyRecord.model_validate(
            {
                "date": "2024/01/01",
                "energy_p1": 10.0,
                "energy_p2": 5.0,
                "energy_p3": None,
                "energy_p4": None,
                "energy_p5": None,
                "energy_p6": None,
            }
        )
        assert record.total == pytest.approx(15.0)

    def test_reactive_energy_data_total(self) -> None:
        data = ReactiveEnergyData.model_validate(
            {
                "cups": "ES0021000000000000AA",
                "energy": [
                    {"date": "2024/01/01", "energy_p1": 10.0, "energy_p2": 5.0},
                    {"date": "2024/01/02", "energy_p1": 8.0},
                ],
            }
        )
        assert data.total_kwh == pytest.approx(23.0)

    def test_reactive_response_none_energy(self) -> None:
        response = ReactiveResponse.model_validate(
            {"reactiveEnergy": None, "distributorError": []}
        )
        assert response.reactive_energy is None
        assert response.has_errors is False


# ── Distributors ───────────────────────────────────────────────────────────────

class TestDistributorsModel:
    def test_codes_shorthand(self) -> None:
        response = DistributorsResponse.model_validate(
            {
                "distExistenceUser": {"distributorCodes": ["0021", "0031"]},
                "distributorError": [],
            }
        )
        assert response.codes == ["0021", "0031"]

    def test_empty_distributors_response(self) -> None:
        response = DistributorsResponse.model_validate(
            {"distExistenceUser": {"distributorCodes": []}, "distributorError": []}
        )
        assert response.codes == []
        assert response.has_errors is False


# ── Groups ─────────────────────────────────────────────────────────────────────

class TestGroupModel:
    def test_validates_from_api(self) -> None:
        group = Group.model_validate({"name": "My Group", "description": "Test"})
        assert group.name == "My Group"

    def test_defaults_to_empty_strings(self) -> None:
        group = Group.model_validate({})
        assert group.name == ""
        assert group.description == ""


# ── Exceptions ─────────────────────────────────────────────────────────────────

class TestExceptions:
    def test_to_dict_format(self) -> None:
        from exceptions import DatadisAuthError

        err = DatadisAuthError("Bad credentials")
        d = err.to_dict()
        assert d["success"] is False
        assert d["source"] == "datadis"
        assert d["error_code"] == "401"
        assert "Bad credentials" in d["message"]

    def test_rate_limit_has_retry_after(self) -> None:
        from exceptions import DatadisRateLimitError

        err = DatadisRateLimitError(retry_after=60)
        assert err.retry_after == 60
        assert err.status_code == 429

    def test_error_without_status_code(self) -> None:
        from exceptions import DatadisTimeoutError

        err = DatadisTimeoutError()
        d = err.to_dict()
        assert d["error_code"] == "unknown"
