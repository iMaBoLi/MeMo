import pytest

from memo import hardware
from memo.hardware import Hardware, recommend
from memo.models import CATALOG


@pytest.mark.parametrize(
    "computer,models",
    [
        (Hardware(3.8, 4, "", 0), ("qwen3.5-0.8b", "whisper-small")),
        (Hardware(7.8, 4, "", 0), ("qwen3.5-2b", "persian-turbo")),
        (Hardware(15.7, 12, "", 0), ("qwen3.5-4b", "persian-turbo")),
        (Hardware(31.8, 16, "RTX 4070", 12), ("qwen3.5-9b", "persian-turbo")),
    ],
)
def test_recommendation(computer, models):
    assert recommend(computer) == models
    assert set(models) <= set(CATALOG)


def test_this_computer_can_be_inspected(tmp_path):
    found = hardware.detect()
    assert found.ram_gb > 0 and found.cores > 0
    assert hardware.free_disk_gb(tmp_path / "not" / "yet") > 0
