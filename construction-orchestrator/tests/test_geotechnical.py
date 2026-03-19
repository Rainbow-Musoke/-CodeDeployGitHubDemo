"""
Tests for the Ground-First Geotechnical Engine.
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from backend.models.soil import (
    SoilProfile, SoilType, FoundationType, RiskLevel, classify_foundation
)
from backend.services.geotechnical import GeotechnicalService


def make_profile(soil_type: SoilType, bearing=150.0, gwt=3.0) -> SoilProfile:
    return SoilProfile(
        site_id="TEST-001",
        soil_type=soil_type,
        bearing_capacity_kpa=bearing,
        groundwater_depth_m=gwt,
    )


class TestSoilClassification:

    def test_swampy_clay_gets_piled_raft(self):
        spec = classify_foundation(make_profile(SoilType.SWAMPY_SOFT_CLAY, bearing=40))
        assert spec.foundation_type == FoundationType.PILED_RAFT
        assert spec.requires_pile_driving is True
        assert spec.requires_dewatering is True

    def test_rocky_terrain_gets_pad_footing(self):
        spec = classify_foundation(make_profile(SoilType.ROCKY_TERRAIN, bearing=3000))
        assert spec.foundation_type == FoundationType.PAD_FOOTING
        assert spec.requires_rock_breaking is True
        assert spec.requires_pile_driving is False

    def test_murram_gets_strip_foundation(self):
        spec = classify_foundation(make_profile(SoilType.STIFF_CLAY_MURRAM, bearing=180))
        assert spec.foundation_type == FoundationType.STRIP_FOUNDATION
        assert spec.requires_dewatering is False
        assert spec.estimated_cost_multiplier == 1.0

    def test_black_cotton_gets_raft_slab(self):
        spec = classify_foundation(make_profile(SoilType.EXPANSIVE_BLACK_COTTON, bearing=80))
        assert spec.foundation_type == FoundationType.RAFT_SLAB
        assert spec.requires_soil_stabilization is True

    def test_high_gwt_adds_dewatering(self):
        spec = classify_foundation(make_profile(SoilType.STIFF_CLAY_MURRAM, gwt=0.5))
        assert spec.requires_dewatering is True

    def test_risk_levels(self):
        assert make_profile(SoilType.SWAMPY_SOFT_CLAY, bearing=40).risk_level == RiskLevel.CRITICAL
        assert make_profile(SoilType.STIFF_CLAY_MURRAM, bearing=200).risk_level == RiskLevel.LOW

    def test_cost_multipliers_ordered(self):
        strip = classify_foundation(make_profile(SoilType.STIFF_CLAY_MURRAM)).estimated_cost_multiplier
        raft  = classify_foundation(make_profile(SoilType.EXPANSIVE_BLACK_COTTON)).estimated_cost_multiplier
        piled = classify_foundation(make_profile(SoilType.SWAMPY_SOFT_CLAY)).estimated_cost_multiplier
        assert strip < raft < piled


class TestFoundationValidation:

    def setup_method(self):
        self.svc = GeotechnicalService()

    def test_matching_foundation_accepted(self):
        profile = make_profile(SoilType.STIFF_CLAY_MURRAM)
        valid, msg = self.svc.validate_foundation_match(profile, "strip_foundation")
        assert valid is True

    def test_upgrade_foundation_accepted(self):
        profile = make_profile(SoilType.STIFF_CLAY_MURRAM)
        valid, msg = self.svc.validate_foundation_match(profile, "raft_slab")
        assert valid is True

    def test_inadequate_foundation_rejected(self):
        profile = make_profile(SoilType.SWAMPY_SOFT_CLAY, bearing=40)
        valid, msg = self.svc.validate_foundation_match(profile, "strip_foundation")
        assert valid is False
        assert "REJECTED" in msg

    def test_analysis_returns_blueprint_action(self):
        profile = make_profile(SoilType.ROCKY_TERRAIN, bearing=3000)
        result = self.svc.analyse_site(profile)
        assert "blueprint_action" in result
        assert "rock-breaking" in result["blueprint_action"].lower()


class TestBoQEngine:

    def test_boq_generates_positive_total(self):
        from backend.services.quantity_surveyor import QuantitySurveyorService
        svc = QuantitySurveyorService()
        boq = svc.generate_boq_from_bim(
            project_id="TEST-001",
            floor_area_m2=100.0,
            number_of_storeys=2,
            building_class="1a_single_dwelling",
            foundation_cost_multiplier=1.0,
        )
        assert boq.total_ugx > 0
        assert boq.subtotal_ugx > 0
        assert len(boq.items) > 5

    def test_dewatering_adds_cost(self):
        from backend.services.quantity_surveyor import QuantitySurveyorService
        svc = QuantitySurveyorService()
        base = svc.generate_boq_from_bim("P1", 100, 1, "1a", 1.0, has_dewatering=False)
        with_dew = svc.generate_boq_from_bim("P2", 100, 1, "1a", 1.0, has_dewatering=True)
        assert with_dew.subtotal_ugx > base.subtotal_ugx

    def test_higher_multiplier_increases_cost(self):
        from backend.services.quantity_surveyor import QuantitySurveyorService
        svc = QuantitySurveyorService()
        cheap = svc.generate_boq_from_bim("P1", 100, 1, "1a", foundation_cost_multiplier=1.0)
        expensive = svc.generate_boq_from_bim("P2", 100, 1, "1a", foundation_cost_multiplier=3.2)
        assert expensive.subtotal_ugx > cheap.subtotal_ugx


class TestScheduler:

    def test_schedule_achieves_time_saving(self):
        from backend.services.scheduler import SchedulerService
        from datetime import date
        svc = SchedulerService()
        schedule = svc.generate_master_schedule(
            project_id="TEST-001",
            start_date=date(2025, 6, 1),
            floor_area_m2=150.0,
            number_of_storeys=2,
            foundation_type="strip_foundation",
        )
        assert schedule.time_saving_vs_linear_pct > 0
        assert len(schedule.packages) > 0

    def test_outdoor_tasks_avoid_rain_months(self):
        from backend.services.scheduler import SchedulerService, TaskType
        from datetime import date
        svc = SchedulerService()
        # Start in April (rainy month) — outdoor tasks should be shifted
        schedule = svc.generate_master_schedule(
            project_id="TEST-002",
            start_date=date(2025, 4, 1),
            floor_area_m2=100.0,
            number_of_storeys=1,
            foundation_type="strip_foundation",
        )
        rainy_months = {3, 4, 5, 10, 11}
        for pkg in schedule.packages:
            if pkg.task_type == TaskType.OUTDOOR and pkg.weather_sensitive:
                # The package may be moved to a non-rainy month
                if pkg.planned_start.month in rainy_months:
                    # Only mobilisation (non-weather-sensitive) should start in rainy months
                    assert pkg.task_type != TaskType.OUTDOOR or not pkg.weather_sensitive


if __name__ == "__main__":
    import pytest
    pytest.main([__file__, "-v"])
