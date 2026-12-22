Locally vendored Tesseract.js v7.0.0 and tesseract.js-core v7.0.0 (Apache-2.0).
The JS glue is distributed unmodified; filenames use the wasm.js suffix expected
by the browser worker. Only LSTM variants are bundled (OEM 1).
English, Romanian, German, French and Spanish tessdata_fast models from Debian's
tesseract-ocr-{eng,ron,deu,fra,spa} packages are included (Apache-2.0),
reproducibly gzipped. Additional language packages: version 1:4.1.0-2.
Automatic recognition uses the five bundled languages; a specific language can
be selected for retry. No remote model downloads.
All paths are resolved to the integration's own static files.
Licenses and third-party notices are in licenses/.
Upstream:
https://github.com/naptha/tesseract.js
https://github.com/naptha/tesseract.js-core
https://github.com/tesseract-ocr/tessdata_fast
