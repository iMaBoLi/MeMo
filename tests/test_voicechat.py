"""The live voice conversation, without a microphone, a speaker or a model."""

import asyncio
import json
import queue
import time

import httpx
import numpy as np

from memo.ai.client import LLMClient
from memo.controller import Controller
from memo.features import voicechat
from memo.voice.audio import BLOCK, Segmenter


def chat():
    app = Controller()
    feature = app._hub.features["voicechat"]
    feature.on = True
    return app, feature


def spoken(feature):
    found = []
    while not feature._queue.empty():
        found.append(feature._queue.get()[1])
    return found


def test_the_answer_is_spoken_sentence_by_sentence():
    _, feature = chat()
    for piece in ("It is 3", ".5 degrees. Take a", " coat! And an umbrella"):
        feature.heard_text(piece)
    assert spoken(feature) == ["It is 3.5 degrees.", "Take a coat!"]
    feature.observe("reply", {"text": "It is 3.5 degrees. Take a coat! And an umbrella"})
    assert spoken(feature) == ["And an umbrella"]
    feature.observe("reply", {"text": "Done."})  # an instant command, not streamed
    assert spoken(feature) == ["Done."]


def test_talking_over_it_silences_it():
    _, feature = chat()
    stopped = []
    feature.speaker.playing = True
    feature.speaker.stop = lambda: stopped.append(True)
    feature.say("a long story")
    turn = feature._turn
    feature.voice_heard(0.1)
    assert not stopped
    feature.voice_heard(0.5)
    assert stopped and feature._turn == turn + 1


def test_its_own_voice_is_not_a_command():
    _, feature = chat()
    feature._said.append((time.monotonic(), "The weather in Tehran is sunny today."))
    feature._silent_since = time.monotonic()
    assert feature.accept("weather in Tehran is sunny") == ""
    assert feature.accept("open the calculator") == "open the calculator"


def test_an_unfinished_sentence_waits_for_the_rest(monkeypatch):
    app, feature = chat()
    sent = []
    monkeypatch.setattr(app, "command", sent.append)
    assert feature.accept("open the browser and") == ""
    assert feature.accept("search for cats") == "open the browser and search for cats"
    assert feature.accept("I would like to") == ""
    feature._held = (time.monotonic() - 10, feature._held[1])
    feature.tick()
    assert sent == ["I would like to"]


def test_saying_stop_ends_it(monkeypatch):
    app, feature = chat()
    monkeypatch.setattr(app, "voice_mode", lambda conversation: None)
    assert feature.accept("پایان گفتگو.") == "" and not feature.on


def test_a_louder_voice_is_needed_while_memo_talks():
    segmenter = Segmenter()
    block = np.full(BLOCK, 0.02, np.float32)
    segmenter.boost = voicechat.ECHO_BOOST
    segmenter.add(block)
    assert segmenter.speech == 0
    segmenter.boost = 1.0
    segmenter.add(block)
    assert segmenter.speech > 0


def test_a_streamed_answer_and_tool_call_are_put_together():
    def lines(*deltas):
        body = "".join(f"data: {json.dumps({'choices': [{'delta': d}]})}\n\n" for d in deltas)
        return body + "data: [DONE]\n\n"

    def answer(request):
        assert json.loads(request.content)["stream"] is True
        return httpx.Response(200, text=lines(
            {"content": "Hel"}, {"content": "lo."},
            {"tool_calls": [{"index": 0, "id": "a", "extra_content": {"k": 1},
                             "function": {"name": "act", "arguments": '{"x":'}}]},
            {"tool_calls": [{"index": 0, "function": {"arguments": "1}"}}]}))

    heard = queue.Queue()
    client = LLMClient("http://x/v1/", "", "m", transport=httpx.MockTransport(answer))
    reply = asyncio.run(client.complete([], [], on_text=heard.put))
    assert reply["content"] == "Hello." and [heard.get(), heard.get()] == ["Hel", "lo."]
    call = reply["tool_calls"][0]
    assert call["id"] == "a" and call["extra_content"] == {"k": 1}
    assert call["function"] == {"name": "act", "arguments": '{"x":1}'}


def test_a_provider_that_cannot_stream_is_asked_again():
    def answer(request):
        if json.loads(request.content).get("stream"):
            return httpx.Response(400, text="no stream")
        return httpx.Response(200, json={"choices": [{"message": {"content": "ok"}}]})

    client = LLMClient("http://x/v1/", "", "m", transport=httpx.MockTransport(answer))
    assert asyncio.run(client.complete([], [], on_text=print))["content"] == "ok"
