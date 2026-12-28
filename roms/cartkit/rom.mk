# The README shows this GIF, so it stays in docs/ (docs/roms-spec.md section 1).
cartkit_GIF := docs/ship.gif
# At 1x: the loop is long, and the page and the README stretch the picture anyway.
cartkit_GIF_CMD := uv run python tools/capture_gif.py $(BUILD)/cartkit.nes -o docs/ship.gif --scale 1

# The background is one picture of the whole screen (ADR 0019), not a sheet of tiles. One
# run writes both its tiles and the screen that places them.
cartkit_GENERATED      := screen.bin
cartkit_OWN_BACKGROUND := 1

$(BUILD)/cartkit/bg.chr: roms/cartkit/assets/scene.png tools/png2screen.py tools/png2chr.py | $(BUILD)/cartkit
	uv run python tools/png2screen.py $< --chr $@ --screen $(BUILD)/cartkit/screen.bin

$(BUILD)/cartkit/screen.bin: $(BUILD)/cartkit/bg.chr ;
