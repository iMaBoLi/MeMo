import queue

from memo.system.background import SingleInstance


def test_a_second_start_shows_the_first():
    first = SingleInstance(port=47999)
    shown = queue.Queue()
    first.on_show = lambda: shown.put(True)
    assert first.first
    assert not SingleInstance(port=47999).first
    assert shown.get(timeout=5)
    first.close()
