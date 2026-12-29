"""v312: moving shots of the clay set. The page draws the frames (web/js/motion.js, stage.film) and sends them; here they become two videos, the
clay and its depth map, kept in the set's folder with the realistic videos made from them:
    takes/<id>/clay.mp4, depth.mp4, take.json, video_1.mp4..."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import time
import uuid
from pathlib import Path
from typing import Any

ID = re.compile(r"take_[0-9a-f]{8}")
KINDS = ("clay", "depth")
MOST_FRAMES = 400


class Takes:
    def __init__(self, store: Any, ffmpeg: Any) -> None:
        self.store, self.ffmpeg = store, ffmpeg

    def folder(self, scene_id: str, take_id: str) -> Path:
        if not ID.fullmatch(str(take_id or "")):
            raise ValueError("Unknown moving shot.")
        return self.store.folder(scene_id) / "takes" / take_id

    def read(self, scene_id: str, take_id: str) -> dict[str, Any]:
        path = self.folder(scene_id, take_id) / "take.json"
        if not path.is_file():
            raise ValueError("That moving shot is no longer there.")
        return json.loads(path.read_text(encoding="utf-8"))

    def write(self, scene_id: str, take: dict[str, Any]) -> dict[str, Any]:
        folder = self.folder(scene_id, take["id"])
        with self.store.lock:
            temporary = folder / "take.tmp"
            temporary.write_text(json.dumps(take, indent=1, ensure_ascii=False), encoding="utf-8")
            temporary.replace(folder / "take.json")
        return take

    def list(self, scene_id: str) -> list[dict[str, Any]]:
        """The finished ones, newest first."""
        found = []
        for path in (self.store.folder(scene_id) / "takes").glob("take_*/take.json"):
            try:
                take = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if take.get("clay"):
                found.append(take)
        return sorted(found, key=lambda take: -float(take.get("created") or 0))

    def begin(self, scene_id: str, fields: dict[str, Any]) -> dict[str, Any]:
        for path in (self.store.folder(scene_id) / "takes").glob("take_*"):  # one left half sent (the page was closed)
            if (path / "raw").is_dir() and time.time() - (path / "raw").stat().st_mtime > 3600:
                shutil.rmtree(path, ignore_errors=True)
        count = int(fields.get("count") or 0)
        if not 2 <= count <= MOST_FRAMES:
            raise ValueError(f"A moving shot has 2 to {MOST_FRAMES} frames.")
        words = lambda key, most: re.sub(r"\s+", " ", str(fields.get(key) or "")).strip()[:most]
        take = {"id": f"take_{uuid.uuid4().hex[:8]}", "label": words("label", 80) or "Shot", "created": time.time(), "count": count,
                "fps": max(1, min(60, int(fields.get("fps") or 24))), "first": words("first", 80), "last": words("last", 80), "camera": words("camera", 300),
                "slow": max(1.0, min(2.0, float(fields.get("slow") or 1))), "clay": "", "depth": "", "videos": []}
        (self.folder(scene_id, take["id"]) / "raw").mkdir(parents=True)
        return self.write(scene_id, take)

    def add(self, scene_id: str, take_id: str, index: int, kind: str, data: bytes) -> None:
        take = self.read(scene_id, take_id)
        if kind not in KINDS or not 0 <= index < take["count"] or data[:2] != b"\xff\xd8":
            raise ValueError("That is not a frame of this moving shot.")
        (self.folder(scene_id, take_id) / "raw" / f"{kind}_{index:05d}.jpg").write_bytes(data)

    def finish(self, scene_id: str, take_id: str) -> dict[str, Any]:
        take, folder = self.read(scene_id, take_id), self.folder(scene_id, take_id)
        raw = folder / "raw"
        for kind in KINDS:
            have = len(list(raw.glob(f"{kind}_*.jpg")))
            if have == 0 and kind == "depth":
                continue
            if have != take["count"]:
                raise ValueError(f"Some frames of the moving shot did not arrive ({have} of {take['count']}).")
            done = subprocess.run([self.ffmpeg(), "-v", "error", "-y", "-framerate", str(take["fps"]), "-i", str(raw / f"{kind}_%05d.jpg"), "-c:v", "libx264", "-crf", "12",
                                   "-preset", "fast", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(folder / f"{kind}.mp4")], capture_output=True, text=True, timeout=600)
            if done.returncode:
                raise RuntimeError(f"The video could not be written: {done.stderr.strip()[-300:]}")
            take[kind] = f"takes/{take_id}/{kind}.mp4"
        shutil.rmtree(raw, ignore_errors=True)
        return self.write(scene_id, take)

    def add_video(self, scene_id: str, take_id: str, video: Path, about: dict[str, Any]) -> dict[str, Any]:
        take, folder = self.read(scene_id, take_id), self.folder(scene_id, take_id)
        target = folder / f"video_{uuid.uuid4().hex[:6]}{video.suffix.lower()}"
        shutil.copyfile(video, target)
        take["videos"].append({"path": f"takes/{take_id}/{target.name}", "created": time.time(), **about})
        return self.write(scene_id, take)

    def remove(self, scene_id: str, take_id: str) -> None:
        shutil.rmtree(self.folder(scene_id, take_id), ignore_errors=True)
