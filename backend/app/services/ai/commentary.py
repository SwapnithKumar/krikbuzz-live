"""One-line AI ball commentary + G2 innings summary with deterministic cricket fallbacks."""

from __future__ import annotations

import hashlib
from typing import Any

from app.services.ai.gemini import GeminiClient

_WICKET_TEMPLATES = [
    "{over_ball} OUT! {bowler} strikes — {dismissed} departs ({wicket_type})! Score {score}.",
    "{over_ball} Massive breakthrough! {bowler} removes {dismissed} ({wicket_type}). {score}.",
    "{over_ball} Timber and celebration! {dismissed} is out ({wicket_type}) off {bowler}. {score}.",
]
_SIX_TEMPLATES = [
    "{over_ball} SIX! {striker} launches {bowler} way over the rope! {score}.",
    "{over_ball} BOOM! Clean strike from {striker} off {bowler} for six runs. {score}.",
    "{over_ball} Into the stands! {striker} clears the boundary with ease off {bowler}. {score}.",
]
_FOUR_TEMPLATES = [
    "{over_ball} FOUR! {striker} finds the gap beautifully against {bowler}. {score}.",
    "{over_ball} Cracked away for four by {striker} off {bowler}! {score}.",
    "{over_ball} Timed to perfection — four runs for {striker} off {bowler}. {score}.",
]
_DOT_TEMPLATES = [
    "{over_ball} Dot ball. Tight line from {bowler}, {striker} defends solidly.",
    "{over_ball} No run — {bowler} keeps the pressure on {striker}.",
    "{over_ball} Good discipline by {bowler}; {striker} lets it pass safely.",
]
_SINGLE_TEMPLATES = [
    "{over_ball} {runs} run — {striker} rotates strike against {bowler}. {score}.",
    "{over_ball} Quick {runs} off {bowler}; {striker} keeps the scoreboard ticking. {score}.",
]
_TWO_THREE_TEMPLATES = [
    "{over_ball} {runs} runs! Good running between the wickets by {striker} off {bowler}. {score}.",
    "{over_ball} Worked into space for {runs} runs off {bowler}. {score}.",
]


def _pick(templates: list[str], seed: int) -> str:
    return templates[seed % len(templates)]


def deterministic_ball_commentary(ball_event: dict[str, Any]) -> str:
    """Crisp, strictly grounded single-line commentary derived solely from ball data."""
    seq = int(ball_event.get("seq", 0))
    over_num = int(ball_event.get("over", 1))
    ball_num = int(ball_event.get("ball", 1))
    over_ball = f"{over_num - 1}.{ball_num}"
    striker = str(ball_event.get("striker", "Batter"))
    bowler = str(ball_event.get("bowler", "Bowler"))
    batter_runs = int(ball_event.get("batter_runs", 0))
    extras = int(ball_event.get("extras", 0))
    extra_type = ball_event.get("extra_type")
    wicket = bool(ball_event.get("wicket", False))
    wicket_type = str(ball_event.get("wicket_type") or "out").replace("_", " ")
    dismissed = str(ball_event.get("dismissed_batter") or striker)
    score_obj = ball_event.get("score") or {}
    score = f"{score_obj.get('runs', 0)}/{score_obj.get('wickets', 0)}"

    seed = int(hashlib.md5(f"{seq}-{over_ball}".encode()).hexdigest()[:8], 16)

    if wicket:
        return _pick(_WICKET_TEMPLATES, seed).format(
            over_ball=over_ball,
            bowler=bowler,
            dismissed=dismissed,
            wicket_type=wicket_type,
            score=score,
        )
    if extra_type == "wide":
        return f"{over_ball} Wide from {bowler}, {extras} extra run{'s' if extras != 1 else ''} added. {score}."
    if extra_type == "no_ball":
        return f"{over_ball} No-ball by {bowler}! {int(ball_event.get('total_runs', extras))} total run(s) added. {score}."
    if extra_type == "bye":
        return f"{over_ball} {extras} bye(s) taken off {bowler} as the ball slips past the keeper. {score}."
    if extra_type == "leg_bye":
        return f"{over_ball} {extras} leg-bye(s) off the pads against {bowler}. {score}."
    if batter_runs == 6:
        return _pick(_SIX_TEMPLATES, seed).format(
            over_ball=over_ball, striker=striker, bowler=bowler, score=score
        )
    if batter_runs == 4:
        return _pick(_FOUR_TEMPLATES, seed).format(
            over_ball=over_ball, striker=striker, bowler=bowler, score=score
        )
    if batter_runs == 0:
        return _pick(_DOT_TEMPLATES, seed).format(
            over_ball=over_ball, striker=striker, bowler=bowler
        )
    if batter_runs == 1:
        return _pick(_SINGLE_TEMPLATES, seed).format(
            over_ball=over_ball, runs=1, striker=striker, bowler=bowler, score=score
        )
    return _pick(_TWO_THREE_TEMPLATES, seed).format(
        over_ball=over_ball, runs=batter_runs, striker=striker, bowler=bowler, score=score
    )


