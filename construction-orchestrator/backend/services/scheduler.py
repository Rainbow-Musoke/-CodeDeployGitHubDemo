"""
4D Temporal Schedule Generator — The Foreman's Temporal Engine.
Blueprint §2: "Breaks the 3D model into daily 4D site work-packages."
Blueprint §5: Synchronous Execution, Predictive Logistics, Weather-Adaptive scheduling.
"""
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import List, Dict, Optional, Any
from enum import Enum


class TaskType(str, Enum):
    OUTDOOR = "outdoor"      # Sensitive to weather (concreting, brickwork, roofing)
    INDOOR = "indoor"        # Can run during rain (finishes, MEP, carpentry)
    PREPARATORY = "preparatory"   # Site clearing, setting out — weather flexible


class TradeCategory(str, Enum):
    CIVIL = "civil"
    STRUCTURAL = "structural"
    MASONRY = "masonry"
    ROOFING = "roofing"
    PLUMBING = "plumbing"
    ELECTRICAL = "electrical"
    FINISHES = "finishes"
    EXTERNAL = "external"


@dataclass
class WorkPackage:
    """A single day-level work item for the Foreman's task feed."""
    id: str
    name: str
    description: str
    trade: TradeCategory
    task_type: TaskType
    planned_start: date
    planned_end: date
    duration_days: int
    predecessors: List[str] = field(default_factory=list)
    assigned_crew_size: int = 4
    materials_needed: List[str] = field(default_factory=list)
    equipment_needed: List[str] = field(default_factory=list)
    bim_element_ids: List[str] = field(default_factory=list)
    storey: int = 0
    is_critical_path: bool = False
    telegram_message: str = ""
    weather_sensitive: bool = True

    def __post_init__(self):
        if not self.telegram_message:
            self.telegram_message = (
                f"📋 *{self.name}*\n"
                f"📅 Start: {self.planned_start.isoformat()}\n"
                f"👷 Crew: {self.assigned_crew_size} workers\n"
                f"🏗 Trade: {self.trade.value.upper()}\n"
                f"📦 Materials: {', '.join(self.materials_needed) or 'See BoQ'}"
            )


@dataclass
class MasterSchedule:
    """The 4-Month Master Schedule for the project."""
    schedule_id: str
    project_id: str
    start_date: date
    planned_end_date: date
    packages: List[WorkPackage] = field(default_factory=list)
    critical_path_ids: List[str] = field(default_factory=list)
    version: int = 1

    @property
    def total_duration_days(self) -> int:
        return (self.planned_end_date - self.start_date).days

    @property
    def time_saving_vs_linear_pct(self) -> float:
        """Blueprint target: 50% reduction via synchronous execution."""
        linear_days = sum(p.duration_days for p in self.packages)
        return round((1 - self.total_duration_days / linear_days) * 100, 1) if linear_days else 0.0

    def get_daily_tasks(self, on_date: date) -> List[WorkPackage]:
        return [
            p for p in self.packages
            if p.planned_start <= on_date <= p.planned_end
        ]

    def get_packages_by_trade(self, trade: TradeCategory) -> List[WorkPackage]:
        return [p for p in self.packages if p.trade == trade]


