"""Run commands one at a time and report what happens to whatever shows it.

Everything here runs on one asyncio loop in its own thread. The public methods
without "async" may be called from any thread (the window, the microphone).
"""

import asyncio
import contextlib
import logging
import re
import threading
import time
import uuid
from collections.abc import Awaitable, Callable
from typing import Any

from memo.ai.client import LLMClient, LLMError
from memo.core.agent import Agent
from memo.core.audit import AuditLog
from memo.settings import permissions
from memo.tools import control
from memo.tools.base import Args, Risk, Tool
from memo.tools.memory import Memory
from memo.voice.wake import command_after_name

log = logging.getLogger(__name__)

MAX_QUEUED = 5
MAX_TEXT = 2000
MAX_TYPED = 12_000  # a written request may be a long one, with pasted text in it
CONFIRM_SECONDS = 60
FOLLOW_UP_SECONDS = 15  # after a command, the name is not needed for this long
YES = {"yes", "yeah", "approve", "confirm"}
NO = {"no", "not", "don", "dont", "cancel", "deny", "stop"}
# A critical action needs one of these whole sentences: a stray "yes" is not enough.
CRITICAL_YES = {"confirm", "i confirm", "yes confirm", "yes i confirm"}
Emit = Callable[[str, dict[str, Any]], None]


def spoken_answer(text: str, critical: bool = False) -> bool | None:
    """Read a spoken yes or no; None when it is neither."""
    words = re.sub(r"[^\w\s]", " ", text.lower()).split()
    if NO & set(words):
        return False
    if critical:
        return True if " ".join(words) in CRITICAL_YES else None
    return True if YES & set(words) and len(words) <= 3 else None


