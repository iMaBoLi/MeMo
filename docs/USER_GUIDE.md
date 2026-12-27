# MeMo user guide

How to use every page. To install MeMo see [installation](INSTALL.md); every setting is listed
in [configuration](CONFIGURATION.md).

- [First run](#first-run)
- [Giving commands](#giving-commands)
- [Approvals and stopping](#approvals-and-stopping)
- [Main pages](#main-pages)
- [Settings](#settings)
- [Models](#models)
- [Agents and tools](#agents-and-tools)
- [Toolbox pages](#toolbox-pages)

## First run

1. MeMo looks at the computer and recommends a speech model and a command model.
2. Accept them or pick others, and wait for the download. It continues where it stopped if the
   connection drops.
3. When Home says it is ready, turn the microphone on or type a command.

To use Gemini instead of local models, set **Settings → AI → Runs** to Gemini and enter an API
key.

## Giving commands

**By voice.** Say the name first: «ممو», «میمو» or "MeMo". After a command the name is not needed
for 15 seconds (**Settings → Voice → Keep listening after a command**). Turn **Wake word** off to
treat every sentence as a command.

**By typing.** Type on Home, or press **Ctrl+K** for the command panel. In the panel, **Tab**
completes, **Ctrl+D** pins a favorite and **Shift+Enter** adds another command.

**Simple commands** run without the command model, so they are immediate:

| Say or type | Result |
|---|---|
| «کروم رو باز کن», "open firefox", "open calculator" | Opens Chrome, Firefox, the calculator, the text editor or the file manager |
| «یوتیوب رو باز کن», "open github" | Opens YouTube, Google, GitHub, Gmail or Wikipedia |
| «صدا رو بذار روی ۵۰», "volume 50" | Sets the volume |
| «بی صدا», "mute", "next song", "pause" | Mutes, skips, plays or pauses |
| «قفل کن», "lock the screen" | Locks the computer |
| «اسکرین شات بگیر», "take a screenshot" | Saves a picture in `data/screenshots` |
| «یادداشت کن فردا نان بخر», "note that I called" | Adds a line to `data/notes.txt` |
| «تایمر ۱۰ دقیقه», "remind me in 20 minutes to stretch" | Sets a reminder that survives a restart |
| «ساعت چنده», "what time is it" | Tells the time |

Everything else goes to the command model, which picks from its [tools](API.md#tools).

**Long tasks** can be stopped and taken up again: say «ادامه بده» or "continue".

**Your own commands** open programs and web pages with one sentence. Edit `config/commands.json`
(**Settings → My commands**):

```json
[{"say": ["حالت کار", "work mode"], "open": ["https://mail.google.com", "notepad"]}]
```

For chains of commands and conditions use **Toolbox → Workflows and my commands**.

## Approvals and stopping

- Safe actions run at once. Risky ones show a card with what will happen.
- Answer by clicking, or say «بله» / "yes". Critical actions need «تأیید» / "confirm", or only a
  click if **Critical actions** is set to Click only.
- An unanswered question is refused after **Wait for my approval** (1 minute by default).
- To stop screen control, push the mouse into the top left corner of a screen.
- **Access** sets each kind of action to Normal, Ask or Off.

## Main pages

| Page | What you can do there |
|---|---|
| **Home** | Turn the microphone on, type a command, see the conversation, system state and recent activity |
| **Models** | Download, switch, import and delete command and speech models |
| **History** | Past actions and commands; under file changes, take back a created, replaced or trashed file |
| **Tasks** | To-do items with priority and due date, and commands scheduled daily or every few minutes |
| **Toolbox** | Every other tool, listed [below](#toolbox-pages) |
| **Memory** | What MeMo was asked to remember; add or delete facts |
| **Access** | What MeMo may do |
| **Settings** | Appearance, voice, general, AI, Local API, your commands and the settings file |

The buttons at the bottom of the side bar change the theme and fold the bar.

## Settings

Changes take effect at once, except the **AI** group, which has **Save and restart**. Use the
search box to find a setting. Every value and its default is in
[configuration](CONFIGURATION.md#settings).

## Models

- The command model decides what to do and, if it can see, reads the screen. The speech model
  turns your voice into text.
- Bigger models are more accurate and need more memory. The lists and their needs are in the
  [README](../README.md#-models).
- **Download** without switching, **Use** to switch, **Delete** to free space.
- Add your own GGUF model with tool calling, or a faster-whisper model, by Hugging Face
  `owner/name`, or choose files you already downloaded.

## Agents and tools

- MeMo works as one agent: it asks the command model, checks permission, runs tools and replies,
  up to 40 steps per task.
- **Agents team** splits a job between a researcher, a files agent, a coder, a writer and a
  reviewer. They only get tools that change nothing.
- **Mission control** shows each step of running and past tasks.
- **Control centre** switches single tools off.

## Toolbox pages

### Productivity

| Page | What it does | How to use it |
|---|---|---|
| **App launcher** | Find and start your programs | Type part of a program's name and start it. |
| **Clipboard** | What you copied, ready to use again | Turn on history to keep what you copy; click an entry to use it again. |
| **Focus mode** | A timer for one task, without distractions | Name the task, choose the minutes and start; distractions are held back until it ends. |
| **Meeting assistant** | Record, transcribe, summarize and collect the tasks | Record only with everyone's agreement, then summarize and collect the tasks. |
| **Notifications** | Sort and sum up what the system tells you | Turn reading on to sort notifications and get a suggested reply. |
| **Projects** | Tasks by project, with progress and late work | Group tasks into a project and follow progress and late work. |
| **Screen selection** | Mark a part of the screen and ask about it | Mark a part of the screen and ask about it. |
| **Selection toolbar** | Quick actions beside the text you select | Choose what appears beside text you select. |
| **Smart suggestions** | Shortcuts, tools and fixes that fit what you do; you decide | Look through the suggestions and accept only the ones that help. |
| **Text actions** | Summarize, translate, rewrite and explain text | Paste or copy text, then summarize, translate or rewrite it. |
| **Translator** | Translate text as you copy it, and speech from recordings | Turn on live translation of copied text, or translate a recording. |
| **Work sessions** | Keep the goal, files and history of each piece of work | Start a session with a goal; its files and history stay together. |
| **Workspaces** | Save your open programs and window layout, and bring them back | Save the open programs and layout, and bring them back later. |

### Knowledge

| Page | What it does | How to use it |
|---|---|---|
| **Activity insights** | How you use MeMo, day by day, kept on this computer | See how you use MeMo; turn recording off or delete the history whenever you like. |
| **Ask the web** | An answer from the internet, with its sources | Ask a question; the answer comes with its sources. It sends your question to the internet. |
| **Files by meaning** | Describe a file to find it, or summarize one | Describe the file you are looking for, or choose one to summarize. |
| **Knowledge base** | Search and ask about your PDF, Word and text files | Add folders to the index, then search or ask a question about them. |
| **Knowledge graph** | How the people, projects and subjects in your notes and files connect | Build the map from your notes and files; click a name to see its connections. |
| **Search everything** | Programs, documents, files, tasks, notes and history | Type once to search programs, files, documents, tasks, notes and history. |
| **Timeline** | What happened when: notes, projects, documents and commands | Choose a day or search to see what happened when. |
| **Visual reports** | Charts of your activity, resources and your own data | Choose what to chart and save the report. |

### Agent

| Page | What it does | How to use it |
|---|---|---|
| **App profiles and models** | Behaviour, model, permissions and shortcuts for each program | Make a profile for a program or task; it applies while that is in front. |
| **Live voice conversation** | Talk back and forth, and cut in whenever you like | Start a conversation and just talk; speak over the answer to cut in. |
| **Mission control** | Running and past tasks, step by step | Watch the running task step by step, stop it, or run an old one again. |
| **Phone companion** | Send commands and text from your phone, and watch the work | Turn it on, open the address on your phone and enter a new pairing code. |

### System

| Page | What it does | How to use it |
|---|---|---|
| **Backup centre** | Scheduled and encrypted backups, compared and restored piece by piece | Choose what to keep and how often; set a password to encrypt. Restoring first backs up the current files. |
| **Control centre** | Models, tools and agents in one place | See the models and agents, and switch off any single tool you do not want the model to use. |
| **Desktop companions** | A floating assistant, a live panel and widgets on your desktop | Choose which small windows stay on your desktop. |
| **Developer mode** | Tool calls, timings, tokens and technical reports | See which tools ran, how long they took and what the model used. |
| **Diagnostics and recovery** | Check MeMo's parts, back up and restore | Check the health of the parts, make a report, repair damaged files or reset settings. |
| **Error diagnosis** | Explain errors and logs and suggest what to do | Paste an error or choose a log; read the explanation before letting MeMo fix it. |
| **Integration hub** | Connect services, keep their tokens safe and see everything that is sent | Add a connection, check the preview of what will be sent, then confirm. |
| **Localization studio** | Translate the window, correct words and add languages | Choose a language, correct any word, or import a new language file. |
| **Network intelligence** | Connection, speed, latency and help with network problems | Run a check to see what is wrong with the connection. |
| **Performance** | Memory, processor and graphics use, and what MeMo does about pressure | See what uses memory and processor, and choose what MeMo does when they run short. |
| **Quality centre** | Tests, module health, dependencies, speed and accessibility | Check modules, dependencies, speed and accessibility. |
| **Software manager** | Installed programs, updates, install and remove, and what starts with the system | Look up programs and updates; installing and removing always asks first. |
| **System cleanup** | Find temporary files and caches and free space safely | Scan first; nothing is removed until you choose it and confirm. |
| **Themes and accessibility** | Styles, effects, contrast, size and keyboard shortcuts | Pick a style or import a theme pack; shortcuts and text size are set here too. |

### Automation

| Page | What it does | How to use it |
|---|---|---|
| **Agents team** | Specialists that share one job | Write one "agent: task" per line. A line with "then" makes the next tasks wait for the earlier results. |
| **Automatic rules** | Run a command when something happens | Pick an event and the command that runs when it happens. |
| **Browser agent** | Open sites, read them, fill forms and press buttons | Open a page, read it, then use the numbers next to fields and buttons to fill and press them. |
| **Plugins** | Add abilities made by others, with their permissions in your hands | Install a plugin, read its permissions, then turn it on. Each permission can be revoked. |
| **Template library** | Ready commands for code, data and writing | Pick a template, fill in the blanks and run it. |
| **Windows and elements** | See open windows and press their buttons by name | List the open windows, pick one, and press its buttons by name. |
| **Workflows and my commands** | Chain commands, add conditions, and say them in your own words | Name a list of commands, then say or run that name. |

### Studios

| Page | What it does | How to use it |
|---|---|---|
| **API testing** | Send HTTP requests, save collections and run tests | Fill in the method and address, send, then save the request to run it again or add tests. |
| **Code sandbox** | Run generated code apart from your files and the network | Paste code and run it with no network and no access to your files. |
| **Coding studio** | Understand a project, change its code with a preview, test and undo | Choose a project folder, ask for a change, read the preview and only then apply it. |
| **Data analysis** | Question, check and chart CSV, Excel and JSON data | Choose a data file, then ask a question, check for problems or draw a chart. |
| **Database explorer** | Look into SQLite databases, search, chart and back them up | Open a SQLite file, browse its tables or write a reading query. |
| **Design assistant** | Posters, banners, covers and social pictures, editable, with your templates | Describe the design or start from a template, edit it, then export. |
| **Document studio** | Make, convert and compare Word, PDF and Markdown files | Write or open a text and save it as Word, PDF, Markdown or HTML, or compare two files. |
| **File conversion** | Convert images, documents, sound and video, one or a whole folder | Choose a file or folder and the format you want; the original is kept. |
| **Git and projects** | Status, differences, branches, commits and remotes of your repositories | Choose a repository to see changes, commit them and push. |
| **Image studio** | Make pictures from words and edit them: background, size, objects, batches | Set the image engine address to make pictures; editing and batches work without it. |
| **Media studio** | Transcripts, subtitles, cutting, joining and cleaning audio and video | Choose a sound or video file, then transcribe, cut, join or make subtitles. |
| **Presentation studio** | Slides from text, a file or a subject, as PowerPoint and PDF | Give a subject, text or file, edit the slides and export PowerPoint or PDF. |
| **Smart terminal** | Commands from your words, explained before they run | Describe what you want, read the explanation of the command, then run it. |
| **Spreadsheet assistant** | Formulas, error checks, summaries and charts for Excel | Choose an Excel file to check errors, add formulas or charts; a copy is changed. |

### Files

| Page | What it does | How to use it |
|---|---|---|
| **Archive manager** | Duplicates, large and old files, sorting and ZIP files | Choose a folder to find duplicates, large or old files, or pack and extract ZIP files. |
