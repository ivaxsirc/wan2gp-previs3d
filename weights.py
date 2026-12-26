"""v143: the trained models the plan reading can use, downloaded on request, under the names the plugin looks for (v153: in the
settings' models folder, settings/previs3d/models/plans/, so that a new version of the plugin copied over the old one keeps them). None of them ships with the plugin (their licences do not allow it, or say nothing): the user presses Download, the files
come from where their authors publish them, and the plugin uses them from then on.

- CubiCasa5K (cubicasa/model_best_val_loss_var.pkl, about 208 MB, Google Drive): CC BY-NC 4.0, non-commercial use only.
- RT-DETR-L of Architect-Ant (structure/rtdetr_l_autoresearch_60ep.pt, about 66 MB, GitHub).
- YOLOv8 of FYP-Floorplan (furniture/yolov8_best.pt, about 6 MB, GitHub): no licence stated, personal use.

A file is written as <name>.part and renamed only when it is whole and is a model (a torch zip or a pickle): a web page, a Git LFS
pointer or a cut download never takes the model's place."""

from __future__ import annotations

import html
import re
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Callable

DRIVE = "https://drive.usercontent.google.com/download"

PLAN_MODELS: dict[str, dict[str, Any]] = {
    "cubicasa": {
        "label": "CubiCasa5K",
        "path": "cubicasa/model_best_val_loss_var.pkl",
        "drive": "1gRB7ez1e4H7a9Y09lLqRuna0luZO5VRK",
        "urls": [],
        "page": "https://drive.google.com/file/d/1gRB7ez1e4H7a9Y09lLqRuna0luZO5VRK/view",
        "mb": 208,
        "licence": "CC BY-NC 4.0",
        "ultralytics": False,
    },
    "structure": {
        "label": "RT-DETR (Architect-Ant)",
        "path": "structure/rtdetr_l_autoresearch_60ep.pt",
        "urls": ["https://github.com/OldDeLorean/rtdetr-floorplan-detector/raw/main/weights/rtdetr_l_autoresearch_60ep.pt",
                 "https://media.githubusercontent.com/media/OldDeLorean/rtdetr-floorplan-detector/main/weights/rtdetr_l_autoresearch_60ep.pt"],
        "page": "https://github.com/OldDeLorean/rtdetr-floorplan-detector",
        "mb": 66,
        "licence": "",
        "ultralytics": True,
    },
    "furniture": {
        "label": "YOLOv8 (FYP-Floorplan)",
        "path": "furniture/yolov8_best.pt",
        "urls": ["https://github.com/REIkd/FYP-Floorplan/raw/main/models/detection/yolov8_best.pt",
                 "https://media.githubusercontent.com/media/REIkd/FYP-Floorplan/main/models/detection/yolov8_best.pt"],
        "page": "https://github.com/REIkd/FYP-Floorplan",
        "mb": 6,
        "licence": "",
        "ultralytics": True,
    },
}

SMALLEST = 1_000_000  # bytes: every one of these models is far larger; less is a page or a pointer
CHUNK = 1 << 20
AGENT = "Mozilla/5.0 (Previs 3D plugin for WanGP)"


def model_path(plugin_dir: Path, key: str) -> Path:
    return plugin_dir / PLAN_MODELS[key]["path"]


def present(plugin_dir: Path, key: str) -> bool:
    path = model_path(plugin_dir, key)
    try:
        return path.is_file() and path.stat().st_size >= SMALLEST
    except OSError:
        return False


def status(plugin_dir: Path, ultralytics: bool) -> dict[str, Any]:
    """{key: {label, present, mb, licence, needs_ultralytics, page}} for the page."""
    return {key: {"label": entry["label"], "present": present(plugin_dir, key), "mb": entry["mb"], "licence": entry["licence"],
                  "needs_ultralytics": bool(entry["ultralytics"] and not ultralytics), "page": entry["page"]}
            for key, entry in PLAN_MODELS.items()}


def is_model(head: bytes) -> bool:
    """A torch checkpoint is a zip (torch >= 1.6) or a pickle (older ones, such as CubiCasa's)."""
    return head.startswith(b"PK\x03\x04") or head[:1] == b"\x80"


