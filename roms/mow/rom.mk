# Build steps only mow has: the mower's sprites and the golf course.
MOW        := $(BUILD)/mow
MOW_ASSETS := roms/mow/assets

mow_GENERATED   := mower.inc course.inc
mow_OWN_SPRITES := 1
# Its recording is a whole round with the two other pictures, not scripted button presses.
mow_GIF     := docs/site/mow.gif
mow_GIF_CMD := uv run python tools/capture_mow_site.py $(BUILD)/mow.nes -o docs/site

# One run writes both the sprite tiles and the tables that place them.
$(MOW)/sprites.chr: $(MOW_ASSETS)/mower.png $(MOW_ASSETS)/sprites.png tools/mkmower.py tools/png2chr.py | $(MOW)
	uv run python tools/mkmower.py $(MOW_ASSETS)/mower.png $(MOW_ASSETS)/sprites.png --chr $(MOW)/sprites.chr --inc $(MOW)/mower.inc

$(MOW)/mower.inc: $(MOW)/sprites.chr ;

# The golf hole: a text drawing -> tile map, palette areas and route (ADR 0013).
MOW_DRAWINGS := $(addprefix $(MOW_ASSETS)/,course.txt tee.txt fairway.txt green.txt)
$(MOW)/course.inc: $(MOW_DRAWINGS) $(MOW_ASSETS)/mower.png tools/mkcourse.py tools/mkmower.py | $(MOW)
	uv run python tools/mkcourse.py $< --tee $(MOW_ASSETS)/tee.txt --fairway $(MOW_ASSETS)/fairway.txt --green $(MOW_ASSETS)/green.txt -o $@
