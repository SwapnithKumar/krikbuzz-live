"""Grounded 'Ask the Match' assistant — Safe LLM Text-to-SQL + verified DB fallback + multilingual output."""

from __future__ import annotations

import asyncio
import json
import re
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_engine, session_scope
from app.models import Ball, Match
from app.services.ai.provider import LLMClient
from app.services.ai.text_to_sql import (
    PUBLIC_SCHEMA_DOC,
    execute_readonly_sql,
    validate_safe_select_sql,
)
from app.services.formats import get_format_config
from app.services.match_engine import (
    compute_scorecard,
    get_active_innings,
    get_previous_over_summary,
)
from app.services.scoring import calculate_required_run_rate, calculate_run_rate, format_overs

LANGUAGE_NAMES: dict[str, str] = {
    "en": "English",
    "hi": "Hindi (Devanagari script)",
    "te": "Telugu (Telugu script)",
    "ta": "Tamil (Tamil script)",
    "kn": "Kannada (Kannada script)",
}

# Explicit out-of-scope questions that cannot ever be answered from the DB
_EXTERNAL_UNSUPPORTED_KEYWORDS: tuple[str, ...] = (
    "who will win",
    "predict who",
    "going to win",
    "will india win",
    "will australia win",
    "world cup 2027",
    "world cup 2030",
    "weather",
    "pitch report",
    "forecast",
    "career",
    "net worth",
    "salary",
    "girlfriend",
    "wife",
    "coach",
    "umpire",
    "stadium capacity",
    "ticket price",
    "stock market",
    "prime minister",
)

# Order matters: more specific intents first.
_INTENT_PATTERNS: list[tuple[str, tuple[str, ...]]] = [
    ("unsupported_future", _EXTERNAL_UNSUPPORTED_KEYWORDS),
    (
        "toss",
        (
            "who won the toss",
            "toss winner",
            "toss decision",
            "elected to bat",
            "elected to bowl",
            "toss",
        ),
    ),
    ("player_of_match", ("player of the match", "man of the match", "potm", "motm")),
    (
        "current_players",
        (
            "who is batting",
            "who's batting",
            "on strike",
            "at the crease",
            "who is bowling",
            "who's bowling",
            "current bowler",
            "current batter",
            "current batsman",
        ),
    ),
    (
        "match_info",
        (
            "type of match",
            "kind of match",
            "match format",
            "which format",
            "what format",
            "is this a t20",
            "is this an odi",
            "is this a test",
            "how many overs",
            "where is this match",
            "which venue",
            "what venue",
            "which stadium",
            "what stadium",
            "which series",
            "what series",
            "which teams",
            "who is playing",
            "match info",
            "match details",
            "venue",
            "format",
        ),
    ),
    (
        "highest_scorer",
        (
            "top scorer",
            "highest scorer",
            "most runs",
            "leading run",
            "who scored the most",
            "best batter",
            "best batsman",
            "top batter",
            "orange cap",
        ),
    ),
    (
        "most_wickets",
        (
            "most wickets",
            "top bowler",
            "leading wicket",
            "highest wicket",
            "best bowler",
            "who took the most",
            "purple cap",
        ),
    ),
    (
        "previous_over",
        (
            "previous over",
            "last over",
            "what happened in the last over",
            "past over",
            "completed over",
        ),
    ),
    (
        "recent_balls",
        ("recent balls", "last 6 balls", "last few balls", "latest balls", "last deliveries"),
    ),
    (
        "runs_required",
        (
            "runs required",
            "runs needed",
            "how many more runs",
            "need to win",
            "required run rate",
            "rrr",
            "chase",
        ),
    ),
    ("target", ("what is the target", "target score", "target?", "the target")),
    (
        "wickets_fallen",
        (
            "how many wickets",
            "wickets fallen",
            "wickets lost",
            "fall of wickets",
            "fow",
            "who got out",
        ),
    ),
    ("run_rate", ("run rate", "crr", "scoring rate", "runs per over")),
    ("extras_breakdown", ("extras", "wides", "no ball", "no-ball", "byes", "leg bye")),
    (
        "boundaries",
        ("boundaries", "how many fours", "how many sixes", "4s", "6s", "fours", "sixes"),
    ),
    (
        "current_score",
        (
            "current score",
            "what is the score",
            "live score",
            "score right now",
            "score?",
            "scorecard",
            "what's the score",
        ),
    ),
    (
        "dot_balls",
        ("dot balls", "dots bowled", "how many dots", "no run balls"),
    ),
    (
        "powerplay_score",
        ("powerplay", "power play", "first 6 overs", "first six overs"),
    ),
    (
        "match_summary",
        ("summary", "overview", "how is the match", "match status", "tell me about the match"),
    ),
]

