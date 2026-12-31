"""The editor's web app, served by WanGP at /previs3d/ behind its authentication."""
from __future__ import annotations

import json
import re
import shutil
import tempfile
import uuid
from pathlib import Path
from typing import Any

from fastapi import Body, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response
from pydantic import BaseModel

from .scenes import RevisionConflict

WEB = Path(__file__).resolve().parent / "web"
ASSET = re.compile(r"^[A-Za-z0-9_./-]+$")
PICTURES = (".png", ".jpg", ".jpeg", ".webp")
VIDEOS = (".mp4", ".mov", ".mkv", ".webm")
MODELS = (".glb", ".gltf", ".ply")


class HouseSnap(BaseModel):  # v113 (module level: with postponed annotations FastAPI cannot see a class made inside create_app)
    plan: str
    house: dict


class WallOpening(BaseModel):  # v192: a window or door where the user clicked on a wall
    object_id: str
    point: list[float]
    kind: str = "window"
    width: float = 1.2
    height: float = 1.2
    sill: float = 0.9


class WallsBetween(BaseModel):  # v193: what goes in the gap between two walls
    first_id: str
    second_id: str
    kind: str = "window"
    height: float = 1.2
    sill: float = 0.9


class FurnitureBuild(BaseModel):  # v195: the furniture placed on a storey's plan, to put in
    pieces: list[dict]
    level: int = 0


class FacadePhoto(BaseModel):  # v187: a side of the house built again with the openings marked on its photo
    side: str
    openings: list[dict]
    depth: float = 0.3
    top_storey: list[float] | None = None
    side_face: dict | None = None


class DrawnBuild(BaseModel):  # v181: the walls drawn on a layer, checked, to build
    read: dict
    metres_per_pixel: float
    level: int = 0
    height: float = 2.6
    outdoor_only: bool = False


class RoomAt(BaseModel):  # v136: a room grown from a click on its plan
    plan: str
    house: dict
    x: float
    z: float
    index: int = -1


class PhotoCheckApply(BaseModel):  # v167
    shifts: list[dict] = []
    edits: list[dict] = []
    furnish: list[dict] = []  # v168: the rooms to furnish from the same photos afterwards


class FacadeApply(BaseModel):  # v164
    picture: str
    materials: list[dict] = []


class WordsApply(BaseModel):  # v163: the changes with words the user kept
    edits: list[dict] = []


class FurnishApply(BaseModel):  # v116
    room: str
    proposals: list[dict]


class Created(BaseModel):
    title: str = ""
    prompt: str = ""
    link: dict[str, Any] = {}


class SentPicture(BaseModel):
    scene: str
    path: str
    card: str = ""
    shot: str = ""
    at: str = "start"
    main: bool = False


class Saved(BaseModel):
    scene: dict[str, Any]
    revision: int | None = None


class Build(BaseModel):
    request: str
    context: str = ""
    make_models: bool = False
    keep_existing: bool = False


class Resize(BaseModel):
    room: str
    width: float
    depth: float
    height: float


class Look(BaseModel):
    picture: str
    box: list[float] = []
    points: list | None = None
    found: str | None = None
    color: list | None = None
    as_texture: bool = False
    ratio: float = 0.0


class HidePhoto(BaseModel):
    picture: str
    hidden: bool = True


class Find(BaseModel):
    picture: str
    text: str


class Repaint(BaseModel):
    version: int = -1
    items: list[dict] = []
    model: str = ""
    map: bool = False


class Polish(BaseModel):
    version: int = -1
    change: float = 0.4
    model: str = ""
    room: str = ""
    style: str = ""
    snapback: bool = False
    simple: bool = True
    mood: str = ""
    fix: str = ""
    lora_scale: float = 1.0
    finish: bool = False  # v226: sharpened at the end (ImageSR 2.0 Flash ×1)
    style_use: str = "look"  # v279: "content": the photo shows how the place really is, and its things are copied
    keep_people: bool = True  # v292: the people with a photo kept as they were (their faces)
    creativity: int = 3


class Settings(BaseModel):
    image_model: str | None = None
    image_resolution: str | None = None
    shape_model: str | None = None
    shape_mode: int | None = None
    shape_texture: str | None = None
    shape_refine: str | None = None
    shape_refine_level: int | None = None
    repaint_model: str | None = None
    realism_lora: str | None = None
    realism_lora_strength: float | None = None
    qwen21_loras: str | None = None
    polish_loras: str | None = None
    photo_model: str | None = None
    edit_model: str | None = None
    recon_model: str | None = None
    realistic_model: str | None = None
    structure_model: str | None = None
    anyangle_model: str | None = None
    people_method: str | None = None  # v240
    relief: str | None = None  # v255
    turnaround_model: str | None = None  # v262
    turnaround_resolution: str | None = None  # v263


def _json_object(text: str) -> dict:
    """A form field holding a JSON object (v87: the ways to prepare the capture); anything else is an empty one."""
    try:
        value = json.loads(text) if text and text.strip() else {}
    except ValueError:
        return {}
    return value if isinstance(value, dict) else {}


def _json_list(text: str) -> list:
    try:
        value = json.loads(text or "[]")
    except ValueError:
        return []
    return value if isinstance(value, list) else []


def _temporary(upload: UploadFile, allowed: tuple[str, ...]) -> Path:
    suffix = Path(upload.filename or "").suffix.lower()
    if suffix not in allowed:
        raise HTTPException(400, f"{upload.filename}: expected {', '.join(allowed)}.")
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as handle:
        shutil.copyfileobj(upload.file, handle)
        return Path(handle.name)


