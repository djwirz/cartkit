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

# --create-dep writes a .d file listing included files, so edits to them rebuild.
$(BUILD)/%.o: src/%.s | $(BUILD)
	$(CA65) --create-dep $(BUILD)/$*.d -o $@ $<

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
