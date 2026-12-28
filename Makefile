# cartkit build. Needs cc65 (ca65, ld65), make and uv. Works with GNU Make 3.81.

# Machine-specific settings (for example MESEN), not committed. See docs/dev-loop.md.
-include local.mk

CA65 ?= ca65
LD65 ?= ld65
# The Mesen executable inside the app bundle. Override in local.mk or the environment.
MESEN ?= /Applications/Mesen.app/Contents/MacOS/Mesen

BUILD := build

# A folder under roms/ with a rom.toml is a ROM, named after the folder (ADR 0018). Nothing
# here lists them.
ROMS := $(patsubst roms/%/rom.toml,%,$(wildcard roms/*/rom.toml))
NES  := $(ROMS:%=$(BUILD)/%.nes)

# Which ROM `make run`, `make watch` and `make gif` use.
ROM ?= cartkit

.PHONY: rom run watch gif site test clean
.DEFAULT_GOAL := rom

rom: $(NES)

# A ROM's own build steps, if it has any, in roms/<name>/rom.mk. It may set:
#   <name>_GENERATED    more files in build/<name>/ that main.s needs
#   <name>_OWN_SPRITES  non-empty if it has its own rule for build/<name>/sprites.chr
#   <name>_OWN_BACKGROUND  the same for build/<name>/bg.chr
#   <name>_GIF          where `make gif` writes (default roms/<name>/site/<name>.gif)
#   <name>_GIF_CMD      the command that records it (default tools/capture_gif.py)
-include $(wildcard roms/*/rom.mk)

# Generated assets (ADR 0006, ADR 0008): PNG -> tiles, TOML -> palette include. Each tile
# sheet is padded to 4096 bytes, one NES pattern table.
define SPRITES_RULE
$(BUILD)/$(1)/sprites.chr: roms/$(1)/assets/sprites.png tools/png2chr.py | $(BUILD)/$(1)
	uv run python tools/png2chr.py $$< -o $$@ --size 4096
endef

define BACKGROUND_RULE
$(BUILD)/$(1)/bg.chr: roms/$(1)/assets/background.png tools/png2chr.py | $(BUILD)/$(1)
	uv run python tools/png2chr.py $$< -o $$@ --size 4096
endef

# The rules every ROM gets; $(1) is its name. $$ delays a $ until make runs the rule.
# -g puts debug info in the object so ld65 can write the .dbg symbol file Mesen loads
# (ADR 0010). --create-dep writes a .d file listing included files, so edits to them
# rebuild. It may not list .incbin files, so the generated files are named as well.
define ROM_RULES
$(BUILD)/$(1):
	mkdir -p $$@

$(BUILD)/$(1)/palette.inc: roms/$(1)/assets/palettes.toml tools/mkpalette.py | $(BUILD)/$(1)
	uv run python tools/mkpalette.py $$< -o $$@

$(BUILD)/$(1)/header.o: shared/header.s | $(BUILD)/$(1)
	$(CA65) -g --create-dep $(BUILD)/$(1)/header.d -o $$@ $$<

$(BUILD)/$(1)/main.o: roms/$(1)/src/main.s $(addprefix $(BUILD)/$(1)/,bg.chr sprites.chr palette.inc $($(1)_GENERATED)) | $(BUILD)/$(1)
	$(CA65) -g -I $(BUILD)/$(1) --bin-include-dir $(BUILD)/$(1) --create-dep $(BUILD)/$(1)/main.d -o $$@ $$<

# Link order: the header first.
$(BUILD)/$(1).nes: $(BUILD)/$(1)/header.o $(BUILD)/$(1)/main.o cfg/nrom.cfg
	$(LD65) -C cfg/nrom.cfg --dbgfile $(BUILD)/$(1).dbg -o $$@ $(BUILD)/$(1)/header.o $(BUILD)/$(1)/main.o

-include $(BUILD)/$(1)/header.d $(BUILD)/$(1)/main.d
endef

$(foreach name,$(ROMS),$(eval $(call ROM_RULES,$(name))))
$(foreach name,$(ROMS),$(if $($(name)_OWN_SPRITES),,$(eval $(call SPRITES_RULE,$(name)))))
$(foreach name,$(ROMS),$(if $($(name)_OWN_BACKGROUND),,$(eval $(call BACKGROUND_RULE,$(name)))))

GIF     = $(or $($(ROM)_GIF),roms/$(ROM)/site/$(ROM).gif)
GIF_CMD = $(or $($(ROM)_GIF_CMD),uv run python tools/capture_gif.py $(BUILD)/$(ROM).nes -o $(GIF))

# Build, then open a ROM (ROM=mow for the second) in a fresh Mesen, replacing the one this started last time
# (tools/runmesen.py, ADR 0010). A Mesen you started by hand is never touched.
run: $(BUILD)/$(ROM).nes
	@uv run python tools/runmesen.py "$(MESEN)" "$(CURDIR)/$<" "$(BUILD)/mesen.pid"

# Rebuild and reload whenever a source, config, asset or tool file changes.
watch:
	uv run watchfiles --target-type command "$(MAKE) run ROM=$(ROM)" shared cfg tools roms

# Re-record one ROM's committed recording, played from the ROM in cynes. The same ROM gives
# the same file; regenerate it after changing the ROM. cartkit's is the README's GIF.
gif: $(BUILD)/$(ROM).nes
	$(GIF_CMD)

# The website, from the manifests and docs/site/ (tools/mksite.py). It needs no ROM.
site:
	rm -rf $(BUILD)/site
	uv run python tools/mksite.py -o $(BUILD)/site

# ruff for the Python, pytest for the ROM files, the tools and headless runs.
test: rom site
	uv run ruff check .
	uv run ruff format --check .
	uv run pytest -q

clean:
	rm -rf $(BUILD)