_NUMBER_RE = re.compile(r"\d+(?:\.\d+)?")


def classify_intent(question: str) -> str:
    q = question.lower().strip()
    for intent, keywords in _INTENT_PATTERNS:
        if any(kw in q for kw in keywords):
            return "unsupported" if intent == "unsupported_future" else intent
    if re.search(r"\bscore\b", q):
        return "current_score"
    if re.search(r"\bwicket", q):
        return "wickets_fallen"
    if re.search(r"\btarget\b", q):
        return "target"
    if re.search(r"\b(batter|batsman|scorer|runs)\b", q):
        return "highest_scorer"
    if re.search(r"\bbowler\b", q):
        return "most_wickets"
    return "unsupported"


def _extract_numbers(obj: Any) -> set[str]:
    nums: set[str] = set()
    if isinstance(obj, bool) or obj is None:
        return nums
    if isinstance(obj, (int, float)):
        s = str(obj)
        nums.add(s)
        if isinstance(obj, float):
            nums.add(f"{obj:.1f}")
            nums.add(f"{obj:.2f}")
            if obj.is_integer():
                nums.add(str(int(obj)))
    elif isinstance(obj, str):
        for match in _NUMBER_RE.findall(obj):
            nums.add(match)
    elif isinstance(obj, dict):
        for v in obj.values():
            nums.update(_extract_numbers(v))
    elif isinstance(obj, (list, tuple)):
        for item in obj:
            nums.update(_extract_numbers(item))
    return nums


def is_numerically_grounded(answer: str, facts: Any) -> bool:
    """Reject any AI answer introducing numbers absent from the verified DB facts/rows."""
    allowed = _extract_numbers(facts)
    allowed_floats = set()
    for token in allowed:
        try:
            allowed_floats.add(float(token))
        except ValueError:
            pass
    for token in _NUMBER_RE.findall(answer):
        if token in allowed:
            continue
        try:
            if float(token) in allowed_floats:
                continue
        except ValueError:
            pass
        return False
    return True


