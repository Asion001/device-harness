.PHONY: check erc drc export clean
check: ; ./scripts/check.sh
erc: ; ./scripts/erc.sh
drc: ; ./scripts/drc.sh
export: ; ./scripts/export.sh
clean: ; rm -rf output/* && touch output/.gitkeep

.PHONY: mech fw fw-test sim all preview
sim: ; python3 scripts/sim.py
mech: ; python3 mechanical/enclosure.py
preview: ; python3 scripts/preview.py
fw-test: ; cd firmware && pio test -e native
fw: ; cd firmware && pio run
all: conflicts leaks parts check sim mech fw-test fw
	python3 scripts/check_pins.py
	python3 scripts/check_mech.py

.PHONY: conflicts
conflicts: ; python3 scripts/check_conflicts.py

.PHONY: leaks
leaks:
	python3 scripts/check_leaks.py
	gitleaks git . --config .gitleaks.toml --redact || docker run --rm -v "$$PWD:/repo" ghcr.io/gitleaks/gitleaks:v8.24.2 git /repo --config /repo/.gitleaks.toml --redact

.PHONY: parts datasheets
parts: ; python3 scripts/check_parts.py --online --report docs/parts.md --images docs/parts
datasheets: ; python3 scripts/fetch_datasheets.py
