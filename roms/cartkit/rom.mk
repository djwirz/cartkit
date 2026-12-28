# The README shows this GIF, so it stays in docs/ (docs/roms-spec.md section 1).
cartkit_GIF := docs/ship.gif

# The background is one picture of the whole screen (ADR 0019), not a sheet of tiles. One
# run writes both its tiles and the screen that places them.
cartkit_GENERATED      := screen.bin
cartkit_OWN_BACKGROUND := 1

$(BUILD)/cartkit/bg.chr: roms/cartkit/assets/scene.png tools/png2screen.py tools/png2chr.py | $(BUILD)/cartkit
	uv run python tools/png2screen.py $< --chr $@ --screen $(BUILD)/cartkit/screen.bin

$(BUILD)/cartkit/screen.bin: $(BUILD)/cartkit/bg.chr ;
