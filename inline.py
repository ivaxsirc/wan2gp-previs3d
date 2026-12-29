"""v311 (deepbeepmeep: «your actions shouldn't start a Deepy job when Showrunner calls them: Showrunner's own task is one long Deepy job, so yours
would wait until it ends; ask the inspector inside the action with ctx.call and return the result directly»).

While an agent's action runs, Previs 3D's own work runs on the action's thread, and what it uses of Deepy is stood in for here: a question about
pictures goes to WanGP's visual inspector (ctx.call), a generation to the caller's session. The builders stay as they are: they ask `service.deepy`,
which is this stand-in on that thread and the plugin's Deepy client everywhere else."""
from __future__ import annotations

import contextlib
import shutil
import threading
import time
import uuid
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Iterator

_HERE = threading.local()
INSPECTOR_PICTURES = 8  # what WanGP's local inspector takes at once


def client() -> "InlineClient | None":
    """The stand-in for Deepy on this thread, or None outside an agent's action."""
    return getattr(_HERE, "client", None)


@contextlib.contextmanager
def inside(ctx: Any) -> Iterator["InlineClient"]:
    before = client()
    _HERE.client = made = InlineClient(ctx)
    try:
        yield made
    finally:
        _HERE.client = before
        made.close()


class Turn:
    """The lock of the plugin's own generations. An action waits for it without deaf ears: the caller's stop ends the wait, and it gives up in the
    end (a job of the page may hold the turn while it waits for Deepy, which is waiting for this action)."""

    def __init__(self, patience: float = 600.0) -> None:
        self._lock, self.patience = threading.Lock(), patience

    def __enter__(self) -> "Turn":
        inline = client()
        if inline is None:
            self._lock.acquire()
            return self
        until = time.monotonic() + self.patience
        while not self._lock.acquire(timeout=0.5):
            if inline.ctx.cancelled():
                raise RuntimeError("Cancelled.")
            if time.monotonic() > until:
                raise RuntimeError("Previs 3D is busy with another job of its page: try again when it ends.")
        return self

    def __exit__(self, *_details: Any) -> None:
        self._lock.release()


class InlineClient:
    unavailable_reason = ""

    def __init__(self, ctx: Any) -> None:
        self.ctx = ctx
        self.last_media: list[Any] = []
        self._copies: Path | None = None

    # Generations, in the caller's queue
    def ensure_workspace(self, *_args: Any, **_options: Any) -> str:
        return "current"

    def web_session(self, *_args: Any, **_options: Any) -> "InlineSession":
        return InlineSession(self.ctx)

    # Questions, to the inspector
    def ask(self, question: str, media: Any = None) -> "InlineAnswer":
        media = list(media or [])
        if media:
            self.last_media = media
        # a step in words alone (the inventory turned into JSON) goes with the pictures it is about: the inspector always looks at something
        return InlineAnswer(self, question, media or self.last_media)

    def named(self, path: str) -> str:
        """The file as the caller may name it: a copy in WanGP's outputs, which every caller can read (the sets' folder may be closed to it)."""
        if self._copies is None:
            self._copies = Path(self.ctx.outputs_dir) / f"previs3d_{uuid.uuid4().hex[:8]}"
            self._copies.mkdir(parents=True, exist_ok=True)
        target = self._copies / f"{uuid.uuid4().hex[:6]}{Path(path).suffix.lower()}"
        shutil.copyfile(path, target)
        return str(self.ctx.virtualize(str(target)))

    def close(self) -> None:
        if self._copies is not None:
            shutil.rmtree(self._copies, ignore_errors=True)


class InlineAnswer:
    """A question to the inspector in the shape of a Deepy job: with ... as job, job.events(), job.result()."""

    def __init__(self, owner: InlineClient, question: str, media: list[Any]) -> None:
        self.owner, self.question, self.media = owner, question, media

    def __enter__(self) -> "InlineAnswer":
        return self

    def __exit__(self, *_details: Any) -> None:
        return None

    def events(self) -> Iterator[Any]:
        return iter(())

    def cancel(self) -> None:
        return None

    @staticmethod
    def _end(status: str, reply: str = "", error: str = "") -> SimpleNamespace:
        return SimpleNamespace(status=status, reply=reply, text=reply, error=error, outputs=[])

    def result(self) -> SimpleNamespace:
        ctx = self.owner.ctx
        if ctx.cancelled():
            return self._end("cancelled")
        if not self.media:
            return self._end("error", error="This needs a picture to look at.")
        if len(self.media) > INSPECTOR_PICTURES:
            return self._end("error", error=f"The inspector looks at {INSPECTOR_PICTURES} pictures at most at once: give fewer.")
        question, inputs, titles = self.question, [], []
        for number, entry in enumerate(self.media, 1):
            path, title = (entry.get("path"), entry.get("reference_title")) if isinstance(entry, dict) else (entry, "")
            inputs.append({"media_id": self.owner.named(str(path))})
            if title:
                titles.append(f"Picture {number}: {title}.")
        if titles:
            question = " ".join(titles) + "\n" + question
        answer = ctx.call("wangp_toolbox", {"action": "inspect_media", "arguments": {"media_inputs": inputs, "question": question}})
        answer = answer.get("result") if isinstance(answer.get("result"), dict) else answer
        if ctx.cancelled():
            return self._end("cancelled")
        if not answer.get("answer"):
            return self._end("error", error=str(answer.get("error") or "The visual inspector gave no answer."))
        return self._end("done", str(answer["answer"]))


class InlineSession:
    """The caller's WanGP session: its tasks end when the caller stops."""

    def __init__(self, ctx: Any) -> None:
        self._ctx = ctx

    def __getattr__(self, name: str) -> Any:
        if name == "submit_media_postprocessing":  # Deepy starts its queue for submit_task alone: the callers of this know the other way
            raise AttributeError(name)
        return getattr(self._ctx.session, name)

    def submit_task(self, settings: dict[str, Any], callbacks: Any = None) -> "InlineTask":
        return InlineTask(self._ctx, self._ctx.session.submit_task(settings, callbacks=callbacks))


class InlineTask:
    def __init__(self, ctx: Any, task: Any) -> None:
        self._ctx, self._task = ctx, task

    def __getattr__(self, name: str) -> Any:
        return getattr(self._task, name)

    def result(self, *args: Any, **options: Any) -> Any:
        ended = threading.Event()

        def watch() -> None:
            while not ended.wait(0.5):
                if self._ctx.cancelled():
                    self._task.cancel()
                    return
        threading.Thread(target=watch, name="previs3d-stop", daemon=True).start()
        try:
            return self._task.result(*args, **options)
        finally:
            ended.set()
