"""
Live Bill of Quantities (BoQ) Engine — The QS Agent Complement.
Automates material takeoffs and applies live market pricing.
Blueprint §2: "Live-BoQ Agent — automated material takeoffs and live market pricing"
"""
from dataclasses import dataclass, field
from typing import List, Dict, Optional, Any
from enum import Enum
import math


class MaterialCategory(str, Enum):
    CONCRETE = "concrete"
    REINFORCEMENT = "reinforcement"
    MASONRY = "masonry"
    ROOFING = "roofing"
    FINISHES = "finishes"
    STRUCTURAL_STEEL = "structural_steel"
    TIMBER = "timber"
    ELECTRICAL = "electrical"
    PLUMBING = "plumbing"
    DRAINAGE = "drainage"
    EARTHWORKS = "earthworks"
    FORMWORK = "formwork"


# --------------------------------------------------------------------------- #
# Uganda market unit rates (UGX, Q1 2025 — update via live price API)         #
# --------------------------------------------------------------------------- #
MATERIAL_RATES_UGX: Dict[str, Dict[str, Any]] = {
    # Concrete
    "concrete_c25_m3":          {"rate": 850_000,   "unit": "m³",  "category": MaterialCategory.CONCRETE},
    "concrete_c30_m3":          {"rate": 980_000,   "unit": "m³",  "category": MaterialCategory.CONCRETE},
    "concrete_blinding_m3":     {"rate": 420_000,   "unit": "m³",  "category": MaterialCategory.CONCRETE},
    # Reinforcement
    "rebar_y10_tonne":          {"rate": 3_200_000, "unit": "t",   "category": MaterialCategory.REINFORCEMENT},
    "rebar_y12_tonne":          {"rate": 3_150_000, "unit": "t",   "category": MaterialCategory.REINFORCEMENT},
    "rebar_y16_tonne":          {"rate": 3_100_000, "unit": "t",   "category": MaterialCategory.REINFORCEMENT},
    "rebar_y20_tonne":          {"rate": 3_080_000, "unit": "t",   "category": MaterialCategory.REINFORCEMENT},
    "brc_mesh_m2":              {"rate": 28_000,    "unit": "m²",  "category": MaterialCategory.REINFORCEMENT},
    # Masonry
    "clay_brick_1000":          {"rate": 420_000,   "unit": "1000", "category": MaterialCategory.MASONRY},
    "cement_50kg_bag":          {"rate": 36_000,    "unit": "bag", "category": MaterialCategory.MASONRY},
    "sand_m3":                  {"rate": 120_000,   "unit": "m³",  "category": MaterialCategory.MASONRY},
    "aggregate_20mm_m3":        {"rate": 145_000,   "unit": "m³",  "category": MaterialCategory.MASONRY},
    # Roofing
    "iron_sheet_gauge30_m2":    {"rate": 38_000,    "unit": "m²",  "category": MaterialCategory.ROOFING},
    "timber_50x100_m":          {"rate": 12_000,    "unit": "m",   "category": MaterialCategory.TIMBER},
    "ridging_m":                {"rate": 18_000,    "unit": "m",   "category": MaterialCategory.ROOFING},
    # Formwork
    "formwork_slab_m2":         {"rate": 85_000,    "unit": "m²",  "category": MaterialCategory.FORMWORK},
    "formwork_beam_m2":         {"rate": 95_000,    "unit": "m²",  "category": MaterialCategory.FORMWORK},
    "formwork_column_m2":       {"rate": 90_000,    "unit": "m²",  "category": MaterialCategory.FORMWORK},
    # Finishes
    "plaster_m2":               {"rate": 35_000,    "unit": "m²",  "category": MaterialCategory.FINISHES},
    "floor_tiles_m2":           {"rate": 95_000,    "unit": "m²",  "category": MaterialCategory.FINISHES},
    "wall_tiles_m2":            {"rate": 85_000,    "unit": "m²",  "category": MaterialCategory.FINISHES},
    "paint_litre":              {"rate": 28_000,    "unit": "litre", "category": MaterialCategory.FINISHES},
    # Earthworks
    "excavation_m3":            {"rate": 45_000,    "unit": "m³",  "category": MaterialCategory.EARTHWORKS},
    "backfill_compacted_m3":    {"rate": 55_000,    "unit": "m³",  "category": MaterialCategory.EARTHWORKS},
    "hardcore_m3":              {"rate": 130_000,   "unit": "m³",  "category": MaterialCategory.EARTHWORKS},
    # Labour (composite rates)
    "skilled_labour_day":       {"rate": 45_000,    "unit": "day", "category": MaterialCategory.CONCRETE},
    "unskilled_labour_day":     {"rate": 22_000,    "unit": "day", "category": MaterialCategory.CONCRETE},
}


