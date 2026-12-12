# <sub><sub>✨</sub></sub>🔐<sup>✨</sup> [Cryptic](https://the-human-guy.github.io/cryptic)

**Encrypt, Decrypt, and Edit Files in your browser**

## How it works

Cryptic is entirely client-side, it utilizes [Web Crypto API](https://developer.mozilla.org/en-US/docs/Web/API/Web_Crypto_API) and [OpenPGP.js](https://openpgpjs.org/)<sup>(by Proton Mail)</sup> to perform encryption within your browser, on your own computer without sending anything to a server

Currently it allows the following encryption modes:

- AES-CBC
- AES-GCM
- PGP

[How to choose AES mode](https://stackoverflow.com/questions/1220751/how-to-choose-an-aes-encryption-mode-cbc-ecb-ctr-ocb-cfb)

- **AES-GCM** encrypts *and* authenticates: a wrong passphrase or any modification of the file is detected.
- **AES-CBC** only encrypts, as the standard prescribes: modifications are not detected, and a wrong
  passphrase is usually (not always) caught by the padding check.
- **PGP** files are standard binary OpenPGP messages, usable with GnuPG and other OpenPGP tools.

## AES file format

Encrypted files use only standard building blocks, so they can be decrypted with other tools.
The key is derived with PBKDF2-HMAC-SHA256 (600,000 iterations) from the passphrase.

| Offset | Size | Field |
| --- | --- | --- |
| 0 | 7 | magic `CRYPTIC` (ASCII) |
| 7 | 1 | format version (`1`) |
| 8 | 1 | algorithm: `1` = AES-256-GCM, `2` = AES-256-CBC |
| 9 | 4 | PBKDF2 iterations (uint32, big-endian) |
| 13 | 16 | PBKDF2 salt |
| 29 | 12 (GCM) / 16 (CBC) | IV |
| 41 / 45 | rest | ciphertext — GCM: followed by the 16-byte tag; CBC: PKCS#7 padded |

With GCM, the 13 header bytes are authenticated as *additional data* (AAD).
Files from older versions have no header (salt + IV + ciphertext, 250,000 iterations); they can still be decrypted.

Decrypting a CBC file with the OpenSSL 3 command line:

```bash
f=enc-notes.txt; pass='my passphrase'
hex() { od -An -tx1 -v -j "$1" -N "$2" "$f" | tr -d ' \n'; }
salt=$(hex 13 16); iv=$(hex 29 16); iter=$((16#$(hex 9 4)))
key=$(openssl kdf -keylen 32 -kdfopt digest:SHA256 -kdfopt "pass:$pass" \
  -kdfopt "hexsalt:$salt" -kdfopt "iter:$iter" PBKDF2 | tr -d ':')
tail -c +46 "$f" | openssl enc -d -aes-256-cbc -K "$key" -iv "$iv"
```

GCM is not supported by `openssl enc`; in Python (`pycryptodome`), see `decrypt_file` in
[tests/utils.py](tests/utils.py).

## How to run locally

Clone this repo, then:
`bash ./host-web.sh` and open http://localhost:8000

There is no build step: the JSX sources in `js/` are transpiled in the browser by
[Babel standalone](https://babeljs.io/docs/babel-standalone), running inside a service worker
(`service-worker.js`). `boot.js` registers the service worker and then loads `js/main.js`.

## Dependencies

All third-party libraries are pinned and vendored in `vendor/` (nothing is loaded from a CDN):

| Library | Version |
| --- | --- |
| React / ReactDOM (UMD) | 18.3.1 |
| @babel/standalone | 7.29.17 |
| OpenPGP.js | 6.3.3 |
| classless.css + themes | snapshot of classless.de, Dec 2024 |

To update, change the versions in `scripts/vendor-deps.sh` and run `bash ./scripts/vendor-deps.sh`
(it verifies the npm registry's sha512 integrity hash of every package).

> Do not load Babel unpinned: Babel 8 defaults the React preset to the automatic JSX runtime
> (`import ... from "react/jsx-runtime"`), which broke the app in 2026. The service worker also sets
> `runtime: 'classic'` explicitly.

## Todo

- AES-CTR
- PGP: allow users to choose type (ecc) and openpgp.enums.curve
- More editor & preview modes

## Pre-commit version bump
`cp ./pre-commit ./.git/hooks/pre-commit && chmod +x ./.git/hooks/pre-commit`

## How to run tests locally

The tests are end-to-end tests with [Playwright](https://playwright.dev/python/) and pytest.
They start a local web server automatically.

```
python3 -m venv .venv
source .venv/bin/activate        # fish: source .venv/bin/activate.fish
pip install -r requirements.txt
playwright install chromium
pytest tests/
```

Options:

- `pytest tests/ --headed` to watch the browser, `-k pgp` to run a subset
- `pytest tests/ --base-url https://the-human-guy.github.io/cryptic/` to test a running instance instead of a local server (or set `PYTEST_BASE_URL`)
- `CHROMIUM_EXECUTABLE=/path/to/chrome pytest tests/` to use an already installed Chromium

## About

Cryptic is a small experiment in three things: rapid prototyping with classless CSS,
running React without a build step by transpiling it on the fly in the browser,
and learning how encryption algorithms work and differ.

Along the way it became a handy little tool: encrypt, decrypt and edit files and notes
right in your browser, with nothing ever leaving your computer.
