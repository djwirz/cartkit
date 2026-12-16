# cartkit build. Needs cc65 (ca65, ld65), make and uv. Works with GNU Make 3.81.

CA65 ?= ca65
LD65 ?= ld65

BUILD := build
ROM   := $(BUILD)/cartkit.nes
SRC   := $(wildcard src/*.s)
OBJ   := $(patsubst src/%.s,$(BUILD)/%.o,$(SRC))

.PHONY: rom test clean
.DEFAULT_GOAL := rom

rom: $(ROM)

$(ROM): $(OBJ) cfg/nrom.cfg
	$(LD65) -C cfg/nrom.cfg -o $@ $(OBJ)

# Generated assets (ADR 0006, ADR 0008): PNG -> tiles, TOML -> palette include.
# Each tile sheet is padded to 4096 bytes, one NES pattern table.
GENERATED := $(BUILD)/bg.chr $(BUILD)/sprites.chr $(BUILD)/palette.inc

$(BUILD)/bg.chr: assets/background.png tools/png2chr.py | $(BUILD)
	uv run python tools/png2chr.py $< -o $@ --size 4096

$(BUILD)/sprites.chr: assets/sprites.png tools/png2chr.py | $(BUILD)
	uv run python tools/png2chr.py $< -o $@ --size 4096

$(BUILD)/palette.inc: assets/palettes.toml tools/mkpalette.py | $(BUILD)
	uv run python tools/mkpalette.py $< -o $@

# --create-dep writes a .d file listing included files, so edits to them rebuild.
$(BUILD)/%.o: src/%.s | $(BUILD)
	$(CA65) -I $(BUILD) --bin-include-dir $(BUILD) --create-dep $(BUILD)/$*.d -o $@ $<

# main.s pulls in the generated tiles and palette; the .d file may not list .incbin
# files, so name them here to be sure edits to the art rebuild the ROM.
$(BUILD)/main.o: $(GENERATED)

$(BUILD):
	mkdir -p $(BUILD)

# ruff for the Python, pytest for the ROM file (and later the tools and headless runs).
test: rom
	uv run ruff check .
	uv run ruff format --check .
	uv run pytest -q

clean:
	rm -rf $(BUILD)

-include $(OBJ:.o=.d)
