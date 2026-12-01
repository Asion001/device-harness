# Contributing

Thanks for helping. This repo is a template, so changes should help any device, not one board.

## Setup
```sh
pip install -r mechanical/requirements.txt platformio pre-commit
pre-commit install          # runs leak checks and cross-checks on every commit
```
KiCad 9 is needed for `make erc/drc/export` (or Docker, which the scripts use automatically).

## Before opening a PR
- `make all` and `pre-commit run --all-files` pass.
- Commit with your GitHub noreply email (Settings > Emails > Keep my email address private).
- Strip image metadata: `exiftool -all= image.jpg`.
- Put firmware credentials in `firmware/include/secrets.h` (git-ignored), never in tracked files.

## Style
- Scripts are POSIX shell or Python 3 standard library where possible.
- Every check must also run in CI, using the same script.
