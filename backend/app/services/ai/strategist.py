"""AI Cricket Strategist — evidence-separated tactical intelligence grounded in DB telemetry.

Every insight strictly separates:
  - verified_stats       : Direct database facts (scores, wickets, balls, economy, matchups)
  - calculated_insights  : Deterministic formulas (run rates, phase splits, turning points)
  - model_estimates      : Probabilistic model outputs (explicitly labeled estimates)
  - tactical_suggestions : Non-binding strategic recommendations (never stated as facts)
"""

from __future__ import annotations

import asyncio
import json
from typing import Any

from sqlalchemy.orm import Session

from app.db.session import session_scope
from app.models import Match
from app.services.ai.ask_match import is_numerically_grounded
from app.services.ai.provider import LLMClient
from app.services.analytics import compute_match_analytics
from app.services.formats import get_format_config
from app.services.match_engine import compute_scorecard, get_active_innings
from app.services.scoring import calculate_required_run_rate, calculate_run_rate, format_overs


def _build_strategist_prep(
    db: Session, match: Match, question: str | None
) -> dict[str, Any]:
    cfg = get_format_config(match.format, match.format_config, match.overs_per_innings)
    bpo = cfg.balls_per_over
    innings = get_active_innings(db, match)
    scorecard = compute_scorecard(db, match.id, cycle=match.current_cycle)
    analytics = compute_match_analytics(db, match.id, cycle=match.current_cycle)

    active_card = next(
        (c for c in scorecard["innings"] if c["innings_number"] == match.current_innings),
        scorecard["innings"][-1] if scorecard["innings"] else None,
    )
    active_an = next(
        (a for a in analytics["innings"] if a["innings_number"] == match.current_innings),
        analytics["innings"][-1] if analytics["innings"] else None,
    )

    crr = calculate_run_rate(innings.total_runs, innings.legal_balls, bpo)
    max_balls = innings.max_balls or cfg.effective_max_legal_balls
    runs_req, req_rr = calculate_required_run_rate(
        innings.target,
        innings.total_runs,
        innings.legal_balls,
        match.overs_per_innings if max_balls is not None else None,
        balls_per_over=bpo,
        max_legal_balls=max_balls,
    )

    verified_stats: list[str] = [
        f"{innings.batting_team}: {innings.total_runs}/{innings.wickets} in {format_overs(innings.legal_balls, bpo)} ({cfg.display_name}).",
    ]
    if active_card and active_card.get("batting"):
        top_bat = max(active_card["batting"], key=lambda x: x["runs"])
        verified_stats.append(
            f"Top active-innings batter: {top_bat['name']} — {top_bat['runs']} ({top_bat['balls']} balls, SR {top_bat['strike_rate']})."
        )
    if active_card and active_card.get("bowling"):
        top_bowl = max(active_card["bowling"], key=lambda x: (x["wickets"], -x["runs_conceded"]))
        verified_stats.append(
            f"Leading active-innings bowler: {top_bowl['name']} — {top_bowl['wickets']}/{top_bowl['runs_conceded']} in {top_bowl['overs']} (Econ {top_bowl['economy']})."
        )
    if innings.target is not None:
        verified_stats.append(f"Target set: {innings.target} ({runs_req} run(s) still required).")

    calculated_insights: list[str] = [f"Current Run Rate: {crr:.2f} per over."]
    if req_rr is not None:
        pressure = req_rr - crr
        calculated_insights.append(
            f"Required Run Rate: {req_rr:.2f} ({'ahead of' if pressure <= 0 else 'behind'} required pace by {abs(pressure):.2f} RPO)."
        )
    if active_an and active_an.get("phases"):
        best_phase = max(active_an["phases"], key=lambda p: p["run_rate"])
        calculated_insights.append(
            f"Highest scoring phase so far: {best_phase['phase'].replace('_', ' ').title()} at {best_phase['run_rate']} RPO ({best_phase['runs']}/{best_phase['wickets']})."
        )
    if analytics.get("turning_points"):
        tp = analytics["turning_points"][0]
        calculated_insights.append(f"Key turning point: {tp['title']} — {tp['detail']}")

    model_estimates: list[str] = []
    wp = active_card.get("win_probability") if active_card else None
    if wp:
        if cfg.is_multi_day and wp.get("draw_pct"):
            model_estimates.append(
                f"Estimated outcome probabilities (model estimate): {innings.batting_team} {wp['batting_pct']}%, Draw {wp['draw_pct']}%, {innings.bowling_team} {wp['bowling_pct']}%."
            )
        else:
            model_estimates.append(
                f"Estimated win probability (model estimate): {innings.batting_team} {wp['batting_pct']}% vs {innings.bowling_team} {wp['bowling_pct']}%."
            )
    if active_card and active_card.get("projected_score"):
        model_estimates.append(
            f"Projected innings total at current pace/wickets (estimate): {active_card['projected_score']}."
        )

    # Deterministic tactical suggestions
    tactical_suggestions: list[str] = []
    if cfg.is_multi_day:
        tactical_suggestions.append(
            "Build a controlled session partnership to push the lead/reduce the deficit without losing clusters of wickets."
        )
        tactical_suggestions.append(
            "With red-ball timing flexible, rotate strike early and target tired spells before the next new ball."
        )
    elif innings.target is not None and req_rr is not None:
        next5 = round(max(crr, req_rr) * 5)
        if req_rr > crr + 1.5:
            tactical_suggestions.append(
                f"Target ~{next5} runs across the next 5 overs by looking for low-risk boundary matchups rather than reckless swings."
            )
        else:
            tactical_suggestions.append(
                f"Chase is under control — targeting ~{next5} runs over the next 5 overs keeps wickets in hand for the finish."
            )
        tactical_suggestions.append(
            "Bowling side should hunt for dot-ball pressure in the middle phase to force the required rate higher."
        )
    else:
        target5 = round(max(7.5, crr) * 5)
        tactical_suggestions.append(
            f"With {10 - innings.wickets} wickets in hand, aiming for ~{target5} runs in the next 5 overs sets up a strong finish."
        )
        tactical_suggestions.append(
            "Use the best economical bowler against the highest-strike-rate batter to disrupt boundary rhythm."
        )

    headline = f"{match.format} Strategic Briefing — {innings.batting_team} ({innings.total_runs}/{innings.wickets})"
    context = {
        "match": match.name,
        "format": match.format,
        "question": question,
        "verified_stats": verified_stats,
        "calculated_insights": calculated_insights,
        "model_estimates": model_estimates,
    }
    return {
        "match_id": match.id,
        "format": match.format,
        "data_source": match.data_source,
        "headline": headline,
        "verified_stats": verified_stats,
        "calculated_insights": calculated_insights,
        "model_estimates": model_estimates,
        "tactical_suggestions": tactical_suggestions,
        "context": context,
    }


