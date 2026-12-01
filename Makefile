.PHONY: check erc drc export clean
check: ; ./scripts/check.sh
erc: ; ./scripts/erc.sh
drc: ; ./scripts/drc.sh
export: ; ./scripts/export.sh
clean: ; rm -rf output/* && touch output/.gitkeep

.PHONY: mech fw fw-test all
mech: ; python3 mechanical/enclosure.py
fw-test: ; cd firmware && pio test -e native
fw: ; cd firmware && pio run
all: check mech fw-test fw
	python3 scripts/check_pins.py
	python3 scripts/check_mech.py
