"""Clean-room audio operations engine (callikino-style).

State lives in memory until generate_ffmpeg_command / render.
Uses ffmpeg CLI when available; otherwise returns the command for the user.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import time
import uuid
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any, Dict, List, Optional

from ..config import DATA_DIR


@dataclass
class Asset:
    name: str
    path: str
    kind: str = "audio"  # audio | speech | music


@dataclass
class Session:
    session_id: str
    assets: Dict[str, Asset] = field(default_factory=dict)
    ops: List[Dict[str, Any]] = field(default_factory=list)
    created_at: float = field(default_factory=time.time)


class CallikinoEngine:
    """In-memory audio session that eventually emits ffmpeg commands."""

    def __init__(self, data_dir: Optional[Path] = None):
        self.data_dir = data_dir or (DATA_DIR / "callikino")
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self._sessions: Dict[str, Session] = {}
        self._active: Optional[str] = None
        self._ffmpeg = shutil.which("ffmpeg")

    def new_session(self) -> Dict[str, Any]:
        sid = str(uuid.uuid4())
        self._sessions[sid] = Session(session_id=sid)
        self._active = sid
        return {"session_id": sid, "status": "created"}

    def _sess(self, session_id: Optional[str] = None) -> Optional[Session]:
        sid = session_id or self._active
        return self._sessions.get(sid) if sid else None

    def import_asset(
        self,
        path: str,
        name: str,
        kind: str = "audio",
        session_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        sess = self._sess(session_id)
        if not sess:
            created = self.new_session()
            sess = self._sessions[created["session_id"]]
        p = Path(path).expanduser().resolve()
        if not p.exists():
            return {"error": f"file not found: {p}"}
        sess.assets[name] = Asset(name=name, path=str(p), kind=kind)
        return {
            "session_id": sess.session_id,
            "name": name,
            "path": str(p),
            "kind": kind,
        }

    def set_volume(
        self,
        name: str,
        level_db: float = 0.0,
        session_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        sess = self._sess(session_id)
        if not sess:
            return {"error": "no active session"}
        if name not in sess.assets:
            return {"error": f"unknown asset: {name}"}
        sess.ops.append({"op": "set_volume", "name": name, "level_db": level_db})
        return {"session_id": sess.session_id, "op": "set_volume", "name": name, "level_db": level_db}

    def audio_duck(
        self,
        music: str,
        speech: str,
        duck_db: float = -14.0,
        session_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        sess = self._sess(session_id)
        if not sess:
            return {"error": "no active session"}
        for n in (music, speech):
            if n not in sess.assets:
                return {"error": f"unknown asset: {n}"}
        sess.ops.append({
            "op": "audio_duck",
            "music": music,
            "speech": speech,
            "duck_db": duck_db,
        })
        return {
            "session_id": sess.session_id,
            "op": "audio_duck",
            "music": music,
            "speech": speech,
            "duck_db": duck_db,
        }

    def generate_ffmpeg_command(
        self,
        output: str,
        session_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        sess = self._sess(session_id)
        if not sess:
            return {"error": "no active session"}
        if not sess.assets:
            return {"error": "no assets imported"}

        inputs: List[str] = []
        filter_parts: List[str] = []
        name_to_idx: Dict[str, int] = {}
        for i, (name, asset) in enumerate(sess.assets.items()):
            inputs.extend(["-i", asset.path])
            name_to_idx[name] = i

        labels = {}
        for name, idx in name_to_idx.items():
            vol = 0.0
            for op in sess.ops:
                if op["op"] == "set_volume" and op["name"] == name:
                    vol = float(op["level_db"])
            gain = 10 ** (vol / 20.0)
            filter_parts.append(f"[{idx}:a]volume={gain:.4f}[a{idx}]")
            labels[name] = f"[a{idx}]"

        duck_ops = [o for o in sess.ops if o["op"] == "audio_duck"]
        if duck_ops:
            op = duck_ops[-1]
            m_lab = labels.get(op["music"])
            s_lab = labels.get(op["speech"])
            if m_lab and s_lab:
                duck_gain = 10 ** (float(op["duck_db"]) / 20.0)
                filter_parts.append(
                    f"{m_lab}volume={duck_gain:.4f}[music_ducked]"
                )
                labels[op["music"]] = "[music_ducked]"

        mix_inputs = "".join(labels.values())
        n = len(labels)
        if n == 1:
            filter_parts.append(f"{list(labels.values())[0]}anull[out]")
        else:
            filter_parts.append(f"{mix_inputs}amix=inputs={n}:duration=longest[out]")

        filter_complex = ";".join(filter_parts)
        cmd = [
            "ffmpeg", "-y",
            *inputs,
            "-filter_complex", filter_complex,
            "-map", "[out]",
            output,
        ]
        cmd_str = " ".join(f'"{c}"' if " " in c else c for c in cmd)
        return {
            "session_id": sess.session_id,
            "command": cmd_str,
            "argv": cmd,
            "output": output,
            "note": "State is in-memory. Run the command (or call render) only after user confirmation.",
            "ffmpeg_available": bool(self._ffmpeg),
        }

    def render(
        self,
        output: str,
        confirmed: bool = False,
        session_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        if not confirmed:
            return {"error": "render requires confirmed=True (user must explicitly request render)"}
        gen = self.generate_ffmpeg_command(output, session_id=session_id)
        if "error" in gen:
            return gen
        if not self._ffmpeg:
            return {
                "error": "ffmpeg not found on PATH",
                "command": gen["command"],
            }
        try:
            proc = subprocess.run(
                gen["argv"],
                capture_output=True,
                text=True,
                timeout=600,
            )
            if proc.returncode != 0:
                return {
                    "error": "ffmpeg failed",
                    "stderr": proc.stderr[-2000:],
                    "command": gen["command"],
                }
            return {
                "status": "ok",
                "output": output,
                "command": gen["command"],
            }
        except Exception as e:
            return {"error": str(e), "command": gen.get("command")}
