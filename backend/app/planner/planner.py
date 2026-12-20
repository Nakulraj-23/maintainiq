"""Planner: turn a checked diagnosis into a draft work order, using tools.

This is a small, bounded agent loop:
  - The model sees the diagnosis, the failure mode's usual parts and labour,
    the tool list, and the results of the tools called so far.
  - Each turn it answers with ONE JSON object: either
        {"tool": "<name>", "args": {...}}       to call a tool, or
        {"final": {...}}                        to finish.
  - Code runs the tool (after validating arguments) and loops, at most
    MAX_STEPS times. If the model never finishes, the plan is marked
    incomplete; nothing is guessed.
Code, not the model, does the arithmetic: the cost shown is recomputed from
the tool, and the slot must be one a tool returned. The result is a draft
with status "pending_approval": nothing happens until a supervisor approves.
"""
from __future__ import annotations

import json
from datetime import datetime

from sqlalchemy.orm import Session

from app.knowledge.library import load_library
from app.llm.router import complete_json, register_offline
from app.models import Alert, AuditEvent, Diagnosis, WorkOrder
from app.planner.tools import SPEC, ToolError, estimate_cost, run_tool

MAX_STEPS = 5  # stock, slot, cost, finish + one spare

SYSTEM = """You plan maintenance work for an air compressor. You can call tools; you cannot book or buy anything.
Each reply is ONE JSON object, either {"tool": "<name>", "args": {...}} or
{"final": {"title": "...", "parts": [{"part_no": "...", "qty": 1}], "slot_id": <id or null>, "labour_hours": <number>,
           "notes": [{"text": "...", "refs": ["tool:<name>"]}]}}.
Check stock for the usual parts, find a downtime slot long enough for the labour, estimate the cost, then finish.
Only use part numbers and slot ids that tools returned. Every note must cite the tool output it relies on."""


def _plan_context(diag: Diagnosis) -> dict:
    mode = diag.gated.get("failure_mode")
    doc = next((d for d in load_library() if d.slug == mode), None)
    return {
        "failure_mode": mode,
        "title": doc.title if doc else None,
        "usual_parts": doc.parts if doc else [],
        "labour_hours": doc.labour_hours if doc else 0,
        "actions": [k["text"] for k in diag.gated["kept"] if k["kind"] == "actions"],
        "history": [],
    }


def _user_prompt(ctx: dict) -> str:
    return (f"Diagnosis: {ctx['failure_mode']} ({ctx['title']})\nUsual parts: {ctx['usual_parts']}\n"
            f"Usual labour hours: {ctx['labour_hours']}\nActions: {json.dumps(ctx['actions'])}\n"
            f"Tools: {json.dumps(SPEC)}\nTool calls so far: {json.dumps(ctx['history'])}")


@register_offline("plan_step")
def offline_plan_step(ctx: dict) -> dict:
    done = {h["tool"]: h for h in ctx["history"] if "result" in h}
    if "check_parts_stock" not in done and ctx["usual_parts"]:
        return {"tool": "check_parts_stock", "args": {"part_nos": ctx["usual_parts"]}}
    if "find_downtime_slot" not in done:
        return {"tool": "find_downtime_slot", "args": {"hours": max(ctx["labour_hours"], 0.5)}}
    stock = done.get("check_parts_stock", {}).get("result", {}).get("parts", [])
    parts = [{"part_no": p["part_no"], "qty": 1} for p in stock if p["found"]]
    if "estimate_cost" not in done:
        return {"tool": "estimate_cost", "args": {"parts": parts, "labour_hours": ctx["labour_hours"]}}
    slot = done["find_downtime_slot"]["result"]
    notes = []
    short = [p["part_no"] for p in stock if p["found"] and p["stock_qty"] < 1]
    notes.append({"text": "Parts out of stock: " + ", ".join(short) if short else "All parts are in stock.",
                  "refs": ["tool:check_parts_stock"]})
    if slot.get("slot_id"):
        when = datetime.fromisoformat(slot["start"]).strftime("%d %b %Y, %H:%M")
        notes.append({"text": f"Earliest free maintenance window starts {when}.",
                      "refs": ["tool:find_downtime_slot"]})
    return {"final": {"title": f"Repair: {ctx['title']}", "parts": parts, "slot_id": slot.get("slot_id"),
                      "labour_hours": ctx["labour_hours"], "notes": notes}}


def plan(db: Session, diag: Diagnosis, actor: str, now: datetime) -> WorkOrder:
    if diag.verdict == "abstain":
        raise ValueError("The diagnosis abstained; a person must investigate before planning.")
    alert = db.get(Alert, diag.alert_id)
    ctx = _plan_context(diag)
    final, providers = None, []
    for _ in range(MAX_STEPS):
        r = complete_json(db, "plan_step", SYSTEM, _user_prompt(ctx), ctx)
        providers.append(f"{r.provider}/{r.model}")
        if "final" in r.data and isinstance(r.data["final"], dict):
            final = r.data["final"]
            break
        name, args = r.data.get("tool"), r.data.get("args") or {}
        step = {"tool": name, "args": args}
        try:
            step["result"] = run_tool(db, str(name), args, alert.asset_id, now)
        except ToolError as exc:
            step["error"] = str(exc)
        ctx["history"].append(step)

    results = {h["tool"]: h["result"] for h in ctx["history"] if "result" in h}
    problems = []
    if final is None:
        problems.append(f"The planner did not finish within {MAX_STEPS} steps.")
        final = {"title": f"Investigate: {ctx['title']}", "parts": [], "slot_id": None,
                 "labour_hours": ctx["labour_hours"], "notes": []}

    # Validate the model's final answer against what the tools actually returned.
    known_parts = {p["part_no"] for p in results.get("check_parts_stock", {}).get("parts", []) if p["found"]}
    parts = [p for p in final.get("parts") or [] if isinstance(p, dict) and p.get("part_no") in known_parts]
    if len(parts) != len(final.get("parts") or []):
        problems.append("Removed parts that the stock check did not return.")
    slot_id = final.get("slot_id")
    if slot_id is not None and slot_id != results.get("find_downtime_slot", {}).get("slot_id"):
        problems.append("Removed a slot that the slot search did not return.")
        slot_id = None
    labour = float(final.get("labour_hours") or ctx["labour_hours"] or 0)
    cost = estimate_cost(db, parts, labour)  # recomputed by code
    notes = [n for n in final.get("notes") or []
             if isinstance(n, dict) and all(str(r).removeprefix("tool:") in results for r in n.get("refs") or ["x"])]

    wo = WorkOrder(
        alert_id=alert.id, diagnosis_id=diag.id, title=str(final.get("title") or "Repair")[:250],
        plan={"failure_mode": ctx["failure_mode"], "actions": ctx["actions"], "parts": parts,
              "labour_hours": labour, "cost": cost, "notes": notes, "tool_calls": ctx["history"],
              "problems": problems, "steps": len(providers), "providers": providers},
        cost_inr=cost["total_inr"], slot_id=slot_id, created_by=actor,
    )
    db.add(wo)
    db.flush()
    db.add(AuditEvent(actor=actor, action="workorder.drafted", entity="work_order", entity_id=wo.id,
                      details={"alert_id": alert.id, "cost_inr": wo.cost_inr, "slot_id": slot_id,
                               "steps": len(providers), "problems": problems}))
    db.commit()
    return wo
