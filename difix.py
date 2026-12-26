"""NVIDIA Difix (Difix3D+, CVPR 2025): a single-step diffusion model that removes the artifacts of a view rendered from a 3D reconstruction
(holes, smears, floating bits), guided by a real photo of the place, without moving anything. The plugin uses it to clean a scan's capture
before the realistic pass.

Difix is under the NVIDIA License: research and non-commercial use only. Neither its code nor its weights ship with the plugin: they are
downloaded once, on request, from NVIDIA's own GitHub repository (the pipeline) and Hugging Face (the weights, nvidia/difix_ref).

Its code was written for diffusers 0.25. WanGP uses a newer diffusers, where one module moved and one class was renamed: the old names are
registered as aliases of the new ones before the code is loaded, so the original files run unchanged."""

from __future__ import annotations

import gc
import sys
import threading
import urllib.request
from pathlib import Path
from typing import Callable

REPOSITORY = "nvidia/difix_ref"
CODE = {
    "pipeline_difix.py": "https://raw.githubusercontent.com/nv-tlabs/Difix3D/main/src/pipeline_difix.py",
    "mv_unet.py": "https://raw.githubusercontent.com/nv-tlabs/Difix3D/main/src/mv_unet.py",
}
PROMPT = "remove degradation"
_lock = threading.Lock()  # one Difix run at a time: it holds the GPU for a few seconds


def installed(folder: Path) -> bool:
    return all((folder / "code" / name).is_file() for name in CODE) and (folder / "weights" / "model_index.json").is_file()


def install(folder: Path, report: Callable[[str, float | None], None], cancelled: Callable[[], bool]) -> None:
    """Downloads the pipeline code and the weights (about 5 GB) into folder."""
    code = folder / "code"
    code.mkdir(parents=True, exist_ok=True)
    for name, url in CODE.items():
        report(f"Downloading Difix's code: {name}", None)
        with urllib.request.urlopen(url, timeout=120) as response:
            data = response.read()
        (code / name).write_bytes(data)
    report("Downloading Difix's weights from Hugging Face (about 5 GB)", None)
    from huggingface_hub import snapshot_download
    if cancelled():
        raise RuntimeError("Cancelled.")
    snapshot_download(REPOSITORY, local_dir=str(folder / "weights"))


def _aliases() -> None:
    """The diffusers 0.25 names Difix's code imports, pointing at their diffusers 0.3x places."""
    import importlib
    try:
        importlib.import_module("diffusers.models.unet_2d_blocks")
    except ImportError:
        sys.modules["diffusers.models.unet_2d_blocks"] = importlib.import_module("diffusers.models.unets.unet_2d_blocks")
    embeddings = importlib.import_module("diffusers.models.embeddings")
    if not hasattr(embeddings, "PositionNet") and hasattr(embeddings, "GLIGENTextBoundingboxProjection"):
        embeddings.PositionNet = embeddings.GLIGENTextBoundingboxProjection


def repair(folder: Path, picture: Path, reference: Path | None, target: Path, long_edge: int = 1024) -> Path:
    """The picture cleaned by Difix, guided by the reference photo, at the picture's own size. Raises on failure (the caller goes on
    without it)."""
    import torch
    from PIL import Image

    with _lock:
        _aliases()
        code = str(folder / "code")
        if code not in sys.path:
            sys.path.insert(0, code)
        from pipeline_difix import DifixPipeline  # noqa: E402 (downloaded on request)

        with Image.open(picture) as image:
            source = image.convert("RGB")
        size = source.size
        scale = long_edge / max(size)
        work = (max(8, round(size[0] * scale / 8) * 8), max(8, round(size[1] * scale / 8) * 8))
        image = source.resize(work, Image.LANCZOS)
        guide = None
        if reference is not None:
            with Image.open(reference) as photo:
                guide = photo.convert("RGB").resize(work, Image.LANCZOS)
        device = "cuda" if torch.cuda.is_available() else "cpu"
        dtype = torch.float16 if device == "cuda" else torch.float32
        pipe = DifixPipeline.from_pretrained(str(folder / "weights"), trust_remote_code=True, torch_dtype=dtype)
        try:
            pipe.to(device)
            with torch.inference_mode():
                result = pipe(PROMPT, image=image, ref_image=guide, num_inference_steps=1, timesteps=[199], guidance_scale=0.0).images[0]
        finally:
            del pipe
            gc.collect()
            if device == "cuda":
                torch.cuda.empty_cache()
        result.resize(size, Image.LANCZOS).save(target)
        return target
