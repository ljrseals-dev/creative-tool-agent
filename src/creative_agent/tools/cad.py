"""Clean-room parametric CAD engine (Computer-Aided Design).

Maintains a feature tree of simple solid primitives and boolean ops.
Exports:
  - JSON feature tree (machine-readable)
  - OpenSCAD script (open, human-readable, FreeCAD/OpenSCAD importable)
  - Optional simple STL for basic primitives (pure math, no external CAD kernel)

Designed so Brute Genius can optimize dimensional tolerances, wall thickness,
fillet radii, etc. against strength / weight / cost objectives.

This is deliberately independent of FreeCAD, CadQuery, or any proprietary
kernel. Production users can later replace the export step with a FreeCAD
Python macro or CadQuery backend while keeping the same tool API.
"""

from __future__ import annotations

import json
import math
import time
import uuid
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from ..config import DATA_DIR


@dataclass
class Feature:
    feature_id: str
    kind: str  # box | cylinder | sphere | extrude | cut | fillet | hole
    params: Dict[str, Any]
    name: str = ""
    timestamp: float = field(default_factory=time.time)


@dataclass
class CadProject:
    project_id: str
    name: str
    units: str = "mm"  # mm | inch
    features: List[Feature] = field(default_factory=list)
    parameters: Dict[str, float] = field(default_factory=dict)  # named params for optimization
    created_at: float = field(default_factory=time.time)
    notes: str = ""


