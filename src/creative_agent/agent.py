"""Lightweight local agent loop that follows the master prompt routing rules.

This is a demonstration host: it does not drive a real GUI. It shows how a
planner should call the MCP tools (or the in-process engines) according to the
safety and routing rules.
"""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

from .config import system_prompt
from .tools import (
    BruteGeniusEngine,
    PeditEngine,
    CallikinoEngine,
    ShortcutEngine,
    CadEngine,
)


class CreativeAgent:
    """Minimal rule-based router for creative tasks."""

    def __init__(self):
        self.brute = BruteGeniusEngine()
        self.pedit = PeditEngine()
        self.audio = CallikinoEngine()
        self.video = ShortcutEngine()
        self.cad = CadEngine()
        self.history: List[Dict[str, Any]] = []

    def prompt(self) -> str:
        return system_prompt()

    def handle(self, user_message: str) -> Dict[str, Any]:
        """Very simple intent router for demo / testing. Real hosts use an LLM
        with the system prompt and the MCP tools.
        """
        msg = user_message.lower().strip()
        self.history.append({"role": "user", "content": user_message})

        # 1. Combinatorial / optimization
        if any(k in msg for k in ("best eq", "optimal", "bitrate comparison", "search space", "brute")):
            # Demo space
            space = {
                "low_shelf_db": [-3, 0, 3],
                "presence_db": [0, 2, 4],
                "target_lufs": [-16, -14, -12],
            }
            result = self.brute.plan(
                space=space,
                objective="loudness / LUFS target",
                max_cost_usd=0.05,
            )
            reply = {
                "intent": "brute_genius_plan",
                "result": result,
                "next": "Show cost to user. If they confirm, call brute_genius_launch(plan_id, confirmed=True).",
            }
            self.history.append({"role": "assistant", "content": reply})
            return reply

        # 2. Image
        if any(k in msg for k in ("edit image", "brighten", "contrast", "photo", "pedit")):
            reply = {
                "intent": "pedit",
                "guidance": (
                    "1. pedit_project_open(path)\n"
                    "2. pedit_apply(project_id, operation, params)\n"
                    "3. pedit_preview(project_id)\n"
                    "4. Only on explicit user request: pedit_export(..., confirmed=True)"
                ),
            }
            self.history.append({"role": "assistant", "content": reply})
            return reply

        # 3. Audio
        if any(k in msg for k in ("duck", "mix audio", "volume", "callikino")):
            reply = {
                "intent": "callikino",
                "guidance": (
                    "1. callikino_import_asset(path, name)\n"
                    "2. callikino_set_volume / callikino_audio_duck\n"
                    "3. callikino_generate_ffmpeg_command(output)\n"
                    "4. Only on explicit user request: callikino_render(..., confirmed=True)"
                ),
            }
            self.history.append({"role": "assistant", "content": reply})
            return reply

        # 4. Video → Premiere
        if any(k in msg for k in ("premiere", "rough cut", "the_shortcut", "export xml")):
            reply = {
                "intent": "shortcut_premiere",
                "guidance": (
                    "Use shortcut_premiere(project_dir, run_dir) or build with "
                    "shortcut_new_sequence → shortcut_add_clip → shortcut_export_premiere. "
                    "Do NOT hand-write XML."
                ),
            }
            self.history.append({"role": "assistant", "content": reply})
            return reply

        # 5. CAD (Computer-Aided Design)
        if any(k in msg for k in (
            "cad", "parametric", "tolerance", "wall thickness",
            "mechanical", "openscad", "freecad", "step file", "stl",
        )):
            reply = {
                "intent": "cad",
                "guidance": (
                    "CAD = Computer-Aided Design (not automobiles).\n"
                    "1. cad_project_new(name, units='mm', parameters={...})\n"
                    "2. cad_add_feature(project_id, kind='box'|'cylinder'|'hole'|..., params)\n"
                    "3. cad_set_parameter / cad_optimize_hint → brute_genius_plan for tolerances\n"
                    "4. cad_export_openscad or cad_export_json"
                ),
            }
            self.history.append({"role": "assistant", "content": reply})
            return reply

        # 6. Default
        reply = {
            "intent": "native_or_clarify",
            "message": (
                "No specialized creative tool matched. "
                "For screen/voice actions use the host (Freefall or compatible) native tools. "
                "Or rephrase: best EQ / edit image / duck audio / premiere cut / CAD part."
            ),
        }
        self.history.append({"role": "assistant", "content": reply})
        return reply


def main() -> None:
    agent = CreativeAgent()
    print("Creative Toolchain Agent (demo router)")
    print("System prompt loaded ({} chars)".format(len(agent.prompt())))
    print("Type a request (or 'quit'):")
    while True:
        try:
            line = input("> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not line or line.lower() in ("q", "quit", "exit"):
            break
        out = agent.handle(line)
        print(json.dumps(out, indent=2, default=str))


if __name__ == "__main__":
    main()