def _open(url: str):
    request = urllib.request.Request(url, headers={"User-Agent": AGENT})
    return urllib.request.urlopen(request, timeout=60)


def _drive_form(page: str) -> str | None:
    """Google Drive answers a large file with a page saying it cannot scan it for viruses, and a form to download it anyway: the URL that
    form sends."""
    form = re.search(r'<form[^>]*id="download-form"[^>]*action="([^"]+)"[^>]*>(.*?)</form>', page, re.S)
    if not form:
        return None
    fields = dict(re.findall(r'<input[^>]*type="hidden"[^>]*name="([^"]+)"[^>]*value="([^"]*)"', form.group(2)))
    if not fields:
        return None
    return html.unescape(form.group(1)) + "?" + urllib.parse.urlencode({name: html.unescape(value) for name, value in fields.items()})


def _fetch(url: str, part: Path, report: Callable[[int, int], None], cancelled: Callable[[], bool], drive: bool) -> None:
    response = _open(url)
    try:
        kind = (response.headers.get("Content-Type") or "").lower()
        if "text/html" in kind:
            page = response.read(2_000_000).decode("utf-8", "replace")
            follow = _drive_form(page) if drive else None
            if not follow:
                if "quota" in page.lower() or "too many users" in page.lower():
                    raise RuntimeError("Google Drive says too many people have downloaded this file today; try again tomorrow")
                raise RuntimeError("the server answered with a web page, not the file")
            response.close()
            response = _open(follow)
            if "text/html" in (response.headers.get("Content-Type") or "").lower():
                raise RuntimeError("Google Drive answered with a web page again, not the file")
        total = int(response.headers.get("Content-Length") or 0)
        received = 0
        with part.open("wb") as handle:
            while True:
                if cancelled():
                    raise RuntimeError("Cancelled.")
                chunk = response.read(CHUNK)
                if not chunk:
                    break
                handle.write(chunk)
                received += len(chunk)
                report(received, total)
        if total and received < total:
            raise RuntimeError(f"the download stopped at {received / CHUNK:.1f} of {total / CHUNK:.1f} MB")
    finally:
        response.close()
    with part.open("rb") as handle:
        head = handle.read(64)
    if head.startswith(b"version https://git-lfs"):
        raise RuntimeError("GitHub gave the Git LFS pointer, not the file")
    if part.stat().st_size < SMALLEST or not is_model(head):
        raise RuntimeError("what arrived is not a model file")


def download(plugin_dir: Path, key: str, report: Callable[[str, float | None], None], cancelled: Callable[[], bool]) -> Path:
    """Downloads one model to its place. Tries each source in turn; raises with every reason if none gives the file."""
    if key not in PLAN_MODELS:
        raise ValueError(f"No model called {key!r}.")
    entry = PLAN_MODELS[key]
    path = model_path(plugin_dir, key)
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(path.name + ".part")
    sources = list(entry["urls"])
    if entry.get("drive"):
        sources.insert(0, f"{DRIVE}?" + urllib.parse.urlencode({"id": entry["drive"], "export": "download", "confirm": "t"}))
    reasons = []
    for url in sources:
        if cancelled():
            raise RuntimeError("Cancelled.")

        def progress(received: int, total: int) -> None:
            size = f"{received / CHUNK:.0f} / {total / CHUNK:.0f} MB" if total else f"{received / CHUNK:.0f} MB"
            report(f"Downloading {entry['label']}: {size}", received / total if total else None)

        report(f"Downloading {entry['label']}", None)
        try:
            _fetch(url, part, progress, cancelled, drive=url.startswith(DRIVE))
        except Exception as error:  # the next source; every reason is said at the end
            part.unlink(missing_ok=True)
            if str(error) == "Cancelled.":
                raise
            reasons.append(f"{urllib.parse.urlsplit(url).netloc}: {error}")
            continue
        part.replace(path)
        return path
    raise RuntimeError(f"{entry['label']} could not be downloaded ({'; '.join(reasons)}). You can download it by hand from "
                       f"{entry['page']} and put it as {path}.")
