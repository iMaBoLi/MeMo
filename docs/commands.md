# Commands

[Home](../README.md) · [Using MeMo](guide.md) · **Commands** · [Recording](recording.md) · [Settings](settings.md) · [Models](models.md) · [Develop](development.md)

<img src="img/panel.svg" width="840" alt="The floating panel widens when something happens">

These run at once, without the AI model. Say them after "MeMo", or type them.

| To | Say |
| --- | --- |
| Open a site or program | `open youtube` · `open chrome` · `go to gmail` |
| Manage a window | `close chrome` · `minimize firefox` · `maximize edge` · `switch to chrome` |
| Click a written label | `click Save` · `double click report` · `right click report` |
| Scroll and press keys | `scroll down` · `scroll up a lot` · `press ctrl s` |
| Edit | `copy` · `paste` · `undo` · `select all` · `save` · `new tab` · `close tab` |
| Sound and screen | `volume 50` · `mute` · `brightness 70` · `take a screenshot` |
| Media | `play music` · `pause` · `next song` |
| Computer | `lock screen` · `restart computer` · `shut down` (confirmed first) |
| Search | `google cats` · `search youtube for jazz` · `weather in Paris` · `translate bonjour` |
| Notes and time | `note buy milk` · `remind me in 10 minutes to stretch` · `what time is it` |

Which programs and shortcuts work depends on the system. The full list is in
[`memo/commands/catalog.py`](../memo/commands/catalog.py).

## Your own commands

Add them on the **Tasks** page under *My commands*, or in `config/commands.json`:

```json
[{"say": ["work mode"], "open": ["https://mail.google.com", "notepad"]}]
```

Commands you send are not saved or suggested in *Run a command*.
