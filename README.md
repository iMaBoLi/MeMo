<div align="center">

<img src="docs/img/hero.svg" width="840" alt="MeMo, a voice assistant for your computer">

**Version 1.0.0** · Windows 10/11 and Ubuntu 22.04+ · Python 3.12

[Using MeMo](docs/guide.md) · [Commands](docs/commands.md) · [Recording](docs/recording.md) ·
[Settings](docs/settings.md) · [Models](docs/models.md) · [Build and develop](docs/development.md)

</div>

MeMo is a voice assistant for your computer. Call its name and say what you want: it opens
programs, finds files, sets reminders and, when needed, uses the mouse and keyboard. It speaks
and understands English.

The models run on your computer. Online mode (Gemini) is optional, and then what you say and
pictures of the screen go to Google.

## Start

<img src="docs/img/install.svg" width="840" alt="git clone, cd MeMo, uv sync, uv run memo">

```bash
git clone https://github.com/iMaBoLi/MeMo.git
cd MeMo
uv sync
uv run memo
```

You need 4 GB of memory, [Git](https://git-scm.com/) and [uv](https://docs.astral.sh/uv/). On the
first start MeMo recommends models for your computer and downloads them.

## How it works

<img src="docs/img/flow.svg" width="840" alt="A request: speech to text, ready-made command or the AI, permission, done">

Simple sentences such as "open YouTube" run at once, without the AI model. Everything else goes
to the model, which works step by step. Your [Access](docs/guide.md#access) choices decide when
MeMo asks before acting.

## The floating panel

<img src="docs/img/panel.svg" width="840" alt="The floating panel widens when something happens">

A drop hanging from the top of the screen shows what MeMo is doing while the window is away.

## Record a task

<img src="docs/img/record.svg" width="840" alt="A recorded task: click, type, press Enter">

Do something once and MeMo can [play it again](docs/recording.md), exactly or with the AI.

> **To stop MeMo at any time, push the mouse into the top left corner of a screen.**

## Licences

TinyASR (the library in `memo/voice/bin` and its models) is under the GPL-3.0-or-later.

MeMo has no licence file yet. The fonts Google Sans and Vazirmatn are under the SIL Open Font
License (copies in `memo/ui/fonts`).
