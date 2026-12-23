"""Configurable cricket format and competition rules engine.

Eliminates hardcoded T20 / 6-ball / 20-over / 2-innings assumptions across the platform.
All format families (Test, ODI, T20, T10, The Hundred, First-class, List A, Women's,
Youth, and custom limited-overs competitions) are described via MatchFormatConfig.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Literal

FormatType = Literal[
    "TEST",
    "ODI",
    "T20",
    "T10",
    "HUNDRED",
    "FIRST_CLASS",
    "LIST_A",
    "WOMENS_T20",
    "WOMENS_ODI",
    "YOUTH_T20",
    "CUSTOM",
]

CompetitionCategory = Literal[
    "international",
    "franchise",
    "domestic",
    "womens",
    "youth",
]


@dataclass(frozen=True)
class PowerplayRule:
    name: str
    start_over: int  # 1-indexed inclusive
    end_over: int  # 1-indexed inclusive
    max_fielders_outside: int
    mandatory: bool = True


@dataclass(frozen=True)
class BowlingLimitRules:
    max_overs_per_bowler: int | None = None
    consecutive_overs_allowed: bool = False
    max_balls_per_bowler: int | None = None


@dataclass(frozen=True)
class TieBreakRules:
    super_over_enabled: bool = True
    max_super_overs: int | None = None  # None = unlimited until separated
    allow_draw: bool = False
    allow_tie: bool = True


@dataclass(frozen=True)
class ExtraRunRules:
    wide_runs: int = 1
    no_ball_runs: int = 1
    free_hit_on_no_ball: bool = True
    free_hit_on_waist_high: bool = True


@dataclass(frozen=True)
class MatchFormatConfig:
    format_type: str
    display_name: str
    category: CompetitionCategory = "international"
    innings_per_team: int = 1
    maximum_overs: int | None = 20
    balls_per_over: int = 6
    max_legal_balls_per_innings: int | None = None
    maximum_match_days: int = 1
    max_wickets: int = 10
    follow_on_enabled: bool = False
    follow_on_deficit: int | None = None
    declaration_enabled: bool = False
    forfeit_enabled: bool = False
    powerplay_rules: tuple[PowerplayRule, ...] = field(default_factory=tuple)
    bowling_limit_rules: BowlingLimitRules = field(default_factory=BowlingLimitRules)
    tie_break_rules: TieBreakRules = field(default_factory=TieBreakRules)
    extra_run_rules: ExtraRunRules = field(default_factory=ExtraRunRules)
    competition_specific_rules: dict[str, Any] = field(default_factory=dict)

    @property
    def total_regular_innings(self) -> int:
        return self.innings_per_team * 2

    @property
    def effective_max_legal_balls(self) -> int | None:
        if self.max_legal_balls_per_innings is not None:
            return self.max_legal_balls_per_innings
        if self.maximum_overs is None:
            return None
        return self.maximum_overs * self.balls_per_over

    @property
    def is_multi_day(self) -> bool:
        return self.maximum_match_days > 1 or self.innings_per_team >= 2

    @property
    def is_hundred(self) -> bool:
        return self.format_type == "HUNDRED"

    def phase_for_over(self, over_number: int) -> str:
        """Return match phase label for a 1-indexed over/set number."""
        if self.is_multi_day:
            if over_number <= 15:
                return "new_ball"
            if over_number >= 80:
                return "second_new_ball"
            return "consolidation"
        for pp in self.powerplay_rules:
            if pp.start_over <= over_number <= pp.end_over:
                return pp.name.lower().replace(" ", "_")
        max_ov = self.maximum_overs or 20
        death_start = max(1, int(max_ov * 0.75) + 1)
        if over_number >= death_start:
            return "death"
        return "middle"

    def validate(self) -> None:
        if self.innings_per_team < 1 or self.innings_per_team > 2:
            raise ValueError(f"innings_per_team must be 1 or 2, got {self.innings_per_team}")
        if self.balls_per_over < 1 or self.balls_per_over > 12:
            raise ValueError(f"balls_per_over must be between 1 and 12, got {self.balls_per_over}")
        if self.max_wickets < 1 or self.max_wickets > 11:
            raise ValueError(f"max_wickets must be between 1 and 11, got {self.max_wickets}")
        if self.maximum_overs is not None and self.maximum_overs < 1:
            raise ValueError("maximum_overs must be positive when provided")
        if self.maximum_match_days < 1 or self.maximum_match_days > 6:
            raise ValueError("maximum_match_days must be between 1 and 6")

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["total_regular_innings"] = self.total_regular_innings
        data["effective_max_legal_balls"] = self.effective_max_legal_balls
        data["is_multi_day"] = self.is_multi_day
        return data

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> MatchFormatConfig:
        pps = tuple(PowerplayRule(**pp) for pp in (raw.get("powerplay_rules") or []))
        blr = raw.get("bowling_limit_rules") or {}
        tbr = raw.get("tie_break_rules") or {}
        err = raw.get("extra_run_rules") or {}
        cfg = cls(
            format_type=str(raw.get("format_type", "T20")).upper(),
            display_name=str(raw.get("display_name", raw.get("format_type", "T20"))),
            category=raw.get("category", "international"),
            innings_per_team=int(raw.get("innings_per_team", 1)),
            maximum_overs=(
                int(raw["maximum_overs"]) if raw.get("maximum_overs") is not None else None
            ),
            balls_per_over=int(raw.get("balls_per_over", 6)),
            max_legal_balls_per_innings=(
                int(raw["max_legal_balls_per_innings"])
                if raw.get("max_legal_balls_per_innings") is not None
                else None
            ),
            maximum_match_days=int(raw.get("maximum_match_days", 1)),
            max_wickets=int(raw.get("max_wickets", 10)),
            follow_on_enabled=bool(raw.get("follow_on_enabled", False)),
            follow_on_deficit=(
                int(raw["follow_on_deficit"])
                if raw.get("follow_on_deficit") is not None
                else None
            ),
            declaration_enabled=bool(raw.get("declaration_enabled", False)),
            forfeit_enabled=bool(raw.get("forfeit_enabled", False)),
            powerplay_rules=pps,
            bowling_limit_rules=BowlingLimitRules(
                max_overs_per_bowler=blr.get("max_overs_per_bowler"),
                consecutive_overs_allowed=bool(blr.get("consecutive_overs_allowed", False)),
                max_balls_per_bowler=blr.get("max_balls_per_bowler"),
            ),
            tie_break_rules=TieBreakRules(
                super_over_enabled=bool(tbr.get("super_over_enabled", True)),
                max_super_overs=tbr.get("max_super_overs"),
                allow_draw=bool(tbr.get("allow_draw", False)),
                allow_tie=bool(tbr.get("allow_tie", True)),
            ),
            extra_run_rules=ExtraRunRules(
                wide_runs=int(err.get("wide_runs", 1)),
                no_ball_runs=int(err.get("no_ball_runs", 1)),
                free_hit_on_no_ball=bool(err.get("free_hit_on_no_ball", True)),
                free_hit_on_waist_high=bool(err.get("free_hit_on_waist_high", True)),
            ),
            competition_specific_rules=dict(raw.get("competition_specific_rules") or {}),
        )
        cfg.validate()
        return cfg


FORMAT_PRESETS: dict[str, MatchFormatConfig] = {
    "TEST": MatchFormatConfig(
        format_type="TEST",
        display_name="Test Match",
        category="international",
        innings_per_team=2,
        maximum_overs=None,
        balls_per_over=6,
        max_legal_balls_per_innings=None,
        maximum_match_days=5,
        follow_on_enabled=True,
        follow_on_deficit=200,
        declaration_enabled=True,
        forfeit_enabled=True,
        powerplay_rules=(),
        bowling_limit_rules=BowlingLimitRules(max_overs_per_bowler=None),
        tie_break_rules=TieBreakRules(super_over_enabled=False, allow_draw=True, allow_tie=True),
        extra_run_rules=ExtraRunRules(
            wide_runs=1, no_ball_runs=1, free_hit_on_no_ball=False, free_hit_on_waist_high=False
        ),
        competition_specific_rules={
            "sessions_per_day": 3,
            "overs_per_day_target": 90,
            "new_ball_available_over": 80,
            "drs_reviews_per_innings": 3,
        },
    ),
    "ODI": MatchFormatConfig(
        format_type="ODI",
        display_name="One Day International",
        category="international",
        innings_per_team=1,
        maximum_overs=50,
        balls_per_over=6,
        max_legal_balls_per_innings=300,
        maximum_match_days=1,
        powerplay_rules=(
            PowerplayRule(name="Powerplay 1", start_over=1, end_over=10, max_fielders_outside=2),
            PowerplayRule(name="Powerplay 2", start_over=11, end_over=40, max_fielders_outside=4),
            PowerplayRule(name="Powerplay 3", start_over=41, end_over=50, max_fielders_outside=5),
        ),
        bowling_limit_rules=BowlingLimitRules(max_overs_per_bowler=10),
        tie_break_rules=TieBreakRules(super_over_enabled=True, max_super_overs=None),
        extra_run_rules=ExtraRunRules(free_hit_on_no_ball=True),
        competition_specific_rules={"drs_reviews_per_innings": 2, "two_new_balls": True},
    ),
    "T20": MatchFormatConfig(
        format_type="T20",
        display_name="Twenty20",
        category="international",
        innings_per_team=1,
        maximum_overs=20,
        balls_per_over=6,
        max_legal_balls_per_innings=120,
        maximum_match_days=1,
        powerplay_rules=(
            PowerplayRule(name="Powerplay", start_over=1, end_over=6, max_fielders_outside=2),
        ),
        bowling_limit_rules=BowlingLimitRules(max_overs_per_bowler=4),
        tie_break_rules=TieBreakRules(super_over_enabled=True, max_super_overs=None),
        extra_run_rules=ExtraRunRules(free_hit_on_no_ball=True),
        competition_specific_rules={"drs_reviews_per_innings": 2},
    ),
    "T20_FRANCHISE": MatchFormatConfig(
        format_type="T20_FRANCHISE",
        display_name="Franchise T20",
        category="franchise",
        innings_per_team=1,
        maximum_overs=20,
        balls_per_over=6,
        max_legal_balls_per_innings=120,
        maximum_match_days=1,
        powerplay_rules=(
            PowerplayRule(name="Powerplay", start_over=1, end_over=6, max_fielders_outside=2),
        ),
        bowling_limit_rules=BowlingLimitRules(max_overs_per_bowler=4),
        tie_break_rules=TieBreakRules(super_over_enabled=True, max_super_overs=None),
        extra_run_rules=ExtraRunRules(free_hit_on_no_ball=True),
        competition_specific_rules={
            "impact_player_enabled": True,
            "strategic_timeout_overs": [6, 16],
            "drs_reviews_per_innings": 2,
        },
    ),
    "T10": MatchFormatConfig(
        format_type="T10",
        display_name="T10 League",
        category="franchise",
        innings_per_team=1,
        maximum_overs=10,
        balls_per_over=6,
        max_legal_balls_per_innings=60,
        maximum_match_days=1,
        powerplay_rules=(
            PowerplayRule(name="Powerplay", start_over=1, end_over=2, max_fielders_outside=2),
        ),
        bowling_limit_rules=BowlingLimitRules(max_overs_per_bowler=2),
        tie_break_rules=TieBreakRules(super_over_enabled=True, max_super_overs=3),
        extra_run_rules=ExtraRunRules(free_hit_on_no_ball=True),
        competition_specific_rules={"drs_reviews_per_innings": 1},
    ),
    "HUNDRED": MatchFormatConfig(
        format_type="HUNDRED",
        display_name="The Hundred",
        category="franchise",
        innings_per_team=1,
        maximum_overs=20,  # 20 sets of 5 legal balls = 100 balls
        balls_per_over=5,
        max_legal_balls_per_innings=100,
        maximum_match_days=1,
        powerplay_rules=(
            PowerplayRule(name="Powerplay", start_over=1, end_over=5, max_fielders_outside=2),
        ),
        bowling_limit_rules=BowlingLimitRules(
            max_overs_per_bowler=4,
            max_balls_per_bowler=20,
            consecutive_overs_allowed=True,  # bowlers may bowl 5 or 10 balls in a row
        ),
        tie_break_rules=TieBreakRules(super_over_enabled=True, max_super_overs=2),
        extra_run_rules=ExtraRunRules(wide_runs=1, no_ball_runs=2, free_hit_on_no_ball=True),
        competition_specific_rules={
            "ball_countdown_mode": True,
            "ends_switch_every_balls": 10,
            "strategic_timeout_balls": 50,
            "set_label": "set",
        },
    ),
    "FIRST_CLASS": MatchFormatConfig(
        format_type="FIRST_CLASS",
        display_name="First-Class",
        category="domestic",
        innings_per_team=2,
        maximum_overs=None,
        balls_per_over=6,
        max_legal_balls_per_innings=None,
        maximum_match_days=4,
        follow_on_enabled=True,
        follow_on_deficit=150,
        declaration_enabled=True,
        forfeit_enabled=True,
        powerplay_rules=(),
        bowling_limit_rules=BowlingLimitRules(max_overs_per_bowler=None),
        tie_break_rules=TieBreakRules(super_over_enabled=False, allow_draw=True),
        extra_run_rules=ExtraRunRules(free_hit_on_no_ball=False, free_hit_on_waist_high=False),
        competition_specific_rules={"sessions_per_day": 3, "overs_per_day_target": 90},
    ),
    "LIST_A": MatchFormatConfig(
        format_type="LIST_A",
        display_name="List A One-Day",
        category="domestic",
        innings_per_team=1,
        maximum_overs=50,
        balls_per_over=6,
        max_legal_balls_per_innings=300,
        maximum_match_days=1,
        powerplay_rules=(
            PowerplayRule(name="Powerplay 1", start_over=1, end_over=10, max_fielders_outside=2),
            PowerplayRule(name="Powerplay 2", start_over=11, end_over=40, max_fielders_outside=4),
            PowerplayRule(name="Powerplay 3", start_over=41, end_over=50, max_fielders_outside=5),
        ),
        bowling_limit_rules=BowlingLimitRules(max_overs_per_bowler=10),
        tie_break_rules=TieBreakRules(super_over_enabled=True),
        extra_run_rules=ExtraRunRules(free_hit_on_no_ball=True),
    ),
    "WOMENS_T20": MatchFormatConfig(
        format_type="WOMENS_T20",
        display_name="Women's T20I",
        category="womens",
        innings_per_team=1,
        maximum_overs=20,
        balls_per_over=6,
        max_legal_balls_per_innings=120,
        maximum_match_days=1,
        powerplay_rules=(
            PowerplayRule(name="Powerplay", start_over=1, end_over=6, max_fielders_outside=2),
        ),
        bowling_limit_rules=BowlingLimitRules(max_overs_per_bowler=4),
        tie_break_rules=TieBreakRules(super_over_enabled=True),
        extra_run_rules=ExtraRunRules(free_hit_on_no_ball=True),
    ),
    "WOMENS_ODI": MatchFormatConfig(
        format_type="WOMENS_ODI",
        display_name="Women's ODI",
        category="womens",
        innings_per_team=1,
        maximum_overs=50,
        balls_per_over=6,
        max_legal_balls_per_innings=300,
        maximum_match_days=1,
        powerplay_rules=(
            PowerplayRule(name="Powerplay 1", start_over=1, end_over=10, max_fielders_outside=2),
            PowerplayRule(name="Powerplay 2", start_over=11, end_over=40, max_fielders_outside=4),
            PowerplayRule(name="Powerplay 3", start_over=41, end_over=50, max_fielders_outside=5),
        ),
        bowling_limit_rules=BowlingLimitRules(max_overs_per_bowler=10),
        tie_break_rules=TieBreakRules(super_over_enabled=True),
        extra_run_rules=ExtraRunRules(free_hit_on_no_ball=True),
    ),
    "YOUTH_T20": MatchFormatConfig(
        format_type="YOUTH_T20",
        display_name="U19 Youth T20",
        category="youth",
        innings_per_team=1,
        maximum_overs=20,
        balls_per_over=6,
        max_legal_balls_per_innings=120,
        maximum_match_days=1,
        powerplay_rules=(
            PowerplayRule(name="Powerplay", start_over=1, end_over=6, max_fielders_outside=2),
        ),
        bowling_limit_rules=BowlingLimitRules(max_overs_per_bowler=4),
        tie_break_rules=TieBreakRules(super_over_enabled=True),
        extra_run_rules=ExtraRunRules(free_hit_on_no_ball=True),
        competition_specific_rules={"bouncer_limit_per_over": 1},
    ),
}


def get_format_config(
    format_name: str,
    override_config: dict[str, Any] | None = None,
    overs_per_innings: int | None = None,
) -> MatchFormatConfig:
    """Resolve MatchFormatConfig from format name + optional persisted JSON override."""
    cfg: MatchFormatConfig | None = None
    if override_config:
        try:
            cfg = MatchFormatConfig.from_dict(override_config)
        except Exception:
            cfg = None
    if cfg is None:
        key = (format_name or "T20").upper().strip()
        cfg = FORMAT_PRESETS.get(key, FORMAT_PRESETS["T20"])
    if (
        overs_per_innings is not None
        and not cfg.is_multi_day
        and cfg.maximum_overs != overs_per_innings
        and not cfg.is_hundred
    ):
        return MatchFormatConfig(
            **{
                **{k: v for k, v in cfg.__dict__.items()},
                "maximum_overs": overs_per_innings,
                "max_legal_balls_per_innings": overs_per_innings * cfg.balls_per_over,
            }
        )
    return cfg


def list_format_configs() -> list[dict[str, Any]]:
    return [cfg.to_dict() for cfg in FORMAT_PRESETS.values()]


def check_follow_on_eligible(
    format_config: MatchFormatConfig,
    team1_innings1_runs: int,
    team2_innings1_runs: int,
) -> bool:
    """Determine if follow-on is available under the format's Laws of Cricket rules."""
    if not format_config.follow_on_enabled or format_config.follow_on_deficit is None:
        return False
    return (team1_innings1_runs - team2_innings1_runs) >= format_config.follow_on_deficit
