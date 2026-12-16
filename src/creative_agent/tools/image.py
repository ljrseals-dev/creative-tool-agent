"""Clean-room layered image editing engine (pedit-style).

Non-destructive operation log + preview. Export only on explicit request.
Uses Pillow; no Photoshop dependency.
"""

from __future__ import annotations

import json
import time
import uuid
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

try:
    from PIL import Image, ImageEnhance, ImageFilter, ImageOps
except ImportError:  # pragma: no cover
    Image = None  # type: ignore

from ..config import DATA_DIR


@dataclass
class LayerOp:
    op_id: str
    operation: str
    params: Dict[str, Any]
    timestamp: float = field(default_factory=time.time)


@dataclass
class Project:
    project_id: str
    source_path: str
    ops: List[LayerOp] = field(default_factory=list)
    created_at: float = field(default_factory=time.time)
    last_preview: Optional[str] = None


class PeditEngine:
    """In-memory / on-disk non-destructive image project."""

    def __init__(self, data_dir: Optional[Path] = None):
        self.data_dir = data_dir or (DATA_DIR / "pedit")
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self._projects: Dict[str, Project] = {}
        self._load()

    def _path(self, project_id: str) -> Path:
        return self.data_dir / f"{project_id}.json"

    def _save(self, proj: Project) -> None:
        self._path(proj.project_id).write_text(
            json.dumps(asdict(proj), indent=2, default=str), encoding="utf-8"
        )
        self._projects[proj.project_id] = proj

    def _load(self) -> None:
        for p in self.data_dir.glob("*.json"):
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
                ops = [LayerOp(**o) for o in data.get("ops", [])]
                proj = Project(
                    project_id=data["project_id"],
                    source_path=data["source_path"],
                    ops=ops,
                    created_at=data.get("created_at", time.time()),
                    last_preview=data.get("last_preview"),
                )
                self._projects[proj.project_id] = proj
            except Exception:
                continue

    def project_open(self, path: str) -> Dict[str, Any]:
        if Image is None:
            return {"error": "Pillow (PIL) is required: pip install Pillow"}
        src = Path(path).expanduser().resolve()
        if not src.exists():
            return {"error": f"file not found: {src}"}
        project_id = str(uuid.uuid4())
        proj = Project(project_id=project_id, source_path=str(src))
        self._save(proj)
        return {
            "project_id": project_id,
            "source": str(src),
            "status": "open",
            "message": "Project opened. Apply non-destructive ops then preview.",
        }

    def apply(self, project_id: str, operation: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        proj = self._projects.get(project_id)
        if not proj:
            return {"error": f"unknown project_id: {project_id}"}
        params = params or {}
        op = LayerOp(op_id=str(uuid.uuid4()), operation=operation, params=params)
        proj.ops.append(op)
        self._save(proj)
        return {
            "project_id": project_id,
            "op_id": op.op_id,
            "operation": operation,
            "params": params,
            "layer_count": len(proj.ops),
        }

    def preview(self, project_id: str, out_path: Optional[str] = None) -> Dict[str, Any]:
        if Image is None:
            return {"error": "Pillow (PIL) is required"}
        proj = self._projects.get(project_id)
        if not proj:
            return {"error": f"unknown project_id: {project_id}"}
        try:
            img = Image.open(proj.source_path).convert("RGBA")
            img = self._apply_ops(img, proj.ops)
            if out_path is None:
                out_path = str(self.data_dir / f"{project_id}_preview.png")
            img.save(out_path)
            proj.last_preview = out_path
            self._save(proj)
            return {
                "project_id": project_id,
                "preview_path": out_path,
                "size": img.size,
                "mode": img.mode,
                "ops_applied": len(proj.ops),
            }
        except Exception as e:
            return {"error": str(e)}

    def export(self, project_id: str, out_path: str, confirmed: bool = False) -> Dict[str, Any]:
        """Export final image. Requires confirmed=True."""
        if not confirmed:
            return {
                "error": "export requires confirmed=True (user must explicitly request export)",
            }
        if Image is None:
            return {"error": "Pillow (PIL) is required"}
        proj = self._projects.get(project_id)
        if not proj:
            return {"error": f"unknown project_id: {project_id}"}
        try:
            img = Image.open(proj.source_path).convert("RGBA")
            img = self._apply_ops(img, proj.ops)
            Path(out_path).parent.mkdir(parents=True, exist_ok=True)
            img.save(out_path)
            return {
                "project_id": project_id,
                "exported_to": out_path,
                "size": img.size,
                "ops_applied": len(proj.ops),
            }
        except Exception as e:
            return {"error": str(e)}

    def review(self, project_id: str) -> Dict[str, Any]:
        proj = self._projects.get(project_id)
        if not proj:
            return {"error": f"unknown project_id: {project_id}"}
        return {
            "project_id": project_id,
            "source": proj.source_path,
            "ops": [asdict(o) for o in proj.ops],
            "last_preview": proj.last_preview,
        }

    def _apply_ops(self, img: "Image.Image", ops: List[LayerOp]) -> "Image.Image":
        for op in ops:
            name = op.operation.lower()
            p = op.params
            if name in ("brightness", "enhance_brightness"):
                factor = float(p.get("factor", 1.2))
                img = ImageEnhance.Brightness(img).enhance(factor)
            elif name in ("contrast", "enhance_contrast"):
                factor = float(p.get("factor", 1.2))
                img = ImageEnhance.Contrast(img).enhance(factor)
            elif name in ("color", "saturation"):
                factor = float(p.get("factor", 1.2))
                img = ImageEnhance.Color(img).enhance(factor)
            elif name in ("sharpness",):
                factor = float(p.get("factor", 1.5))
                img = ImageEnhance.Sharpness(img).enhance(factor)
            elif name in ("blur", "gaussian_blur"):
                radius = float(p.get("radius", 2.0))
                img = img.filter(ImageFilter.GaussianBlur(radius))
            elif name in ("sharpen",):
                img = img.filter(ImageFilter.SHARPEN)
            elif name in ("grayscale", "greyscale"):
                img = ImageOps.grayscale(img).convert("RGBA")
            elif name in ("autocontrast",):
                img = ImageOps.autocontrast(img.convert("RGB")).convert("RGBA")
            elif name in ("flip_horizontal", "mirror"):
                img = ImageOps.mirror(img)
            elif name in ("flip_vertical",):
                img = ImageOps.flip(img)
            elif name in ("rotate",):
                angle = float(p.get("angle", 90))
                img = img.rotate(angle, expand=True)
            elif name in ("resize",):
                w = int(p.get("width", img.width))
                h = int(p.get("height", img.height))
                img = img.resize((w, h), Image.Resampling.LANCZOS)
            # Unknown ops are ignored (non-destructive skip)
        return img