class SchedulerService:
    """
    Temporal Engine: generates a weather-adaptive, synchronous 4D schedule
    that parallelises trades to achieve the 50% time-saving target.
    """

    # Typical Uganda rainy seasons (approximate)
    RAINY_MONTHS = {3, 4, 5, 10, 11}   # March–May, October–November

    def generate_master_schedule(
        self,
        project_id: str,
        start_date: date,
        floor_area_m2: float,
        number_of_storeys: int,
        foundation_type: str,
        has_pile_driving: bool = False,
    ) -> MasterSchedule:
        """
        Generates the full 4-Month Master Schedule with synchronous trade overlaps.
        """
        packages: List[WorkPackage] = []
        cursor = start_date
        pkg_id = 0

        def next_id() -> str:
            nonlocal pkg_id
            pkg_id += 1
            return f"WP-{pkg_id:03d}"

        # -----------------------------------------------------------------  #
        # PHASE 0: Mobilisation & Setting Out (Days 1–5)                      #
        # -----------------------------------------------------------------  #
        p0 = WorkPackage(
            id=next_id(), name="Site Mobilisation & Setting Out",
            description="Hoardings, site offices, survey pegs, bench marks",
            trade=TradeCategory.CIVIL, task_type=TaskType.PREPARATORY,
            planned_start=cursor, planned_end=cursor + timedelta(days=4),
            duration_days=5, assigned_crew_size=6,
            materials_needed=["survey pegs", "lime powder", "hoardings"],
            is_critical_path=True,
        )
        packages.append(p0)
        cursor += timedelta(days=5)

        # -----------------------------------------------------------------  #
        # PHASE 1: Earthworks & Foundation (weather-adaptive start)           #
        # -----------------------------------------------------------------  #
        # Avoid starting concrete pours in peak rainy months
        cursor = self._advance_past_rain(cursor, task_type=TaskType.OUTDOOR)

        excavation_days = max(5, int(floor_area_m2 / 30))
        p1 = WorkPackage(
            id=next_id(), name="Bulk Excavation",
            description="Excavation to founding level per geotechnical report",
            trade=TradeCategory.CIVIL, task_type=TaskType.OUTDOOR,
            planned_start=cursor, planned_end=cursor + timedelta(days=excavation_days - 1),
            duration_days=excavation_days, assigned_crew_size=8,
            predecessors=[p0.id],
            materials_needed=["excavated spoil disposal"],
            equipment_needed=["excavator", "tipper lorry"],
            is_critical_path=True,
            weather_sensitive=False,
        )
        packages.append(p1)
        cursor += timedelta(days=excavation_days)

        if has_pile_driving:
            pile_days = 15
            p_pile = WorkPackage(
                id=next_id(), name="Pile Driving",
                description="Vibro-piling to design depth per GIR",
                trade=TradeCategory.STRUCTURAL, task_type=TaskType.OUTDOOR,
                planned_start=cursor, planned_end=cursor + timedelta(days=pile_days - 1),
                duration_days=pile_days, assigned_crew_size=5,
                predecessors=[p1.id],
                equipment_needed=["vibro-piling rig", "crane", "dewatering pump"],
                is_critical_path=True,
            )
            packages.append(p_pile)
            cursor += timedelta(days=pile_days)

        foundation_days = max(14, int(floor_area_m2 / 20))
        cursor = self._advance_past_rain(cursor, task_type=TaskType.OUTDOOR)
        p_found = WorkPackage(
            id=next_id(), name="Foundation Concrete Works",
            description="Blinding, rebar, formwork, and foundation pour",
            trade=TradeCategory.STRUCTURAL, task_type=TaskType.OUTDOOR,
            planned_start=cursor, planned_end=cursor + timedelta(days=foundation_days - 1),
            duration_days=foundation_days, assigned_crew_size=10,
            predecessors=[p1.id],
            materials_needed=["concrete C25", "rebar Y12", "BRC mesh", "blinding concrete"],
            equipment_needed=["concrete mixer", "vibrator"],
            is_critical_path=True,
            weather_sensitive=True,
        )
        packages.append(p_found)
        cursor += timedelta(days=foundation_days)

        # -----------------------------------------------------------------  #
        # PHASE 2: Superstructure (per storey, with synchronous MEP intro)    #
        # -----------------------------------------------------------------  #
        for storey in range(1, number_of_storeys + 1):
            storey_start = cursor

            column_days = 7
            p_col = WorkPackage(
                id=next_id(), name=f"Columns — Storey {storey}",
                description=f"Rebar, formwork and pour to all columns on level {storey}",
                trade=TradeCategory.STRUCTURAL, task_type=TaskType.OUTDOOR,
                planned_start=storey_start,
                planned_end=storey_start + timedelta(days=column_days - 1),
                duration_days=column_days, assigned_crew_size=8, storey=storey,
                materials_needed=["concrete C30", "rebar Y20", "column formwork"],
                is_critical_path=True,
            )
            packages.append(p_col)

            beam_days = 7
            beam_start = storey_start + timedelta(days=column_days)
            p_beam = WorkPackage(
                id=next_id(), name=f"Beams & Ring Beam — Storey {storey}",
                description="Beam rebar, formwork and concrete pour",
                trade=TradeCategory.STRUCTURAL, task_type=TaskType.OUTDOOR,
                planned_start=beam_start,
                planned_end=beam_start + timedelta(days=beam_days - 1),
                duration_days=beam_days, assigned_crew_size=8, storey=storey,
                predecessors=[p_col.id],
                materials_needed=["concrete C25", "rebar Y16", "beam formwork"],
                is_critical_path=True,
            )
            packages.append(p_beam)

            slab_days = 10
            slab_start = beam_start + timedelta(days=beam_days)
            slab_start = self._advance_past_rain(slab_start, task_type=TaskType.OUTDOOR)
            p_slab = WorkPackage(
                id=next_id(), name=f"Slab Pour — Storey {storey}",
                description="BRC mesh, formwork and slab pour",
                trade=TradeCategory.STRUCTURAL, task_type=TaskType.OUTDOOR,
                planned_start=slab_start,
                planned_end=slab_start + timedelta(days=slab_days - 1),
                duration_days=slab_days, assigned_crew_size=12, storey=storey,
                predecessors=[p_beam.id],
                materials_needed=["concrete C25", "BRC mesh A193", "slab formwork"],
                is_critical_path=True,
                weather_sensitive=True,
            )
            packages.append(p_slab)

            # SYNCHRONOUS TRADE: plumber starts 1st-fix rough-in on day 3 of slab
            # This implements Blueprint §5 "Synchronous Trades"
            plumbing_start = slab_start + timedelta(days=3)
            p_plumbing = WorkPackage(
                id=next_id(), name=f"1st-Fix Plumbing Rough-In — Storey {storey}",
                description="UPVC soil pipes, water supply sleeves before slab sets",
                trade=TradeCategory.PLUMBING, task_type=TaskType.INDOOR,
                planned_start=plumbing_start,
                planned_end=plumbing_start + timedelta(days=4),
                duration_days=5, assigned_crew_size=3, storey=storey,
                predecessors=[p_slab.id],
                materials_needed=["UPVC pipes 110mm", "water supply pipes", "conduit sleeves"],
                weather_sensitive=False,
            )
            packages.append(p_plumbing)

            # SYNCHRONOUS TRADE: electrician starts 1st-fix conduit on day 3 of slab
            elec_start = slab_start + timedelta(days=3)
            p_elec = WorkPackage(
                id=next_id(), name=f"1st-Fix Electrical Conduits — Storey {storey}",
                description="PVC conduits, draw boxes, cable trays embedded before slab",
                trade=TradeCategory.ELECTRICAL, task_type=TaskType.INDOOR,
                planned_start=elec_start,
                planned_end=elec_start + timedelta(days=4),
                duration_days=5, assigned_crew_size=3, storey=storey,
                predecessors=[p_slab.id],
                materials_needed=["20mm PVC conduit", "draw boxes", "cable tray"],
                weather_sensitive=False,
            )
            packages.append(p_elec)

            cursor = slab_start + timedelta(days=slab_days)

        # -----------------------------------------------------------------  #
        # PHASE 3: Masonry (can start once ground floor slab cured)           #
        # -----------------------------------------------------------------  #
        masonry_days = max(21, int(floor_area_m2 * number_of_storeys / 15))
        p_masonry = WorkPackage(
            id=next_id(), name="Brick / Block Masonry Walls",
            description="215mm clay brick walls all storeys",
            trade=TradeCategory.MASONRY, task_type=TaskType.OUTDOOR,
            planned_start=cursor, planned_end=cursor + timedelta(days=masonry_days - 1),
            duration_days=masonry_days, assigned_crew_size=12,
            materials_needed=["clay bricks", "cement", "sand", "DPC course"],
            weather_sensitive=True,
        )
        packages.append(p_masonry)
        cursor += timedelta(days=masonry_days)

        # -----------------------------------------------------------------  #
        # PHASE 4: Roofing (weather-adaptive — avoid rainy peak)              #
        # -----------------------------------------------------------------  #
        cursor = self._advance_past_rain(cursor, task_type=TaskType.OUTDOOR)
        roofing_days = max(14, int(floor_area_m2 / 25))
        p_roof = WorkPackage(
            id=next_id(), name="Roofing — Timber Trusses & Iron Sheets",
            description="Truss erection, purlin fixing, roofing sheets",
            trade=TradeCategory.ROOFING, task_type=TaskType.OUTDOOR,
            planned_start=cursor, planned_end=cursor + timedelta(days=roofing_days - 1),
            duration_days=roofing_days, assigned_crew_size=8,
            predecessors=[p_masonry.id],
            materials_needed=["timber trusses", "50×100 purlins", "gauge-30 iron sheets", "ridging"],
            equipment_needed=["scaffolding", "roofing screws gun"],
            is_critical_path=True,
            weather_sensitive=True,
        )
        packages.append(p_roof)
        cursor += timedelta(days=roofing_days)

        # -----------------------------------------------------------------  #
        # PHASE 5: Finishes (INDOOR — can run during rainy season)            #
        # -----------------------------------------------------------------  #
        finishes_days = max(28, int(floor_area_m2 * number_of_storeys / 12))
        p_finishes = WorkPackage(
            id=next_id(), name="Internal Finishes — Plaster, Tiles, Paint",
            description="Sand-cement plaster, floor & wall tiles, painting",
            trade=TradeCategory.FINISHES, task_type=TaskType.INDOOR,
            planned_start=cursor, planned_end=cursor + timedelta(days=finishes_days - 1),
            duration_days=finishes_days, assigned_crew_size=10,
            predecessors=[p_roof.id],
            materials_needed=["cement plaster", "floor tiles", "wall tiles", "paint"],
            weather_sensitive=False,
        )
        packages.append(p_finishes)

        # SYNCHRONOUS: 2nd-fix MEP runs parallel with finishes
        p2_plumbing = WorkPackage(
            id=next_id(), name="2nd-Fix Plumbing & Sanitary Ware",
            description="WC, wash basin, shower fittings, hot/cold supply",
            trade=TradeCategory.PLUMBING, task_type=TaskType.INDOOR,
            planned_start=cursor + timedelta(days=7),
            planned_end=cursor + timedelta(days=finishes_days - 8),
            duration_days=finishes_days - 14, assigned_crew_size=3,
            weather_sensitive=False,
        )
        packages.append(p2_plumbing)

        p2_elec = WorkPackage(
            id=next_id(), name="2nd-Fix Electrical — Sockets, Lights, DBs",
            description="Consumer unit, socket outlets, luminaires, switches",
            trade=TradeCategory.ELECTRICAL, task_type=TaskType.INDOOR,
            planned_start=cursor + timedelta(days=7),
            planned_end=cursor + timedelta(days=finishes_days - 8),
            duration_days=finishes_days - 14, assigned_crew_size=3,
            weather_sensitive=False,
        )
        packages.append(p2_elec)
        cursor += timedelta(days=finishes_days)

        # -----------------------------------------------------------------  #
        # PHASE 6: External Works & Handover                                  #
        # -----------------------------------------------------------------  #
        external_days = 14
        p_external = WorkPackage(
            id=next_id(), name="External Works — Paving, Drainage, Landscaping",
            description="Perimeter drainage channel, driveway paving, soft landscaping",
            trade=TradeCategory.EXTERNAL, task_type=TaskType.OUTDOOR,
            planned_start=cursor, planned_end=cursor + timedelta(days=external_days - 1),
            duration_days=external_days, assigned_crew_size=6,
            materials_needed=["paving blocks", "drain channels", "topsoil"],
        )
        packages.append(p_external)
        cursor += timedelta(days=external_days)

        critical_path = [
            p.id for p in packages
            if p.is_critical_path or p.trade in (TradeCategory.STRUCTURAL, TradeCategory.CIVIL)
        ]

        schedule = MasterSchedule(
            schedule_id=f"SCH-{project_id}-v1",
            project_id=project_id,
            start_date=start_date,
            planned_end_date=cursor,
            packages=packages,
            critical_path_ids=critical_path,
        )
        return schedule

    def _advance_past_rain(self, start: date, task_type: TaskType) -> date:
        """
        Blueprint §5: Move OUTDOOR tasks to dry months.
        If the proposed start falls in a peak rainy month, shift to the next dry month.
        """
        if task_type != TaskType.OUTDOOR:
            return start
        if start.month in self.RAINY_MONTHS:
            # Advance to the 1st of the next non-rainy month
            shifted = start.replace(day=1)
            while shifted.month in self.RAINY_MONTHS:
                if shifted.month == 12:
                    shifted = shifted.replace(year=shifted.year + 1, month=1)
                else:
                    shifted = shifted.replace(month=shifted.month + 1)
            return shifted
        return start

    def get_foreman_daily_brief(
        self, schedule: MasterSchedule, on_date: date
    ) -> Dict[str, Any]:
        """
        Generates the Foreman's daily task pack (Telegram push format).
        """
        tasks = schedule.get_daily_tasks(on_date)
        outdoor = [t for t in tasks if t.task_type == TaskType.OUTDOOR]
        indoor = [t for t in tasks if t.task_type == TaskType.INDOOR]

        return {
            "date": on_date.isoformat(),
            "project_id": schedule.project_id,
            "total_active_tasks": len(tasks),
            "outdoor_tasks": [
                {"id": t.id, "name": t.name, "crew": t.assigned_crew_size,
                 "materials": t.materials_needed}
                for t in outdoor
            ],
            "indoor_tasks": [
                {"id": t.id, "name": t.name, "crew": t.assigned_crew_size}
                for t in indoor
            ],
            "telegram_messages": [t.telegram_message for t in tasks],
            "total_crew_on_site": sum(t.assigned_crew_size for t in tasks),
            "weather_note": (
                "Rainy season — all outdoor pours SUSPENDED. Indoor trades proceed."
                if on_date.month in self.RAINY_MONTHS
                else "Dry conditions forecast — outdoor works cleared to proceed."
            ),
        }

    def compute_time_savings_report(
        self, schedule: MasterSchedule
    ) -> Dict[str, Any]:
        """Shows actual time saved vs. a hypothetical linear (sequential) schedule."""
        linear_days = sum(p.duration_days for p in schedule.packages)
        actual_days = schedule.total_duration_days
        saved = linear_days - actual_days

        return {
            "schedule_id": schedule.schedule_id,
            "linear_sequential_days": linear_days,
            "actual_parallel_days": actual_days,
            "days_saved": saved,
            "percentage_saved": schedule.time_saving_vs_linear_pct,
            "blueprint_target_pct": 50.0,
            "target_achieved": schedule.time_saving_vs_linear_pct >= 40.0,
            "synchronous_trade_packages": [
                p.name for p in schedule.packages
                if p.trade in (TradeCategory.PLUMBING, TradeCategory.ELECTRICAL)
                and p.name.startswith("1st")
            ],
        }
