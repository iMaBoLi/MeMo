import pytest

from memo.ai import hardware
from memo.ai.hardware import Hardware, recommend
from memo.ai.models import CATALOG


@pytest.mark.parametrize(
    "computer,language,models",
    [
        (Hardware(3.8, 4, "", 0), "Persian", ("holo-3.1-0.8b", "whisper-small")),
        (Hardware(7.8, 4, "", 0), "Persian", ("holo-3.1-4b", "persian-turbo")),
        (Hardware(15.7, 12, "", 0), "Persian", ("holo-3.1-4b", "persian-turbo")),
        (Hardware(15.7, 12, "", 0), "English", ("holo-3.1-4b", "whisper-medium")),
        (Hardware(31.8, 16, "RTX 4070", 12), "Persian", ("holo-3.1-9b", "persian-turbo")),
    ],
)
def test_recommendation(computer, language, models):
    choice = recommend(computer, language)
    assert (choice.llm, choice.speech) == models
    assert set(models) <= set(CATALOG)


def test_a_full_disk_means_a_smaller_model():
    assert recommend(Hardware(31.8, 16, "RTX 4070", 12), disk_gb=4).llm == "holo-3.1-0.8b"


def test_this_computer_can_be_inspected(tmp_path):
    found = hardware.detect()
    assert found.ram_gb > 0 and found.cores > 0
    assert hardware.free_disk_gb(tmp_path / "not" / "yet") > 0
