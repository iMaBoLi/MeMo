# Security and privacy

## What MeMo can reach, and how to stop it

| Access | Used for | Switch it off |
|---|---|---|
| Microphone | Commands, voice conversation, meetings (asks for consent) | Microphone button |
| Screen | Looking and clicking, screenshots, marked area | **Access**: screen, mouse and keyboard groups |
| Files | Search, read, change (home folder only, never MeMo itself) | **Access**: find, read, change files |
| Programs and commands | Opening programs, command lines, installing | **Access**, or one tool at a time in **Control centre** |
| Clipboard | History (off until turned on), read and write | **Access**: clipboard |
| Notifications | Reading is off until turned on; kept in memory only | **Notifications** page |

## Commands and code written by the model

- Every tool has a risk level. Medium and higher always wait for your approval; high risk needs
  «تأیید» or a click.
- A command line (`terminal`) is medium risk, and high when it looks destructive. Running a
  program (`run_command`), installing software and running a project's tests are high risk.
- Generated code runs in the sandbox without network or your files, or not at all when the
  system cannot isolate it.
- Text from files, web pages, the screen and plugins is given to the model as data. This lowers
  the chance of prompt injection; it cannot rule it out. Approvals are the real barrier.

## Secrets

- `config/settings.json` is readable by its owner only (Linux). It holds API keys in plain text.
- Backups without a password leave the API keys out; encrypted ones include them.
- Tokens of connected services are kept with Windows DPAPI or the Linux secret service, and
  otherwise in a file only you can read.
- Secrets are masked in the action log and in reports.

## Network

| Listener | Reachable from | Protection |
|---|---|---|
| Local model | this computer | random key for each start |
| Local API (off) | this computer | token, rate limit, web pages refused |
| Phone companion (off) | private network only | TLS, one-time pairing code, token per phone, rate limit |
| Single-instance port | this computer | can only show the window |

The phone companion uses a certificate the computer makes itself: compare the fingerprint the
phone shows with the one on the page. A paired phone can send commands and text, and see
commands, replies and task titles. It cannot approve a risky action.

## What leaves the computer

Nothing in local mode, except what you ask for: model downloads, web search and browsing,
services you connected, plugins with the network permission and Git push. In online (Gemini)
mode, what you say or type and pictures of the screen are sent to Google.

## Known limits

- Plugins can read and write what your account can; on Windows their network is not blocked.
- Windows protections have not been tested on Windows.