async def generate_ball_commentary(
    ball_event: dict[str, Any], gemini: GeminiClient, *, force_deterministic: bool = False
) -> tuple[str, str]:
    """Generate one line of commentary from ball data only. Never raises."""
    if gemini.is_configured and not force_deterministic:
        facts = {
            "over_ball": f"{int(ball_event['over']) - 1}.{ball_event['ball']}",
            "striker": ball_event.get("striker"),
            "bowler": ball_event.get("bowler"),
            "batter_runs": ball_event.get("batter_runs"),
            "extras": ball_event.get("extras"),
            "extra_type": ball_event.get("extra_type"),
            "total_runs": ball_event.get("total_runs"),
            "wicket": ball_event.get("wicket"),
            "wicket_type": ball_event.get("wicket_type"),
            "dismissed_batter": ball_event.get("dismissed_batter"),
            "score": f"{ball_event['score']['runs']}/{ball_event['score']['wickets']}",
            "overs": ball_event["score"]["overs"],
        }
        prompt = (
            "Write ONE crisp, natural broadcast-style cricket commentary line (max 18 words) for this ball. "
            "Do NOT start with 'In over X.Y' or mention 'no extras' or 'no wickets'. "
            "Use ONLY the provided JSON facts — do NOT invent speeds, stadium details, or history.\n"
            f"DELIVERY_FACTS: {facts}"
        )
        text = await gemini.generate_text(
            prompt,
            system_instruction="You are a concise, factual live cricket commentator.",
            temperature=0.5,
            max_output_tokens=60,
            timeout=6.0,
        )
        if text:
            one_line = " ".join(text.splitlines()).strip()
            if len(one_line) > 220:
                one_line = one_line[:217].rstrip() + "..."
            return one_line, gemini.provider_label

    return deterministic_ball_commentary(ball_event), "deterministic"


def deterministic_innings_summary(innings_card: dict[str, Any]) -> tuple[str, list[str]]:
    batting_team = innings_card["batting_team"]
    runs = innings_card["total_runs"]
    wickets = innings_card["wickets"]
    overs = innings_card["overs"]
    rr = innings_card["run_rate"]
    fours = innings_card.get("fours", 0)
    sixes = innings_card.get("sixes", 0)

    headline = f"{batting_team} finished on {runs}/{wickets} in {overs} overs (RR {rr})."
    highlights: list[str] = []

    batting = sorted(innings_card.get("batting", []), key=lambda x: x["runs"], reverse=True)
    if batting:
        top = batting[0]
        highlights.append(
            f"Top scorer: {top['name']} scored {top['runs']} off {top['balls']} balls "
            f"({top['fours']} fours, {top['sixes']} sixes)."
        )
    else:
        highlights.append(f"Team posted {runs}/{wickets} at a run rate of {rr}.")

    bowling = sorted(
        innings_card.get("bowling", []),
        key=lambda x: (x["wickets"], -x["runs_conceded"]),
        reverse=True,
    )
    if bowling and bowling[0]["wickets"] > 0:
        tb = bowling[0]
        highlights.append(
            f"Best bowler: {tb['name']} took {tb['wickets']} wicket(s) for {tb['runs_conceded']} runs in {tb['overs']} overs."
        )
    else:
        highlights.append(
            f"Total extras conceded: {innings_card.get('extras', {}).get('total', 0)} runs."
        )

    highlights.append(f"Boundary count: {fours} fours and {sixes} sixes across {overs} overs.")
    return headline, highlights[:3]


async def generate_innings_summary(
    innings_card: dict[str, Any], gemini: GeminiClient
) -> tuple[str, list[str], str]:
    """Generate an AI innings summary with exactly 3 grounded highlights (G2)."""
    fallback_headline, fallback_highlights = deterministic_innings_summary(innings_card)
    if not gemini.is_configured:
        return fallback_headline, fallback_highlights, "deterministic"

    facts = {
        "batting_team": innings_card["batting_team"],
        "total_runs": innings_card["total_runs"],
        "wickets": innings_card["wickets"],
        "overs": innings_card["overs"],
        "run_rate": innings_card["run_rate"],
        "fours": innings_card.get("fours", 0),
        "sixes": innings_card.get("sixes", 0),
        "top_batters": sorted(
            innings_card.get("batting", []), key=lambda x: x["runs"], reverse=True
        )[:3],
        "top_bowlers": sorted(
            innings_card.get("bowling", []), key=lambda x: x["wickets"], reverse=True
        )[:3],
    }
    prompt = (
        "Summarize this completed cricket innings strictly using the JSON facts. "
        'Return JSON: {"headline": string, "highlights": [string, string, string]} '
        "with EXACTLY 3 concise highlights. Do not invent any statistics.\n"
        f"INNINGS_FACTS: {facts}"
    )
    parsed = await gemini.generate_json(
        prompt,
        system_instruction="You summarize verified cricket innings data strictly as JSON.",
        temperature=0.3,
        max_output_tokens=220,
    )
    if (
        parsed
        and isinstance(parsed.get("headline"), str)
        and isinstance(parsed.get("highlights"), list)
        and len(parsed["highlights"]) == 3
    ):
        highlights = [str(h).strip() for h in parsed["highlights"] if str(h).strip()]
        if len(highlights) == 3:
            return parsed["headline"].strip(), highlights, gemini.provider_label

    return fallback_headline, fallback_highlights, "deterministic"