def create_app(service) -> FastAPI:
    app = FastAPI(title="Previs 3D", docs_url=None, redoc_url=None, openapi_url=None)
    store = service.store

    @app.exception_handler(KeyError)
    async def missing(request, error):
        return JSONResponse({"detail": str(error).strip("'\"")}, status_code=404)

    @app.exception_handler(ValueError)
    async def invalid(request, error):
        return JSONResponse({"detail": str(error)}, status_code=400)

    @app.exception_handler(PermissionError)
    async def forbidden(request, error):
        return JSONResponse({"detail": str(error)}, status_code=403)

    @app.exception_handler(RevisionConflict)
    async def conflict(request, error):
        return JSONResponse({"detail": "The scene changed meanwhile.", "scene": error.current}, status_code=409)

    @app.get("/", response_class=HTMLResponse)
    def index():
        return HTMLResponse((WEB / "index.html").read_text(encoding="utf-8"), headers={"Cache-Control": "no-cache"})

    @app.get("/assets/{name:path}")
    def asset(name: str):
        path = (WEB / name).resolve()
        if not ASSET.fullmatch(name) or WEB not in path.parents or not path.is_file():
            raise HTTPException(404)
        return FileResponse(path, headers={"Cache-Control": "no-cache"})

    # v300: the poses the user keeps, for any figure of any set
    @app.get("/api/poses")
    def my_poses():
        return {"poses": service.my_poses()}

    @app.post("/api/poses")
    def keep_pose(request: dict):
        return {"poses": service.keep_pose(request)}

    @app.delete("/api/poses")
    def forget_pose(name: str):
        return {"poses": service.forget_pose(name)}

    # v305: the storyboard, a PDF of every frame
    @app.get("/api/scenes/{scene_id}/storyboard")
    def storyboard(scene_id: str, which: str = "both", columns: int = 3):
        try:
            path = service.storyboard(scene_id, which, columns)
        except ValueError as error:
            raise HTTPException(400, str(error)) from error
        return FileResponse(path, media_type="application/pdf", filename=path.name)

    @app.get("/api/guide")
    def guide(language: str = "ca"):
        # v297: the user's guide, GUIA.md (Catalan) or GUIDE.md (English), shown by the «Guia» button
        path = WEB.parent / ("GUIA.md" if language == "ca" else "GUIDE.md")
        return {"text": path.read_text(encoding="utf-8") if path.is_file() else ""}

    @app.get("/api/status")
    def status():
        return service.status()

    @app.post("/api/settings")
    def save_settings(request: Settings):
        return service.save_config(**request.model_dump(exclude_none=True))

    # Moving shots (v312): drawn by the page frame by frame, made into videos here --------------------------------------------------------------

    def of_takes(run):
        try:
            return run()
        except ValueError as error:
            raise HTTPException(400, str(error)) from error

    @app.get("/api/scenes/{scene_id}/takes")
    def takes(scene_id: str):
        return {"takes": service.takes.list(scene_id)}

    @app.post("/api/scenes/{scene_id}/takes")
    def begin_take(scene_id: str, fields: dict = Body(...)):
        return of_takes(lambda: service.takes.begin(scene_id, fields))

    @app.post("/api/scenes/{scene_id}/takes/{take_id}/frames")
    async def take_frames(scene_id: str, take_id: str, frames: list[UploadFile] = File(...)):
        for upload in frames:  # named clay_12.jpg, depth_12.jpg
            kind, _, number = Path(upload.filename or "").stem.partition("_")
            data = await upload.read()
            of_takes(lambda: service.takes.add(scene_id, take_id, int(number) if number.isdigit() else -1, kind, data))
        return {"kept": len(frames)}

    @app.post("/api/scenes/{scene_id}/takes/{take_id}/finish")
    def finish_take(scene_id: str, take_id: str):
        return of_takes(lambda: service.takes.finish(scene_id, take_id))

    @app.post("/api/scenes/{scene_id}/takes/{take_id}/film")
    def film_take(scene_id: str, take_id: str, options: dict = Body(...)):
        return of_takes(lambda: service.film(scene_id, take_id, options))

    @app.delete("/api/scenes/{scene_id}/takes/{take_id}")
    def remove_take(scene_id: str, take_id: str):
        of_takes(lambda: service.takes.remove(scene_id, take_id))
        return {"takes": service.takes.list(scene_id)}

    # Showrunner's API for plugins (v311): its productions, their cards' pictures, and the frames sent back ------------------------------------

    def of_showrunner(run):
        try:
            return run()
        except (ValueError, KeyError) as error:  # what Showrunner refuses, in its words (a card the user locked)
            raise HTTPException(400, str(error.args[0] if error.args else error)) from error

    @app.get("/api/showrunner")
    def showrunner_state():
        api = service.showrunner()
        return {"available": api is not None, "productions": api.productions() if api is not None else []}

    @app.get("/api/showrunner/{production}")
    def showrunner_production(production: str):
        return of_showrunner(lambda: service.showrunner_production(production))

    @app.get("/api/showrunner/{production}/cards/{card}/{index}")
    def showrunner_picture(production: str, card: str, index: int):
        pictures = of_showrunner(lambda: service.showrunner_pictures(production, card))
        if not 0 <= index < len(pictures):
            raise HTTPException(404, "That card has no such picture.")
        return FileResponse(pictures[index], headers={"Cache-Control": "no-cache"})

    @app.post("/api/showrunner/{production}/send")
    def showrunner_send(production: str, request: SentPicture):
        of_showrunner(lambda: service.showrunner_send(production, request.scene, request.path, request.card, request.shot, request.at, request.main))
        return {"sent": True}

    # Scenes ---------------------------------------------------------------------------------------------------------------------------------

    @app.get("/api/scenes")
    def scenes():
        return {"scenes": store.catalog()}

    @app.post("/api/scenes")
    def create(request: Created):
        return store.create(request.title, request.prompt, request.link)

    @app.get("/api/scenes/{scene_id}")
    def read(scene_id: str):
        return {"scene": store.get(scene_id), "frames": store.frames(scene_id), "jobs": service.jobs(scene_id)}

    @app.put("/api/scenes/{scene_id}")
    def save(scene_id: str, request: Saved):
        return store.save(scene_id, request.scene, base_revision=request.revision, author="editor")

    @app.delete("/api/scenes/{scene_id}")
    def delete(scene_id: str):
        store.delete(scene_id)
        return {"deleted": scene_id}

    @app.get("/api/scenes/{scene_id}/file")
    def file(scene_id: str, path: str):
        target = store.resolve(scene_id, path)
        if not target.is_file():
            raise HTTPException(404)
        return FileResponse(target, headers={"Cache-Control": "private, max-age=3600"})

    @app.post("/api/scenes/{scene_id}/upload")
    async def upload(scene_id: str, file: UploadFile = File(...)):
        """A model of the user's own (GLB or PLY), kept in the scene for an object to show."""
        temporary = _temporary(file, MODELS)
        try:
            sub = "scans" if temporary.suffix == ".ply" else "assets"
            return {"src": await run_in_threadpool(store.keep_file, scene_id, temporary, sub, file.filename)}
        finally:
            temporary.unlink(missing_ok=True)

    @app.post("/api/scenes/{scene_id}/plate")
    async def plate(scene_id: str, file: UploadFile = File(...)):
        """A reference picture for a camera to trace the set on, kept in the scene."""
        temporary = _temporary(file, PICTURES)
        try:
            return {"src": await run_in_threadpool(store.keep_file, scene_id, temporary, "plates", file.filename)}
        finally:
            temporary.unlink(missing_ok=True)

    # Generation ---------------------------------------------------------------------------------------------------------------------------

    @app.post("/api/scenes/{scene_id}/build")
    def build(scene_id: str, request: Build):
        return service.build_scene(scene_id, request.request, request.context, request.make_models, request.keep_existing)

    @app.post("/api/scenes/{scene_id}/objects/{object_id}/model")
    def make_model(scene_id: str, object_id: str):
        return service.make_model(scene_id, object_id)

    @app.post("/api/scenes/{scene_id}/objects/{object_id}/style-photo")
    def style_photo(scene_id: str, object_id: str, objects: str = Form(...), shapes: bool = Form(False)):
        """v253: the pieces around a thing marked in a photo take their look from that photo."""
        try:
            return service.style_from_photo(scene_id, object_id, [value for value in objects.split(",") if value.strip()][:60], shapes)
        except ValueError as error:
            raise HTTPException(400, str(error)) from error

    @app.post("/api/scenes/{scene_id}/objects/{object_id}/photo-model")
    def photo_model(scene_id: str, object_id: str, how: str = "auto"):
        return service.model_from_photo(scene_id, object_id, how if how in ("auto", "object", "place") else "auto")

    @app.post("/api/scenes/{scene_id}/turnaround")
    async def turnaround(scene_id: str, photo: UploadFile = File(...), kind: str = Form("person"), resolution: str = Form(""), count: int = Form(8)):
        """v262: one photo of a person turned round on the spot by a video model; its four views a quarter turn apart."""
        path = _temporary(photo, PICTURES)
        try:
            return await run_in_threadpool(service.turnaround, scene_id, path, kind if kind in ("arc", "full") else "person",
                                           resolution if resolution in ("720p", "1080p") else "", max(1, min(64, count)))
        finally:
            path.unlink(missing_ok=True)

    @app.get("/api/scenes/{scene_id}/orbit-last")
    def orbit_last(scene_id: str):
        """v277: the last building video, its kept photos and the job still making one."""
        try:
            return service.orbit_last(scene_id)
        except KeyError as error:
            raise HTTPException(404, str(error)) from error

    @app.post("/api/scenes/{scene_id}/orbit-keep")
    def orbit_keep(scene_id: str, video: str = Form(...), views: str = Form("")):
        try:
            return service.orbit_keep(scene_id, video, [view for view in views.split("|") if view])
        except KeyError as error:
            raise HTTPException(404, str(error)) from error

    @app.post("/api/scenes/{scene_id}/orbit-frames")
    async def orbit_frames(scene_id: str, video: str = Form(...), count: int = Form(8), taken: str = Form("")):
        """v275: the frames of a building's orbit video, as many as asked."""
        try:
            return await run_in_threadpool(service.orbit_frames, scene_id, video, count,
                                           [int(part) for part in taken.split(",") if part.strip().isdigit()])
        except ValueError as error:
            raise HTTPException(400, str(error)) from error

    @app.post("/api/scenes/{scene_id}/objects/{object_id}/character")
    async def character(scene_id: str, object_id: str, photos: list[UploadFile] = File(...), apart: bool = Form(True)):
        """v216: a figure's character from its photos (one, or four: front, right, back, left), on its skeleton."""
        kept, paths = [], []
        try:
            folder = store.folder(scene_id)
            for upload in photos:
                path = _temporary(upload, PICTURES)
                kept.append(path)
                paths.append(folder / await run_in_threadpool(store.keep_file, scene_id, path, "uploads", upload.filename))
            return service.character_from_photos(scene_id, object_id, paths, apart)
        except ValueError as error:
            raise HTTPException(400, str(error)) from error
        finally:
            for path in kept:
                path.unlink(missing_ok=True)

    @app.post("/api/scenes/{scene_id}/objects/{object_id}/paint-photo")
    async def paint_photo(scene_id: str, object_id: str, photo: UploadFile = File(...), back: bool = Form(True)):
        """v242: the figure's realistic body painted from a photo of the person (SAM 3D Body + the photo projected)."""
        path = _temporary(photo, PICTURES)
        try:
            return service.paint_from_photo(scene_id, object_id, path, back)
        except ValueError as error:
            raise HTTPException(400, str(error)) from error
        finally:
            path.unlink(missing_ok=True)

    @app.post("/api/scenes/{scene_id}/objects/{object_id}/character-pose")
    def character_pose(scene_id: str, object_id: str):
        """v237: tie a 3D character again, in the pose of its photo."""
        try:
            return service.character_pose(scene_id, object_id)
        except ValueError as error:
            raise HTTPException(400, str(error)) from error

    @app.post("/api/scenes/{scene_id}/objects/{object_id}/pose-photo")
    async def pose_photo(scene_id: str, object_id: str, photo: UploadFile = File(...), person: int = Form(0)):
        """v224: a figure takes the pose of a person in a photo (SAM 3D Body)."""
        path = _temporary(photo, PICTURES)
        try:
            return service.pose_from_photo(scene_id, object_id, path, person)
        except ValueError as error:
            raise HTTPException(400, str(error)) from error
        finally:
            path.unlink(missing_ok=True)

    @app.post("/api/scenes/{scene_id}/people-photo")
    async def people_photo(scene_id: str, photo: UploadFile = File(...), x: float = Form(0.0), z: float = Form(0.0), level: int = Form(0),
                           facing: float = Form(0.0)):
        """v224: everyone in a photo becomes a figure, posed and placed as in the photo."""
        path = _temporary(photo, PICTURES)
        try:
            return service.people_from_photo(scene_id, path, [x, z], level, facing)
        except ValueError as error:
            raise HTTPException(400, str(error)) from error
        finally:
            path.unlink(missing_ok=True)

    @app.post("/api/scenes/{scene_id}/objects/{object_id}/motion-video")
    async def motion_video(scene_id: str, object_id: str, video: UploadFile = File(...), frames: int = Form(46), step: int = Form(1),
                           character: bool = Form(False)):
        """v227: a figure moving like the subject of a video (ActionMesh V2)."""
        path = _temporary(video, VIDEOS)
        try:
            return service.motion_from_video(scene_id, object_id, path, frames, step, character)
        except ValueError as error:
            raise HTTPException(400, str(error)) from error
        finally:
            path.unlink(missing_ok=True)

    @app.post("/api/scenes/{scene_id}/furniture-photo")
    async def furniture_photo(scene_id: str, photo: UploadFile = File(...), x: float = Form(0.0), z: float = Form(0.0), level: int = Form(0),
                              facing: float = Form(0.0), words: str = Form(""), camera: bool = Form(True)):
        """v225: the furniture of one photo, piece by piece (Magic Mask + SAM 3D Objects), with the photo's camera."""
        path = _temporary(photo, PICTURES)
        try:
            return service.furniture_from_photo(scene_id, path, [x, z], level, facing, words, camera)
        except ValueError as error:
            raise HTTPException(400, str(error)) from error
        finally:
            path.unlink(missing_ok=True)

    @app.post("/api/scenes/{scene_id}/scan")
    async def scan(scene_id: str, files: list[UploadFile] = File(...), model: str = Form(""), name: str = Form("Scan"), size: str = Form("room"),
                   options: str = Form("")):
        pictures, video, kept = [], None, []
        try:
            for upload in files:
                path = _temporary(upload, PICTURES + VIDEOS)
                kept.append(path)
                if path.suffix in VIDEOS:
                    if video is not None:
                        raise HTTPException(400, "Give one video at most.")
                    video = (path, upload.filename)
                else:
                    pictures.append((path, upload.filename))
            folder = store.folder(scene_id)  # the job reads them after this request ends: keep them in the scene, in their order
            pictures = [folder / store.keep_file(scene_id, path, "uploads", name) for path, name in pictures]
            video = folder / store.keep_file(scene_id, video[0], "uploads", video[1]) if video else None
        finally:
            for path in kept:
                path.unlink(missing_ok=True)
        try:  # v278: Grog3D's scene type, more detail and the photos on the mesh
            chosen = json.loads(options) if options else {}
        except ValueError:
            chosen = {}
        return service.reconstruct(scene_id, pictures, video, model, name, size, chosen if isinstance(chosen, dict) else {})

    @app.post("/api/scenes/{scene_id}/pose-from-words")
    def pose_from_words(scene_id: str, text: str = Form(""), body: str = Form("woman")):
        """v296: any pose a sentence describes (a picture drawn, then read by SAM 3D Body)."""
        try:
            return service.pose_from_words(scene_id, text, body)
        except ValueError as error:
            raise HTTPException(400, str(error)) from error

    @app.post("/api/scenes/{scene_id}/place-in-photo")
    def place_in_photo(scene_id: str, picture: str = Form(...), text: str = Form("")):
        """v288: where a sentence puts a person, found in a camera's background photo."""
        try:
            return service.place_in_photo(scene_id, picture, text)
        except ValueError as error:
            raise HTTPException(400, str(error)) from error

    @app.post("/api/scenes/{scene_id}/objects/{object_id}/to-scale")
    def scan_to_scale(scene_id: str, object_id: str, height: float = Form(0.0)):
        """v294: a Grog3D scan at its real size (MoGe-2 on its first photo, or its real height)."""
        try:
            return service.scan_to_scale(scene_id, object_id, max(0.0, height))
        except ValueError as error:
            raise HTTPException(400, str(error)) from error

    @app.post("/api/scenes/{scene_id}/objects/{object_id}/photo-cameras")
    def photo_cameras(scene_id: str, object_id: str, photos: str = Form("")):
        """v287: cameras where the scan's photos were taken, each photo as its frames' background."""
        try:
            return service.photo_cameras(scene_id, object_id, [name for name in photos.split("|") if name])
        except ValueError as error:
            raise HTTPException(400, str(error)) from error

    @app.post("/api/scenes/{scene_id}/cameras/{camera_id}/plate-sharpen")
    def plate_sharpen(scene_id: str, camera_id: str, factor: int = Form(2), method: str = Form("imagesr")):
        try:
            return service.sharpen_plate(scene_id, camera_id, factor if factor in (1, 2, 4) else 2, method=method if method in ("imagesr", "winky") else "imagesr")
        except ValueError as error:
            raise HTTPException(400, str(error)) from error

    @app.post("/api/scenes/{scene_id}/objects/{object_id}/split")
    def split_scan(scene_id: str, object_id: str, words: str = Form("")):
        """v281: a Grog3D scan split into the things in it, each its own object."""
        try:
            return service.split_scan(scene_id, object_id, words)
        except ValueError as error:
            raise HTTPException(400, str(error)) from error

    @app.post("/api/scenes/{scene_id}/objects/{object_id}/align")
    def align(scene_id: str, object_id: str):
        result = service.align(scene_id, object_id)
        return {**result, "scene": store.get(scene_id)}

    @app.get("/api/scenes/{scene_id}/objects/{object_id}/view")
    def scan_view(scene_id: str, object_id: str, source: str):
        """The photo or video frame a scan was made from, by its name in the scan's cameras file."""
        path = service.scan_view(scene_id, object_id, source)
        return FileResponse(path, headers={"Cache-Control": "private, max-age=3600"})

    # Frames ---------------------------------------------------------------------------------------------------------------------------------

    @app.post("/api/scenes/{scene_id}/frames")
    async def capture(scene_id: str, clay: UploadFile = File(...), depth: UploadFile | None = File(None), mask: UploadFile | None = File(None),
                      ids: UploadFile | None = File(None), place: UploadFile | None = File(None), solos: list[UploadFile] = File([]), statues: list[UploadFile] = File([]), meta: str = Form("{}")):
        paths = [_temporary(clay, (".png",))]
        try:
            depth_path = _temporary(depth, (".png",)) if depth is not None else None
            mask_path = _temporary(mask, (".png",)) if mask is not None else None
            ids_path = _temporary(ids, (".png",)) if ids is not None else None
            place_path = _temporary(place, (".png",)) if place is not None else None
            paths += [path for path in (depth_path, mask_path, ids_path, place_path) if path]
            alone = [_temporary(solo, (".png",)) for solo in solos[:6]]
            paths += alone
            white = [_temporary(statue, (".png",)) for statue in statues[:6]]
            paths += white
            return await run_in_threadpool(store.add_frame, scene_id, paths[0], depth_path, json.loads(meta or "{}"), mask_path, ids_path, place_path, alone, white)
        finally:
            for path in paths:
                path.unlink(missing_ok=True)

    @app.post("/api/scenes/{scene_id}/frames/{frame_id}/textured")
    async def textured(scene_id: str, frame_id: str, picture: UploadFile = File(...), depth: UploadFile | None = File(None),
                       ids: UploadFile | None = File(None), ids_legend: str = Form("")):
        # v89: the depth map and the object map taken again with it, from the same camera, so that the review's outlines and the
        # depth fit the textured capture (they did not, for a free-view frame whose camera had moved)
        paths = [_temporary(picture, (".png",))]
        extra = {}
        try:
            if depth is not None:
                paths.append(_temporary(depth, (".png",)))
                extra["depth"] = paths[-1]
            if ids is not None:
                paths.append(_temporary(ids, (".png",)))
                extra["ids"] = paths[-1]
            legend = json.loads(ids_legend) if ids_legend.strip() else None
            return await run_in_threadpool(service.set_textured, scene_id, frame_id, paths[0], extra.get("depth"), extra.get("ids"), legend)
        finally:
            for path in paths:
                path.unlink(missing_ok=True)

    @app.delete("/api/scenes/{scene_id}/frames/{frame_id}/realistic/{index}")
    def remove_realistic(scene_id: str, frame_id: str, index: int):
        return store.remove_last_realistic(scene_id, frame_id, index)

    @app.post("/api/scenes/{scene_id}/frames/{frame_id}/prepare")
    def prepare(scene_id: str, frame_id: str, request: dict):
        return service.prepare_frame(scene_id, frame_id, request if isinstance(request, dict) else {})

    @app.post("/api/scenes/{scene_id}/frames/{frame_id}/sharpen")
    def sharpen(scene_id: str, frame_id: str, version: int = Body(-1, embed=True), creativity: int = Body(3, embed=True)):
        """v226: a realistic version sharpened at its own size (ImageSR 2.0 Flash ×1)."""
        try:
            return service.sharpen(scene_id, frame_id, version, creativity)
        except ValueError as error:
            raise HTTPException(400, str(error)) from error

    @app.post("/api/scenes/{scene_id}/frames/{frame_id}/enlarge")
    def enlarge(scene_id: str, frame_id: str, version: int = Body(-1, embed=True), factor: int = Body(2, embed=True)):
        """v293: a realistic version enlarged ×2 or ×4 by WinkyUpscaler 2, faithfully."""
        try:
            return service.enlarge(scene_id, frame_id, version, 4 if factor >= 4 else 2)
        except ValueError as error:
            raise HTTPException(400, str(error)) from error

    # v302: a face posed with sliders (LivePortrait)
    @app.post("/api/liveportrait")
    def install_liveportrait_route(scene: str = Body("", embed=True)):
        return service.install_liveportrait(scene)

    # v337: any photo, without a set
    @app.post("/api/photo")
    def loose_photo_open(photo: UploadFile = File(...)):
        path = _temporary(photo, PICTURES)
        try:
            return service.loose_photo_open(path)
        except ValueError as error:
            raise HTTPException(400, str(error)) from error
        finally:
            path.unlink(missing_ok=True)

    @app.post("/api/photo/{token}")
    def loose_photo_edit(token: str, face: int = Body(0, embed=True), values: dict = Body({}, embed=True), keep: bool = Body(False, embed=True)):
        try:
            return Response(service.loose_photo_edit(token, face, values, keep), media_type="image/png" if keep else "image/jpeg",
                            headers={"Cache-Control": "no-store"})
        except (ValueError, TypeError) as error:
            raise HTTPException(400, str(error)) from error

    # v308: only a painted area of a realistic picture redone
    @app.post("/api/scenes/{scene_id}/frames/{frame_id}/fix")
    async def fix_region(scene_id: str, frame_id: str, mask: UploadFile = File(...), text: str = Form(""), version: int = Form(-1),
                         reference: UploadFile | None = File(None)):
        mask_path = _temporary(mask, PICTURES)
        ref_path = _temporary(reference, PICTURES) if reference is not None and reference.filename else None
        try:
            return service.fix_region(scene_id, frame_id, version, mask_path, text, ref_path)
        except ValueError as error:
            raise HTTPException(400, str(error)) from error
        finally:
            mask_path.unlink(missing_ok=True)
            if ref_path is not None:
                ref_path.unlink(missing_ok=True)

    # v307: a realistic picture checked against its clay
    @app.post("/api/scenes/{scene_id}/frames/{frame_id}/check")
    def check_realistic(scene_id: str, frame_id: str, version: int = Body(-1, embed=True)):
        try:
            return service.check_realistic(scene_id, frame_id, version)
        except ValueError as error:
            raise HTTPException(400, str(error)) from error

    @app.post("/api/scenes/{scene_id}/frames/{frame_id}/faces")
    def face_find(scene_id: str, frame_id: str, version: int = Body(-1, embed=True)):
        try:
            return service.face_find(scene_id, frame_id, version)
        except ValueError as error:
            raise HTTPException(400, str(error)) from error

    @app.post("/api/scenes/{scene_id}/frames/{frame_id}/face")
    def face_edit(scene_id: str, frame_id: str, version: int = Body(-1, embed=True), face: int = Body(0, embed=True),
                  values: dict = Body({}, embed=True), keep: bool = Body(False, embed=True)):
        try:
            result = service.face_edit(scene_id, frame_id, version, face, values, keep)
        except ValueError as error:
            raise HTTPException(400, str(error)) from error
        if isinstance(result, bytes):
            return Response(result, media_type="image/jpeg", headers={"Cache-Control": "no-store"})
        return result

    @app.post("/api/winky")
    def install_winky_route(scene: str = Body("", embed=True)):
        """v293: WinkyUpscaler 2's weights."""
        return service.install_winky(scene)

    @app.post("/api/scenes/{scene_id}/frames/{frame_id}/close-faces")
    def close_faces(scene_id: str, frame_id: str, version: int = Body(-1, embed=True), model: str = Body("", embed=True)):
        """v324: the faces of a version again, from close up."""
        try:
            return service.close_faces(scene_id, frame_id, version, model)
        except ValueError as error:
            raise HTTPException(400, str(error)) from error

    @app.post("/api/scenes/{scene_id}/objects/{object_id}/invent")
    def invent_person(scene_id: str, object_id: str, text: str = Body("", embed=True), clothes: str | None = Body(None, embed=True)):
        """v323: a person who does not exist, from words, for a figure."""
        try:
            return service.invent_person(scene_id, object_id, text, clothes)
        except ValueError as error:
            raise HTTPException(400, str(error)) from error

    @app.post("/api/scenes/{scene_id}/objects/{object_id}/invented-turn")
    def invented_turn(scene_id: str, object_id: str, part: str = Body("body", embed=True)):
        """v326: the turn video of an invented person's face or body."""
        try:
            return service.invented_turn(scene_id, object_id, part)
        except ValueError as error:
            raise HTTPException(400, str(error)) from error

    @app.get("/api/scenes/{scene_id}/objects/{object_id}/invented.zip")
    def invented_files(scene_id: str, object_id: str):
        try:
            return FileResponse(service.invented_files(scene_id, object_id), filename="persona_inventada.zip")
        except ValueError as error:
            raise HTTPException(404, str(error)) from error

    @app.post("/api/scenes/{scene_id}/objects/{object_id}/sheet")
    def character_sheet(scene_id: str, object_id: str, style: str = Body(..., embed=True), model: str = Body("", embed=True), text: str = Body("", embed=True)):
        """v322: the figure's person as a drawn character."""
        try:
            return service.character_sheet(scene_id, object_id, style, model, text)
        except ValueError as error:
            raise HTTPException(400, str(error)) from error

    @app.post("/api/scenes/{scene_id}/frames/{frame_id}/draw")
    def draw(scene_id: str, frame_id: str, options: dict = Body(...)):
        """v316: a frame drawn as anime, comic, watercolour… as a new version of it."""
        try:
            return service.draw(scene_id, frame_id, options)
        except ValueError as error:
            raise HTTPException(400, str(error)) from error

    @app.post("/api/scenes/{scene_id}/frames/{frame_id}/polish")
    def polish(scene_id: str, frame_id: str, request: Polish):
        return service.polish(scene_id, frame_id, request.version, request.change, request.model, request.room, request.style, request.snapback, request.simple, request.mood[:400], request.fix[:600], request.lora_scale,
                              request.finish, request.creativity, "content" if request.style_use == "content" else "look", request.keep_people)

    @app.get("/api/scenes/{scene_id}/style-photos")
    def style_photos(scene_id: str):
        return service.style_photos(scene_id)

    @app.post("/api/scenes/{scene_id}/style-photos")
    async def add_style_photo(scene_id: str, picture: UploadFile = File(...)):
        path = _temporary(picture, PICTURES)
        try:
            return await run_in_threadpool(service.add_style_photo, scene_id, path, picture.filename or "")
        finally:
            path.unlink(missing_ok=True)

    @app.delete("/api/scenes/{scene_id}/frames/{frame_id}")
    def remove_frame(scene_id: str, frame_id: str):
        store.remove_frame(scene_id, frame_id)
        return {"frames": store.frames(scene_id)}

    @app.post("/api/scenes/{scene_id}/frames/{frame_id}/realistic")
    async def realistic(scene_id: str, frame_id: str, prompt: str = Form(""), references: list[UploadFile] = File(default=[]),
                        structure_prompt: str = Form(""), strength: float = Form(0.8), photo: UploadFile | None = File(None),
                        angle_strength: float = Form(1.0), scan_colours: str = Form(""),
                        restore: str = Form(""), people_prompt: str = Form(""), people_from: int = Form(-1), edit_model: str = Form(""),
                        difix: str = Form(""), fidelity: float = Form(0.0), by_object: str = Form(""), lock: str = Form("1"),
                        pipeline: str = Form(""), coherence: float | None = Form(None), zones: str = Form("[]"), absent: str = Form(""),
                        snapback: str = Form("1"), control: str = Form("depth"), change: float | None = Form(None),
                        simple: str = Form("1"), style: str = Form(""), description: str = Form(""), mood: str = Form(""),
                        sample_photo: str = Form(""), sample_strength: float = Form(1.0), chain: str = Form(""), use_prepared: str = Form("1"),
                        prepare: str = Form(""), finish_change: float = Form(0.0), looks: str = Form("[]"), phrases: str = Form("[]")):
        kept = []
        for upload in references or []:
            path = _temporary(upload, PICTURES)
            try:
                kept.append(store.folder(scene_id) / store.keep_file(scene_id, path, "uploads", upload.filename))
            finally:
                path.unlink(missing_ok=True)
        structure = {"prompt": structure_prompt, "strength": strength, "scan_colours": bool(scan_colours.strip()), "model": edit_model.strip(),
                     "by_object": bool(by_object.strip()), "lock": lock.strip() != "off", "pipeline": pipeline.strip(),
                     "coherence": coherence, "zones": _json_list(zones), "absent": [line for line in absent.splitlines() if line.strip()],
                     "snapback": snapback.strip() != "0", "control": control.strip(), "change": change, "simple": simple.strip() != "0", "mood": mood.strip(), "style": style.strip(), "description": description.strip(),
                     "sample_photo": sample_photo.strip(), "sample_strength": sample_strength, "chain": chain.strip() == "1",
                     "use_prepared": use_prepared.strip() != "0", "prepare": _json_object(prepare), "finish_change": finish_change,
                     "looks": _json_list(looks)} if structure_prompt.strip() else None
        source = None
        if photo is not None and photo.filename:
            path = _temporary(photo, PICTURES)
            try:
                source = store.folder(scene_id) / store.keep_file(scene_id, path, "uploads", photo.filename)
            finally:
                path.unlink(missing_ok=True)
        return service.make_realistic(scene_id, frame_id, prompt, kept, structure, source, angle_strength, restore.strip() or None,
                                      {"prompt": people_prompt, "from": people_from} if people_prompt.strip() and people_from >= 0 else None,
                                      bool(difix.strip()), fidelity, _json_list(phrases))

    @app.post("/api/scenes/{scene_id}/frames/{frame_id}/describe-capture")
    def describe_capture(scene_id: str, frame_id: str):
        return service.describe_capture(scene_id, frame_id)

    @app.post("/api/scenes/{scene_id}/describe")
    async def describe(scene_id: str, pictures: list[UploadFile] = File(...)):
        kept = []
        for upload in pictures:
            path = _temporary(upload, PICTURES)
            try:
                kept.append(store.folder(scene_id) / store.keep_file(scene_id, path, "uploads", upload.filename))
            finally:
                path.unlink(missing_ok=True)
        return service.describe_place(scene_id, kept)

    # v107: a whole house from its floor plans (Deepy reads them; the user puts the tables right; the plugin builds every storey)
    @app.post("/api/scenes/{scene_id}/house-from-plan")
    async def house_from_plan(scene_id: str, plans: list[UploadFile] = File(None), levels: str = Form("[]"), notes: str = Form(""),
                              language: str = Form("en"), look_only: str = Form("1"), floors: str = Form(""), legend: str = Form("1"), check: str = Form("1"), zoom: str = Form("1"), lines: str = Form("1"), cubicasa: str = Form("1"), furniture: str = Form("1"), structure: str = Form("1"),
                              phase: str = Form("")):
        """v110: several plans, one per storey; levels: the storey chosen for each (null: the one Deepy reads)."""
        try:
            chosen = json.loads(levels or "[]")
        except ValueError:
            chosen = []
        kept = []
        for index, upload in enumerate(plans or []):
            if upload is None or not upload.filename:
                continue
            path = _temporary(upload, PICTURES)
            try:
                plan_path = store.keep_file(scene_id, path, "plates", upload.filename)
            finally:
                path.unlink(missing_ok=True)
            level = chosen[index] if index < len(chosen) else None
            kept.append({"plan": plan_path, "level": int(level) if isinstance(level, (int, float)) else None})
        return await run_in_threadpool(service.build_house_from_plan, scene_id, kept, notes[:2000], language, look_only.strip() != "0", floors,
                                      legend.strip() != "0", check.strip() != "0", zoom.strip() != "0", lines.strip() != "0", cubicasa.strip() != "0", furniture.strip() != "0", structure.strip() != "0",
                                      phase.strip() if phase.strip() in ("rooms", "") else "")

    @app.post("/api/scenes/{scene_id}/house-trace")
    async def house_trace(scene_id: str, plans: list[UploadFile] = File(None), levels: str = Form("[]")):
        """v177: plans to trace by hand: each kept in the set and given an empty storey (no reading), for the house review's tracing."""
        try:
            chosen = json.loads(levels or "[]")
        except ValueError:
            chosen = []
        kept = []
        for index, upload in enumerate(plans or []):
            if upload is None or not upload.filename:
                continue
            path = _temporary(upload, PICTURES)
            try:
                plan_path = store.keep_file(scene_id, path, "plates", upload.filename)
            finally:
                path.unlink(missing_ok=True)
            level = chosen[index] if index < len(chosen) and isinstance(chosen[index], (int, float)) else index
            kept.append({"plan": plan_path, "level": int(level)})
        if not kept:
            raise HTTPException(400, "Add a plan to trace.")
        return service.trace_floors(scene_id, kept)

    @app.post("/api/scenes/{scene_id}/clean-sketch")
    async def clean_sketch(scene_id: str, sketch: UploadFile = File(...)):
        """v252: a hand sketch of a plan redrawn as a clean plan (Qwen Image)."""
        path = _temporary(sketch, PICTURES)
        try:
            return service.clean_sketch(scene_id, path, sketch.filename or "")
        finally:
            path.unlink(missing_ok=True)

    @app.post("/api/scenes/{scene_id}/cast-photos")
    async def cast_photos(scene_id: str, photos: list[UploadFile] = File(...), people: str = Form("[]"), paint: bool = Form(True)):
        """v254: the people of the description, each with a photo, given to the figures Deepy laid out."""
        try:
            described = json.loads(people)
        except ValueError:
            described = []
        paths = [_temporary(photo, PICTURES) for photo in photos[:12]]
        try:
            entries = [(path, str((described[index] or {}).get("name") or "")[:80] if index < len(described) else "",
                        str((described[index] or {}).get("body") or "") if index < len(described) else "") for index, path in enumerate(paths)]
            return service.cast_photos(scene_id, entries, paint)
        finally:
            for path in paths:
                path.unlink(missing_ok=True)

    @app.post("/api/scenes/{scene_id}/objects/{object_id}/moves")
    async def move_like_video(scene_id: str, object_id: str, video: UploadFile = File(...), start: float = Form(0.0), seconds: float = Form(5.0), rate: int = Form(8),
                              person: int = Form(0), calm: float = Form(1.0)):
        """v314: a figure moves like the person of a video, with its own body."""
        path = _temporary(video, VIDEOS)
        try:
            return service.move_like_video(scene_id, object_id, path, Path(video.filename or "").stem[:60], start, seconds, rate, person, calm)
        except ValueError as error:
            raise HTTPException(400, str(error)) from error
        finally:
            path.unlink(missing_ok=True)

    @app.post("/api/scenes/{scene_id}/objects/{object_id}/described-move")
    def described_move(scene_id: str, object_id: str, options: dict = Body(...)):
        """v321: a figure does what is written."""
        try:
            return service.described_move(scene_id, object_id, options)
        except (ValueError, TypeError) as error:
            raise HTTPException(400, str(error)) from error

    @app.get("/api/face-model")
    def face_model():
        """v315: MediaPipe's face reader (3.7 MB), downloaded the first time; the page runs it."""
        try:
            return FileResponse(service.face_model(), media_type="application/octet-stream")
        except RuntimeError as error:
            raise HTTPException(502, str(error)) from error

    @app.post("/api/scenes/{scene_id}/objects/{object_id}/photo-face")
    def photo_face(scene_id: str, object_id: str, moment: float | None = Body(None, embed=True), keep: bool = Body(False, embed=True)):
        """v320: the figure's real photo with the figure's face (LivePortrait): a JPEG, or kept in the scene."""
        try:
            if keep:
                return service.photo_face_keep(scene_id, object_id, moment)
            return Response(service.photo_face(scene_id, object_id, moment), media_type="image/jpeg", headers={"Cache-Control": "no-store"})
        except ValueError as error:
            raise HTTPException(400, str(error)) from error

    @app.post("/api/scenes/{scene_id}/objects/{object_id}/photo-acts")
    def photo_acts(scene_id: str, object_id: str):
        try:
            return service.photo_acts(scene_id, object_id)
        except ValueError as error:
            raise HTTPException(400, str(error)) from error

    @app.post("/api/scenes/{scene_id}/face-moves")
    def keep_face_moves(scene_id: str, clip: dict = Body(...)):
        """v315: the movement of a face read from a video by the page, kept in the scene."""
        try:
            return service.keep_face_moves(scene_id, clip)
        except (ValueError, TypeError) as error:
            raise HTTPException(400, str(error)) from error

    @app.post("/api/scenes/{scene_id}/objects/{object_id}/cast-photo")
    def cast_photo(scene_id: str, object_id: str, photo: UploadFile = File(...), name: str = Form(""), body: str = Form(""), paint: str = Form("1")):
        """v313: a figure is this person of Showrunner's cast."""
        path = _temporary(photo, PICTURES)
        try:
            return service.give_photo(scene_id, object_id, path, name[:80], body, paint.strip() != "0")
        except ValueError as error:
            raise HTTPException(400, str(error)) from error
        finally:
            path.unlink(missing_ok=True)

    @app.post("/api/scenes/{scene_id}/deepbump")
    def install_deepbump(scene_id: str):
        """v255: DeepBump's model downloaded apart (GPL-3, its author's repository), and ONNX Runtime if it is missing."""
        return service.install_deepbump(scene_id)

    @app.get("/api/scenes/{scene_id}/relief")
    def relief(scene_id: str, path: str):
        """v255: a texture's normal map by DeepBump, as a picture."""
        try:
            return FileResponse(service.relief(scene_id, path), media_type="image/png")
        except (ValueError, ImportError) as error:
            raise HTTPException(409, str(error)) from error
        except KeyError as error:
            raise HTTPException(404, str(error)) from error

    @app.post("/api/scenes/{scene_id}/storey-move")
    def storey_move(scene_id: str, level: int = Form(...), dx: float = Form(0.0), dy: float = Form(0.0), dz: float = Form(0.0), scale: float = Form(1.0)):
        """v265: a whole storey moved and scaled together."""
        try:
            return service.move_storey(scene_id, level, dx, dy, dz, scale)
        except ValueError as error:
            raise HTTPException(400, str(error)) from error

    @app.post("/api/scenes/{scene_id}/house-tour")
    def house_tour(scene_id: str, level: int | None = None):
        """v251: a camera in each room, in the order of a walk through the house."""
        return service.house_tour(scene_id, level)

    @app.post("/api/scenes/{scene_id}/house-furniture")
    def house_furniture(scene_id: str, floors: str = Form(...), notes: str = Form(""), language: str = Form("en"), legend: str = Form("1"),
                        lines: str = Form("1"), furniture: str = Form("1")):
        """v146: the second pass: the furniture of the storeys whose rooms the user confirmed."""
        return service.furnish_house_from_plan(scene_id, floors, notes[:2000], language, legend.strip() != "0", lines.strip() != "0",
                                               furniture.strip() != "0")

    @app.post("/api/scenes/{scene_id}/objects/{object_id}/straighten-scan")
    async def straighten_scan(scene_id: str, object_id: str, ceiling: float = Form(2.6)):
        """v152: a Grog3D scan to real scale (its floor-to-ceiling height), straight, on its storey's floor."""
        return await run_in_threadpool(service.straighten_scan, scene_id, object_id, ceiling)

    @app.post("/api/scenes/{scene_id}/photo-check")
    async def photo_check(scene_id: str, photos: list[UploadFile] = File(...), captions: str = Form("[]"), language: str = Form("en")):
        """v167: check the house built from plans against real photos of it, each with what it is."""
        try:
            said = json.loads(captions)
        except ValueError:
            said = []
        saved = []
        for index, upload in enumerate(photos[:30]):
            data = await upload.read()
            if not data:
                continue
            suffix = Path(upload.filename or "").suffix.lower()
            path = service.store.folder(scene_id) / "plates" / f"check_{uuid.uuid4().hex[:8]}{suffix if suffix in ('.jpg', '.jpeg', '.png', '.webp') else '.jpg'}"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            caption = said[index] if isinstance(said, list) and index < len(said) else ""
            saved.append({"picture": path.relative_to(service.store.folder(scene_id)).as_posix(), "caption": str(caption or "")[:200]})
        try:
            return service.photo_check(scene_id, saved, language)
        except ValueError as error:
            raise HTTPException(400, str(error)) from error

    @app.post("/api/scenes/{scene_id}/photo-check-apply")
    def photo_check_apply(scene_id: str, body: PhotoCheckApply):
        """v167: the corrections the user kept: storeys moved, rooms made again."""
        return service.photo_check_apply(scene_id, body.shifts, body.edits, body.furnish)

    @app.post("/api/scenes/{scene_id}/facade-read")
    async def facade_read(scene_id: str, photo: UploadFile = File(None), use_deepy: bool = Form(True), notes: str = Form(""),
                          language: str = Form("en"), picture: str = Form("")):
        """v164: the materials of the house's outside walls, from a photo of it. v174: or from a photo already in the set (picture)."""
        folder = service.store.folder(scene_id)
        if photo is None:
            if not picture or ".." in picture or not (folder / picture).is_file():
                raise HTTPException(400, "Add a photo of the house from outside.")
            return service.facade_read(scene_id, picture, use_deepy, notes, language)
        data = await photo.read()
        if not data:
            raise HTTPException(400, "The photo is empty.")
        suffix = Path(photo.filename or "").suffix.lower()
        path = folder / "plates" / f"facade_{uuid.uuid4().hex[:8]}{suffix if suffix in ('.jpg', '.jpeg', '.png', '.webp') else '.jpg'}"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return service.facade_read(scene_id, path.relative_to(folder).as_posix(), use_deepy, notes, language)

    @app.post("/api/scenes/{scene_id}/facade-apply")
    def facade_apply(scene_id: str, body: FacadeApply):
        """v164: the materials on the outside of the walls."""
        try:
            return service.facade_apply(scene_id, body.picture, body.materials)
        except ValueError as error:
            raise HTTPException(400, str(error)) from error

    @app.post("/api/scenes/{scene_id}/words-edit")
    async def words_edit(scene_id: str, request: str = Form(...), level: int = Form(0), language: str = Form("en"),
                         object_id: str = Form(""), pictures: list[UploadFile] = File(None)):
        """v163: change the built house with words and pictures (the last picture: the view of the set)."""
        saved = []
        for index, upload in enumerate((pictures or [])[:6]):
            data = await upload.read()
            if not data:
                continue
            suffix = Path(upload.filename or "picture.jpg").suffix.lower() if Path(upload.filename or "").suffix.lower() in (".jpg", ".jpeg", ".png", ".webp") else ".jpg"
            path = service.store.folder(scene_id) / "plates" / f"words_{uuid.uuid4().hex[:8]}_{index}{suffix}"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            saved.append(path.relative_to(service.store.folder(scene_id)).as_posix())
        return service.words_edit(scene_id, level, request, saved, language, object_id)

    @app.get("/api/scenes/{scene_id}/objects/{object_id}/wall")
    def wall_of(scene_id: str, object_id: str):
        """v165: which room's wall a selected wall is (for «Change with words»)."""
        return {"wall": service.wall_of(scene_id, object_id)}

    @app.post("/api/scenes/{scene_id}/words-apply")
    def words_apply(scene_id: str, body: WordsApply):
        """v163: the changes the user kept: the rooms made again with them."""
        return service.words_apply(scene_id, body.edits)

    @app.post("/api/scenes/{scene_id}/slabs")
    def fill_slabs(scene_id: str):
        """v162: the floor slab between the storeys of a house built before v162."""
        return service.fill_slabs(scene_id)

    @app.post("/api/scenes/{scene_id}/scans-plan")
    def scans_plan(scene_id: str, level: int = Form(0), ceiling: float = Form(2.6), language: str = Form("en")):
        """v152: the plan of a storey from the Grog3D scans of its rooms, shown in the house review."""
        return service.scans_plan(scene_id, level, ceiling, language)

    @app.post("/api/scenes/{scene_id}/house-from-photos")
    async def house_from_photos(scene_id: str, photos: list[UploadFile] = File(None), captions: str = Form("[]"), notes: str = Form(""),
                                language: str = Form("en")):
        """v150: the floor plan of a real home from photos of it; captions: the user's words for each photo (may be empty)."""
        try:
            said = json.loads(captions or "[]")
        except ValueError:
            said = []
        kept = []
        for index, upload in enumerate((photos or [])[:80]):
            if upload is None or not upload.filename:
                continue
            path = _temporary(upload, PICTURES)
            try:
                photo = store.keep_file(scene_id, path, "plates", upload.filename)
            finally:
                path.unlink(missing_ok=True)
            caption = said[index] if index < len(said) and isinstance(said[index], str) else ""
            kept.append({"photo": photo, "caption": caption[:300]})
        return await run_in_threadpool(service.house_from_photos, scene_id, kept, notes[:3000], language)

    @app.post("/api/scenes/{scene_id}/house-design")
    async def house_design(scene_id: str, brief: str = Form(""), language: str = Form("en"), pictures: list[UploadFile] = File(None)):
        """v133: a home designed by Deepy from a description, shown in the house review before it is built. v174: and from photos of a
        house like it (its façade)."""
        saved = []
        for index, upload in enumerate((pictures or [])[:4]):
            data = await upload.read()
            if not data:
                continue
            suffix = Path(upload.filename or "").suffix.lower()
            path = service.store.folder(scene_id) / "plates" / f"design_{uuid.uuid4().hex[:8]}_{index}{suffix if suffix in ('.jpg', '.jpeg', '.png', '.webp') else '.jpg'}"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            saved.append(path.relative_to(service.store.folder(scene_id)).as_posix())
        try:
            return service.design_house(scene_id, brief[:3000], language, saved)
        except ValueError as error:
            raise HTTPException(400, str(error)) from error

    @app.get("/api/scenes/{scene_id}/house-layers")
    def house_layers(scene_id: str):
        """v205: the Photoshop files a house from its plans left for each storey (its walls; its furniture), to put right."""
        return {"layers": service.house_layers(scene_id)}

    @app.post("/api/scenes/{scene_id}/walls-drawing")
    async def walls_drawing(scene_id: str, drawing: UploadFile = File(...)):
        """v181: a Photoshop file with the walls on a layer over the plan (or that layer alone as a picture), read for the user to check."""
        path = _temporary(drawing, (".psd", ".png", ".webp", ".jpg", ".jpeg"))
        try:
            kept = await run_in_threadpool(store.keep_file, scene_id, path, "uploads", drawing.filename)
            return await run_in_threadpool(service.drawn_walls_read, scene_id, kept)
        except ValueError as error:
            raise HTTPException(400, str(error)) from error
        finally:
            path.unlink(missing_ok=True)

    @app.post("/api/scenes/{scene_id}/walls-drawing/propose")
    async def walls_drawing_propose(scene_id: str, plan: UploadFile = File(...)):
        """v182: a plan's walls found by the plugin, as a Photoshop file to put right («Murs» over the plan), and read at once."""
        path = _temporary(plan, (".png", ".jpg", ".jpeg", ".webp"))
        try:
            kept = await run_in_threadpool(store.keep_file, scene_id, path, "plates", plan.filename)
            return await run_in_threadpool(service.drawn_walls_propose, scene_id, kept)
        except ValueError as error:
            raise HTTPException(400, str(error)) from error
        finally:
            path.unlink(missing_ok=True)

    @app.post("/api/scenes/{scene_id}/wall-opening")
    def wall_opening(scene_id: str, request: WallOpening):
        try:
            return service.open_in_wall(scene_id, request.object_id, request.point, request.kind, request.width, request.height, request.sill)
        except ValueError as error:
            raise HTTPException(400, str(error)) from error

    @app.post("/api/scenes/{scene_id}/between-walls")
    def between_walls(scene_id: str, request: WallsBetween):
        try:
            return service.open_between(scene_id, request.first_id, request.second_id, request.kind, request.height, request.sill)
        except ValueError as error:
            raise HTTPException(400, str(error)) from error

    @app.post("/api/scenes/{scene_id}/furniture-plan")
    async def furniture_plan(scene_id: str, drawing: UploadFile = File(...), level: int = Form(0)):
        """v195: the plan's PSD with the furniture on its layers, read; or the plan's picture, for Deepy to propose the furniture."""
        suffix = Path(drawing.filename or "").suffix.lower()
        path = _temporary(drawing, (".psd", ".png", ".jpg", ".jpeg", ".webp"))
        try:
            kept = await run_in_threadpool(store.keep_file, scene_id, path, "uploads" if suffix == ".psd" else "plates", drawing.filename)
            if suffix == ".psd":
                return await run_in_threadpool(service.furniture_read, scene_id, kept, level)
            return await run_in_threadpool(service.furniture_propose, scene_id, kept, level)
        except ValueError as error:
            raise HTTPException(400, str(error)) from error
        finally:
            path.unlink(missing_ok=True)

    @app.post("/api/scenes/{scene_id}/furniture-plan/build")
    def furniture_plan_build(scene_id: str, request: FurnitureBuild):
        try:
            return service.furniture_build(scene_id, request.pieces, request.level)
        except ValueError as error:
            raise HTTPException(400, str(error)) from error

    @app.post("/api/scenes/{scene_id}/facade-photo/propose")
    async def facade_photo_propose(scene_id: str, photo: UploadFile = File(...)):
        """v267: the façade's photo marked by Magic Mask (house, windows, doors) on a Photoshop file."""
        path = _temporary(photo, PICTURES)
        try:
            return await run_in_threadpool(service.facade_photo_propose, scene_id, path)
        finally:
            path.unlink(missing_ok=True)

    @app.post("/api/scenes/{scene_id}/facade-photo")
    async def facade_photo(scene_id: str, drawing: UploadFile = File(...)):
        """v187: the photo of one side of the house, marked in Photoshop («Façana», «Finestres», «Portes»), read for the user to check."""
        path = _temporary(drawing, (".psd",))
        try:
            kept = await run_in_threadpool(store.keep_file, scene_id, path, "uploads", drawing.filename)
            return await run_in_threadpool(service.facade_photo_read, scene_id, kept)
        except ValueError as error:
            raise HTTPException(400, str(error)) from error
        finally:
            path.unlink(missing_ok=True)

    @app.post("/api/scenes/{scene_id}/facade-photo/apply")
    def facade_photo_apply(scene_id: str, request: FacadePhoto):
        try:
            return service.facade_photo_apply(scene_id, request.side, request.openings, request.depth, request.top_storey, request.side_face)
        except ValueError as error:
            raise HTTPException(400, str(error)) from error

    @app.get("/api/scenes/{scene_id}/walls-drawing/storeys")
    def walls_drawing_storeys(scene_id: str):
        """v261: the storeys built from drawn walls, with their plans (for their furniture)."""
        return {"storeys": service._drawn_storeys(scene_id)}

    @app.post("/api/scenes/{scene_id}/walls-drawing/build")
    def walls_drawing_build(scene_id: str, request: DrawnBuild):
        try:
            return service.drawn_walls_build(scene_id, request.read, request.metres_per_pixel, request.level, request.height, request.outdoor_only)
        except ValueError as error:
            raise HTTPException(400, str(error)) from error

    @app.post("/api/scenes/{scene_id}/room-at")
    def room_at(scene_id: str, request: RoomAt):
        return service.room_at(scene_id, request.plan, request.house, request.x, request.z, request.index)

    @app.post("/api/scenes/{scene_id}/house-rooms-walls")
    def house_rooms_walls(scene_id: str, request: HouseSnap):
        """v175: the storey's rooms found from the plan's walls, named from Deepy's reading."""
        try:
            return service.rooms_from_walls(scene_id, request.plan, request.house)
        except ValueError as error:
            raise HTTPException(400, str(error)) from error

    @app.post("/api/scenes/{scene_id}/house-structure-psd")
    def house_structure_psd(scene_id: str, request: HouseSnap):
        """v212: the storey's structure as the plugin reads it, on Photoshop layers over the plan, to put right before building."""
        try:
            return service.house_structure_psd(scene_id, request.plan, request.house)
        except ValueError as error:
            raise HTTPException(400, str(error)) from error

    @app.post("/api/scenes/{scene_id}/house-structure-read")
    async def house_structure_read(scene_id: str, drawing: UploadFile = File(...), plan: str = Form(...), house: str = Form(...)):
        """v212: the structure file put right, brought back: its walls, limits and openings; the rooms found between them."""
        path = _temporary(drawing, (".psd",))
        try:
            kept = await run_in_threadpool(store.keep_file, scene_id, path, "uploads", drawing.filename)
            return await run_in_threadpool(service.house_structure_read, scene_id, plan, json.loads(house), store.folder(scene_id) / kept)
        except ValueError as error:
            raise HTTPException(400, str(error)) from error
        finally:
            path.unlink(missing_ok=True)

    @app.post("/api/scenes/{scene_id}/house-snap")
    def house_snap(scene_id: str, request: HouseSnap):
        return service.snap_house(scene_id, request.plan, request.house)

    # v116: a room of the house completed from its real photos (what Deepy sees, matched to the room's pieces; the user keeps what is right)
    @app.post("/api/scenes/{scene_id}/furnish")
    async def furnish(scene_id: str, room: str = Form(...), notes: str = Form(""), photos: list[UploadFile] = File(None)):
        kept = []
        for upload in photos or []:
            if upload is None or not upload.filename:
                continue
            path = _temporary(upload, PICTURES)
            try:
                kept.append(store.keep_file(scene_id, path, "plates", upload.filename))
            finally:
                path.unlink(missing_ok=True)
        return await run_in_threadpool(service.furnish_room, scene_id, room, kept[:8], notes[:1000])

    @app.post("/api/scenes/{scene_id}/furnish-apply")
    def furnish_apply(scene_id: str, request: FurnishApply):
        return service.furnish_apply(scene_id, request.room, request.proposals)

    @app.post("/api/scenes/{scene_id}/room-from-photos")
    async def room_from_photos(scene_id: str, pictures: list[UploadFile] = File(None), room: str = Form(""), level: int = Form(0),
                               walls_only: str = Form(""), notes: str = Form(""), plan: UploadFile | None = File(None),
                               captions: str = Form("[]"), inventory: str = Form(""), look_only: str = Form(""),
                               language: str = Form("en"), kept_pictures: str = Form("[]"), kept_plan: str = Form(""), spec: str = Form(""),
                               checked: str = Form(""), look_photo: int = Form(-1), photo_note: str = Form("")):
        kept, plan_path = [], None
        # Building after the user checked Deepy's inventory: the photos and the plan are already in the set's folder from the first turn.
        folder = store.folder(scene_id)
        try:
            again = [str(entry) for entry in json.loads(kept_pictures or "[]")][:6]
        except (ValueError, TypeError):
            again = []
        for path in again + [kept_plan] if kept_plan else again:
            if path and (not path.startswith("plates/") or ".." in path or not (folder / path).is_file()):
                raise HTTPException(400, f"Not a picture of this set: {path}")
        kept = [path for path in again if path]
        plan_path = kept_plan or None
        if plan is not None and plan.filename:
            path = _temporary(plan, PICTURES)
            try:
                plan_path = store.keep_file(scene_id, path, "plates", plan.filename)
            finally:
                path.unlink(missing_ok=True)
        for upload in pictures or []:
            path = _temporary(upload, PICTURES)
            try:
                kept.append(store.keep_file(scene_id, path, "plates", upload.filename))
            finally:
                path.unlink(missing_ok=True)
        try:
            told = [str(entry) for entry in json.loads(captions or "[]")] if captions else []
        except (ValueError, TypeError):
            told = []
        return service.build_room_from_photos(scene_id, kept, room, level, bool(walls_only.strip()), notes, plan_path, told, inventory,
                                              bool(look_only.strip()), language.strip()[:5] or "en", spec,
                                              checked, look_photo, photo_note)

    @app.get("/api/scenes/{scene_id}/room-size")
    def room_size(scene_id: str, room: str):
        return service.room_size(scene_id, room)

    @app.post("/api/scenes/{scene_id}/room-size")
    def resize_room(scene_id: str, request: Resize):
        return service.resize_room(scene_id, request.room, request.width, request.depth, request.height)

    # The review of a realistic picture, object by object (v45)
    @app.get("/api/scenes/{scene_id}/frames/{frame_id}/review")
    def frame_review(scene_id: str, frame_id: str, version: int = -1):
        return service.frame_review(scene_id, frame_id, version)

    # How an object should look, alone (v46): drawn from its close-up in the photos, or a picture of the user's own
    @app.post("/api/scenes/{scene_id}/objects/{object_id}/alone")
    def draw_alone(scene_id: str, object_id: str):
        return service.draw_alone(scene_id, object_id)

    # v104: its pictures alone kept, and going back to one of them
    @app.get("/api/scenes/{scene_id}/objects/{object_id}/alones")
    def alone_pictures(scene_id: str, object_id: str):
        return service.alone_pictures(scene_id, object_id)

    @app.post("/api/scenes/{scene_id}/objects/{object_id}/alones")
    def choose_alone(scene_id: str, object_id: str, request: Look):
        return service.choose_alone(scene_id, object_id, request.picture)

    # v99: its picture alone, drawn from its side, made a straight front from its four corners
    @app.post("/api/scenes/{scene_id}/objects/{object_id}/alone-straighten")
    def straighten_alone(scene_id: str, object_id: str, request: Look):
        return service.straighten_alone(scene_id, object_id, request.points, request.ratio)

    @app.get("/api/scenes/{scene_id}/objects/{object_id}/photos")
    def object_photos(scene_id: str, object_id: str):
        return service.object_photos(scene_id, object_id)

    @app.post("/api/scenes/{scene_id}/objects/{object_id}/room-photo")
    async def add_room_photo(scene_id: str, object_id: str, file: UploadFile = File(...)):
        temporary = _temporary(file, PICTURES)
        try:
            return await run_in_threadpool(service.add_room_photo, scene_id, object_id, temporary, file.filename or "")
        finally:
            temporary.unlink(missing_ok=True)

    @app.post("/api/scenes/{scene_id}/objects/{object_id}/look")
    def set_look(scene_id: str, object_id: str, request: Look):
        return service.set_look(scene_id, object_id, request.picture, request.box, request.points, request.found, request.color)

    @app.post("/api/scenes/{scene_id}/objects/{object_id}/texture-mesh")
    def texture_mesh(scene_id: str, object_id: str):
        return service.texture_object_mesh(scene_id, object_id)

    @app.get("/api/scenes/{scene_id}/objects/{object_id}/meshes")
    def object_meshes(scene_id: str, object_id: str):
        return service.object_meshes(scene_id, object_id)

    @app.post("/api/scenes/{scene_id}/objects/{object_id}/crop")
    def crop_picture(scene_id: str, object_id: str, request: Look):
        return service.crop_picture(scene_id, object_id, request.picture, request.box, request.points, request.found, request.color, request.as_texture)

    @app.post("/api/scenes/{scene_id}/objects/{object_id}/face")
    def face_picture(scene_id: str, object_id: str, request: Look):
        return service.face_picture(scene_id, object_id, request.picture, request.box, request.points, request.ratio)

    @app.post("/api/scenes/{scene_id}/objects/{object_id}/face-upload")
    async def face_upload(scene_id: str, object_id: str, picture: UploadFile = File(...)):
        path = _temporary(picture, PICTURES)
        try:
            return await run_in_threadpool(service.face_upload, scene_id, object_id, path)
        finally:
            path.unlink(missing_ok=True)

    @app.post("/api/scenes/{scene_id}/objects/{object_id}/texture")
    async def upload_texture(scene_id: str, object_id: str, picture: UploadFile = File(...)):
        path = _temporary(picture, PICTURES)
        try:
            return await run_in_threadpool(service.set_texture, scene_id, object_id, path)
        finally:
            path.unlink(missing_ok=True)

    @app.post("/api/scenes/{scene_id}/objects/{object_id}/hide-photo")
    def hide_room_photo(scene_id: str, object_id: str, request: HidePhoto):
        return service.hide_room_photo(scene_id, object_id, request.picture, request.hidden)

    @app.post("/api/scenes/{scene_id}/find-in-photo")
    def find_in_photo(scene_id: str, request: Find):
        return service.find_in_photo(scene_id, request.picture, request.text)

    @app.post("/api/scenes/{scene_id}/objects/{object_id}/alone-picture")
    async def upload_alone(scene_id: str, object_id: str, file: UploadFile = File(...)):
        temporary = _temporary(file, PICTURES)
        try:
            return await run_in_threadpool(service.upload_alone, scene_id, object_id, temporary)
        finally:
            temporary.unlink(missing_ok=True)

    @app.post("/api/scenes/{scene_id}/frames/{frame_id}/repaint")
    def repaint_objects(scene_id: str, frame_id: str, request: Repaint):
        return service.repaint_objects(scene_id, frame_id, request.version, request.items, request.model, request.map)

    @app.post("/api/scenes/{scene_id}/difix")
    def install_difix(scene_id: str):
        return service.install_difix(scene_id)

    @app.post("/api/scenes/{scene_id}/plan-models/{key}")
    def download_plan_model(scene_id: str, key: str):
        return service.download_plan_model(scene_id, key)

    @app.post("/api/scenes/{scene_id}/pose-lora")
    def install_pose_lora(scene_id: str):
        """v235: the VNCCS PoseStudio LoRA for Qwen Image 2.1 (people from their photos, in their figures' poses)."""
        return service.install_pose_lora(scene_id)

    @app.get("/api/realism-lora")
    def realism_lora_state():
        return service.realism_lora_state()

    @app.post("/api/scenes/{scene_id}/realism-lora")
    def install_realism_lora(scene_id: str):
        """v280: Anything2Real 2601 into WanGP's LoRA folder for Qwen Image Edit, set as the 2511's realism LoRA."""
        return service.install_realism_lora(scene_id)

    @app.post("/api/scenes/{scene_id}/anyangle-lora")
    def install_anyangle(scene_id: str):
        return service.install_anyangle(scene_id)

    # Jobs -----------------------------------------------------------------------------------------------------------------------------------

    @app.get("/api/jobs")
    def jobs(scene: str | None = None):
        return {"jobs": service.jobs(scene)}

    @app.get("/api/jobs/{job_id}")
    def job(job_id: str):
        return service.job(job_id)

    @app.post("/api/jobs/{job_id}/cancel")
    def cancel(job_id: str):
        return service.cancel(job_id)

    return app
