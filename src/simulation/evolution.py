"""Pokémon 3-stage evolution system (Lv 1 -> Lv 10 -> Lv 20 + branching evolutions)."""
from __future__ import annotations


def resolve_stage_for_level(
    line_data: dict,
    level: int,
    current_stage_idx: int,
    stats,
    everstone_active: bool = False,
) -> dict:
    """Return the target stage dict for a given level & stat profile."""
    stages = line_data["stages"]
    if everstone_active:
        return stages[min(current_stage_idx, len(stages) - 1)]

    # Group eligible stages by stage number (1, 2, 3)
    eligible = [s for s in stages if level >= s["min_level"]]
    if not eligible:
        return stages[0]
    max_stage_num = max(s["stage"] for s in eligible)
    candidates = [s for s in eligible if s["stage"] == max_stage_num]
    if len(candidates) == 1:
        return candidates[0]

    # Branching evolution (e.g. Ralts -> Kirlia -> Gardevoir / Gallade)
    for cand in candidates:
        cond = cand.get("branch_condition")
        if cond == "elemental_gte_melee" and stats.elemental_damage >= stats.melee_damage:
            return cand
        if cond == "melee_gt_elemental" and stats.melee_damage > stats.elemental_damage:
            return cand
    return candidates[0]


def next_evolution_info(line_data: dict, current_stage: dict) -> tuple[int | None, str]:
    """Return (required_level, next_name) or (None, 'MAX')."""
    cur_num = current_stage["stage"]
    next_cands = [s for s in line_data["stages"] if s["stage"] == cur_num + 1]
    if not next_cands:
        return None, "MAX"
    req_lv = next_cands[0]["min_level"]
    names = " / ".join(s["name"] for s in next_cands)
    return req_lv, names
