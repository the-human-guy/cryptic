# <sub><sub>✨</sub></sub>🔐<sup>✨</sup> [Cryptic](https://the-human-guy.github.io/cryptic)

**Encrypt, Decrypt, and Edit Files in your browser**

## How it works

Cryptic is entirely client-side, it utilizes [Web Crypto API](https://developer.mozilla.org/en-US/docs/Web/API/Web_Crypto_API) and [OpenPGP.js](https://openpgpjs.org/)<sup>(by Proton Mail)</sup> to perform encryption within your browser, on your own computer without sending anything to a server

Currently it allows the following encryption modes:

- AES-CBC
- AES-GCM
- PGP

[How to choose AES mode](https://stackoverflow.com/questions/1220751/how-to-choose-an-aes-encryption-mode-cbc-ecb-ctr-ocb-cfb)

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

- Cover with tests
- AES-CTR
- PGP: allow users to choose type (ecc) and openpgp.enums.curve
- More editor & preview modes

## Pre-commit version bump
`cp ./pre-commit ./.git/hooks/pre-commit && chmod +x ./.git/hooks/pre-commit`

## How to run tests locally
```
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium
pytest tests/
```

Fish shell:

```
python3 -m venv .venv
source .venv/bin/activate.fish
pip install -r requirements.txt
playwright install chromium
pytest tests/
```
