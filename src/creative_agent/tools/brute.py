"""Clean-room exhaustive combinatorial search engine (Brute Genius style).

Implements plan → (user confirm) → launch → results with cost estimation.
No external paid scoring by default; objectives are local callables or simple
heuristics. Designed to be swapped for a real MCP backend later.
"""

from __future__ import annotations

import itertools
import json
import time
import uuid
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional

from ..config import DATA_DIR, DEFAULT_COST_PER_EVAL, MAX_COMBINATIONS, MAX_PLAN_COST_USD


@dataclass
class Plan:
    plan_id: str
    space: Dict[str, List[Any]]
    objective: str
    max_cost_usd: float
    estimated_combinations: int
    estimated_cost_usd: float
    status: str = "planned"  # planned | launched | completed | killed
    created_at: float = field(default_factory=time.time)
    results: Optional[List[Dict[str, Any]]] = None
    top_k: int = 10


class BruteGeniusEngine:
    """In-process exhaustive search with cost gates."""

    def __init__(self, data_dir: Optional[Path] = None):
        self.data_dir = data_dir or (DATA_DIR / "brute")
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self._plans: Dict[str, Plan] = {}
        self._load()

    def _path(self, plan_id: str) -> Path:
        return self.data_dir / f"{plan_id}.json"

    def _save(self, plan: Plan) -> None:
        self._path(plan.plan_id).write_text(
            json.dumps(asdict(plan), indent=2, default=str), encoding="utf-8"
        )
        self._plans[plan.plan_id] = plan

    def _load(self) -> None:
        for p in self.data_dir.glob("*.json"):
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
                plan = Plan(**data)
                self._plans[plan.plan_id] = plan
            except Exception:
                continue

    def plan(
        self,
        space: Dict[str, List[Any]],
        objective: str,
        max_cost_usd: float,
        cost_per_eval: Optional[float] = None,
    ) -> Dict[str, Any]:
        """Estimate size and cost. Does NOT execute."""
        if not space:
            return {"error": "space must be a non-empty dict of discrete dimensions"}
        sizes = [len(v) for v in space.values() if isinstance(v, (list, tuple))]
        if not sizes:
            return {"error": "each dimension in space must be a list of discrete values"}
        n = 1
        for s in sizes:
            n *= max(1, s)
            if n > MAX_COMBINATIONS:
                return {
                    "error": f"search space exceeds MAX_COMBINATIONS ({MAX_COMBINATIONS})",
                    "estimated_combinations": n,
                }
        cpe = cost_per_eval if cost_per_eval is not None else DEFAULT_COST_PER_EVAL
        cost = n * cpe
        if max_cost_usd > MAX_PLAN_COST_USD:
            return {
                "error": f"max_cost_usd exceeds hard ceiling {MAX_PLAN_COST_USD}",
                "estimated_cost_usd": cost,
            }
        if cost > max_cost_usd:
            return {
                "error": "estimated cost exceeds max_cost_usd",
                "estimated_combinations": n,
                "estimated_cost_usd": round(cost, 6),
                "max_cost_usd": max_cost_usd,
                "hint": "Reduce dimensions or raise max_cost_usd after review.",
            }
        plan_id = str(uuid.uuid4())
        plan = Plan(
            plan_id=plan_id,
            space=space,
            objective=objective,
            max_cost_usd=max_cost_usd,
            estimated_combinations=n,
            estimated_cost_usd=round(cost, 6),
        )
        self._save(plan)
        return {
            "plan_id": plan_id,
            "estimated_combinations": n,
            "estimated_cost_usd": plan.estimated_cost_usd,
            "max_cost_usd": max_cost_usd,
            "objective": objective,
            "status": "planned",
            "message": "Plan ready. Call brute_genius_launch only after explicit user confirmation of cost.",
        }

    def launch(self, plan_id: str, confirmed: bool = False) -> Dict[str, Any]:
        """Execute a planned search. Requires confirmed=True."""
        plan = self._plans.get(plan_id)
        if not plan:
            return {"error": f"unknown plan_id: {plan_id}"}
        if plan.status != "planned":
            return {"error": f"plan status is {plan.status}, expected planned"}
        if not confirmed:
            return {
                "error": "launch requires confirmed=True after user cost confirmation",
                "estimated_cost_usd": plan.estimated_cost_usd,
            }
        plan.status = "launched"
        self._save(plan)

        # Enumerate and score
        keys = list(plan.space.keys())
        values = [plan.space[k] for k in keys]
        scored: List[Dict[str, Any]] = []
        for combo in itertools.product(*values):
            params = dict(zip(keys, combo))
            score = self._score(params, plan.objective)
            scored.append({"params": params, "score": score})
        scored.sort(key=lambda x: x["score"], reverse=True)
        plan.results = scored
        plan.status = "completed"
        self._save(plan)
        return {
            "plan_id": plan_id,
            "status": "completed",
            "total_evaluated": len(scored),
            "top": scored[: plan.top_k],
        }

    def results(self, plan_id: str, top_k: int = 10) -> Dict[str, Any]:
        plan = self._plans.get(plan_id)
        if not plan:
            return {"error": f"unknown plan_id: {plan_id}"}
        if not plan.results:
            return {"plan_id": plan_id, "status": plan.status, "results": []}
        return {
            "plan_id": plan_id,
            "status": plan.status,
            "top_k": top_k,
            "results": plan.results[:top_k],
        }

    def status(self, plan_id: str) -> Dict[str, Any]:
        plan = self._plans.get(plan_id)
        if not plan:
            return {"error": f"unknown plan_id: {plan_id}"}
        return {
            "plan_id": plan_id,
            "status": plan.status,
            "estimated_combinations": plan.estimated_combinations,
            "estimated_cost_usd": plan.estimated_cost_usd,
            "has_results": bool(plan.results),
        }

    def kill(self, plan_id: str) -> Dict[str, Any]:
        plan = self._plans.get(plan_id)
        if not plan:
            return {"error": f"unknown plan_id: {plan_id}"}
        plan.status = "killed"
        self._save(plan)
        return {"plan_id": plan_id, "status": "killed"}

    def _score(self, params: Dict[str, Any], objective: str) -> float:
        """Simple local objectives. Extend or replace with real evaluators."""
        obj = objective.lower()
        # Heuristic examples – replace with domain evaluators in production
        if "loudness" in obj or "lufs" in obj:
            # Prefer params near common broadcast targets
            target = -14.0
            val = float(params.get("target_lufs", params.get("lufs", -16)))
            return -abs(val - target)
        if "bitrate" in obj or "size" in obj:
            # Prefer higher quality / lower size trade-off (mock)
            br = float(params.get("bitrate_mbps", 8))
            return br * 0.5 - abs(br - 10)  # soft preference around 10 Mbps
        if "tolerance" in obj or "cad" in obj:
            # Prefer tighter tolerance until cost rises
            tol = float(params.get("tolerance", 0.1))
            return -tol * 10 + (1.0 / max(tol, 1e-6)) * 0.01
        # Default: prefer higher numeric values of a "score" key, else 0
        if "score" in params:
            return float(params["score"])
        return sum(hash(str(v)) % 100 for v in params.values()) / 100.0
