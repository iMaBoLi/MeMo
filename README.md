# MeMo 1.4.1

<div dir="rtl">

## فارسی

ممو دستیار صوتی کامپیوتر شماست. اسمش را صدا بزنید و بگویید چه می‌خواهید: برنامه باز می‌کند، فایل پیدا می‌کند، یادآور می‌گذارد و در صورت نیاز با ماوس و کیبورد کار را انجام می‌دهد. مدل‌ها روی خود کامپیوتر اجرا می‌شوند.

- **اجرا:** `uv sync` و بعد `uv run memo` (ویندوز ۱۰ و ۱۱ یا اوبونتو ۲۲.۰۴ به بالا).
- **ساخت exe:** دستورهای بخش Build در پایین. خروجی در `dist/MeMo` است.
- **فرمان:** «ممو، کروم رو باز کن»، یا کلیدهای `Ctrl+K` برای تایپ. نگه‌داشتن `Ctrl+Alt+Space` برای صحبت، `Ctrl+Alt+M` برای پنجره کوچک.
- **توقف:** ماوس را به گوشه بالا-چپ صفحه ببرید.
- کارهای پرخطر پیش از اجرا تأیید می‌خواهند؛ دسترسی‌ها در Settings، بخش Access تنظیم می‌شوند.

</div>

## English

MeMo is a voice assistant for your computer. Call its name and say what you want: it opens
programs, finds files, sets reminders and, when needed, uses the mouse and keyboard. The models
run on your computer; online mode (Gemini) is optional, and then what you say and pictures of
the screen go to Google.

## Run from the source

