# cartkit build. Needs cc65 (ca65, ld65), make and uv. Works with GNU Make 3.81.

# Machine-specific settings (for example MESEN), not committed. See docs/dev-loop.md.
-include local.mk

CA65 ?= ca65
LD65 ?= ld65
# The Mesen executable inside the app bundle. Override in local.mk or the environment.
MESEN ?= /Applications/Mesen.app/Contents/MacOS/Mesen

BUILD := build
CARTKIT_ROM := $(BUILD)/cartkit.nes
DBG   := $(BUILD)/cartkit.dbg
# Its source and art are in roms/cartkit/; the header both ROMs use is in shared/ (ADR 0018).
CARTKIT_DIR := roms/cartkit
# Link order: the header first.
OBJ   := $(BUILD)/header.o $(BUILD)/main.o

# The second ROM, a golf course that mows itself (ADR 0011). It shares the tools, the
# linker config and the header with cartkit; its own source and art are in roms/mow/.
MOW_DIR := roms/mow
MOW     := $(BUILD)/mow
MOW_ROM := $(BUILD)/mow.nes
MOW_OBJ := $(MOW)/header.o $(MOW)/main.o
MOW_GENERATED := $(MOW)/bg.chr $(MOW)/sprites.chr $(MOW)/mower.inc $(MOW)/palette.inc $(MOW)/course.inc

# Which ROM `make run` and `make watch` open: cartkit (the first) or mow.
ROM ?= cartkit

.PHONY: rom run watch gif test clean
.DEFAULT_GOAL := rom

rom: $(CARTKIT_ROM) $(MOW_ROM)

$(CARTKIT_ROM): $(OBJ) cfg/nrom.cfg
	$(LD65) -C cfg/nrom.cfg --dbgfile $(DBG) -o $@ $(OBJ)

# Generated assets (ADR 0006, ADR 0008): PNG -> tiles, TOML -> palette include.
# Each tile sheet is padded to 4096 bytes, one NES pattern table.
GENERATED := $(BUILD)/bg.chr $(BUILD)/sprites.chr $(BUILD)/palette.inc

$(BUILD)/bg.chr: $(CARTKIT_DIR)/assets/background.png tools/png2chr.py | $(BUILD)
	uv run python tools/png2chr.py $< -o $@ --size 4096

$(BUILD)/sprites.chr: $(CARTKIT_DIR)/assets/sprites.png tools/png2chr.py | $(BUILD)
	uv run python tools/png2chr.py $< -o $@ --size 4096

$(BUILD)/palette.inc: $(CARTKIT_DIR)/assets/palettes.toml tools/mkpalette.py | $(BUILD)
	uv run python tools/mkpalette.py $< -o $@

# -g puts debug info in the object so ld65 can write the .dbg symbol file Mesen loads
# (ADR 0010). --create-dep writes a .d file listing included files, so edits to them rebuild.
$(BUILD)/header.o: shared/header.s | $(BUILD)
	$(CA65) -g --create-dep $(BUILD)/header.d -o $@ $<

$(BUILD)/main.o: $(CARTKIT_DIR)/src/main.s | $(BUILD)
	$(CA65) -g -I $(BUILD) --bin-include-dir $(BUILD) --create-dep $(BUILD)/main.d -o $@ $<

# main.s pulls in the generated tiles and palette; the .d file may not list .incbin
# files, so name them here to be sure edits to the art rebuild the ROM.
$(BUILD)/main.o: $(GENERATED)

$(BUILD) $(MOW):
	mkdir -p $@

$(MOW_ROM): $(MOW_OBJ) cfg/nrom.cfg
	$(LD65) -C cfg/nrom.cfg --dbgfile $(BUILD)/mow.dbg -o $@ $(MOW_OBJ)

$(MOW)/bg.chr: $(MOW_DIR)/assets/background.png tools/png2chr.py | $(MOW)
	uv run python tools/png2chr.py $< -o $@ --size 4096

# One run writes both the sprite tiles and the tables that place them.
$(MOW)/sprites.chr: $(MOW_DIR)/assets/mower.png $(MOW_DIR)/assets/sprites.png tools/mkmower.py tools/png2chr.py | $(MOW)
	uv run python tools/mkmower.py $(MOW_DIR)/assets/mower.png $(MOW_DIR)/assets/sprites.png --chr $(MOW)/sprites.chr --inc $(MOW)/mower.inc

$(MOW)/mower.inc: $(MOW)/sprites.chr ;

$(MOW)/palette.inc: $(MOW_DIR)/assets/palettes.toml tools/mkpalette.py | $(MOW)
	uv run python tools/mkpalette.py $< -o $@

# The golf hole: a text drawing -> tile map, palette areas and route (ADR 0013).
MOW_DRAWINGS := $(addprefix $(MOW_DIR)/assets/,course.txt tee.txt fairway.txt green.txt)
$(MOW)/course.inc: $(MOW_DRAWINGS) $(MOW_DIR)/assets/mower.png tools/mkcourse.py tools/mkmower.py | $(MOW)
	uv run python tools/mkcourse.py $< --tee $(MOW_DIR)/assets/tee.txt --fairway $(MOW_DIR)/assets/fairway.txt --green $(MOW_DIR)/assets/green.txt -o $@

$(MOW)/header.o: shared/header.s | $(MOW)
	$(CA65) -g --create-dep $(MOW)/header.d -o $@ $<

$(MOW)/main.o: $(MOW_DIR)/src/main.s $(MOW_GENERATED) | $(MOW)
	$(CA65) -g -I $(MOW) --bin-include-dir $(MOW) --create-dep $(MOW)/main.d -o $@ $<

# Build, then open a ROM (ROM=mow for the second) in a fresh Mesen, replacing the one this started last time
# (tools/runmesen.py, ADR 0010). A Mesen you started by hand is never touched.
run: $(BUILD)/$(ROM).nes
	@uv run python tools/runmesen.py "$(MESEN)" "$(CURDIR)/$<" "$(BUILD)/mesen.pid"

# Rebuild and reload whenever a source, config, asset or tool file changes.
watch:
	uv run watchfiles --target-type command "$(MAKE) run ROM=$(ROM)" shared cfg tools roms

# The README's animated GIF, played from the ROM by tools/capture_gif.py in cynes. The
# same ROM gives the same file; the GIF is committed, regenerate it after changing the ROM.
gif: rom
	uv run python tools/capture_gif.py $(CARTKIT_ROM) -o docs/ship.gif

# ruff for the Python, pytest for the ROM file (and later the tools and headless runs).
test: rom
	uv run ruff check .
	uv run ruff format --check .
	uv run pytest -q

clean:
	rm -rf $(BUILD)

-include $(OBJ:.o=.d) $(MOW_OBJ:.o=.d)