@dataclass
class BoQLineItem:
    code: str
    description: str
    quantity: float
    unit: str
    unit_rate_ugx: float
    category: MaterialCategory
    amount_ugx: float = 0.0
    notes: str = ""

    def __post_init__(self):
        self.amount_ugx = round(self.quantity * self.unit_rate_ugx, 2)


@dataclass
class BillOfQuantities:
    boq_id: str
    project_id: str
    version: int
    items: List[BoQLineItem] = field(default_factory=list)
    contingency_percentage: float = 10.0    # 10% as per UNBC2019 recommended practice
    vat_percentage: float = 18.0            # Uganda VAT rate

    @property
    def subtotal_ugx(self) -> float:
        return sum(i.amount_ugx for i in self.items)

    @property
    def contingency_ugx(self) -> float:
        return self.subtotal_ugx * self.contingency_percentage / 100

    @property
    def vat_ugx(self) -> float:
        return (self.subtotal_ugx + self.contingency_ugx) * self.vat_percentage / 100

    @property
    def total_ugx(self) -> float:
        return self.subtotal_ugx + self.contingency_ugx + self.vat_ugx

    @property
    def total_usd(self) -> float:
        # Use live exchange rate in production — hardcoded fallback
        exchange_rate = 3_750  # UGX per USD (approximate 2025 mid-rate)
        return round(self.total_ugx / exchange_rate, 2)

    def by_category(self) -> Dict[str, float]:
        summary: Dict[str, float] = {}
        for item in self.items:
            cat = item.category.value
            summary[cat] = summary.get(cat, 0.0) + item.amount_ugx
        return dict(sorted(summary.items(), key=lambda x: x[1], reverse=True))


