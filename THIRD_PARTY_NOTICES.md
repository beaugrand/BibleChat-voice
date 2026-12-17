# Third-party notices

BibleChat itself is licensed under the Apache License 2.0 (see `LICENSE` and `NOTICE`). It is built with, or downloads on request, the
following work by others. Each keeps its own license.

## Code included in BibleChat

| Component | Used for | License |
|---|---|---|
| [The SWORD Project](https://crosswire.org/sword/) locale files (libsword-common) | Bible book names in 30 languages (`bibleask/data/booknames.json`); names are facts, files GPL-2 | GPL-2 (source of the name list) |
| [qrcode-generator](https://github.com/kazuhikoarase/qrcode-generator) by Kazuhiko Arase | Makes the church QR codes; built into both `index.html` files | MIT |
| [Tesseract.js](https://github.com/naptha/tesseract.js) and [tesseract.js-core](https://github.com/naptha/tesseract.js-core) 7.0.0 | 📷 Bible Lens: reads the photographed page on the phone; copied into the phone site's `ocr/` by `web/build_ocr.py` (licenses in `ocr/LICENSES.txt`; the bundled worker also contains buffer and zlib.js (MIT), ieee754 (BSD-3-Clause) and regenerator-runtime (MIT)) | Apache 2.0 |
| [Supertonic 3](https://github.com/supertone-inc/supertonic) (Supertone Inc.) | 🧠 Downloaded voice (beta). The code is MIT. The voice **model** is under the **BigScience Open RAIL-M license** (<https://huggingface.co/Supertone/supertonic-3/blob/main/LICENSE>): it must be passed on with its use restrictions (no deceiving, no impersonating a real person, no medical advice, no harming minors, no illegal use), and machine-made speech must not be presented as human. BibleChat does **not** include or redistribute the model: the phone downloads it from Hugging Face (fixed revision `aafc6e32416a594460b32413efc49d7fe4ce6d46`) when the person taps Download, and the app says the voice is machine-made and links the license. | MIT (code); Open RAIL-M (model) |
| [ONNX Runtime Web](https://github.com/microsoft/onnxruntime) 1.23.2 | 🧠 Downloaded voice: runs the model on the phone; copied into the phone site's `ort/` by `web/build_ort.py` (license in `ort/LICENSES.txt`) | MIT |
| English language data `eng.traineddata` (4.0.0_best_int) from [tesseract-ocr/tessdata](https://github.com/tesseract-ocr/tessdata_best), via the npm package [@tesseract.js-data/eng](https://www.npmjs.com/package/@tesseract.js-data/eng) 1.0.0 | 📷 Bible Lens: the English reading model | Apache 2.0 (data); MIT (npm package) |
| [Bible](https://github.com/Lugsole/net.lugsole.bible_gui) by Lugsole | Reading view and the SPB, TSV and MyBible readers are modelled on it | MIT (notice below) |

> Copyright (c) 2020 Lugsole. Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions: The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software. THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.

## Reference data included in BibleChat

| Data | Used for | License |
|---|---|---|
| **Nave's Topical Bible** (Orville J. Nave, 1896), from the CrossWire SWORD module "Nave" (text from [CCEL](https://ccel.org/ccel/n/nave/bible.xml)) | Topic results in chat, e.g. "fallen angels", and the topics of a verse in Read mode | Public domain |
| **Strong's Exhaustive Concordance** Hebrew and Greek dictionaries (James Strong, 1890), from the CrossWire SWORD modules "StrongsHebrew" and "StrongsGreek" | The original Hebrew/Greek word, its meaning and pronunciation | Public domain |
| **Scofield Reference Notes** (C. I. Scofield, 1917 edition), from the CrossWire SWORD module "Scofield" | The highlighted words in Read mode | Public domain |
| **Matthew Henry's Concise Commentary**, from the CrossWire SWORD module "MHCC" (text from CCEL) | "Matthew Henry's Commentary" when you click a verse | Public domain |
| **Easton's Bible Dictionary** (M. G. Easton, 1897), as parsed from CCEL by the [NEUU bible-dictionary-dataset](https://github.com/neuu-org/bible-dictionary-dataset) | The dotted names and places in Read mode | Public domain (dataset: CC BY 4.0, NEUU) |
| **Cross-references** from [OpenBible.info](https://www.openbible.info/labs/cross-references/) (data of 2024-11-04), via the [Scrollmapper](https://github.com/scrollmapper/bible_databases) project | "Cross-references" when you click a verse, and cross-reference questions in chat | CC BY (attribution: OpenBible.info) |
| **King James Version with Strong's numbers**, from the CrossWire SWORD module "KJV" (engKJV2006eb) | Which Hebrew/Greek word stands behind each English word, and every verse that uses it | Public domain |
| **BGE-small-en v1.5** sentence model ([BAAI](https://huggingface.co/BAAI/bge-small-en-v1.5)), stored with 8-bit weights in `bibleask/data/meaning/` | Search by meaning ("matched by meaning"), on the computer and the phone | MIT (Copyright (c) 2022 staoxiao; full text in `bibleask/data/meaning/LICENSE.txt`) |
| **Berean Standard Bible** (open-bibles copy) | The verse "meaning fingerprints" in `bibleask/data/meaning/` | Public domain |
| **Original line** (`bibleask/data/original.json.gz`): Westminster Leningrad Codex and Greek Textus Receptus from eBible.org | The Hebrew/Greek line of a verse in the study panel and in Study Paths | Public domain |
| **The Quran, George Sale's translation (1734)**, text from [Project Gutenberg eBook #7440](https://www.gutenberg.org/ebooks/7440); only the passages quoted in the Study Paths, in `packaging/outside/quran.json` and the built paths | The Quran's words beside the Bible in "What does the Quran say about the Bible?", labelled "not Scripture" | Public domain |
| **The Quran, Marmaduke Pickthall's "The Meaning of the Glorious Koran" (1930)**, text from [Tanzil.net](https://tanzil.net/trans/) corrected against the 1930 London printing (George Allen & Unwin; [archive.org scan](https://archive.org/details/dli.csl.3756)); only the passages quoted in the Study Paths | The same, side by side with Sale | Public domain in the US (published 1930) and where the term is life plus 70 years (Pickthall died 1936). Tanzil.net is credited as the source of the digital text |

The **📜 Study Paths** (`packaging/paths/`, `web/paths/`) and the list **Quoted or named in Scripture** (`web/quoted.json`) are
written for BibleChat and licensed with it (Apache 2.0). They contain references and questions, not Bible text; the verses,
words, cross-references and notes they show come from the sources in this file.
The path pictures (`web/paths/img/`) were made with an AI image generator for BibleChat (October 2026; `signs-of-the-times-october-2026.jpg` was drawn with code) and are licensed with
it (Apache 2.0). They show no real people and no text.

## Font included in BibleChat

| Font | Used for | License |
|---|---|---|
| [Noto Sans Phoenician](https://github.com/notofonts/phoenician) (The Noto Project Authors) | Showing Hebrew words in Paleo-Hebrew letters | SIL Open Font License 1.1 |

## Libraries packed into the downloadable app

| Library | License |
|---|---|
| Python | PSF License |
| [llama-cpp-python](https://github.com/abetlen/llama-cpp-python) and [llama.cpp](https://github.com/ggml-org/llama.cpp) | MIT |
| [pypdfium2](https://github.com/pypdfium2-team/pypdfium2) / PDFium | Apache-2.0 or BSD-3-Clause / BSD-3-Clause |
| [certifi](https://github.com/certifi/python-certifi) | MPL-2.0 |
| [NumPy](https://numpy.org) (runs the meaning search) | BSD-3-Clause |
| [PyInstaller](https://pyinstaller.org) bootloader | GPL-2.0 with an exception that allows distributing apps built with it |

## Downloaded only when the person asks

Nothing below is shipped inside BibleChat. Each item is fetched from its own home when the person
clicks to get it, and stays under its own license.

- **Bibles** from the [open-bibles](https://github.com/seven1m/open-bibles) collection: public domain or
  Creative Commons (CC BY 4.0 / CC BY-SA 4.0). The license of each one is shown next to it in the app.
- **AI models** from Hugging Face. Bible Assistant 4B and Qwen2.5 1.5B are Apache-2.0; Llama 3.2 uses
  Meta's Llama 3.2 Community License; Qwen2.5 3B is research-only. The model's own page has its terms.
- **Ethiopian Canon (public-domain English)**, assembled by BibleChat (`packaging/build_ethiopian.py`) from
  public-domain texts: the World English Bible; R. H. Charles's *1 Enoch* (1917) and *Jubilees* (1917);
  Morfill and Charles's *2 Enoch* (1896); *1 Clement* from the Ante-Nicene Fathers (1885), as transcribed by
  the [Scrollmapper](https://github.com/scrollmapper/bible_databases_deuterocanonical) project.
- **Amharic New Testament (1962)** from [eBible.org](https://ebible.org/amh/copyright.htm): copyright © 1962, 2003
  United Bible Societies, used with the kind permission of the Bible Society of Ethiopia. Free for
  non-commercial use with this notice; commercial use needs written permission of the Bible Society of Ethiopia.
- **Septuagint in English** from [eBible.org](https://ebible.org): Brenton's *Translation of the Greek
  Septuagint into English* (1851, public domain) and LXX2012, its update to modern English (public domain).
- **Book of Jasher (1840 English translation)**, public domain, as transcribed by the
  [Scrollmapper](https://github.com/scrollmapper/bible_databases_deuterocanonical) project (commit 271173e), hosted by
  BibleChat (`bibles/eng-jasher-1840.zefania.xml`). Labelled in the app: scholars dispute whether it is the book named in Joshua 10:13.
- **Nueva Traducción BibliaTodo (NTBT)**, Spanish, © 2026 BibliaTodo LLC, published by BibliaTodo Bible Society. Used free of
  charge under BibliaTodo's free agreement of use and distribution (version 1.4), registered for BibleChat by Hans W. Beaugrand.
  The wording is kept exactly as received, brackets included (`bibles/spa-ntbt.usfx.xml`, made by `packaging/build_ntbt.py`).
  Credit: «Santa Biblia, Nueva Traducción BibliaTodo (NTBT). Publicada por [BibliaTodo Bible Society](https://www.bibliatodo.org/es/ntbt/),
  sello editorial de BibliaTodo LLC.» BibliaTodo does not sponsor or endorse BibleChat.
  Written permission: email from BibliaTodo Bible Society to Hans W. Beaugrand, 6 November 2026, reference
  BT-EMAIL-20261106-1536 (worldwide, no royalties or fees). License: https://www.bibliatodo.org/en/license
- **Yahweh Edition (English)**, made by BibleChat from the **World Messianic Bible** (public domain, [eBible.org](https://ebible.org/engwmb/)). The only
  change to the wording is that God's Name, written LORD or GOD in capital letters in the source, is written "Yahweh"
  (`bibles/eng-yahweh-edition.usfx.xml`, made by `packaging/build_yahweh.py`). Because the text was changed it is not called the
  World Messianic Bible, as that license asks. "World Messianic Bible" is a trademark of its owners; the eBible.org page and the Bibles list say where the text comes from.
- **Westminster Leningrad Codex** (Hebrew Old Testament) from [eBible.org](https://ebible.org/hboWLC/copyright.htm): the WLC
  text is public domain. **Greek Textus Receptus New Testament** from [eBible.org](https://ebible.org/grctr/copyright.htm): public
  domain (Stephanus 1550, Elzevir 1624, Scrivener 1881 collated; Adam Boyd's notes dedicated to the public domain).
- **NIV**: not included and not downloaded. "Open in NIV ↗" only links to BibleGateway. The NIV is © Biblica, Inc.
- **Dead Sea Scrolls**: not included. BibleChat only links to the Leon Levy Dead Sea Scrolls Digital Library.
- **Bibles people add from their own files** are the person's own business; BibleChat ships none.
