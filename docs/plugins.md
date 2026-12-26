# Writing a MeMo plugin

A plugin is a folder (or a zip of it) with two files. See `examples/plugins/dice`.

## plugin.json

| key | meaning |
| --- | --- |
| `id` | lower-case letters, digits and `_` |
| `version` | your version |
| `api` | plugin API version, currently `1` |
| `memo` | optional: the oldest MeMo it works with, e.g. `"1.0.0"` |
| `description` | shown to the user |
| `permissions` | any of `network`, `notify` |
| `events` | any of `reminder`, `reply` |
| `tools` | `[{"name": ..., "description": ...}]` |

## main.py

Started once per call with one JSON object on standard input:

- a tool call: `{"api": 1, "tool": "roll", "args": {...}}`
- an event: `{"api": 1, "event": "reply", "text": "..."}`
- the Test button: `{"api": 1, "test": true}`

Print one JSON object: `{"result": ..., "notify": "optional message"}`.
`notify` is shown only with the `notify` permission.

## Limits and safety

- A call ends after 30 seconds; on Linux also 20 CPU seconds and 1 GB of memory.
- MeMo's settings and keys are not passed to the plugin.
- Without the `network` permission the network is removed on Linux where `unshare`
  is allowed. **On Windows this is not enforced.**
- A plugin can read and write the files your account can. Install only what you trust.
- Every call asks for approval, and a new version starts switched off.

## Marketplace catalogue

An `https` address serving
`{"plugins": [{"id": "...", "version": "...", "description": "...", "url": "https://.../x.zip"}]}`.