Needs Windows 10/11 or Ubuntu 22.04+, 4 GB of memory, [Git](https://git-scm.com/) and
[uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/iMaBoLi/MeMo.git
cd MeMo
uv sync
uv run memo
```

On Ubuntu, `./build-linux.sh` installs the system packages. Screen control needs an X11 session.

## Build

Windows:

```bat
powershell -ExecutionPolicy Bypass -File build.ps1 -Terminal
```

For a window with a button: `powershell -ExecutionPolicy Bypass -STA -File build.ps1`.

Ubuntu: `./build-linux.sh`

The app is `dist/MeMo/MeMo.exe` (same name on Linux). Building again keeps `config`, `data`,
`models`, `engine` and `logs` next to it.

## Files

A built app keeps everything next to itself; from the source it is in `portable/`, or in
`MEMO_DATA_DIR`. Settings are in `config/settings.json`, your own commands in
`config/commands.json`:

```json
[{"say": ["حالت کار", "work mode"], "open": ["https://mail.google.com", "notepad"]}]
```

## Models

MeMo recommends and downloads them on first start. You can also add a GGUF command model with
tool calling (with its `mmproj` file to see the screen) or a faster-whisper speech model.
Whisper in GGUF format does not work.

<details>
<summary><b>All 4 command models</b> (made for operating a computer, all can look at the screen)</summary>
<br>

**Download links:** MeMo downloads models by itself. To fetch one by hand, a command model needs both `model` and `vision`; a speech model needs every file listed under `all files`, in one folder. Then add it on **Models** with **Choose a folder**.

**Memory** is the computer's RAM. A graphics card is optional; **Graphics memory** is roughly what holds the whole model, for full speed.

| Model | Size | Memory | Graphics memory | Good for | Download links |
|---|---|---|---|---|---|
| Holo 3.1 0.8B | 790 MB | 4 GB | 4 GB | Made for operating a computer; tiny and fastest | [model](https://huggingface.co/mradermacher/Holo-3.1-0.8B-GGUF/resolve/a78bdf3064781ab564fcc7e189bd49765809820b/Holo-3.1-0.8B.Q4_K_M.gguf?download=true) · [vision](https://huggingface.co/mradermacher/Holo-3.1-0.8B-GGUF/resolve/a78bdf3064781ab564fcc7e189bd49765809820b/Holo-3.1-0.8B.mmproj-Q8_0.gguf?download=true) |
| Holo 3.1 4B | 3.2 GB | 8 GB | 6 GB | Made for operating a computer; fast and accurate | [model](https://huggingface.co/mradermacher/Holo-3.1-4B-GGUF/resolve/72283b3ae666b79a6408dfa69d8b38643dac7fa8/Holo-3.1-4B.Q4_K_M.gguf?download=true) · [vision](https://huggingface.co/mradermacher/Holo-3.1-4B-GGUF/resolve/72283b3ae666b79a6408dfa69d8b38643dac7fa8/Holo-3.1-4B.mmproj-Q8_0.gguf?download=true) |
| Holo 3.1 9B | 5.8 GB | 16 GB | 8 GB | Made for operating a computer; most accurate on a graphics card | [model](https://huggingface.co/mradermacher/Holo-3.1-9B-GGUF/resolve/ce69b76eaf72ddb71d270ee708d1c094b3dac346/Holo-3.1-9B.Q4_K_M.gguf?download=true) · [vision](https://huggingface.co/mradermacher/Holo-3.1-9B-GGUF/resolve/ce69b76eaf72ddb71d270ee708d1c094b3dac346/Holo-3.1-9B.mmproj-Q8_0.gguf?download=true) |
| Holo 3.1 35B | 20.3 GB | 32 GB | 32 GB | Made for operating a computer; for powerful computers | [model](https://huggingface.co/mradermacher/Holo-3.1-35B-A3B-GGUF/resolve/987c5cc1ebc6c68b5240e19ee7d4d44cd2c3592c/Holo-3.1-35B-A3B.Q4_K_M.gguf?download=true) · [vision](https://huggingface.co/mradermacher/Holo-3.1-35B-A3B-GGUF/resolve/987c5cc1ebc6c68b5240e19ee7d4d44cd2c3592c/Holo-3.1-35B-A3B.mmproj-Q8_0.gguf?download=true) |

</details>

<details>
<summary><b>All 26 speech models</b> (they run on the processor)</summary>
<br>

| Model | Size | Memory | Languages | Good for | Download links |
|---|---|---|---|---|---|
| Whisper large-v3-turbo Persian | 820 MB | 6 GB | Persian | Tuned for Persian | [model](https://huggingface.co/MohammadBeigi/faster-whisper-large-v3-turbo-persian-int8/resolve/a965a9c36c1d65eedc5d51e14dac7bc14042e02e/model.bin?download=true) · [all files](https://huggingface.co/MohammadBeigi/faster-whisper-large-v3-turbo-persian-int8/tree/a965a9c36c1d65eedc5d51e14dac7bc14042e02e) |
| Whisper tiny | 80 MB | 4 GB | Many | Tiny and instant; makes many mistakes | [model](https://huggingface.co/Systran/faster-whisper-tiny/resolve/d90ca5fe260221311c53c58e660288d3deb8d356/model.bin?download=true) · [all files](https://huggingface.co/Systran/faster-whisper-tiny/tree/d90ca5fe260221311c53c58e660288d3deb8d356) |
| Whisper base | 150 MB | 4 GB | Many | Very light; fair in English | [model](https://huggingface.co/Systran/faster-whisper-base/resolve/ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66/model.bin?download=true) · [all files](https://huggingface.co/Systran/faster-whisper-base/tree/ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66) |
| Whisper small | 490 MB | 4 GB | Many | Light and fast; weaker in Persian | [model](https://huggingface.co/Systran/faster-whisper-small/resolve/536b0662742c02347bc0e980a01041f333bce120/model.bin?download=true) · [all files](https://huggingface.co/Systran/faster-whisper-small/tree/536b0662742c02347bc0e980a01041f333bce120) |
| Whisper medium | 1.5 GB | 8 GB | Many | General model, many languages | [model](https://huggingface.co/Systran/faster-whisper-medium/resolve/08e178d48790749d25932bbc082711ddcfdfbc4f/model.bin?download=true) · [all files](https://huggingface.co/Systran/faster-whisper-medium/tree/08e178d48790749d25932bbc082711ddcfdfbc4f) |
| Whisper large-v3 | 3.1 GB | 16 GB | Many | Large general model; slow without an NVIDIA card | [model](https://huggingface.co/Systran/faster-whisper-large-v3/resolve/edaa852ec7e145841d8ffdb056a99866b5f0a478/model.bin?download=true) · [all files](https://huggingface.co/Systran/faster-whisper-large-v3/tree/edaa852ec7e145841d8ffdb056a99866b5f0a478) |
| Whisper large-v3-turbo | 1.6 GB | 8 GB | Many | Accurate in many languages and fairly fast | [model](https://huggingface.co/deepdml/faster-whisper-large-v3-turbo-ct2/resolve/4df90f75321148c3a29a9e2351b7ddf8f5b115a8/model.bin?download=true) · [all files](https://huggingface.co/deepdml/faster-whisper-large-v3-turbo-ct2/tree/4df90f75321148c3a29a9e2351b7ddf8f5b115a8) |
| Distil-Whisper large-v3 | 1.5 GB | 8 GB | English | English only; near large-v3 accuracy, much faster | [model](https://huggingface.co/Systran/faster-distil-whisper-large-v3/resolve/c3058b475261292e64a0412df1d2681c06260fab/model.bin?download=true) · [all files](https://huggingface.co/Systran/faster-distil-whisper-large-v3/tree/c3058b475261292e64a0412df1d2681c06260fab) |
| Whisper tiny English | 80 MB | 4 GB | English | Tiny, English only | [model](https://huggingface.co/Systran/faster-whisper-tiny.en/resolve/0d3d19a32d3338f10357c0889762bd8d64bbdeba/model.bin?download=true) · [all files](https://huggingface.co/Systran/faster-whisper-tiny.en/tree/0d3d19a32d3338f10357c0889762bd8d64bbdeba) |
| Whisper base English | 150 MB | 4 GB | English | Very light, English only | [model](https://huggingface.co/Systran/faster-whisper-base.en/resolve/3d3d5dee26484f91867d81cb899cfcf72b96be6c/model.bin?download=true) · [all files](https://huggingface.co/Systran/faster-whisper-base.en/tree/3d3d5dee26484f91867d81cb899cfcf72b96be6c) |
| Whisper small English | 490 MB | 4 GB | English | Light and good in English | [model](https://huggingface.co/Systran/faster-whisper-small.en/resolve/d1d751a5f8271d482d14ca55d9e2deeebbae577f/model.bin?download=true) · [all files](https://huggingface.co/Systran/faster-whisper-small.en/tree/d1d751a5f8271d482d14ca55d9e2deeebbae577f) |
| Whisper medium English | 1.5 GB | 8 GB | English | Accurate English | [model](https://huggingface.co/Systran/faster-whisper-medium.en/resolve/a29b04bd15381511a9af671baec01072039215e3/model.bin?download=true) · [all files](https://huggingface.co/Systran/faster-whisper-medium.en/tree/a29b04bd15381511a9af671baec01072039215e3) |
| Whisper large-v2 | 3.1 GB | 16 GB | Many | Large general model; steady on quiet audio | [model](https://huggingface.co/Systran/faster-whisper-large-v2/resolve/f0fe81560cb8b68660e564f55dd99207059c092e/model.bin?download=true) · [all files](https://huggingface.co/Systran/faster-whisper-large-v2/tree/f0fe81560cb8b68660e564f55dd99207059c092e) |
| Distil-Whisper small English | 340 MB | 4 GB | English | Very fast English | [model](https://huggingface.co/Systran/faster-distil-whisper-small.en/resolve/ef77d90526ccd62cde3808ee70626a01e5cf83e4/model.bin?download=true) · [all files](https://huggingface.co/Systran/faster-distil-whisper-small.en/tree/ef77d90526ccd62cde3808ee70626a01e5cf83e4) |
| Distil-Whisper medium English | 790 MB | 8 GB | English | Fast, accurate English | [model](https://huggingface.co/Systran/faster-distil-whisper-medium.en/resolve/80ddfce281f77766d8943d63109199fc8145dfa5/model.bin?download=true) · [all files](https://huggingface.co/Systran/faster-distil-whisper-medium.en/tree/80ddfce281f77766d8943d63109199fc8145dfa5) |
| Distil-Whisper large-v3.5 | 1.5 GB | 8 GB | English | The newest fast English model | [model](https://huggingface.co/Purfview/faster-distil-whisper-large-v3.5/resolve/d5d2dfb3217791c127b3d86be9ecfc5795c6e307/model.bin?download=true) · [all files](https://huggingface.co/Purfview/faster-distil-whisper-large-v3.5/tree/d5d2dfb3217791c127b3d86be9ecfc5795c6e307) |
| Whisper large-v3-turbo Turkish | 1.6 GB | 8 GB | Turkish | Tuned for Turkish | [model](https://huggingface.co/vincespeed/faster-whisper-large-v3-turbo-turkish/resolve/9155d21dbb68f11ca836fb255af870f3f582723b/model.bin?download=true) · [all files](https://huggingface.co/vincespeed/faster-whisper-large-v3-turbo-turkish/tree/9155d21dbb68f11ca836fb255af870f3f582723b) |
| Kotoba Whisper v2 Japanese | 1.5 GB | 8 GB | Japanese | Tuned for Japanese | [model](https://huggingface.co/kotoba-tech/kotoba-whisper-v2.0-faster/resolve/f44edd35eaeb2274e85ac7b31fb2c6f59ff1c4bc/model.bin?download=true) · [all files](https://huggingface.co/kotoba-tech/kotoba-whisper-v2.0-faster/tree/f44edd35eaeb2274e85ac7b31fb2c6f59ff1c4bc) |
| Whisper small Egyptian Arabic | 490 MB | 4 GB | Arabic | Tuned for Egyptian Arabic | [model](https://huggingface.co/moeshawky/faster-whisper-small-egyptian-arabic/resolve/2e9e3b121068c1c6326aabb762b2e89092f62bbc/model.bin?download=true) · [all files](https://huggingface.co/moeshawky/faster-whisper-small-egyptian-arabic/tree/2e9e3b121068c1c6326aabb762b2e89092f62bbc) |
| Whisper large-v3-turbo int8 | 820 MB | 6 GB | Many | Accurate in many languages; half the size of turbo | [model](https://huggingface.co/Zoont/faster-whisper-large-v3-turbo-int8-ct2/resolve/846f74797293e5f605d509a6ab5395a1f2f2874e/model.bin?download=true) · [all files](https://huggingface.co/Zoont/faster-whisper-large-v3-turbo-int8-ct2/tree/846f74797293e5f605d509a6ab5395a1f2f2874e) |
| Whisper large-v3 Russian | 1.4 GB | 8 GB | Russian | Tuned for Russian | [model](https://huggingface.co/bzikst/faster-whisper-large-v3-russian-int8/resolve/157ceddec5214ab3f5f710ae8e377058807d2e97/model.bin?download=true) · [all files](https://huggingface.co/bzikst/faster-whisper-large-v3-russian-int8/tree/157ceddec5214ab3f5f710ae8e377058807d2e97) |
| Belle Whisper large-v3-turbo Chinese | 820 MB | 6 GB | Chinese | Tuned for Chinese | [model](https://huggingface.co/wolfofbackstreet/faster-whisper-belle-whisper-large-v3-turbo-zh-ct2-int8/resolve/ef9ab19499832591c015da632b9848c7edfaea64/model.bin?download=true) · [all files](https://huggingface.co/wolfofbackstreet/faster-whisper-belle-whisper-large-v3-turbo-zh-ct2-int8/tree/ef9ab19499832591c015da632b9848c7edfaea64) |
| Whisper large-v3-turbo Korean | 3.0 GB | 8 GB | Korean | Tuned for Korean | [model](https://huggingface.co/ghost613/faster-whisper-large-v3-turbo-korean/resolve/24ac9326be16e128adb4c855f5a91cf457deb856/model.bin?download=true) · [all files](https://huggingface.co/ghost613/faster-whisper-large-v3-turbo-korean/tree/24ac9326be16e128adb4c855f5a91cf457deb856) |
| Distil-Whisper large-v3 French | 2.1 GB | 8 GB | French | Fast model tuned for French | [model](https://huggingface.co/brandenkmurray/faster-whisper-large-v3-french-distil-dec16/resolve/057779b44e85919e09a2e810f323a505cf7da195/model.bin?download=true) · [all files](https://huggingface.co/brandenkmurray/faster-whisper-large-v3-french-distil-dec16/tree/057779b44e85919e09a2e810f323a505cf7da195) |
| Whisper small Hindi | 490 MB | 4 GB | Hindi | Light, tuned for Hindi | [model](https://huggingface.co/collabora/faster-whisper-small-hindi/resolve/92e09a8982af971cf2033ed592d4ef8b249baad2/model.bin?download=true) · [all files](https://huggingface.co/collabora/faster-whisper-small-hindi/tree/92e09a8982af971cf2033ed592d4ef8b249baad2) |
| Whisper large-v3 Urdu | 2.9 GB | 16 GB | Urdu | Tuned for Urdu; large | [model](https://huggingface.co/echovastudio/faster-whisper-large-v3-urdu/resolve/809ec44767cc7ff5ee615d754e9a91d8bebbf68f/model.bin?download=true) · [all files](https://huggingface.co/echovastudio/faster-whisper-large-v3-urdu/tree/809ec44767cc7ff5ee615d754e9a91d8bebbf68f) |

</details>

## Licences

MeMo has no licence file yet. The fonts Vazirmatn and Google Sans are under the SIL Open Font
License (copies in `memo/ui/fonts`).
