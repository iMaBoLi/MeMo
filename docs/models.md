# Models

[Home](../README.md) · [Using MeMo](guide.md) · [Commands](commands.md) · [Recording](recording.md) · [Settings](settings.md) · **Models** · [Develop](development.md)

<img src="img/flow.svg" width="840" alt="Speech to text first, then the command model when needed">

The **Models** page has one tab for speech to text and one for command models. **Memory** is the
computer's RAM. A graphics card is optional.

## Speech to text

Whisper (tiny to large-v3 and turbo), English only, Distil-Whisper and compact int8 builds.

There are also models tuned for Persian, Arabic, Turkish, Russian, Chinese, Japanese, Korean,
French, Hindi and Urdu. The window and the replies stay English. With one of these, keep
"Always answer" on, or add the name in that language under Settings → Voice.

## Command models

Holo and EvoCUA (made for operating a computer), Qwen 3.5 and 3.6, Gemma 4, Ministral 3,
gpt-oss, GLM 4.6V, FunctionGemma, LFM 2.5, Phi-4 mini and Granite 4.0.

## Your own model

**Add any model**: paste a Hugging Face address or `owner/name` (one file:
`owner/name:file.gguf`), or choose a folder or files you have.

- A command model must be GGUF with tool calling. An `mmproj` file beside it lets it see the screen.
- A speech model must be in the faster-whisper (CTranslate2) format. A language in its name
  (such as "persian") sets the language it is used for.

## Online

Gemini needs your API key. What you say and pictures of the screen then go to Google.