def _retrieve_facts(db: Session, match: Match, intent: str) -> tuple[dict[str, Any], str, bool]:
    cfg = get_format_config(match.format, match.format_config, match.overs_per_innings)
    innings = get_active_innings(db, match)
    card = compute_scorecard(db, match.id, cycle=match.current_cycle)
    active_card = next(
        (c for c in card["innings"] if c["innings_number"] == match.current_innings),
        card["innings"][-1] if card["innings"] else None,
    )
    rr = calculate_run_rate(innings.total_runs, innings.legal_balls, cfg.balls_per_over)
    overs_str = format_overs(innings.legal_balls, cfg.balls_per_over)
    runs_req, req_rr = calculate_required_run_rate(
        innings.target,
        innings.total_runs,
        innings.legal_balls,
        match.overs_per_innings,
        balls_per_over=cfg.balls_per_over,
        max_legal_balls=innings.max_balls or cfg.effective_max_legal_balls,
    )

    if intent == "unsupported":
        return (
            {},
            "I can only answer questions backed by live verified match data — such as format, venue, toss, teams, score, run rate, top scorer, most wickets, dot balls, powerplay runs, extras, boundaries, or match comparisons. I don't have data to answer that question.",
            False,
        )

    if intent == "match_info":
        facts = {
            "name": match.name,
            "series_name": match.series_name,
            "format": match.format,
            "overs_per_innings": match.overs_per_innings,
            "venue": match.venue,
            "team_a": match.team_a,
            "team_b": match.team_b,
            "toss_winner": match.toss_winner,
            "toss_decision": match.toss_decision,
            "status": match.status,
        }
        ans = f"This is a {match.format} match ({match.overs_per_innings} overs per innings) between {match.team_a} and {match.team_b} in the {match.series_name}, played at {match.venue}."
        if match.toss_winner:
            ans += (
                f" {match.toss_winner} won the toss and elected to {match.toss_decision or 'bat'}."
            )
        return facts, ans, True

    if intent == "toss":
        if not match.toss_winner:
            return {}, "Toss information is not recorded for this match.", False
        facts = {
            "toss_winner": match.toss_winner,
            "toss_decision": match.toss_decision or "bat",
            "team_a": match.team_a,
            "team_b": match.team_b,
        }
        return (
            facts,
            f"{match.toss_winner} won the toss and elected to {facts['toss_decision']}.",
            True,
        )

    if intent == "player_of_match":
        if not match.player_of_match_name:
            return (
                {},
                "Player of the Match has not been decided yet — it is calculated when the current match cycle finishes.",
                False,
            )
        facts = {"player_of_match": match.player_of_match_name, "result": match.result_text}
        ans = f"The most recent Player of the Match is {match.player_of_match_name}."
        if match.result_text:
            ans += f" Result: {match.result_text}."
        return facts, ans, True

    if intent == "current_players":
        last_ball = db.scalar(
            select(Ball)
            .where(Ball.match_id == match.id, Ball.cycle == match.current_cycle)
            .order_by(Ball.seq.desc())
            .limit(1)
        )
        if last_ball is None:
            return {}, "No deliveries have been bowled yet in the current match cycle.", False
        facts = {
            "striker": last_ball.striker,
            "non_striker": last_ball.non_striker,
            "bowler": last_ball.bowler,
            "overs": overs_str,
        }
        return (
            facts,
            f"At {overs_str} overs, {last_ball.striker} (striker) and {last_ball.non_striker} (non-striker) are batting against {last_ball.bowler}.",
            True,
        )

    if intent == "current_score":
        facts = {
            "batting_team": innings.batting_team,
            "bowling_team": innings.bowling_team,
            "innings": innings.innings_number,
            "runs": innings.total_runs,
            "wickets": innings.wickets,
            "overs": overs_str,
            "run_rate": rr,
            "target": innings.target,
        }
        ans = f"{innings.batting_team} are {innings.total_runs}/{innings.wickets} in {overs_str} overs (Innings {innings.innings_number}, Run Rate {rr})."
        if innings.target is not None:
            ans += f" Target: {innings.target}."
        return facts, ans, True

    if intent == "run_rate":
        facts = {
            "batting_team": innings.batting_team,
            "runs": innings.total_runs,
            "overs": overs_str,
            "run_rate": rr,
            "target": innings.target,
            "required_run_rate": req_rr,
        }
        ans = f"The current run rate for {innings.batting_team} is {rr} ({innings.total_runs} runs in {overs_str} overs)."
        if req_rr is not None:
            ans += f" Required run rate is {req_rr}."
        return facts, ans, True

    if intent == "target":
        if innings.target is None:
            return (
                {"innings": innings.innings_number, "target": None},
                f"There is no target yet because Innings 1 is still in progress ({innings.batting_team} are {innings.total_runs}/{innings.wickets} in {overs_str} overs).",
                False,
            )
        return (
            {"target": innings.target, "runs": innings.total_runs, "runs_required": runs_req},
            f"The target for {innings.batting_team} is {innings.target}. They need {runs_req} more run(s) to win.",
            True,
        )

    if intent == "runs_required":
        if innings.target is None:
            return (
                {"innings": innings.innings_number, "target": None},
                "Runs required cannot be calculated yet because the first innings is still underway.",
                False,
            )
        max_balls = innings.max_balls or cfg.effective_max_legal_balls
        balls_rem = max(0, max_balls - innings.legal_balls) if max_balls is not None else None
        facts = {
            "batting_team": innings.batting_team,
            "target": innings.target,
            "runs": innings.total_runs,
            "runs_required": runs_req,
            "balls_remaining": balls_rem,
            "required_run_rate": req_rr,
        }
        return (
            facts,
            f"{innings.batting_team} need {runs_req} run(s) from {balls_rem} ball(s) to reach {innings.target} (RRR: {req_rr if req_rr is not None else 'N/A'}).",
            True,
        )

    if intent == "highest_scorer":
        all_batters = [
            {**b, "innings": c["innings_number"], "team": c["batting_team"]}
            for c in card["innings"]
            for b in c.get("batting", [])
        ]
        if not all_batters:
            return (
                {},
                "No batting deliveries have been recorded in the current match cycle yet.",
                False,
            )
        all_batters.sort(key=lambda x: (x["runs"], -x["balls"]), reverse=True)
        top = all_batters[0]
        facts = {
            "top_scorer": top["name"],
            "team": top["team"],
            "runs": top["runs"],
            "balls": top["balls"],
            "fours": top["fours"],
            "sixes": top["sixes"],
            "strike_rate": top["strike_rate"],
        }
        return (
            facts,
            f"{top['name']} ({top['team']}) is the highest scorer with {top['runs']} run(s) off {top['balls']} ball(s) ({top['fours']} fours, {top['sixes']} sixes, SR {top['strike_rate']}).",
            True,
        )

    if intent == "most_wickets":
        all_bowlers = [
            {**bw, "innings": c["innings_number"], "team": c["bowling_team"]}
            for c in card["innings"]
            for bw in c.get("bowling", [])
        ]
        if not all_bowlers:
            return (
                {},
                "No bowling deliveries have been recorded in the current match cycle yet.",
                False,
            )
        all_bowlers.sort(key=lambda x: (x["wickets"], -x["runs_conceded"]), reverse=True)
        top = all_bowlers[0]
        if top["wickets"] == 0:
            return {"wickets": 0}, "No bowler has taken a wicket yet in this match cycle.", False
        facts = {
            "top_bowler": top["name"],
            "team": top["team"],
            "wickets": top["wickets"],
            "runs_conceded": top["runs_conceded"],
            "overs": top["overs"],
            "economy": top["economy"],
        }
        return (
            facts,
            f"{top['name']} ({top['team']}) has taken the most wickets with {top['wickets']} for {top['runs_conceded']} runs in {top['overs']} overs (Economy {top['economy']}).",
            True,
        )

    if intent == "wickets_fallen":
        fow = active_card.get("fall_of_wickets", []) if active_card else []
        facts = {
            "batting_team": innings.batting_team,
            "wickets": innings.wickets,
            "overs": overs_str,
            "fall_of_wickets": fow,
        }
        if innings.wickets == 0:
            return (
                facts,
                f"No wickets have fallen yet for {innings.batting_team} ({innings.total_runs}/0 in {overs_str} overs).",
                True,
            )
        if not fow:
            return (
                facts,
                f"{innings.wickets} wicket(s) have fallen for {innings.batting_team} in {overs_str} overs.",
                True,
            )
        last = fow[-1]
        return (
            facts,
            f"{innings.wickets} wicket(s) have fallen for {innings.batting_team} in {overs_str} overs. Most recent: {last['batter']} ({last['wicket_type']} off {last['bowler']}) at {last['score']}/{last['wicket_number']}.",
            True,
        )

    if intent == "previous_over":
        prev = get_previous_over_summary(
            db, match.id, match.current_cycle, match.current_innings, innings.legal_balls
        )
        if prev is None:
            return {}, "No over has been completed yet in the current innings.", False
        return (
            prev,
            f"Over {prev['over']} bowled by {prev['bowler']}: {prev['runs']} run(s) and {prev['wickets']} wicket(s). Sequence: {' '.join(prev['balls'])}.",
            True,
        )

    if intent == "recent_balls":
        rows = list(
            reversed(
                db.scalars(
                    select(Ball)
                    .where(Ball.match_id == match.id, Ball.cycle == match.current_cycle)
                    .order_by(Ball.seq.desc())
                    .limit(6)
                ).all()
            )
        )
        if not rows:
            return {}, "No deliveries have been bowled yet in the current match cycle.", False
        summary = [
            {
                "over_ball": f"{b.over_number - 1}.{b.ball_number}",
                "total_runs": b.total_runs,
                "wicket": b.wicket,
                "extra_type": b.extra_type,
                "striker": b.striker,
                "bowler": b.bowler,
            }
            for b in rows
        ]
        tokens = [
            "W"
            if s["wicket"]
            else (
                f"{s['total_runs']}({s['extra_type']})" if s["extra_type"] else str(s["total_runs"])
            )
            for s in summary
        ]
        return (
            {"recent_balls": summary},
            f"Last {len(summary)} deliveries: {', '.join(tokens)}.",
            True,
        )

    if intent == "extras_breakdown":
        ex = (
            active_card["extras"]
            if active_card
            else {"wide": 0, "no_ball": 0, "bye": 0, "leg_bye": 0, "total": 0}
        )
        return (
            ex,
            f"Total extras in Innings {innings.innings_number}: {ex['total']} (Wides: {ex['wide']}, No-balls: {ex['no_ball']}, Byes: {ex['bye']}, Leg-byes: {ex['leg_bye']}).",
            True,
        )

    if intent == "dot_balls":
        dots = active_card.get("dot_balls", 0) if active_card else 0
        facts = {
            "innings": innings.innings_number,
            "batting_team": innings.batting_team,
            "dot_balls": dots,
            "overs": overs_str,
        }
        return (
            facts,
            f"In Innings {innings.innings_number}, there have been {dots} dot ball(s) in {overs_str} overs.",
            True,
        )

    if intent == "powerplay_score":
        pp_end = (
            max(r.end_over for r in cfg.powerplay_rules)
            if cfg.powerplay_rules
            else (0 if cfg.is_multi_day else 6)
        )
        if pp_end <= 0:
            return {}, "Powerplay overs do not apply to this format.", False
        pp_balls = db.scalars(
            select(Ball).where(
                Ball.match_id == match.id,
                Ball.cycle == match.current_cycle,
                Ball.innings_number == match.current_innings,
                Ball.over_number <= pp_end,
            )
        ).all()
        if not pp_balls:
            return {}, "The powerplay has not started yet in the current innings.", False
        pp_runs = sum(b.total_runs for b in pp_balls)
        pp_wkts = sum(1 for b in pp_balls if b.wicket)
        pp_legal = sum(1 for b in pp_balls if b.is_legal)
        pp_ov = format_overs(pp_legal, cfg.balls_per_over)
        facts = {
            "innings": innings.innings_number,
            "batting_team": innings.batting_team,
            "powerplay_runs": pp_runs,
            "powerplay_wickets": pp_wkts,
            "overs": pp_ov,
        }
        return (
            facts,
            f"In the powerplay (overs 1–{pp_end}), {innings.batting_team} scored {pp_runs}/{pp_wkts} in {pp_ov} overs.",
            True,
        )

    if intent == "boundaries":
        fours = active_card["fours"] if active_card else 0
        sixes = active_card["sixes"] if active_card else 0
        facts = {
            "fours": fours,
            "sixes": sixes,
            "total_boundaries": fours + sixes,
            "innings": innings.innings_number,
        }
        return (
            facts,
            f"In Innings {innings.innings_number}, {innings.batting_team} have hit {fours} four(s) and {sixes} six(es) ({fours + sixes} total boundaries).",
            True,
        )

    facts = {
        "name": match.name,
        "batting_team": innings.batting_team,
        "bowling_team": innings.bowling_team,
        "innings": innings.innings_number,
        "runs": innings.total_runs,
        "wickets": innings.wickets,
        "overs": overs_str,
        "run_rate": rr,
        "target": innings.target,
        "runs_required": runs_req,
    }
    ans = f"{match.name}: {innings.batting_team} are {innings.total_runs}/{innings.wickets} in {overs_str} overs (Innings {innings.innings_number}, RR {rr})."
    if innings.target is not None:
        ans += f" Chasing {innings.target}, needing {runs_req} more run(s)."
    return facts, ans, True