class Assistant:
    def __init__(
        self,
        llm: LLMClient,
        tools: dict[str, Tool],
        audit: AuditLog,
        emit: Emit,
        memory: Memory | None = None,
        names: list[str] | None = None,
        allowed: Callable[[dict[str, Tool]], dict[str, Tool]] = dict,
        routines: Callable[[str], list[tuple[str, Args]]] = lambda text: [],
    ) -> None:
        self._names = names or []  # empty: every sentence is a command
        # Set while a voice conversation runs: it filters what was heard and hears the answer.
        self.voice_filter: Callable[[str], str] | None = None
        # A small model's rough first look: whether a recording may contain the name.
        self.name_gate: Callable[[str], Awaitable[bool]] | None = None
        self._awake_until = 0.0
        self.follow_up = FOLLOW_UP_SECONDS
        self.confirm_seconds = CONFIRM_SECONDS
        self.plan_first = False  # analyze and rewrite a request before acting on it
        self.min_words = 1  # without the name, shorter speech is taken for noise
        self._llm = llm
        self._tools = tools
        self._audit = audit
        self._emit_to = emit
        self._pending: dict[str, asyncio.Future[bool]] = {}
        self._critical: set[str] = set()  # requests that are high risk
        self.voice_approves_critical = True  # otherwise only a click on screen does
        self._current: asyncio.Task[None] | None = None
        self._tasks: set[asyncio.Task[None]] = set()
        facts = memory.facts if memory else list
        self._allowed = allowed
        self._agent = Agent(
            llm, tools, audit, "computer", self._confirm, self._notify, facts, allowed, routines,
            observe=lambda step: self._emit("step", **step),
            plan=lambda: self.plan_first,
            planned=lambda steps: self._emit("rewritten", text=steps),
            record=lambda title, steps: self._emit("recorded", title=title, steps=steps),
        )
        self._sentences = 0  # finished recordings; makes late live text stale
        self._previewing = False
        self._loop = asyncio.new_event_loop()
        # Each item is (text, False) for a typed command or (recording, True) for audio.
        self._queue: asyncio.Queue[tuple[str, bool | str]] = asyncio.Queue(MAX_QUEUED)
        threading.Thread(target=self._loop.run_forever, daemon=True).start()
        self._call(self._spawn, self._work())

    # Called from other threads.

    @property
    def loop(self) -> asyncio.AbstractEventLoop:
        return self._loop

    def command(self, text: str) -> None:
        if text := text.strip()[:MAX_TYPED]:
            self._call(self._enqueue, text, False)

    def recording(self, wav_base64: str, direct: bool = False) -> None:
        """direct: said with the talk key held, so it needs no name."""
        self._call(self._hear, wav_base64, direct)

    def partial(self, wav_base64: str) -> None:
        """A sentence that is still being spoken, to show its words at once."""
        self._call(self._preview, wav_base64)

    def replay(self, title: str, steps: list[dict[str, Any]]) -> None:
        """Play a recorded task again, after whatever already waits."""
        self._call(self._enqueue_job, (title, steps), "replay", f"Replay: {title}")

    def imitate(self, title: str, text: str, pictures: list[tuple[str, str]]) -> None:
        """Have the model do a demonstrated task, after whatever already waits."""
        self._call(self._enqueue_job, (title, text, pictures), "imitate", f"Do as shown: {title}")

    def answer(self, request: str, approved: bool) -> None:
        self._call(self._resolve, request, approved)

    def set_limits(self, steps: int, replay_speed: float) -> None:
        """How many actions one task may take, and how fast a recording is played."""
        self._agent.max_steps, self._agent.replay_speed = steps, replay_speed

    def set_replay_check(self, check: str, patience: float) -> None:
        """What a replay does when the screen looks different from the recording."""
        self._agent.replay_check, self._agent.replay_patience = check, patience

    def set_planning(self, brief: bool, words: int) -> None:
        """How requests are rewritten: briefly or in full, and from how many words."""
        self._agent.plan_brief, self._agent.plan_words = brief, words

    def stop(self) -> None:
        self._call(self._stop)

    @property
    def resumable(self) -> bool:
        """Whether an interrupted task can be taken up again."""
        return self._agent.resumable

    def resume(self) -> None:
        self.command("continue")

    def close(self) -> None:
        self._call(self._shut_down)

    def stream_to(self, hear: Callable[[str], None] | None) -> None:
        """Pass the answer on piece by piece while the model writes it."""
        self._agent.on_text = hear

    def set_names(self, names: list[str]) -> None:
        self._names = names

    def warm_up(self) -> None:
        self._call(lambda: self._spawn(self._warm_up()))

    def load_conversation(self, turns: list[list[dict[str, Any]]]) -> None:
        self._call(self._agent.load_conversation, turns)

    @property
    def turns(self) -> list[list[dict[str, Any]]]:
        return self._agent.turns

    @property
    def awake(self) -> bool:
        """Whether the next sentence is taken as a command without the name."""
        return not self._names or time.monotonic() < self._awake_until

    @property
    def idle(self) -> bool:
        """Nothing is running and nothing waits."""
        running = self._current and not self._current.done()
        return not running and self._queue.empty()

    def queued(self) -> list[str]:
        """Typed commands that wait their turn."""
        return [item for item, audio in list(self._queue._queue)
                if not audio and isinstance(item, str)]

    def cancel_queued(self, text: str) -> None:
        self._call(self._drop, text)

    # Everything below runs on the loop.

    def _drop(self, text: str) -> None:
        kept = []
        while not self._queue.empty():
            kept.append(self._queue.get_nowait())
        if (text, False) in kept:
            kept.remove((text, False))
        for one in kept:
            self._queue.put_nowait(one)

    def _call(self, function: Callable[..., Any], *args: Any) -> None:
        self._loop.call_soon_threadsafe(function, *args)

    def _shut_down(self) -> None:
        for task in [self._current, *self._tasks]:
            if task:
                task.cancel()
        # One more turn of the loop lets the cancelled tasks finish.
        self._loop.call_soon(self._loop.stop)

    def _emit(self, kind: str, **data: Any) -> None:
        try:
            self._emit_to(kind, data)
        except Exception:
            log.exception("Could not show %s", kind)

    def _spawn(self, work: Any) -> None:
        task = self._loop.create_task(work)
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    def _enqueue_job(self, job: tuple, kind: str, shown: str) -> None:
        if self._queue.full():
            self._emit("error", text="Too many commands are waiting. Wait, or press Stop.")
            return
        self._queue.put_nowait((job, kind))
        self._emit("transcript", text=shown)

    def _enqueue(self, item: str, audio: bool | str) -> None:
        if not audio and item in self.queued():
            return  # the same typed command already waits: once is what was meant
        if self._queue.full():
            if audio is not True:  # overheard talk is dropped silently
                self._emit("error", text="Too many commands are waiting. Wait, or press Stop.")
            return
        self._queue.put_nowait((item, audio))
        if not audio:
            self._emit("transcript", text=item)

    def _preview(self, wav: str) -> None:
        # Never in the way of real work: one at a time, and only when idle.
        busy = self._current and not self._current.done()
        slow = getattr(self._llm, "slow_speech", False)
        if not (slow or self._previewing or busy or self._pending) and self._queue.empty():
            self._previewing = True
            self._spawn(self._show_partial(wav, self._sentences))

    async def _show_partial(self, wav: str, sentence: int) -> None:
        try:
            text = await self._llm.transcribe(wav)
            if text and sentence == self._sentences:
                self._emit("partial", text=text[:MAX_TEXT])
        except LLMError:
            log.warning("Could not show the live text", exc_info=True)
        finally:
            self._previewing = False

    def _hear(self, wav: str, direct: bool = False) -> None:
        self._sentences += 1
        # While a question is open the queue is blocked, so listen for yes or no.
        if self._pending:
            self._spawn(self._hear_answer(wav, next(iter(self._pending))))
        else:
            self._enqueue(wav, "direct" if direct else True)

    async def _hear_answer(self, wav: str, request: str) -> None:
        with contextlib.suppress(LLMError):
            critical = request in self._critical
            answer = spoken_answer(await self._llm.transcribe(wav), critical)
            if answer and critical and not self.voice_approves_critical:
                return
            if answer is not None:
                self._resolve(request, answer)

    def _resolve(self, request: str, approved: bool) -> None:
        answer = self._pending.get(request)
        if answer and not answer.done():
            answer.set_result(approved)

    async def _confirm(self, tool: str, args: Args, risk: Risk) -> bool | None:
        request = uuid.uuid4().hex
        answer: asyncio.Future[bool] = self._loop.create_future()
        self._pending[request] = answer
        if risk >= Risk.HIGH:
            self._critical.add(request)
        try:
            why = control.reason(tool, args) if risk >= Risk.HIGH else ""
            self._emit(
                "confirm",
                id=request,
                tool=tool,
                args=args,
                risk=risk.name.lower(),
                reason=why,
                permission=permissions.title_of(tool),
            )
            approved = await asyncio.wait_for(answer, self.confirm_seconds)
            if approved:
                await asyncio.sleep(0.6)  # the question's window gets out of the way
            return approved
        except TimeoutError:
            self._emit("expired", tool=tool)
            return None
        finally:
            self._pending.pop(request, None)
            self._critical.discard(request)
            self._emit("confirm_closed", id=request)

    async def _notify(self, tool: str, args: Args) -> None:
        self._emit("action", tool=tool, args=args)

    async def _warm_up(self) -> None:
        try:
            await self._agent.warm_up()
        except LLMError:
            log.warning("Could not warm up the model", exc_info=True)

    async def _work(self) -> None:
        while True:
            item = await self._queue.get()
            self._current = self._loop.create_task(self._handle(*item))
            # wait() does not raise if the command is cancelled by Stop.
            await asyncio.wait([self._current])

    async def _handle(self, text: str, audio: bool | str) -> None:
        try:
            if audio == "replay":
                title, steps = text
                self._emit("busy")
                self._emit("mission", text=title)
                self._emit("reply", text=await self._agent.replay(steps))
                return
            if audio == "imitate":
                title, told, pictures = text
                self._emit("busy")
                self._emit("mission", text=title)
                self._emit("reply", text=await self._agent.imitate(title, told, pictures))
                return
            if audio:
                if not self._names:
                    self._emit("busy")
                direct = audio == "direct"
                if not (direct or self.awake or self.name_gate is None
                        or await self.name_gate(text)):
                    self._emit("idle")  # not for MeMo: the large model is not needed
                    return
                if direct or self.awake:  # background talk is not announced
                    self._emit("transcribing")
                text = (await self._llm.transcribe(text))[:MAX_TEXT]
                if not direct:
                    text = await self._addressed(text)
                    if not self._names and len(text.split()) < self.min_words:
                        text = ""  # always answering: a lone sound is not a request
                if text and self.voice_filter:
                    text = self.voice_filter(text)
                if not text:
                    self._emit("idle")
                    return
                self._emit("transcript", text=text)
            self._emit("busy")
            self._emit("mission", text=text)
            self._emit("reply", text=await self._agent.handle(text))
            if audio and self._names:
                self._awake_until = time.monotonic() + self.follow_up
        except LLMError as error:
            self._emit("error", text=str(error))
        except Exception:
            log.exception("Command failed")
            self._emit("error", text="Something went wrong. Try again; details are in logs/memo.log.")

    async def _addressed(self, heard: str) -> str:
        """The command in what was heard, or "" when it was not meant for the assistant."""
        if not heard or not self._names:
            return heard
        command = command_after_name(heard, self._names)
        if command is None:
            return heard if self.awake else ""
        self._awake_until = time.monotonic() + self.follow_up
        self._emit("wake")
        return command

    def _stop(self) -> None:
        self._awake_until = 0.0
        while not self._queue.empty():
            self._queue.get_nowait()
        if self._current:
            self._current.cancel()
        self._emit("stopped")
