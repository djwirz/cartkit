# The background is one picture of the whole screen (ADR 0021). One run writes both its
# tiles and the screen that places them.
backyard_GENERATED      := screen.bin
backyard_OWN_BACKGROUND := 1

$(BUILD)/backyard/bg.chr: roms/backyard/assets/scene.png tools/png2screen.py tools/png2chr.py | $(BUILD)/backyard
	uv run python tools/png2screen.py $< --chr $@ --screen $(BUILD)/backyard/screen.bin

$(BUILD)/backyard/screen.bin: $(BUILD)/backyard/bg.chr ;