class CadEngine:
    """In-memory parametric feature tree + OpenSCAD / JSON export."""

    def __init__(self, data_dir: Optional[Path] = None):
        self.data_dir = data_dir or (DATA_DIR / "cad")
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self._projects: Dict[str, CadProject] = {}
        self._load()

    def _path(self, project_id: str) -> Path:
        return self.data_dir / f"{project_id}.json"

    def _save(self, proj: CadProject) -> None:
        data = {
            "project_id": proj.project_id,
            "name": proj.name,
            "units": proj.units,
            "features": [asdict(f) for f in proj.features],
            "parameters": proj.parameters,
            "created_at": proj.created_at,
            "notes": proj.notes,
        }
        self._path(proj.project_id).write_text(
            json.dumps(data, indent=2, default=str), encoding="utf-8"
        )
        self._projects[proj.project_id] = proj

    def _load(self) -> None:
        for p in self.data_dir.glob("*.json"):
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
                features = [Feature(**f) for f in data.get("features", [])]
                proj = CadProject(
                    project_id=data["project_id"],
                    name=data.get("name", "untitled"),
                    units=data.get("units", "mm"),
                    features=features,
                    parameters=data.get("parameters", {}),
                    created_at=data.get("created_at", time.time()),
                    notes=data.get("notes", ""),
                )
                self._projects[proj.project_id] = proj
            except Exception:
                continue

    def project_new(
        self,
        name: str = "Part",
        units: str = "mm",
        parameters: Optional[Dict[str, float]] = None,
    ) -> Dict[str, Any]:
        """Create a new parametric CAD project."""
        project_id = str(uuid.uuid4())
        proj = CadProject(
            project_id=project_id,
            name=name,
            units=units if units in ("mm", "inch") else "mm",
            parameters=parameters or {},
        )
        self._save(proj)
        return {
            "project_id": project_id,
            "name": name,
            "units": proj.units,
            "parameters": proj.parameters,
            "status": "created",
            "message": "CAD project created (Computer-Aided Design). Add features, set parameters, then export.",
        }

    def set_parameter(
        self,
        project_id: str,
        name: str,
        value: float,
    ) -> Dict[str, Any]:
        """Set or update a named parameter (useful for Brute Genius optimization)."""
        proj = self._projects.get(project_id)
        if not proj:
            return {"error": f"unknown project_id: {project_id}"}
        proj.parameters[name] = float(value)
        self._save(proj)
        return {
            "project_id": project_id,
            "parameter": name,
            "value": float(value),
            "all_parameters": dict(proj.parameters),
        }

    def add_feature(
        self,
        project_id: str,
        kind: str,
        params: Dict[str, Any],
        name: str = "",
    ) -> Dict[str, Any]:
        """Add a feature to the tree.

        Supported kinds:
          box       – length, width, height  (or L/W/H params)
          cylinder  – radius (or diameter), height
          sphere    – radius
          hole      – radius, depth  (subtractive)
          fillet    – radius  (applied to previous solid, conceptual)
          cut       – references another feature or simple box cut
        Parameter names may be expressions referencing project.parameters
        (simple $name substitution at export time).
        """
        proj = self._projects.get(project_id)
        if not proj:
            return {"error": f"unknown project_id: {project_id}"}
        kind = kind.lower().strip()
        allowed = {"box", "cylinder", "sphere", "hole", "fillet", "extrude", "cut"}
        if kind not in allowed:
            return {
                "error": f"unsupported kind: {kind}",
                "allowed": sorted(allowed),
            }
        feat = Feature(
            feature_id=str(uuid.uuid4()),
            kind=kind,
            params=params or {},
            name=name or f"{kind}_{len(proj.features)+1}",
        )
        proj.features.append(feat)
        self._save(proj)
        return {
            "project_id": project_id,
            "feature_id": feat.feature_id,
            "kind": kind,
            "name": feat.name,
            "params": feat.params,
            "feature_count": len(proj.features),
        }

    def list_features(self, project_id: str) -> Dict[str, Any]:
        proj = self._projects.get(project_id)
        if not proj:
            return {"error": f"unknown project_id: {project_id}"}
        return {
            "project_id": project_id,
            "name": proj.name,
            "units": proj.units,
            "parameters": proj.parameters,
            "features": [asdict(f) for f in proj.features],
        }

    def _resolve(self, value: Any, params: Dict[str, float]) -> float:
        """Resolve a numeric value or $param reference."""
        if isinstance(value, (int, float)):
            return float(value)
        if isinstance(value, str):
            s = value.strip()
            if s.startswith("$") and s[1:] in params:
                return float(params[s[1:]])
            try:
                return float(s)
            except ValueError:
                return 0.0
        return 0.0

    def export_openscad(
        self,
        project_id: str,
        out_path: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Export an OpenSCAD script that reconstructs the feature tree."""
        proj = self._projects.get(project_id)
        if not proj:
            return {"error": f"unknown project_id: {project_id}"}
        if not proj.features:
            return {"error": "project has no features"}

        lines: List[str] = [
            f"// Creative Toolchain Agent – OpenSCAD export",
            f"// Project: {proj.name}  units: {proj.units}",
            f"// Generated: {time.strftime('%Y-%m-%d %H:%M:%S')}",
            "",
        ]
        # Named parameters
        for k, v in proj.parameters.items():
            lines.append(f"{k} = {v};")
        if proj.parameters:
            lines.append("")

        # Build CSG expression (simple sequential union / difference)
        solids: List[str] = []
        for feat in proj.features:
            p = feat.params
            res = lambda key, default=0.0: self._resolve(p.get(key, default), proj.parameters)

            if feat.kind == "box":
                L = res("length", res("L", 10))
                W = res("width", res("W", 10))
                H = res("height", res("H", 10))
                solids.append(f"cube([{L}, {W}, {H}], center=false)")
            elif feat.kind == "cylinder":
                r = res("radius", res("r", res("diameter", 10) / 2))
                h = res("height", res("h", 10))
                solids.append(f"cylinder(r={r}, h={h}, $fn=64)")
            elif feat.kind == "sphere":
                r = res("radius", res("r", 5))
                solids.append(f"sphere(r={r}, $fn=64)")
            elif feat.kind == "hole":
                r = res("radius", res("r", 2))
                d = res("depth", res("h", 10))
                # Represent as a cylinder that will be subtracted
                solids.append(f"/* HOLE */ cylinder(r={r}, h={d}, $fn=64)")
            elif feat.kind == "fillet":
                r = res("radius", res("r", 1))
                lines.append(f"// fillet radius {r} (apply in FreeCAD / downstream)")
            else:
                lines.append(f"// unsupported or conceptual feature: {feat.kind} {feat.name}")

        # Simple constructive solid: union of non-holes, difference holes
        positive = [s for s in solids if "/* HOLE */" not in s]
        negative = [s.replace("/* HOLE */ ", "") for s in solids if "/* HOLE */" in s]

        if not positive:
            return {"error": "no positive solid geometry"}

        if len(positive) == 1 and not negative:
            lines.append(positive[0] + ";")
        else:
            lines.append("difference() {")
            if len(positive) == 1:
                lines.append(f"  {positive[0]};")
            else:
                lines.append("  union() {")
                for s in positive:
                    lines.append(f"    {s};")
                lines.append("  }")
            for s in negative:
                lines.append(f"  {s};")
            lines.append("}")

        script = "\n".join(lines) + "\n"
        if out_path is None:
            out_path = str(self.data_dir / f"{proj.name}_{project_id[:8]}.scad")
        Path(out_path).write_text(script, encoding="utf-8")
        return {
            "project_id": project_id,
            "exported_to": out_path,
            "format": "openscad",
            "feature_count": len(proj.features),
            "message": "OpenSCAD script written. Open in OpenSCAD or import into FreeCAD.",
        }

    def export_json(
        self,
        project_id: str,
        out_path: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Export the full feature tree as JSON (for FreeCAD macros or other kernels)."""
        proj = self._projects.get(project_id)
        if not proj:
            return {"error": f"unknown project_id: {project_id}"}
        data = {
            "project_id": proj.project_id,
            "name": proj.name,
            "units": proj.units,
            "parameters": proj.parameters,
            "features": [asdict(f) for f in proj.features],
            "schema": "creative-toolchain-agent/cad/v1",
        }
        if out_path is None:
            out_path = str(self.data_dir / f"{proj.name}_{project_id[:8]}.cad.json")
        Path(out_path).write_text(json.dumps(data, indent=2), encoding="utf-8")
        return {
            "project_id": project_id,
            "exported_to": out_path,
            "format": "json",
            "feature_count": len(proj.features),
        }

    def optimize_hint(
        self,
        project_id: str,
        objective: str = "strength-to-weight",
    ) -> Dict[str, Any]:
        """Return a suggested discrete search space for Brute Genius.

        Example use:
          space = result["suggested_space"]
          brute_genius_plan(space, objective, max_cost_usd=...)
        """
        proj = self._projects.get(project_id)
        if not proj:
            return {"error": f"unknown project_id: {project_id}"}

        # Build a reasonable discrete space from current parameters + common tolerances
        space: Dict[str, List[float]] = {}
        for name, val in proj.parameters.items():
            # ±20% around current value, 3 samples
            space[name] = [
                round(val * 0.8, 4),
                round(val, 4),
                round(val * 1.2, 4),
            ]
        # Always offer a tolerance dimension if none exist
        if "tolerance" not in space:
            space["tolerance"] = [0.05, 0.1, 0.2, 0.5]
        if "wall_thickness" not in space and "thickness" not in space:
            space["wall_thickness"] = [1.0, 1.5, 2.0, 3.0]

        return {
            "project_id": project_id,
            "objective": objective,
            "suggested_space": space,
            "message": (
                "Pass suggested_space to brute_genius_plan. "
                "After ranking, call cad_set_parameter for the winning values, then re-export."
            ),
        }
