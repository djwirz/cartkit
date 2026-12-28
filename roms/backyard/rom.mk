# The background is one picture of the whole screen (ADR 0021). One run writes both its
# tiles and the screen that places them.
backyard_GENERATED      := screen.bin
backyard_OWN_BACKGROUND := 1

$(BUILD)/backyard/bg.chr: roms/backyard/assets/scene.png tools/png2screen.py tools/png2chr.py | $(BUILD)/backyard
	uv run python tools/png2screen.py $< --chr $@ --screen $(BUILD)/backyard/screen.bin

$(BUILD)/backyard/screen.bin: $(BUILD)/backyard/bg.chr ;

# The yard looks the same again every 128 frames (the smoke puffs are that far apart and
# the fire's flicker divides it), so recording that many loops without a jump.
backyard_GIF_CMD := uv run python tools/capture_gif.py $(BUILD)/backyard.nes \
	-o roms/backyard/site/backyard.gif --frames 128