class QuantitySurveyorService:
    """
    Live-BoQ Agent: generates and updates the Bill of Quantities
    from BIM element takeoffs in real time.
    """

    def generate_boq_from_bim(
        self,
        project_id: str,
        floor_area_m2: float,
        number_of_storeys: int,
        building_class: str,
        foundation_cost_multiplier: float = 1.0,
        has_dewatering: bool = False,
        has_rock_breaking: bool = False,
        has_soil_stabilisation: bool = False,
        pile_depth_m: Optional[float] = None,
        num_piles: int = 0,
    ) -> BillOfQuantities:
        """
        Parametric BoQ generation from floor area and building parameters.
        In Phase 2, this will read directly from the BIM element list.
        """
        boq_id = f"BOQ-{project_id}-v1"
        items: List[BoQLineItem] = []

        # ------------------------------------------------------------------ #
        # A. EARTHWORKS                                                        #
        # ------------------------------------------------------------------ #
        excavation_volume = floor_area_m2 * 1.2   # footprint + working space
        items.append(BoQLineItem(
            code="EW01", description="Bulk excavation to founding level",
            quantity=round(excavation_volume, 2), unit="m³",
            unit_rate_ugx=MATERIAL_RATES_UGX["excavation_m3"]["rate"],
            category=MaterialCategory.EARTHWORKS,
        ))
        items.append(BoQLineItem(
            code="EW02", description="Hardcore filling and compaction",
            quantity=round(floor_area_m2 * 0.15, 2), unit="m³",
            unit_rate_ugx=MATERIAL_RATES_UGX["hardcore_m3"]["rate"],
            category=MaterialCategory.EARTHWORKS,
        ))

        # ------------------------------------------------------------------ #
        # B. FOUNDATION (adjusted by soil classification multiplier)           #
        # ------------------------------------------------------------------ #
        base_foundation_rate = 850_000 * foundation_cost_multiplier
        items.append(BoQLineItem(
            code="FN01",
            description=f"Foundation works (soil-adjusted @ {foundation_cost_multiplier:.1f}x baseline)",
            quantity=floor_area_m2, unit="m²",
            unit_rate_ugx=base_foundation_rate,
            category=MaterialCategory.CONCRETE,
        ))

        if has_dewatering:
            items.append(BoQLineItem(
                code="FN02", description="Dewatering — continuous pumping during foundation works",
                quantity=45, unit="day",
                unit_rate_ugx=MATERIAL_RATES_UGX["skilled_labour_day"]["rate"] * 8,
                category=MaterialCategory.EARTHWORKS,
                notes="Estimate: 45 days. Adjust per site programme.",
            ))

        if has_rock_breaking:
            items.append(BoQLineItem(
                code="FN03", description="Rock breaking / mechanical excavation",
                quantity=round(excavation_volume * 0.6, 2), unit="m³",
                unit_rate_ugx=280_000,
                category=MaterialCategory.EARTHWORKS,
            ))

        if has_soil_stabilisation:
            items.append(BoQLineItem(
                code="FN04", description="Lime / cement soil stabilisation of sub-grade",
                quantity=floor_area_m2, unit="m²",
                unit_rate_ugx=95_000,
                category=MaterialCategory.EARTHWORKS,
            ))

        if pile_depth_m and num_piles > 0:
            total_pile_m = pile_depth_m * num_piles
            items.append(BoQLineItem(
                code="FN05",
                description=f"Pile driving — {num_piles} piles × {pile_depth_m}m",
                quantity=round(total_pile_m, 1), unit="m",
                unit_rate_ugx=420_000,
                category=MaterialCategory.CONCRETE,
            ))

        # ------------------------------------------------------------------ #
        # C. CONCRETE FRAME (superstructure)                                   #
        # ------------------------------------------------------------------ #
        total_floor_area = floor_area_m2 * number_of_storeys
        slab_volume = total_floor_area * 0.15   # 150mm slab

        items.append(BoQLineItem(
            code="CO01", description="Reinforced concrete slabs (C25)",
            quantity=round(slab_volume, 2), unit="m³",
            unit_rate_ugx=MATERIAL_RATES_UGX["concrete_c25_m3"]["rate"],
            category=MaterialCategory.CONCRETE,
        ))
        items.append(BoQLineItem(
            code="CO02", description="Formwork to slab soffit",
            quantity=round(total_floor_area * (number_of_storeys - 1), 2) or floor_area_m2,
            unit="m²",
            unit_rate_ugx=MATERIAL_RATES_UGX["formwork_slab_m2"]["rate"],
            category=MaterialCategory.FORMWORK,
        ))
        # Rebar: approx 100 kg/m³ of concrete
        items.append(BoQLineItem(
            code="CO03", description="Mild steel reinforcement (Y12/Y16) to slabs",
            quantity=round(slab_volume * 0.1, 2), unit="t",
            unit_rate_ugx=MATERIAL_RATES_UGX["rebar_y16_tonne"]["rate"],
            category=MaterialCategory.REINFORCEMENT,
        ))

        column_count = math.ceil(floor_area_m2 / 25)
        column_volume = column_count * number_of_storeys * 0.3 * 0.3 * 3.0
        items.append(BoQLineItem(
            code="CO04", description="Reinforced concrete columns (C30)",
            quantity=round(column_volume, 2), unit="m³",
            unit_rate_ugx=MATERIAL_RATES_UGX["concrete_c30_m3"]["rate"],
            category=MaterialCategory.CONCRETE,
        ))
        items.append(BoQLineItem(
            code="CO05", description="High-yield reinforcement (Y20) to columns",
            quantity=round(column_volume * 0.12, 2), unit="t",
            unit_rate_ugx=MATERIAL_RATES_UGX["rebar_y20_tonne"]["rate"],
            category=MaterialCategory.REINFORCEMENT,
        ))

        # ------------------------------------------------------------------ #
        # D. MASONRY WALLS                                                     #
        # ------------------------------------------------------------------ #
        perimeter = 4 * math.sqrt(floor_area_m2)
        wall_area = perimeter * 3.0 * number_of_storeys * 0.65  # 65% solid
        bricks_1000 = wall_area * 60 / 1000   # ~60 bricks/m² for 225mm wall
        items.append(BoQLineItem(
            code="MA01", description="215mm clay brick walls (1:6 cement:sand mortar)",
            quantity=round(bricks_1000, 1), unit="1000 bricks",
            unit_rate_ugx=MATERIAL_RATES_UGX["clay_brick_1000"]["rate"],
            category=MaterialCategory.MASONRY,
        ))
        cement_bags = wall_area * 0.8   # bags per m² of brickwork
        items.append(BoQLineItem(
            code="MA02", description="Cement (50 kg bags) for brickwork mortar",
            quantity=round(cement_bags, 0), unit="bags",
            unit_rate_ugx=MATERIAL_RATES_UGX["cement_50kg_bag"]["rate"],
            category=MaterialCategory.MASONRY,
        ))

        # ------------------------------------------------------------------ #
        # E. ROOFING                                                           #
        # ------------------------------------------------------------------ #
        roof_area = floor_area_m2 * 1.35   # pitch factor
        items.append(BoQLineItem(
            code="RF01", description="Gauge 30 corrugated iron sheets (colour-coated)",
            quantity=round(roof_area, 2), unit="m²",
            unit_rate_ugx=MATERIAL_RATES_UGX["iron_sheet_gauge30_m2"]["rate"],
            category=MaterialCategory.ROOFING,
        ))
        items.append(BoQLineItem(
            code="RF02", description="50×100mm timber purlins",
            quantity=round(roof_area / 0.6, 1), unit="m",
            unit_rate_ugx=MATERIAL_RATES_UGX["timber_50x100_m"]["rate"],
            category=MaterialCategory.TIMBER,
        ))

        # ------------------------------------------------------------------ #
        # F. FINISHES                                                          #
        # ------------------------------------------------------------------ #
        items.append(BoQLineItem(
            code="FI01", description="Two-coat sand-cement plaster (internal & external)",
            quantity=round(wall_area * 2, 2), unit="m²",
            unit_rate_ugx=MATERIAL_RATES_UGX["plaster_m2"]["rate"],
            category=MaterialCategory.FINISHES,
        ))
        items.append(BoQLineItem(
            code="FI02", description="Ceramic floor tiles (400×400mm)",
            quantity=round(total_floor_area, 2), unit="m²",
            unit_rate_ugx=MATERIAL_RATES_UGX["floor_tiles_m2"]["rate"],
            category=MaterialCategory.FINISHES,
        ))
        items.append(BoQLineItem(
            code="FI03", description="Two coats exterior masonry paint",
            quantity=round(wall_area, 2), unit="m²",
            unit_rate_ugx=5_000,
            category=MaterialCategory.FINISHES,
            notes="Rate per m² applied (includes material + labour)",
        ))

        return BillOfQuantities(
            boq_id=boq_id,
            project_id=project_id,
            version=1,
            items=items,
        )

    def apply_price_update(
        self, boq: BillOfQuantities, price_changes: Dict[str, float]
    ) -> BillOfQuantities:
        """
        Zero-Wait Revision: apply live market price changes to existing BoQ.
        price_changes: {"rebar_y16_tonne": 3_350_000, ...}
        """
        for item in boq.items:
            for material_key, new_rate in price_changes.items():
                if material_key.split("_")[0] in item.description.lower():
                    item.unit_rate_ugx = new_rate
                    item.amount_ugx = round(item.quantity * new_rate, 2)
                    item.notes += f" [Price updated: UGX {new_rate:,.0f}]"
        boq.version += 1
        return boq

    def format_summary(self, boq: BillOfQuantities) -> Dict[str, Any]:
        return {
            "boq_id": boq.boq_id,
            "project_id": boq.project_id,
            "version": boq.version,
            "line_items": len(boq.items),
            "subtotal_ugx": f"{boq.subtotal_ugx:,.0f}",
            "contingency_ugx": f"{boq.contingency_ugx:,.0f}",
            "vat_18pct_ugx": f"{boq.vat_ugx:,.0f}",
            "total_ugx": f"{boq.total_ugx:,.0f}",
            "total_usd_approx": f"${boq.total_usd:,.2f}",
            "by_category": {
                k: f"{v:,.0f}" for k, v in boq.by_category().items()
            },
        }