async def _try_llm_text_to_sql(
    db: Session | None, match: Match, question: str, llm: LLMClient, language: str
) -> dict[str, Any] | None:
    """Safely generate, validate, execute read-only SQL, and narrate verified rows in user language."""
    if not llm.is_configured:
        return None
    engine = db.get_bind() if db is not None else get_engine()
    if engine is None:
        return None

    lang_name = LANGUAGE_NAMES.get(language, "English")
    schema = PUBLIC_SCHEMA_DOC.replace("{match_id}", match.id)
    sql_prompt = (
        "You are a cricket SQL analyst. Translate the user's question into ONE safe read-only SELECT query "
        "against the schema below (works across all matches or scoped to the active match).\n"
        f"Active match_id: '{match.id}' (current_cycle={match.current_cycle}, current_innings={match.current_innings}).\n"
        f"{schema}\n"
        f"USER_QUESTION_JSON: {json.dumps(question)}\n"
        'Return STRICT JSON: {"answerable": true|false, "sql": "SELECT ...", "reason": "short reason if unanswerable"}'
    )
    plan = await llm.generate_json(
        sql_prompt,
        system_instruction="Generate ONLY safe, single-statement ANSI SELECT queries from the schema allowlist.",
        temperature=0.0,
        max_output_tokens=280,
    )
    if not plan or not plan.get("answerable") or not isinstance(plan.get("sql"), str):
        return None

    ok, safe_sql, _reason = validate_safe_select_sql(plan["sql"])
    if not ok:
        return None

    try:
        if db is not None:
            rows = execute_readonly_sql(engine, safe_sql)
        else:
            rows = await asyncio.to_thread(execute_readonly_sql, engine, safe_sql)
    except Exception:
        return None

    if not rows:
        return {
            "answer": "I ran a verified database query for that question, and no matching records were found yet.",
            "intent": "text_to_sql",
            "grounded": False,
            "provider": llm.provider_label,
            "data_snapshot": {"sql": safe_sql, "rows": []},
            "generated_sql": safe_sql,
        }

    narrate_prompt = (
        f"Answer the user's question in 1-2 clear sentences strictly in {lang_name} using ONLY the verified SQL rows below. "
        "Do NOT invent, estimate, or alter any number or player name.\n"
        f"QUESTION: {question}\n"
        f"VERIFIED_ROWS: {json.dumps(rows[:20])}"
    )
    answer = await llm.generate_text(
        narrate_prompt,
        system_instruction=f"You are a zero-hallucination cricket analyst replying in {lang_name}.",
        temperature=0.1,
        max_output_tokens=200,
    )
    if not answer:
        return None

    if not is_numerically_grounded(answer, rows):
        return None

    return {
        "answer": answer,
        "intent": "text_to_sql",
        "grounded": True,
        "provider": llm.provider_label,
        "data_snapshot": {"row_count": len(rows), "rows": rows[:10]},
        "generated_sql": safe_sql,
    }


