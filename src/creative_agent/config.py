"""Configuration helpers."""

from __future__ import annotations

import os
from pathlib import Path

# Default locations
PACKAGE_ROOT = Path(__file__).resolve().parent.parent.parent
PROMPTS_DIR = PACKAGE_ROOT / "prompts"
DATA_DIR = Path(os.environ.get("CREATIVE_AGENT_DATA", Path.home() / ".creative-agent"))
DATA_DIR.mkdir(parents=True, exist_ok=True)

# Cost model for brute-force planning (USD per evaluation; adjust to your backend)
DEFAULT_COST_PER_EVAL = float(os.environ.get("BRUTE_COST_PER_EVAL", "0.002"))

# Safety ceilings
MAX_PLAN_COST_USD = float(os.environ.get("MAX_PLAN_COST_USD", "5.0"))
MAX_COMBINATIONS = int(os.environ.get("MAX_COMBINATIONS", "50000"))

def system_prompt() -> str:
    """Load the master system prompt."""
    path = PROMPTS_DIR / "system.md"
    if path.exists():
        return path.read_text(encoding="utf-8")
    return "You are a creative-process agent. Prefer plan → confirm → execute."
