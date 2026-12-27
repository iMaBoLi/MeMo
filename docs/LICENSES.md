# Licences of what MeMo uses

Read from the installed packages (Linux) for version 1.2.1. This is a list, not legal advice.

**Note:** MeMo itself has no `LICENSE` file, so others have no permission to copy or reuse it.
Its owner has to choose one.

## Points to watch when giving MeMo to others

- `fpdf2`, `pynput`, `python-xlib` and, on Windows, `pystray` are LGPL: ship their licence
  text and let the user replace them with another version.
- `certifi` (and `tqdm` in part) are MPL-2.0: changes to their files must stay open.
- The AI engine, llama.cpp, is MIT. Each AI model has its own licence on its Hugging Face
  page (for example Apache-2.0 for Qwen, Google's terms for Gemma); they are downloaded by the
  user, not shipped.
- The fonts Vazirmatn and Google Sans are under the SIL Open Font License (`memo/ui/fonts`).

## Python packages

| Package | Version | Licence | Direct |
|---|---|---|---|
| anyio | 4.16.0 | MIT |  |
| av | 18.1.1 | BSD-3-Clause | yes |
| bottle | 0.13.5 | MIT License |  |
| brotli | 1.2.1 | MIT | yes |
| certifi | 2026.11.20 | Mozilla Public License 2.0 (MPL 2.0) |  |
| cffi | 2.1.1 | MIT-0 |  |
| click | 8.5.1 | BSD-3-Clause |  |
| cryptography | 51.0.1 | Apache-2.0 OR BSD-3-Clause | yes |
| ctranslate2 | 4.9.5 | MIT |  |
| et_xmlfile | 2.0.0 | MIT License |  |
| faster-whisper | 1.2.1 | MIT License | yes |
| filelock | 4.7.0 | MIT |  |
| flatbuffers | 26.12.11 | Apache 2.0 |  |
| fonttools | 4.69.1 | MIT |  |
| fpdf2 | 2.9.0 | LGPL-3.0-only | yes |
| fsspec | 2026.9.0 | BSD-3-Clause |  |
| h11 | 0.16.0 | MIT License |  |
| hf-xet | 1.8.2 | Apache-2.0 |  |
| httpcore | 1.0.9 | BSD-3-Clause |  |
| httpcore2 | 2.18.2 | BSD-3-Clause |  |
| httpx | 0.29.0 | BSD-3-Clause | yes |
| httpx2 | 2.18.2 | BSD-3-Clause |  |
| huggingface_hub | 2.8.0 | Apache Software License |  |
| idna | 3.22 | BSD-3-Clause |  |
| lxml | 6.2.1 | BSD-3-Clause |  |
| mss | 10.2.0 | MIT License | yes |
| numpy | 2.5.5 | BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0 | yes |
| onnxruntime | 1.32.0 | MIT License |  |
| openpyxl | 3.1.5 | MIT License | yes |
| packaging | 26.4 | Apache-2.0 OR BSD-2-Clause |  |
| pillow | 13.0.0 | MIT-CMU |  |
| protobuf | 7.37.1 | BSD-3-Clause |  |
| proxy_tools | 0.1.0 | MIT License |  |
| pycparser | 3.12 | BSD-3-Clause |  |
| pynput | 1.8.2 | GNU Lesser General Public License v3 (LGPLv3) | yes |
| pypdf | 7.4.2 | BSD-3-Clause | yes |
| python-docx | 1.2.0 | MIT License | yes |
| python-pptx | 1.0.2 | MIT License | yes |
| python-xlib | 0.33 | GNU Lesser General Public License v2 or later (LGPLv2+) |  |
| pywebview | 6.2.1 | BSD License | yes |
| PyYAML | 6.0.5 | MIT License |  |
| QtPy | 2.4.3 | MIT License |  |
| Send2Trash | 2.2.0 | BSD-3-Clause | yes |
| six | 1.17.0 | MIT License |  |
| sounddevice | 0.5.6 | MIT | yes |
| tokenizers | 0.23.3 | Apache Software License |  |
| tqdm | 4.70.2 | MPL-2.0 AND MIT |  |
| truststore | 0.10.5 | MIT |  |
| typing_extensions | 4.16.0 | PSF-2.0 |  |
| uharfbuzz | 0.57.0 | Apache License 2.0 | yes |
| websockets | 17.4 | BSD-3-Clause | yes |
| xlsxwriter | 3.3.7 | BSD-2-Clause |  |