def _retrieve_facts_scoped(match_id: str, intent: str) -> tuple[dict[str, Any], str, bool]:
    with session_scope() as scoped_db:
        m = scoped_db.get(Match, match_id)
        if m is None:
            raise ValueError(f"Match '{match_id}' not found")
        return _retrieve_facts(scoped_db, m, intent)


async def answer_match_question(
    db: Session | None, match: Match, question: str, gemini: LLMClient, language: str = "en"
) -> dict[str, Any]:
    """Answer using safe LLM Text-to-SQL for open queries + verified fast-path intents, in user language."""
    q_lower = question.lower().strip()
    if any(kw in q_lower for kw in _EXTERNAL_UNSUPPORTED_KEYWORDS):
        if db is not None:
            _, refusal, _ = _retrieve_facts(db, match, "unsupported")
        else:
            _, refusal, _ = await asyncio.to_thread(_retrieve_facts_scoped, match.id, "unsupported")
        return {
            "answer": refusal,
            "intent": "unsupported",
            "grounded": False,
            "provider": "deterministic",
            "data_snapshot": None,
            "generated_sql": None,
        }

    intent = classify_intent(question)
    lang_name = LANGUAGE_NAMES.get(language, "English")

    # Open-ended / arbitrary analytics question -> try safe read-only LLM Text-to-SQL!
    if intent == "unsupported" and gemini.is_configured:
        sql_result = await _try_llm_text_to_sql(db, match, question, gemini, language)
        if sql_result is not None:
            return sql_result

    if db is not None:
        facts, fallback_answer, answerable = _retrieve_facts(db, match, intent)
    else:
        facts, fallback_answer, answerable = await asyncio.to_thread(
            _retrieve_facts_scoped, match.id, intent
        )

    if not answerable or not gemini.is_configured:
        return {
            "answer": fallback_answer,
            "intent": intent,
            "grounded": answerable,
            "provider": "deterministic",
            "data_snapshot": facts or None,
            "generated_sql": None,
        }

    prompt = (
        f"Answer the user's cricket question in 1-2 crisp sentences strictly in {lang_name} using ONLY the verified "
        "VERIFIED_STATS JSON below. NEVER invent, estimate, or alter any number or player name.\n"
        f"QUESTION_JSON: {json.dumps(question)}\n"
        f"VERIFIED_STATS: {json.dumps(facts)}"
    )
    ai_answer = await gemini.generate_text(
        prompt,
        system_instruction=f"You are a grounded cricket stats assistant replying in {lang_name}. Zero hallucination allowed.",
        temperature=0.1,
        max_output_tokens=160,
    )
    if ai_answer and is_numerically_grounded(ai_answer, facts):
        return {
            "answer": ai_answer,
            "intent": intent,
            "grounded": True,
            "provider": gemini.provider_label,
            "data_snapshot": facts,
            "generated_sql": None,
        }

    return {
        "answer": fallback_answer,
        "intent": intent,
        "grounded": True,
        "provider": "deterministic",
        "data_snapshot": facts,
        "generated_sql": None,
    }
