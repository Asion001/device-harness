## What changed

## Checks
- [ ] `make all` passes locally (ERC, DRC, exports, enclosure, firmware tests and build)
- [ ] `pre-commit run --all-files` passes (includes leak checks)
- [ ] Every new part has `LCSC`, `MPN` and `Datasheet` fields, and `make parts` passes
- [ ] No local paths, personal emails, credentials or image metadata added
- [ ] Non-obvious choices logged in `docs/decisions.md`
