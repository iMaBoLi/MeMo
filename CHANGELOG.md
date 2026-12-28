# Changelog

The version number lives in `memo/__init__.py` and `pyproject.toml`.

## Unreleased

- The countdown on the floating panel says whether a recording starts or a task is played, and how
  to stop each one.
- "Always answer" now sits under the microphone and "Detailed prompts" above the message box.
  New settings: a quick or full rewrite, which requests are rewritten, and what short speech is
  ignored while always answering.
- Faster speech to text: recognition starts as soon as you pause, the model is warmed up, and new
  settings choose speed or accuracy, how long a pause ends a sentence, and words to expect.
- The left panel folds away and back with an animation (menu button or Ctrl B), and stays that way.
- More settings: size of the window, animations, wake sound, stop key, countdown, replay speed,
  recordings kept, steps for one task, time to answer a question, and reset all settings.

- No more white box round the floating panel: its window has no shadow frame and it is always dark.
- Recorded tasks keep every stop between actions, however long, and how long the mouse was held.
- The record button is at the top of the main page.
- A Recordings page in the left panel: play, search, rename and delete recorded tasks and see each step with its wait. It replaces the Recorded tasks button and the History tab.
- Record button on the floating panel. Recording and replaying hide all of MeMo and count 3, 2, 1.
- Recordings keep the exact time between actions and the typing rhythm.
- New "Recorded tasks" list on the home page with a play button.
- The floating panel's window is only as large as the drop: no blank box under it.
- The chat sizes its text to the window.
- Record a task: do it yourself once, then MeMo repeats it exactly or the AI performs it step by step.
- Sent commands are no longer saved or suggested in Run a command.
- The AI is told the exact size and scaling of the screen and sees a ruler on its picture, so clicks land where they should.
- The floating panel is a drop hanging from the top of the screen: it widens when something happens and opens and closes with a liquid animation.
- New commands in Run a command: click, double-click or right-click a text on the screen, scroll, press a shortcut, and more.
- Settings are rewritten: categories beside clear cards. Removed: your own accent color, wake sound switch, live text, speech accuracy, sentence pause and approval wait time.
- The quick actions box is gone from the home page.

## 1.5.0 — 2026-12-27

### Added
- Saved chats: switch between them, search, rename and delete them; the last one opens again.
- Every task is recorded step by step and can be replayed exactly.
- Many more built-in commands.
- Speech-to-text models made for one language (Persian, Arabic, Turkish, Russian, Chinese,
  Japanese, Korean, French, Hindi, Urdu).

### Changed
- A new layout and style for the main page, new message cards and a livelier floating panel.
- The picture of the screen reaches the model much sooner.

### Fixed
- The copy and message buttons can be read in both the light and the dark theme.

## 1.4.3 — 2026-12-27

### Added
- An "Always answer" switch under the microphone, so the name is not needed.
- Separate tabs for speech-to-text and command models, any model can be added by hand, and
  many more models are listed.
- Live processor, memory and graphics usage and the command model's name, each in its own box.
- A switch for the local model to rewrite each prompt in detail before acting on it.
- One chat message per command that updates while it runs, and animations for messages.

### Changed
- The floating panel is part of the app and appears only while the window is in the background.
- The Access page is one choice for how much MeMo asks and a switch per ability.
- Building is faster, above all the second time.
- The first start has two steps: models and microphone.
- Replies are read aloud with an English voice; the recommended speech model is English.
- Persian text in prompts and the conversation is shown right to left.
- A model added by hand is always a new one, even when one with the same name is listed.

### Fixed
- The floating panel appears when the window is minimized or in the background.
- The command box is cleared after sending.

### Fixed
- The floating panel's clipped buttons and broken frame.

### Removed
- Persian and every other language: MeMo is English only. The window translation, the
  right-to-left layout of the window, the Vazirmatn font, Persian commands and dates, and the speech
  models for other languages are gone.
- Persian words are no longer recognised as risky buttons on the screen.

## 1.4.1 — 2026-12-27

### Changed
- Three pages (Home, Activity, Settings), a three-step first start, a small floating window
  and clearer Persian error messages.
- Tools merged and permissions grouped, so the command model reads less.
- The window's translations moved to `en.json` and `fa.json`; smaller fonts.

### Removed
- All tests, the self-test of the build, the browser preview and the CI workflow.
- Outdated documents; the README now holds what is needed.

### Removed
- General-purpose command models (Qwen, Gemma, Ministral, Mistral, GLM): the list now holds
  only Holo 3.1, made for operating a computer. A removed model you had chosen is replaced
  by the recommended Holo model; your own GGUF models still work.
- Most Toolbox pages (studios, coding, documents, browser agent, agents, plugins, workflows,
  phone companion, local API, voice chat and the rest), their tools, permission groups and
  libraries, so MeMo is smaller and starts faster. Data they saved is left on disk.

### Added
- Access: a fourth choice, "Do without asking", for every group and all at once.
- New actions: switch, minimize, maximize and close windows; open files and folders; move,
  rename and create folders; screen brightness; sleep and sign out.
