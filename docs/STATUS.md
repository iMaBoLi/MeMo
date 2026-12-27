# State of the features (version 1.2.2, 2026-12-27)

"Implemented" means the code is there and connected to the window or the model. It does not
mean it was proven in real use.

## What has been verified

On Linux (Ubuntu 24.04), for version 1.2.2:

- The whole test suite and the lint check pass.
- A fresh clone installs with `uv sync`, and the app starts and stays running on a virtual
  display (checked for 1.2.1).
- Every Toolbox page opens without an error, in English and in Persian (checked for 1.2.1).
- The local API and the phone companion's pairing, status and disconnect answer as documented
  (checked for 1.2.1).

For the Windows program, under Wine 11 with Windows Python 3.12 (not a real Windows):

- 302 tests pass, 8 are skipped, and 2 fail because Wine has no system voice and does not keep
  file access times.
- The built `MeMo.exe` loads its speech libraries and downloads and starts the AI engine.

## What has not been verified

- **Nothing was tried on a real Windows.** The window of the Windows program was never opened:
  Wine lacks the parts of .NET it needs.
- The voice features were tried with generated sound only, never with a real microphone and
  speaker.
- The phone companion was not tried with a real phone.
- Data migration, settings reset and engine recovery were not tried by hand.
- Parts that need outside software (image engine, connected services, `pkexec`) work only where
  that software is present.

## Known gaps

- Some replies of tools and some system errors are shown in English in the Persian window.
- On Windows: plugin network blocking is not enforced; a locked-down phone or firewall may stop
  the companion.
- Simultaneous speakers are not separated in meetings.
- With every tool offered, a small model on a weak computer is slow to read them the first time.

## Toolbox pages

| Group | Page | What it does |
|---|---|---|
| Agent | App profiles and models | Behaviour, model, permissions and shortcuts for each program |
| Agent | Live voice conversation | Talk back and forth, and cut in whenever you like |
| Agent | Mission control | Running and past tasks, step by step |
| Agent | Phone companion | Send commands and text from your phone, and watch the work |
| Automation | Agents team | Specialists that share one job |
| Automation | Automatic rules | Run a command when something happens |
| Automation | Browser agent | Open sites, read them, fill forms and press buttons |
| Automation | Plugins | Add abilities made by others, with their permissions in your hands |
| Automation | Template library | Ready commands for code, data and writing |
| Automation | Windows and elements | See open windows and press their buttons by name |
| Automation | Workflows and my commands | Chain commands, add conditions, and say them in your own words |
| Files | Archive manager | Duplicates, large and old files, sorting and ZIP files |
| Knowledge | Activity insights | How you use MeMo, day by day, kept on this computer |
| Knowledge | Ask the web | An answer from the internet, with its sources |
| Knowledge | Files by meaning | Describe a file to find it, or summarize one |
| Knowledge | Knowledge base | Search and ask about your PDF, Word and text files |
| Knowledge | Knowledge graph | How the people, projects and subjects in your notes and files connect |
| Knowledge | Search everything | Programs, documents, files, tasks, notes and history |
| Knowledge | Timeline | What happened when: notes, projects, documents and commands |
| Knowledge | Visual reports | Charts of your activity, resources and your own data |
| Productivity | App launcher | Find and start your programs |
| Productivity | Clipboard | What you copied, ready to use again |
| Productivity | Focus mode | A timer for one task, without distractions |
| Productivity | Meeting assistant | Record, transcribe, summarize and collect the tasks |
| Productivity | Notifications | Sort and sum up what the system tells you |
| Productivity | Projects | Tasks by project, with progress and late work |
| Productivity | Screen selection | Mark a part of the screen and ask about it |
| Productivity | Selection toolbar | Quick actions beside the text you select |
| Productivity | Smart suggestions | Shortcuts, tools and fixes that fit what you do; you decide |
| Productivity | Text actions | Summarize, translate, rewrite and explain text |
| Productivity | Translator | Translate text as you copy it, and speech from recordings |
| Productivity | Work sessions | Keep the goal, files and history of each piece of work |
| Productivity | Workspaces | Save your open programs and window layout, and bring them back |
| Studios | API testing | Send HTTP requests, save collections and run tests |
| Studios | Code sandbox | Run generated code apart from your files and the network |
| Studios | Coding studio | Understand a project, change its code with a preview, test and undo |
| Studios | Data analysis | Question, check and chart CSV, Excel and JSON data |
| Studios | Database explorer | Look into SQLite databases, search, chart and back them up |
| Studios | Design assistant | Posters, banners, covers and social pictures, editable, with your templates |
| Studios | Document studio | Make, convert and compare Word, PDF and Markdown files |
| Studios | File conversion | Convert images, documents, sound and video, one or a whole folder |
| Studios | Git and projects | Status, differences, branches, commits and remotes of your repositories |
| Studios | Image studio | Make pictures from words and edit them: background, size, objects, batches |
| Studios | Media studio | Transcripts, subtitles, cutting, joining and cleaning audio and video |
| Studios | Presentation studio | Slides from text, a file or a subject, as PowerPoint and PDF |
| Studios | Smart terminal | Commands from your words, explained before they run |
| Studios | Spreadsheet assistant | Formulas, error checks, summaries and charts for Excel |
| System | Backup centre | Scheduled and encrypted backups, compared and restored piece by piece |
| System | Control centre | Models, tools and agents in one place |
| System | Desktop companions | A floating assistant, a live panel and widgets on your desktop |
| System | Developer mode | Tool calls, timings, tokens and technical reports |
| System | Diagnostics and recovery | Check MeMo's parts, back up and restore |
| System | Error diagnosis | Explain errors and logs and suggest what to do |
| System | Integration hub | Connect services, keep their tokens safe and see everything that is sent |
| System | Localization studio | Translate the window, correct words and add languages |
| System | Network intelligence | Connection, speed, latency and help with network problems |
| System | Performance | Memory, processor and graphics use, and what MeMo does about pressure |
| System | Quality centre | Tests, module health, dependencies, speed and accessibility |
| System | Software manager | Installed programs, updates, install and remove, and what starts with the system |
| System | System cleanup | Find temporary files and caches and free space safely |
| System | Themes and accessibility | Styles, effects, contrast, size and keyboard shortcuts |
