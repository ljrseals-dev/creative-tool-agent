"""MCP server exposing creative toolchain tools.

Run:
  python -m creative_agent.server

Or register with any MCP client / Freefall-compatible host:
  python -m creative_agent.server
"""

from __future__ import annotations

import json
from typing import Any, Dict, Optional

try:
    from mcp.server.fastmcp import FastMCP
except ImportError:
    # Minimal fallback so the package still imports without mcp installed
    FastMCP = None  # type: ignore

from .tools import (
    BruteGeniusEngine,
    PeditEngine,
    CallikinoEngine,
    ShortcutEngine,
    CadEngine,
)
from .config import system_prompt

brute = BruteGeniusEngine()
pedit = PeditEngine()
callikino = CallikinoEngine()
shortcut = ShortcutEngine()
cad = CadEngine()


def create_server() -> Any:
    if FastMCP is None:
        raise RuntimeError(
            "mcp package required. Install with: pip install mcp"
        )
    mcp = FastMCP("creative-toolchain-agent")

    # ----- Brute Genius -----
    @mcp.tool()
    def brute_genius_plan(
        space: Dict[str, list],
        objective: str,
        max_cost_usd: float,
    ) -> Dict[str, Any]:
        """Plan exhaustive combinatorial search. Returns cost estimate. Does NOT execute.
        ALWAYS call this first. Never launch without user confirmation of cost.
        """
        return brute.plan(space=space, objective=objective, max_cost_usd=max_cost_usd)

    @mcp.tool()
    def brute_genius_launch(plan_id: str, confirmed: bool = False) -> Dict[str, Any]:
        """Launch a planned search. REQUIRES confirmed=True after user cost confirmation."""
        return brute.launch(plan_id=plan_id, confirmed=confirmed)

    @mcp.tool()
    def brute_genius_results(plan_id: str, top_k: int = 10) -> Dict[str, Any]:
        """Get top_k ranked combinations for a completed plan."""
        return brute.results(plan_id=plan_id, top_k=top_k)

    @mcp.tool()
    def brute_genius_status(plan_id: str) -> Dict[str, Any]:
        """Status of a plan."""
        return brute.status(plan_id=plan_id)

    @mcp.tool()
    def brute_genius_kill(plan_id: str) -> Dict[str, Any]:
        """Kill / cancel a plan."""
        return brute.kill(plan_id=plan_id)

    # ----- pedit (image) -----
    @mcp.tool()
    def pedit_project_open(path: str) -> Dict[str, Any]:
        """Open an image as a non-destructive project."""
        return pedit.project_open(path)

    @mcp.tool()
    def pedit_apply(
        project_id: str,
        operation: str,
        params: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Apply a non-destructive layer operation (brightness, contrast, blur, etc.)."""
        return pedit.apply(project_id, operation, params)

    @mcp.tool()
    def pedit_preview(project_id: str, out_path: Optional[str] = None) -> Dict[str, Any]:
        """Render a preview of the current op stack. Prefer this before claiming done."""
        return pedit.preview(project_id, out_path)

    @mcp.tool()
    def pedit_review(project_id: str) -> Dict[str, Any]:
        """List all ops and last preview path."""
        return pedit.review(project_id)

    @mcp.tool()
    def pedit_export(
        project_id: str,
        out_path: str,
        confirmed: bool = False,
    ) -> Dict[str, Any]:
        """Export final image. Requires confirmed=True (user must explicitly request export)."""
        return pedit.export(project_id, out_path, confirmed=confirmed)

    # ----- callikino (audio) -----
    @mcp.tool()
    def callikino_import_asset(
        path: str,
        name: str,
        kind: str = "audio",
        session_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Import an audio asset into the session."""
        return callikino.import_asset(path, name, kind, session_id)

    @mcp.tool()
    def callikino_set_volume(
        name: str,
        level_db: float = 0.0,
        session_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Set volume of a named asset in dB."""
        return callikino.set_volume(name, level_db, session_id)

    @mcp.tool()
    def callikino_audio_duck(
        music: str,
        speech: str,
        duck_db: float = -14.0,
        session_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Duck music under speech by duck_db dB (state mutates in memory)."""
        return callikino.audio_duck(music, speech, duck_db, session_id)

    @mcp.tool()
    def callikino_generate_ffmpeg_command(
        output: str,
        session_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Generate the ffmpeg command for the current session state. Do not render yet."""
        return callikino.generate_ffmpeg_command(output, session_id)

    @mcp.tool()
    def callikino_render(
        output: str,
        confirmed: bool = False,
        session_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Render audio with ffmpeg. Requires confirmed=True."""
        return callikino.render(output, confirmed=confirmed, session_id=session_id)

    # ----- the-shortcut (video → Premiere) -----
    @mcp.tool()
    def shortcut_new_sequence(
        name: str = "RoughCut",
        frame_rate: float = 30.0,
        width: int = 1920,
        height: int = 1080,
    ) -> Dict[str, Any]:
        """Create a new deterministic sequence."""
        return shortcut.new_sequence(name, frame_rate, width, height)

    @mcp.tool()
    def shortcut_add_clip(
        sequence_id: str,
        path: str,
        name: Optional[str] = None,
        start_sec: float = 0.0,
        duration_sec: float = 5.0,
        track: int = 1,
    ) -> Dict[str, Any]:
        """Add a clip to a sequence."""
        return shortcut.add_clip(sequence_id, path, name, start_sec, duration_sec, track)

    @mcp.tool()
    def shortcut_export_premiere(
        sequence_id: str,
        out_path: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Export sequence to Premiere-compatible XML. Deterministic, not LLM-guessed."""
        return shortcut.export_premiere(sequence_id, out_path)

    @mcp.tool()
    def shortcut_premiere(
        project_dir: str,
        run_dir: str,
        export_target: str = "premiere",
    ) -> Dict[str, Any]:
        """Run the deterministic video pipeline to Premiere XML (the-shortcut shape).
        Expects project_dir/clips.json describing the cut.
        """
        return shortcut.run(project_dir, run_dir, export_target)

    # ----- CAD (Computer-Aided Design, parametric) -----
    @mcp.tool()
    def cad_project_new(
        name: str = "Part",
        units: str = "mm",
        parameters: Optional[Dict[str, float]] = None,
    ) -> Dict[str, Any]:
        """Create a new parametric CAD project (Computer-Aided Design, not cars)."""
        return cad.project_new(name=name, units=units, parameters=parameters)

    @mcp.tool()
    def cad_set_parameter(
        project_id: str,
        name: str,
        value: float,
    ) -> Dict[str, Any]:
        """Set a named parameter (e.g. tolerance, wall_thickness) for optimization."""
        return cad.set_parameter(project_id, name, value)

    @mcp.tool()
    def cad_add_feature(
        project_id: str,
        kind: str,
        params: Dict[str, Any],
        name: str = "",
    ) -> Dict[str, Any]:
        """Add a feature: box, cylinder, sphere, hole, fillet, extrude, cut.
        Params may use $name references to project parameters.
        """
        return cad.add_feature(project_id, kind, params, name)

    @mcp.tool()
    def cad_list_features(project_id: str) -> Dict[str, Any]:
        """List all features and parameters of a CAD project."""
        return cad.list_features(project_id)

    @mcp.tool()
    def cad_export_openscad(
        project_id: str,
        out_path: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Export OpenSCAD script (open format, FreeCAD-importable)."""
        return cad.export_openscad(project_id, out_path)

    @mcp.tool()
    def cad_export_json(
        project_id: str,
        out_path: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Export feature tree as JSON for FreeCAD macros or other kernels."""
        return cad.export_json(project_id, out_path)

    @mcp.tool()
    def cad_optimize_hint(
        project_id: str,
        objective: str = "strength-to-weight",
    ) -> Dict[str, Any]:
        """Suggest a discrete search space for Brute Genius (tolerances, thickness, etc.)."""
        return cad.optimize_hint(project_id, objective)

    @mcp.tool()
    def get_system_prompt() -> str:
        """Return the master creative-process system prompt for the host agent."""
        return system_prompt()

    return mcp


def main() -> None:
    mcp = create_server()
    mcp.run()


if __name__ == "__main__":
    main()
