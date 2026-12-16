"""Clean-room deterministic video rough-cut to Premiere XML (the-shortcut style).

Generates a minimal but valid FCP/Premiere-compatible XML sequence from a
simple edit list. Real production pipelines should replace this with a full
deterministic compiler (source selection, timing, validation, QC).
"""

from __future__ import annotations

import json
import time
import uuid
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from ..config import DATA_DIR


@dataclass
class Clip:
    name: str
    path: str
    start_sec: float = 0.0
    duration_sec: float = 5.0
    track: int = 1


@dataclass
class Sequence:
    sequence_id: str
    name: str
    clips: List[Clip] = field(default_factory=list)
    frame_rate: float = 30.0
    width: int = 1920
    height: int = 1080
    created_at: float = field(default_factory=time.time)


class ShortcutEngine:
    """Deterministic sequence builder → Premiere XML."""

    def __init__(self, data_dir: Optional[Path] = None):
        self.data_dir = data_dir or (DATA_DIR / "shortcut")
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self._sequences: Dict[str, Sequence] = {}

    def new_sequence(
        self,
        name: str = "RoughCut",
        frame_rate: float = 30.0,
        width: int = 1920,
        height: int = 1080,
    ) -> Dict[str, Any]:
        sid = str(uuid.uuid4())
        seq = Sequence(
            sequence_id=sid,
            name=name,
            frame_rate=frame_rate,
            width=width,
            height=height,
        )
        self._sequences[sid] = seq
        return {"sequence_id": sid, "name": name, "status": "created"}

    def add_clip(
        self,
        sequence_id: str,
        path: str,
        name: Optional[str] = None,
        start_sec: float = 0.0,
        duration_sec: float = 5.0,
        track: int = 1,
    ) -> Dict[str, Any]:
        seq = self._sequences.get(sequence_id)
        if not seq:
            return {"error": f"unknown sequence_id: {sequence_id}"}
        p = Path(path).expanduser().resolve()
        clip = Clip(
            name=name or p.stem,
            path=str(p),
            start_sec=start_sec,
            duration_sec=duration_sec,
            track=track,
        )
        seq.clips.append(clip)
        return {
            "sequence_id": sequence_id,
            "clip": {
                "name": clip.name,
                "path": clip.path,
                "start_sec": clip.start_sec,
                "duration_sec": clip.duration_sec,
                "track": clip.track,
            },
            "clip_count": len(seq.clips),
        }

    def export_premiere(
        self,
        sequence_id: str,
        out_path: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Write a minimal xmeml sequence that Premiere can import."""
        seq = self._sequences.get(sequence_id)
        if not seq:
            return {"error": f"unknown sequence_id: {sequence_id}"}
        if not seq.clips:
            return {"error": "sequence has no clips"}

        if out_path is None:
            out_path = str(self.data_dir / f"{seq.name}_{sequence_id[:8]}.xml")

        # Build minimal xmeml 4 / Premiere-compatible structure
        root = ET.Element("xmeml", version="4")
        project = ET.SubElement(root, "project")
        ET.SubElement(project, "name").text = seq.name
        children = ET.SubElement(project, "children")
        sequence_el = ET.SubElement(children, "sequence")
        ET.SubElement(sequence_el, "name").text = seq.name
        ET.SubElement(sequence_el, "duration").text = str(
            int(sum(c.duration_sec for c in seq.clips) * seq.frame_rate)
        )
        rate = ET.SubElement(sequence_el, "rate")
        ET.SubElement(rate, "timebase").text = str(int(seq.frame_rate))
        ET.SubElement(rate, "ntsc").text = "FALSE"

        media = ET.SubElement(sequence_el, "media")
        video = ET.SubElement(media, "video")
        format_el = ET.SubElement(video, "format")
        sample = ET.SubElement(format_el, "samplecharacteristics")
        ET.SubElement(sample, "width").text = str(seq.width)
        ET.SubElement(sample, "height").text = str(seq.height)

        track = ET.SubElement(video, "track")
        timeline_pos = 0
        for i, clip in enumerate(seq.clips):
            frames = int(clip.duration_sec * seq.frame_rate)
            start_frames = int(clip.start_sec * seq.frame_rate)
            clipitem = ET.SubElement(track, "clipitem", id=f"clipitem-{i}")
            ET.SubElement(clipitem, "name").text = clip.name
            ET.SubElement(clipitem, "enabled").text = "TRUE"
            ET.SubElement(clipitem, "duration").text = str(frames)
            ET.SubElement(clipitem, "start").text = str(timeline_pos)
            ET.SubElement(clipitem, "end").text = str(timeline_pos + frames)
            ET.SubElement(clipitem, "in").text = str(start_frames)
            ET.SubElement(clipitem, "out").text = str(start_frames + frames)
            file_el = ET.SubElement(clipitem, "file", id=f"file-{i}")
            ET.SubElement(file_el, "name").text = clip.name
            pathurl = ET.SubElement(file_el, "pathurl")
            # Premiere prefers file:// URLs
            pathurl.text = "file://" + clip.path if not clip.path.startswith("file:") else clip.path
            timeline_pos += frames

        tree = ET.ElementTree(root)
        Path(out_path).parent.mkdir(parents=True, exist_ok=True)
        tree.write(out_path, encoding="utf-8", xml_declaration=True)

        return {
            "sequence_id": sequence_id,
            "exported_to": out_path,
            "clip_count": len(seq.clips),
            "total_duration_sec": sum(c.duration_sec for c in seq.clips),
            "message": "Premiere XML written. Open the .xml in Premiere (File > Import).",
        }

    def run(
        self,
        project_dir: str,
        run_dir: str,
        export_target: str = "premiere",
    ) -> Dict[str, Any]:
        """High-level entry matching the-shortcut CLI shape.

        project_dir / run_dir are accepted for API compatibility; this clean-room
        version expects a simple clips.json inside project_dir describing the cut.
        """
        project = Path(project_dir).expanduser()
        run = Path(run_dir).expanduser()
        run.mkdir(parents=True, exist_ok=True)

        clips_json = project / "clips.json"
        if not clips_json.exists():
            return {
                "error": "expected clips.json in project_dir",
                "hint": 'clips.json example: [{"path": "/media/a.mp4", "duration_sec": 5.0}]',
            }
        try:
            clips_data = json.loads(clips_json.read_text(encoding="utf-8"))
        except Exception as e:
            return {"error": f"failed to parse clips.json: {e}"}

        created = self.new_sequence(name=project.name or "RoughCut")
        sid = created["sequence_id"]
        for c in clips_data:
            self.add_clip(
                sequence_id=sid,
                path=c["path"],
                name=c.get("name"),
                start_sec=float(c.get("start_sec", 0.0)),
                duration_sec=float(c.get("duration_sec", 5.0)),
                track=int(c.get("track", 1)),
            )
        out = str(run / f"{project.name or 'cut'}_premiere.xml")
        if export_target.lower() in ("premiere", "xml", "xmeml"):
            return self.export_premiere(sid, out_path=out)
        return {"error": f"unsupported export_target: {export_target}"}