- Speech models: turbo int8 (many languages) and models tuned for Russian, Chinese, Korean,
  French, Hindi and Urdu.
- Holo 3.1 (0.8B, 4B, 9B, 35B) by H Company: command models trained to operate a computer.
  They are now the recommended ones.
- Clicking on written text is exact: MeMo finds the label through Windows UI Automation or
  text recognition and clicks its middle, and a plain click moves onto the element it names.
- The command model first analyzes a request and rewrites it as steps, then carries them out.
  On by default; "Analyze each request first" in Settings switches it off.
- A small status box that stays above every program: what MeMo is doing, with microphone,
  stop and open buttons. It can be switched off in Settings.
- "Do not ask, except for critical actions" on the Access page. Off by default.
- Any GGUF command model on your computer can be added with Choose files or Choose a folder.
  Put its mmproj file beside it so it can look at the screen.

### Changed
- Chat rebuilt: text can be selected, copied and pasted (also by right click); every message
  has copy, edit and send-again buttons; the box takes several lines (Shift+Enter) and long
  text, recalls earlier commands with the arrow keys, and the answer appears while written.
- Lighter, faster model loading: the part that reads pictures and the speech model are loaded
  only when needed, the engine runs below normal priority and keeps less in memory.
- Speech recognition: quiet voices are brought up, word endings are no longer cut off, the
  graphics card is used when it can be, slow retries are limited, and live text pauses on
  computers where it would delay the answer. Accuracy now defaults to "balanced".

### Fixed
- A Whisper model in GGUF format is no longer added as a command model; MeMo says it cannot
  run it, and drops one that was added before.
- Qwen3.5 files downloaded with LM Studio can be added.
- Adding a model that is already there, or another version of it, now says so in one line.
- On Windows, MeMo closed right after starting because the window was given a PNG icon.

## 1.3.1 — 2026-12-27

### Added
- Strength of effects, animation speed and density in Theme Studio, kept across themes.
- Appearance settings are grouped, with a button to Theme Studio.
- Movements for page changes, opening windows, hover, focus, loading, success and errors.
- The orb shows listening, waiting for approval, success and failure with rings of its own.
- Five more themes: AMOLED, Midnight, Aurora, Cyberpunk and Soft Light.
- Theme Studio shows every theme as a preview card, shows edits at once, has a second colour
  and new moving backgrounds, and can duplicate and update theme packs.

### Changed
- A redesigned sidebar, header and pages: each page shows its picture and what it is for,
  tool cards have icons, and dialogs, notices and tips follow the theme.
- One design system for the main window and every desktop window.
- The chosen theme now also dresses the desktop windows. A colour or glass level picked in
  Settings takes over from the theme.

### Fixed
- Reduced motion now also applies to the desktop windows.
- A number field in a Toolbox form was drawn as a highlighted badge.
- A large text size or interface size broke the layout of the main window.
- Small desktop windows squeezed their bars and cut off their last row.
- The floating assistant was slightly wider than its window at a large text size.
- Persian: model names, lists and the model search field sit where they should.
- Animation speed now applies to every animation, and a hidden window pauses all of them.
- Warning, success and error colours follow the theme everywhere; duplicate styles are gone.

## 1.2.2 — 2026-12-27

First release with a built Windows program.

### Fixed
- On Windows, a damaged download could not be deleted, so it failed with a system error
  instead of saying that the file is damaged.
- Tests that need Linux tools are skipped on Windows, so `build.ps1` does not stop on them.

## 1.2.1 — 2026-12-27

### Changed
- A new README: screenshots of the window, every Toolbox page, permissions and project layout.
- Documentation: user guide, installation, configuration, architecture, API and tools,
  developing and contributing.
- Templates for bug reports, feature requests and pull requests.

### Fixed
- The Toolbox did not load (`toolbox.js` redeclared a name from `app.js`).
- A fresh installation logged a failed data migration at its first start.
- On Linux the log no longer starts with an error about GTK.
- Two download tests failed since the free disk space check was added.
- A program stopped on timeout or cancellation is now waited for, so nothing of it is left over.
- Removed two unused attributes.

## 1.1.0 — 2026-12-27

Not tested on Windows, and the newest features were not run end to end (see `docs/STATUS.md`).

### Added
- A redesigned window: dashboard, sidebar, animations, themes, Persian and right-to-left.
- The Toolbox: documents, data, spreadsheets, slides, pictures, audio and video, coding, Git,
  databases, web requests, sandbox, backups, plugins, agents team and more.
- Live voice conversation, speaker separation in meetings, notification replies with permission.
- Phone companion over HTTPS on the local network.
- Control centre: models, agents, and switching off single tools.
- Revoking a single plugin permission; a how-to on every Toolbox page.
- Data migration, settings reset, module health check.

### Changed
- Unencrypted backups no longer contain API keys; the settings file is readable by its owner only.
- Data files are written atomically; logs are limited in size.
- The local model is started again if it stops; a download checks free disk space first.
- A local MeMo no longer looks for the internet by itself.

### Fixed
- Speech recognition with PyAV 19 (`av` is limited to versions below 19).
- Mouse and screen control with older `xdotool` versions.