def _load_strategist_prep_scoped(match_id: str, question: str | None) -> dict[str, Any]:
    with session_scope() as scoped_db:
        m = scoped_db.get(Match, match_id)
        if m is None:
            raise ValueError(f"Match '{match_id}' not found")
        return _build_strategist_prep(scoped_db, m, question)


async def generate_match_strategy(
    db: Session | None,
    match: Match,
    llm: LLMClient,
    *,
    question: str | None = None,
    language: str = "en",
) -> dict[str, Any]:
    """Generate structured strategic intelligence for a match with full evidence typing."""
    if db is not None:
        prep = _build_strategist_prep(db, match, question)
    else:
        prep = await asyncio.to_thread(_load_strategist_prep_scoped, match.id, question)

    verified_stats = prep["verified_stats"]
    calculated_insights = prep["calculated_insights"]
    model_estimates = prep["model_estimates"]
    tactical_suggestions = prep["tactical_suggestions"]
    headline = prep["headline"]
    context = prep["context"]
    provider = "deterministic"
    direct_answer = None

    if llm.is_configured:
        prompt = (
            "You are an AI Cricket Strategist. Based STRICTLY on the verified JSON context, "
            "provide a concise tactical briefing. Never fabricate numbers or present estimates as guarantees.\n"
            f"Reply in language code '{language}'.\n"
            f"CONTEXT: {json.dumps(context)}\n"
            'Return STRICT JSON: {"headline": string, "direct_answer": string, "tactical_suggestions": [string, string]}'
        )
        parsed = await llm.generate_json(
            prompt,
            system_instruction="You are a grounded cricket strategist separating facts from estimates and suggestions.",
            temperature=0.25,
            max_output_tokens=260,
        )
        if parsed and isinstance(parsed.get("tactical_suggestions"), list):
            used_llm = False
            sugs = [
                str(s).strip()
                for s in parsed["tactical_suggestions"]
                if str(s).strip() and is_numerically_grounded(str(s), context)
            ]
            if sugs:
                tactical_suggestions = sugs[:3]
                used_llm = True
            if (
                isinstance(parsed.get("headline"), str)
                and parsed["headline"].strip()
                and is_numerically_grounded(parsed["headline"], context)
            ):
                headline = parsed["headline"].strip()
                used_llm = True
            if (
                isinstance(parsed.get("direct_answer"), str)
                and parsed["direct_answer"].strip()
                and is_numerically_grounded(parsed["direct_answer"], context)
            ):
                direct_answer = parsed["direct_answer"].strip()
                used_llm = True
            if used_llm:
                provider = llm.provider_label

    return {
        "match_id": prep["match_id"],
        "format": prep["format"],
        "data_source": prep["data_source"],
        "provider": provider,
        "headline": headline,
        "direct_answer": direct_answer,
        "verified_stats": verified_stats,
        "calculated_insights": calculated_insights,
        "model_estimates": model_estimates,
        "tactical_suggestions": tactical_suggestions,
        "disclaimer": "Probabilities and projections are model estimates; tactical suggestions are speculative and not guaranteed outcomes.",
    }
