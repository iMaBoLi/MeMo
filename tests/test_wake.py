import pytest

from memo.voice.wake import DEFAULT_NAMES, command_after_name, split_names

NAMES = split_names(DEFAULT_NAMES)


@pytest.mark.parametrize(
    "text,command",
    [
        ("ممو، کروم رو باز کن", "کروم رو باز کن"),
        ("هی میمو صدا رو کم کن.", "صدا رو کم کن"),
        ("می‌مو قفل کن", "قفل کن"),
        ("مه مو؟", ""),
        ("Hey memo, open YouTube", "open YouTube"),
        ("صدا رو کم کن ممو", "صدا رو کم کن"),
        ("ممو", ""),
        ("سلام ممو!", ""),
        ("امروز هوا خیلی خوبه", None),
        ("موهاش خیلی بلنده", None),
        ("مو داره", None),
        ("check the memory usage", None),
        ("", None),
    ],
)
def test_the_name_wakes_the_assistant(text, command):
    assert command_after_name(text, NAMES) == command


def test_a_custom_name():
    assert command_after_name("جارویس، قفل کن", split_names("جارویس")) == "قفل کن"
