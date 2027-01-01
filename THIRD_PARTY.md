# Third-party components and licenses

Watson itself is licensed under the **GNU General Public License v3.0** (see `LICENSE`).
Watson does **not** bundle the components below in this repository – the installer downloads them from their
official sources. Their own licenses apply. This list was checked carefully, but it is not legal advice.

| Component | Used for | License |
|---|---|---|
| Python (via uv, Astral) | runtime | PSF License / uv: Apache-2.0 or MIT |
| pywebview | program window | BSD-3-Clause |
| piper-tts | speech output | **GPL-3.0** |
| kokoro-onnx, phonemizer, espeakng-loader | speech output (voice "Martin") | MIT (kokoro-onnx) / **GPL-3.0** (phonemizer, espeak-ng) |
| pocket-tts (Kyutai), PyTorch | voices "Jürgen"/"Anna" – downloaded by Watson only when you pick one (~1 GB) | MIT / BSD-3-Clause |
| Pocket TTS German model and voices (kyutai/pocket-tts-without-voice-cloning) | German voices, downloaded on first use | **CC-BY-4.0** (credit: Kyutai) |
| Kokoro voice "Martin" (Godelaune/Kokoro-82M-ONNX-German-Martin, from kikiri-tts) | German voice, downloaded by the installer for German | **Apache-2.0** |
| Piper voices (rhasspy/piper-voices) | voices | **per voice** – the installer only downloads voices whose model card names a free license (CC0, CC-BY, MIT, Apache, …) and shows it |
| faster-whisper, CTranslate2, Whisper models | speech recognition | MIT |
| onnx-asr | runs the Parakeet speech recognition | MIT |
| Parakeet TDT 0.6B v3 by NVIDIA, ONNX version by istupakov (optional download) | speech recognition on your own laptop | CC-BY-4.0 |
| name-suggestion-index (OpenStreetMap contributors; shortened table in `studio/assets/laeden.txt.gz`) | looking up shop names in Finances | BSD-3-Clause, Copyright name-suggestion-index contributors; license text: `studio/assets/laeden-LICENSE.md` |
| webrtcvad-wheels | voice detection | MIT |
| multilingual-e5-small (intfloat; ONNX conversion by Xenova), tokenizers | meaning search and local decisions (downloaded once from Hugging Face) | MIT (model), Apache-2.0 (tokenizers) |
| onnxruntime | AI runtime | MIT |
| numpy | maths | BSD-3-Clause |
| sounddevice | microphone / speaker | MIT |
| PyAV (av) | audio tempo | BSD-3-Clause (contains FFmpeg, LGPL/GPL) |
| uiautomation | reading the screen | Apache-2.0 |
| pythonnet, comtypes, pywin32 | Windows access | MIT / MIT / PSF |
| keyring, winrt packages | key vault, Windows Hello | MIT |
| webauthn (Duo Labs) | fingerprint sign-in on the phone | BSD-3-Clause |
| mcp, mcp-server-fetch, mcp-server-time | tool socket (Model Context Protocol) | MIT |
| python-pptx, python-docx, markitdown, pdfplumber | PowerPoint, documents and PDF | MIT |
| Tabler Icons | icons | MIT (`studio/assets/TABLER-LICENSE.txt`) |
| Lutherbibel 1912, Menge-Bibel 1939 (`studio/bibel/`) | Bible texts | public domain (Menge source file CC0, see `studio/bibel/QUELLE.txt`) |
| STEPBible-Data TAHOT/TAGNT/TBESH/TBESG (`studio/bibel/grundtext.txt.gz`, `lexikon.json.gz`) | Hebrew/Greek original text, Strong numbers, lexicon | **CC-BY-4.0** (credit: Tyndale House, Cambridge – www.STEPBible.org) |
| OpenBible.info Bible Cross References (`studio/bibel/querverweise.txt.gz`) | cross references | **CC-BY** (credit: OpenBible.info; mostly Treasury of Scripture Knowledge, public domain) |
| Theographic Bible Metadata (`studio/bibel/personen_orte.json.gz`, `namen_de.json.gz`) | people, places, events, Easton's Bible Dictionary | **CC-BY-SA-4.0** (credit: Robert Rouse; Easton 1897 public domain) |
| Natural Earth 1:10m (studio/bibel/karte.json.gz) | offline map outlines (land, lakes, rivers) | **Public domain** (naturalearthdata.com) |

## Optional components (only if you install them yourself)

| Component | Notes |
|---|---|
| **n8n** (`n8n-linux/installieren.sh`) | Sustainable Use License (fair-code) – free for personal and internal use; read the license before commercial use. |
| **omnivoice.cpp** (own voice, `studio/eigene-stimme/`) | code MIT; the **OmniVoice model weights do not allow commercial use**. Clone only your own voice or a voice you have written permission for. |
| **Hermes Agent** (Nous Research, `hermes-linux/`) | MIT; runs in a sealed Docker box, downloaded only when you set it up |
| **FFmpeg** (Video Studio) | downloaded only when you choose it, from the official BtbN builds (GitHub), checked with SHA-256; GPL-3.0 build. You can also point Watson to your own FFmpeg. |
| **Tailscale** (phone access) | proprietary client, free for personal use |
| **OpenRouter** | online AI service – its terms of service apply; questions you ask Watson are sent there |

## Ideas learned from other projects (no code copied)

- [Meetily](https://github.com/Zackriya-Solutions/meetily) (MIT) – structured meeting summaries and saving audio in chunks (`studio/kundengespraech.py`)
- [Kontolupe](https://github.com/nicococo/kontolupe) (MIT, Copyright (c) 2026 nicococo) – layout of the DKB export and part of the recognition rules (`studio/finanzen.py`)
- [n8n-skills](https://github.com/czlonkowski/n8n-skills) (MIT) – typical workflow mistakes (`studio/n8n_wissen.py`)

- **Worte Jesu (Red-Letter)** – Vorlage: King James Version (eng-kjv2006) von eBible.org, gemeinfrei (Public Domain). Daraus nur die Kennzeichnung, welche Worte Jesus spricht (`studio/bibel/jesus_kjv.json.gz`).

## Kontolupe – licence text

MIT License

Copyright (c) 2026 nicococo

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
