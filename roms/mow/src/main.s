; mow: a person with a mower works round an island golf hole with nobody at the
; controls. A round starts on the overview of the hole. For the tee, the fairway and the
; green in turn it wipes to a close view, mows it, and wipes back to the overview, which
; shows what has been cut; from there the small mower walks on to the next section. The finished hole holds for a while, the grass grows back a few
; tiles at a time, and it starts again, forever.
; docs/mow-spec.md.
;
; The frame loop is the one from ADR 0009: the NMI handler (fired by the PPU when
; vertical blank starts) does the PPU work, the main loop does the thinking. New here is
; the tile queue (ADR 0012): the background can only be changed during vertical blank,
; so the main loop writes down which tiles to change and the NMI handler changes them.
;
; Hardware registers used (see docs/mow-spec.md section 4 for sources):
;   PPUCTRL   $2000  bit 7 = NMI at vblank, bit 3 = sprite tiles from table 1,
;                    bit 2 = PPUDATA moves down a column (32) instead of along (1)
;   PPUMASK   $2001  what to draw
;   PPUSTATUS $2002  bit 7 = "in vertical blank" (cleared when read)
;   OAMADDR   $2003  where in sprite memory the next write goes
;   PPUSCROLL $2005  scroll position (X then Y)
;   PPUADDR   $2006  video memory address (high byte then low byte)
;   PPUDATA   $2007  read/write the byte at that address
;   DMC_FREQ  $4010  bit 7 = sample channel IRQ enable
;   OAMDMA    $4014  write page N: copies CPU $NN00-$NNFF into sprite memory
;   APU_FRAME $4017  bit 6 = 1 inhibits the sound frame IRQ
; The controller ($4016) is never read: nobody drives this ROM.

PPUCTRL   = $2000
PPUMASK   = $2001
PPUSTATUS = $2002
OAMADDR   = $2003
PPUSCROLL = $2005
PPUADDR   = $2006
PPUDATA   = $2007
DMC_FREQ  = $4010
OAMDMA    = $4014
APU_FRAME = $4017

PPUCTRL_RUN  = %10001000    ; NMI on; sprites from pattern table 1; background from 0
PPUCTRL_DOWN = %00000100    ; added while writing a column
PPUMASK_SHOW = %00011110    ; show background and sprites, including the leftmost 8 px

; The hole itself is drawn in roms/mow/assets/course.txt and turned into course.inc by
; tools/mkcourse.py (ADR 0013): the tile map, the palette areas, the route, the flag.
; Tile numbers 1-10 are uncut grass: fairway, then green, each a full tile and four
; rounded corners. The same ten follow twice more, cut light and cut dark, so cutting a
; tile adds 10 or 20 whichever grass it is (ADR 0015).
UNCUT_FIRST = 1
UNCUT_END   = 11            ; one past the last tile that can be mowed
TONE_LIGHT  = 10            ; added to an uncut tile to cut it light
TONE_DARK   = 20            ; or dark

ROWS = 30                   ; rows of tiles on the screen
LANE_TILES = 4              ; what the big mower cuts
LANE_HALF  = 16             ; pixels from its centre to the left edge of that
FLAG_TILE = 1               ; the flag's two sprites: tiles 1 and 2
MARKER_TILE = 3             ; a tee marker

; The mower's position is the centre of its deck, in pixels. It is 16 bits wide (a high
; byte of 1 means "256 and more", $FF means "negative") so that the mower can be wholly
; off any side of the screen.

; The views (`view`). Each close view has its own map and route, in the tables at the end,
; and is one section of a round: section n is view n + 1.
OVERVIEW = 0
TEE      = 1
FAIRWAY  = 2
GREEN    = 3
SECTIONS = 3

; The wipe: the new screen is written over the old one a strip of two tile columns at a
; time, behind the mower, which crosses at this height (ADR 0017).
WIPE_Y      = 120
WIPE_FROM   = 256 - 48      ; low byte of x = -48
WIPE_TO     = 48            ; low byte of x = 304
WIPE_SPEED  = 2             ; pixels a frame
STRIPS      = 16
STRIP_BYTES = 68            ; 2 columns of 30 tiles, then 8 attribute bytes

; Frames per tick. Everything but the wipe moves on this one clock: a tick drives the mower
; one pixel, counts down a hold, or half grows a tile back. 8 keeps a round under ten
; minutes at about 60 frames a second. It lives in RAM (`pace`) so that tests can speed it up.
PACE = 8

; Legs of the route: a direction and a length in pixels.
END   = 0
UP    = 1                   ; `heading` holds one of these, less 1
DOWN  = 2
RIGHT = 3
LEFT  = 4
UP_RIGHT  = 5
DOWN_LEFT = 6
TRAVEL_BIT = %10000000      ; set on a leg that drives without cutting

; What the ROM is doing (`state`).
MOWING  = 0
HOLDING = 1                 ; the finished stripes are left to be looked at
GROWING = 2                 ; the grass comes back
PAUSED  = 3                 ; the overview, before the round starts
WIPING  = 4                 ; changing view
WALKING = 5                 ; across the overview to the next section
FALLING = 6                 ; the finished hole, one step darker
NIGHT   = 7                 ; the finished hole by night
DAWNING = 8                 ; grown back, one step short of day

HOLD_TICKS    = 112         ; the finished hole by day: about 15 seconds
NIGHT_TICKS   = 112         ; and by night
DIM_TICKS     = 4           ; the darker step between them: about half a second
SECTION_TICKS = 38          ; a finished close view: about five seconds
PAUSE_TICKS   = 38          ; the overview at the start of a round
STAND_TICKS   = 15          ; about two seconds standing there before a walk

; The regrowth order comes from a 10-bit linear feedback shift register (LFSR): shift
; right, and if a 1 fell out, flip the bits in this mask. Starting from 1 it passes
; through every number 1-1023 exactly once, in a scattered order, then returns to 1.
LFSR_MASK_HI = $02          ; the mask is $240 (bits 9 and 6)
LFSR_MASK_LO = $40

FLIP_V = %10000000          ; sprite attribute bit 7: draw upside down

QUEUE_MAX = 16              ; tile writes per frame (ADR 0012)

.segment "ZEROPAGE"
nmi_flag:    .res 1         ; set by the NMI handler, cleared by the main loop
queue_ready: .res 1         ; set by the main loop when the queue is complete
queue_len:   .res 1         ; bytes used in `queue` (3 per tile)
queue_peak:  .res 1         ; most bytes ever queued for one frame (read by tests)
pace:        .res 1         ; frames per pixel
tick:        .res 1         ; frames left until the next pixel
mower_x:     .res 1
mower_y:     .res 1
mower_x_hi:  .res 1
mower_y_hi:  .res 1
heading:     .res 1         ; direction - 1: which way the sprites face and the stripe tone
leg:         .res 1         ; offset of the current leg in `route`
leg_left:    .res 1         ; pixels left in this leg
state:       .res 1         ; MOWING, HOLDING or GROWING
hold_left:   .res 1         ; ticks of the hold still to go
lfsr_lo:     .res 1         ; regrowth sequence
lfsr_hi:     .res 1
tile_hi:     .res 1         ; video memory address being built
tile_lo:     .res 1
pointer:     .res 2         ; an address in the course map
tone:        .res 1         ; TONE_LIGHT or TONE_DARK, for the row being cut
walk:        .res 1         ; counts pixels driven; bit 3 picks the walking step
odometer:    .res 2         ; pixels driven this mow, for the green's tile writes
event:       .res 2         ; address of the next one in `green_events`
grow_beat:   .res 1         ; a tile grows back on every other tick
view:        .res 1         ; what is on screen: the overview, or a view being mowed
section:     .res 1         ; 0-2: sections of this round already done
next_view:   .res 1         ; during a wipe, what is replacing it
shown:       .res 2         ; address of the screen data on show
next_screen: .res 2         ; and of the one wiping over it
map:         .res 2         ; the uncut map of `view`: says what is grass
route_ptr:   .res 2         ; the route of `view`
old_pointer: .res 2         ; attribute bytes of the screen being wiped away
frames_base: .res 1         ; 0, or CLOSE_FRAMES for the double-size mower
strip:       .res 1         ; strips of the wipe built so far
strip_ready: .res 1         ; set by the main loop when `strip_buf` is complete
strip_col:   .res 1         ; its left tile column
strip_attr:  .res 1         ; low byte of the address of its first attribute byte
count:       .res 1         ; loop counter
temp:        .res 1
temp_hi:     .res 1
colours:     .res 2         ; address of the background palettes to show
colours_ready: .res 1       ; set by the main loop to have the NMI handler write them

; The mower's sprite lists (tools/mkmower.py). Included up here so that the assembler
; knows MOWER_SPRITES before it is used.
.segment "RODATA"
.include "mower.inc"
EXTRA_SLOT = MOWER_SPRITES * 4  ; flag and markers follow the mower in the sprite table
EXTRAS = 6

.segment "OAM"
oam:   .res 256             ; shadow sprite table at $0200

.segment "BSS"
queue: .res QUEUE_MAX * 3   ; entries of: address high, address low, tile number
strip_buf: .res STRIP_BYTES

.segment "CODE"

reset:
    sei                     ; ignore maskable IRQs
    cld
    ldx #$40
    stx APU_FRAME
    ldx #$FF
    txs                     ; stack at $0100-$01FF
    inx                     ; X = 0
    stx PPUCTRL             ; NMI off
    stx PPUMASK             ; rendering off, so video memory can be written freely
    stx DMC_FREQ

    bit PPUSTATUS
@vblank1:
    bit PPUSTATUS
    bpl @vblank1            ; wait for the PPU to warm up: first vertical blank

    lda #0
    tax
@clear:                     ; clear the 2 KiB of CPU RAM
    sta $0000,x
    sta $0100,x
    sta $0200,x
    sta $0300,x
    sta $0400,x
    sta $0500,x
    sta $0600,x
    sta $0700,x
    inx
    bne @clear

@vblank2:
    bit PPUSTATUS
    bpl @vblank2            ; second vertical blank: the PPU is ready

    lda #$3F                ; palette memory is at $3F00
    sta PPUADDR
    lda #$00
    sta PPUADDR
    ldx #0
@palette:
    lda palette,x
    sta PPUDATA
    inx
    cpx #32
    bne @palette

    ; Copy the overview into the first nametable: 960 tile numbers then the 64 attribute
    ; bytes, 4 pages from $2000. Later screens are wiped over it, strip by strip.
    lda #<course_map
    sta pointer
    lda #>course_map
    sta pointer+1
    lda #$20
    sta PPUADDR
    lda #$00
    sta PPUADDR
    tay
    ldx #4
@copy:
    lda (pointer),y
    sta PPUDATA
    iny
    bne @copy
    inc pointer+1
    dex
    bne @copy

    lda #$FF                ; park all 64 sprites off screen
    ldx #0
@hide:
    sta oam,x
    inx
    bne @hide

    lda #1                  ; 256 and more: the mower starts below the screen
    sta mower_y_hi
    jsr start_pause
    lda #PACE
    sta pace
    sta tick
    jsr place_sprites

    lda #$00
    sta PPUADDR
    sta PPUADDR
    sta PPUSCROLL
    sta PPUSCROLL

    bit PPUSTATUS
@vblank3:
    bit PPUSTATUS
    bpl @vblank3            ; turn the picture on at the top of a frame
    lda #PPUCTRL_RUN
    sta PPUCTRL             ; NMI on
    lda #PPUMASK_SHOW
    sta PPUMASK             ; rendering on

main_loop:
@wait:
    lda nmi_flag
    beq @wait               ; one trip round this loop per frame
    lda #0
    sta nmi_flag
    jsr drive
    jsr place_sprites
    jmp main_loop

; Puts every value a mow uses back to its starting point, for the close view in `view`.
; The tables have no entry for the overview (0), hence the "- 1".
start_mow:
    ldx view
    lda view_x-1,x
    sta mower_x
    lda view_y_lo-1,x
    sta mower_y
    lda view_y_hi-1,x
    sta mower_y_hi
    lda #CLOSE_FRAMES
    sta frames_base
    txa
    asl a                   ; the address tables hold two bytes a view
    tax
    lda view_map-2,x
    sta map
    lda view_map-1,x
    sta map+1
    lda view_route-2,x
    sta route_ptr
    lda view_route-1,x
    sta route_ptr+1
    lda view_events-2,x
    sta event
    lda view_events-1,x
    sta event+1
    lda #UP - 1
    sta heading
    lda #0
    sta mower_x_hi
    sta odometer
    sta odometer+1
    sta leg
    ldy #1
    lda (route_ptr),y
    sta leg_left
    lda #MOWING
    sta state
    rts

; The start of a round: the overview, uncut, with nobody on it.
start_pause:
    lda #OVERVIEW
    sta view
    sta section
    lda #<course_map
    sta shown
    lda #>course_map
    sta shown+1
    lda #PAUSED
    sta state
    lda #PAUSE_TICKS
    sta hold_left
    rts

; Puts the small mower on the section just mowed, ready to walk to the next one. A walk
; is a route like any other, with every leg travelling, so nothing is cut.
start_walk:
    ldx section             ; 1 or 2; the tables start at 1
    lda walk_x-1,x
    sta mower_x
    lda walk_y-1,x
    sta mower_y
    txa
    asl a
    tax
    lda walk_routes-2,x
    sta route_ptr
    lda walk_routes-1,x
    sta route_ptr+1
    lda #<no_events
    sta event
    lda #>no_events
    sta event+1
    lda #UP - 1
    sta heading
    lda #0
    sta frames_base         ; the small drawings
    sta mower_x_hi
    sta mower_y_hi
    sta leg
    ldy #1
    lda (route_ptr),y
    sta leg_left
    rts

; Called once a frame. A wipe moves every frame; everything else moves once every `pace`
; frames: drive, hold, grow or wait, depending on `state`. A walk is twice as brisk.
drive:
    lda state
    cmp #WIPING
    bne @ticked
    jmp wipe
@ticked:
    dec tick
    beq @due
    rts
@due:
    lda pace
    ldx state
    cpx #WALKING
    bne @reload
    lsr a
    bne @reload
    lda #1                  ; `pace` 1, as tests set it, cannot be halved
@reload:
    sta tick
    lda state
    cmp #MOWING
    beq @mow
    cmp #WALKING
    beq @mow
    cmp #HOLDING
    bne @not_holding
    jmp hold                ; too far away for a branch, which reaches 127 bytes
@not_holding:
    cmp #GROWING
    bne @paused
    jmp grow
@paused:
    cmp #PAUSED
    bne @lit
    jmp pause
@lit:
    jmp light               ; FALLING, NIGHT or DAWNING
@mow:

    ; Mowing: move one pixel along the route, and queue any tiles just reached.
    ldy leg
    lda (route_ptr),y       ; this leg's direction
    and #<~TRAVEL_BIT
    tax
    dex
    stx heading             ; 0-5: it picks the step and the picture
    lda step_x,x            ; -1 is $FF: take 1 from the high byte, then add 255
    bpl @x
    dec mower_x_hi
@x:
    clc
    adc mower_x
    sta mower_x
    bcc @y_step
    inc mower_x_hi
@y_step:
    lda step_y,x            ; larger Y is lower on the screen
    bpl @y
    dec mower_y_hi
@y:
    clc
    adc mower_y
    sta mower_y
    bcc @moved
    inc mower_y_hi
@moved:
    inc walk

    lda (route_ptr),y
    bmi @events             ; bit 7 set: travelling, so no row is cut
    lda mower_y             ; a cutting leg goes straight up or down
    and #7
    cpx #UP - 1
    beq @up
    cmp #0
    beq @cut                ; just entered the top line of a tile row
    bne @events
@up:
    cmp #7
    bne @events             ; not yet on the bottom line of a tile row
@cut:
    jsr cut_row
@events:
    jsr play_events

    dec leg_left
    bne @done
    ldy leg
    iny                     ; next leg: each is two bytes
    iny
    sty leg
    lda (route_ptr),y
    beq @finish             ; END
    iny
    lda (route_ptr),y
    sta leg_left
@done:
    rts
@finish:
    lda state
    cmp #WALKING
    bne @mowed
    jmp to_section          ; arrived: wipe to the close view
@mowed:
    lda #HOLDING
    sta state
    lda #SECTION_TICKS
    sta hold_left
    rts

pause:
    dec hold_left
    bne @done
    lda section
    beq to_section          ; the tee is wiped to from the start; the others walked to
    lda #WALKING
    sta state
@done:
    rts

; Wipes to the close view of the next section.
to_section:
    ldx section
    inx
    txa
    pha
    asl a
    tax
    lda view_map-2,x
    sta next_screen
    lda view_map-1,x
    sta next_screen+1
    pla
    jmp start_wipe

; Begins a wipe to the view in A, whose screen data `next_screen` points at.
start_wipe:
    sta next_view
    lda #WIPING
    sta state
    lda #0
    sta strip
    sta mower_y_hi
    lda #WIPE_Y
    sta mower_y
    lda #WIPE_FROM
    sta mower_x
    lda #$FF
    sta mower_x_hi
    lda #RIGHT - 1
    sta heading
    lda #CLOSE_FRAMES
    sta frames_base
    rts

; One frame of the wipe: move the mower, and once it is over a strip, build that strip.
wipe:
    lda mower_x
    clc
    adc #WIPE_SPEED
    sta mower_x
    bcc @walk
    inc mower_x_hi
@walk:
    inc walk
    inc walk
    lda strip
    cmp #STRIPS
    bcs @moved
    ; Strip n is due once the mower's centre has passed its right edge, (n + 1) * 16.
    ; The last edge is 256, which needs the second byte.
    clc
    adc #1
    ldx #0
    stx temp_hi
    asl a
    asl a
    asl a
    asl a
    rol temp_hi             ; the bit that fell out of the last shift
    sta temp
    lda mower_x             ; 16-bit x - edge: negative means not there yet
    sec
    sbc temp
    lda mower_x_hi
    sbc temp_hi
    bmi @moved
    jsr build_strip
    inc strip
@moved:
    lda mower_x_hi
    cmp #1
    bne @done
    lda mower_x
    cmp #WIPE_TO
    bcc @done
    lda next_screen         ; all across: the new view is what is on show
    sta shown
    lda next_screen+1
    sta shown+1
    lda next_view
    sta view
    cmp #OVERVIEW
    beq @overview
    jmp start_mow
@overview:
    inc section
    lda section
    cmp #SECTIONS
    beq @finished
    jsr start_walk          ; the mower stands on the section it has just mowed
    lda #PAUSED
    sta state
    lda #STAND_TICKS
    sta hold_left
    rts
@finished:
    lda #1                  ; nobody on the finished hole: put the mower below the screen
    sta mower_y_hi
    lda #HOLDING
    sta state
    lda #HOLD_TICKS
    sta hold_left
@done:
    rts

; Fills `strip_buf` with strip number `strip` of the next screen.
build_strip:
    lda strip
    asl a
    sta strip_col
    lda strip
    lsr a                   ; an attribute byte is 4 tiles wide: two strips share it
    ora #$C0
    sta strip_attr
    ldx #0
    lda strip_col
    jsr copy_column
    lda strip_col
    clc
    adc #1
    jsr copy_column

    ; The attribute table follows the 960 tile numbers.
    lda next_screen
    clc
    adc #<960
    sta pointer
    lda next_screen+1
    adc #>960
    sta pointer+1
    lda shown
    clc
    adc #<960
    sta old_pointer
    lda shown+1
    adc #>960
    sta old_pointer+1
    lda strip
    lsr a
    tay
@attribute:
    lda strip
    and #1
    bne @both               ; the right strip: both halves of the byte are now new
    ; The left strip: bits 0-1 and 4-5 colour the left half of the byte's 4x4 tiles.
    ; Take those from the new screen and keep the rest as the old one has it.
    lda (pointer),y
    and #%00110011
    sta temp
    lda (old_pointer),y
    and #%11001100
    ora temp
    jmp @store
@both:
    lda (pointer),y
@store:
    sta strip_buf,x
    inx
    tya
    clc
    adc #8                  ; the byte below
    tay
    cpx #STRIP_BYTES
    bne @attribute
    lda #1
    sta strip_ready         ; last, so the NMI never sees half a strip
    rts

; Copies the 30 tiles of column A of the next screen to strip_buf,x.
copy_column:
    clc
    adc next_screen
    sta pointer
    lda next_screen+1
    adc #0
    sta pointer+1
    lda #ROWS
    sta count
    ldy #0
@next:
    lda (pointer),y
    sta strip_buf,x
    inx
    lda pointer             ; down a row: 32 tiles on
    clc
    adc #32
    sta pointer
    bcc @same_page
    inc pointer+1
@same_page:
    dec count
    bne @next
    rts

; The green's stripes run diagonally, so which tile to write and when was worked out at
; build time: queues every entry of `green_events` due at this many pixels driven. An
; entry is 5 bytes: pixels (low, high), video address (high, low), tile.
play_events:
    inc odometer
    bne @next
    inc odometer+1
@next:
    ldy #0
    lda (event),y
    cmp odometer
    bne @done
    iny
    lda (event),y
    cmp odometer+1
    bne @done
    iny
    lda (event),y
    sta tile_hi
    iny
    lda (event),y
    sta tile_lo
    iny
    lda (event),y
    tay
    jsr queue_tile
    lda #1
    sta queue_ready         ; the NMI runs a frame later, so the queue is whole by then
    lda event
    clc
    adc #5
    sta event
    bcc @next
    inc event+1
    bne @next               ; always: the list is not at the top of memory
@done:
    rts

hold:
    dec hold_left
    bne @done
    lda view
    cmp #OVERVIEW
    beq @evening
    lda section             ; a section is done: back to the overview, which shows it
    asl a
    tax
    lda done_maps,x
    sta next_screen
    lda done_maps+1,x
    sta next_screen+1
    lda #OVERVIEW
    jmp start_wipe
@evening:                   ; the finished hole has had its day
    lda #FALLING
    sta state
    lda #DIM_TICKS
    sta hold_left
    lda #<palette_dusk
    ldx #>palette_dusk
    jmp show_colours
@done:
    rts

; The steps from day to night and back: each waits, then changes the colours or moves on.
light:
    dec hold_left
    bne @done
    lda state
    cmp #FALLING
    bne @not_falling
    lda #NIGHT
    sta state
    lda #NIGHT_TICKS
    sta hold_left
    lda #<palette_night
    ldx #>palette_night
    jmp show_colours
@not_falling:
    cmp #NIGHT
    beq start_grow
    jsr start_pause         ; DAWNING: the next round, in daylight
    lda #<palette
    ldx #>palette
    jmp show_colours
@done:
    rts

; Asks the NMI handler to write the 16 bytes at X (high) and A (low) to the background
; palettes. Palette memory can only be written while the PPU is not drawing.
show_colours:
    sta colours
    stx colours+1
    lda #1
    sta colours_ready
    rts

start_grow:
    lda #<course_map        ; grow back by the overview's map, not the last view's
    sta map
    lda #>course_map
    sta map+1
    lda #GROWING
    sta state
    lda #1
    sta lfsr_lo             ; start the regrowth sequence
    lda #0
    sta lfsr_hi
    rts

; Grows back one tile of grass, on every other tick. Each LFSR value v names tile
; n = v - 1 of the screen. Values that are not grass are passed over. When the sequence
; comes back round to 1, every tile has been visited and day breaks.
grow:
    inc grow_beat
    lda grow_beat
    and #1
    bne @done
@next:
    lda lfsr_lo             ; 16-bit n = v - 1
    sec
    sbc #1
    sta tile_lo
    lda lfsr_hi
    sbc #0
    sta tile_hi

    lsr lfsr_hi             ; step the LFSR: shift the 10 bits right
    ror lfsr_lo             ; the bit that falls out lands in the carry flag
    bcc @stepped
    lda lfsr_hi
    eor #LFSR_MASK_HI
    sta lfsr_hi
    lda lfsr_lo
    eor #LFSR_MASK_LO
    sta lfsr_lo
@stepped:

    lda tile_hi             ; the screen has 960 tiles ($03C0): beyond that, skip
    cmp #>960
    bcc @on_screen
    lda tile_lo
    cmp #<960
    bcs @skip
@on_screen:
    lda tile_hi
    ora #$20                ; $2000 + n
    sta tile_hi
    jsr map_tile
    cmp #UNCUT_FIRST
    bcc @skip
    cmp #UNCUT_END
    bcs @skip
    tay                     ; the map's own tile: uncut, with its corner shape
    jsr queue_tile
    lda #1
    sta queue_ready
    jsr @finished_sequence
@done:
    rts
@skip:
    jsr @finished_sequence
    lda state
    cmp #GROWING
    beq @next               ; keep looking; one tile grows at a time
    rts

@finished_sequence:
    lda lfsr_hi
    bne @more
    lda lfsr_lo
    cmp #1
    bne @more
    lda #DAWNING
    sta state
    lda #DIM_TICKS
    sta hold_left
    lda #<palette_dusk
    ldx #>palette_dusk
    jsr show_colours
@more:
    rts

; Cuts the 4 tiles of the lane at the tile row holding mower_y. Only grass changes: the rough and everything else is left alone. A tile
; at (row, column) is number row * 32 + column, at video address $2000 + that number.
cut_row:
    lda mower_y_hi
    bne @done               ; below the screen
    lda mower_y
    lsr a
    lsr a
    lsr a                   ; A = row
    cmp #ROWS
    bcs @done               ; below the screen

    ; 16-bit row * 32: the top three bits of the row go in the high byte.
    pha
    lsr a
    lsr a
    lsr a
    ora #$20
    sta tile_hi
    pla
    asl a
    asl a
    asl a
    asl a
    asl a
    sta tile_lo
    ldx view
    lda mower_x
    sec
    sbc #LANE_HALF          ; left edge of the lane
    lsr a
    lsr a
    lsr a                   ; A = column
    ora tile_lo             ; the low five bits of tile_lo are zero
    sta tile_lo

    lda #LANE_TILES
    sta count
    ldy #TONE_DARK          ; the first lane, driven up the screen, is a dark one
    lda heading
    cmp #UP - 1
    beq @tone
    ldy #TONE_LIGHT
@tone:
    sty tone
@across:
    jsr cut_tile
    inc tile_lo             ; the tile to the right (never crosses a row)
    dec count
    bne @across
    lda queue_len
    beq @done               ; nothing to write: the NMI must not see an empty queue
    lda #1
    sta queue_ready         ; last, so the NMI never sees half a queue
@done:
    rts

; If the tile at tile_hi:tile_lo is grass, queues its cut version.
cut_tile:
    jsr map_tile
    cmp #UNCUT_FIRST
    bcc @done
    cmp #UNCUT_END
    bcs @done
    clc
    adc tone
    tay
    jsr queue_tile
@done:
    rts

; Returns in A what the map of this view holds for the screen tile at video address
; tile_hi:tile_lo ($2000-$23BF).
map_tile:
    lda tile_lo
    clc
    adc map
    sta pointer
    lda tile_hi
    and #$03                ; drop the $20: 0-3 (AND leaves the carry alone)
    adc map+1
    sta pointer+1
    ldy #0
    lda (pointer),y         ; indirect: read the byte that `pointer` points at
    rts

; Adds tile Y at address tile_hi:tile_lo to the queue. Drops it if the queue is full.
queue_tile:
    ldx queue_len
    cpx #QUEUE_MAX * 3
    bcs @full
    lda tile_hi
    sta queue,x
    lda tile_lo
    sta queue+1,x
    tya
    sta queue+2,x
    inx
    inx
    inx
    stx queue_len
    cpx queue_peak
    bcc @full
    stx queue_peak
@full:
    rts

; Writes the mower and person into the shadow sprite table, from the list for the way
; it faces, which foot is forward and the size (tools/mkmower.py), then the flag and the
; tee markers. A sprite that would fall off the screen is hidden: positions are one byte
; in OAM, so it would otherwise come out on the far side.
place_sprites:
    lda walk
    lsr a
    lsr a
    lsr a
    lsr a                   ; bit 3 of `walk` is now in the carry flag
    lda heading
    rol a                   ; heading * 2 + step
    clc
    adc frames_base
    asl a                   ; times 2: the table holds addresses
    tax
    lda mower_frames,x
    sta pointer
    lda mower_frames+1,x
    sta pointer+1

    ldy #0                  ; offset into both the list and oam: 4 bytes per sprite
@next:
    lda (pointer),y
    cmp #HIDDEN
    beq @hide
    ; Y = mower_y + offset, in 16 bits. X holds the high byte of the offset: $FF if it
    ; is negative.
    ldx #0
    lda (pointer),y
    bpl @y
    dex
@y:
    clc
    adc mower_y
    sta temp
    txa
    adc mower_y_hi
    bne @hide               ; above or below the screen
    lda temp
    sta oam,y
    iny
    lda (pointer),y         ; tile
    sta oam,y
    iny
    lda (pointer),y         ; attribute: palette and flip bits
    sta oam,y
    iny
    ldx #0                  ; X = mower_x + offset, the same way
    lda (pointer),y
    bpl @x
    dex
@x:
    clc
    adc mower_x
    sta oam,y
    txa
    adc mower_x_hi
    beq @placed
    lda #$FF                ; off a side: move it below the screen
    sta oam-3,y
@placed:
    iny
    bne @check
@hide:
    lda #$FF
    sta oam,y
    iny
    iny
    iny
    iny
@check:
    cpy #MOWER_SPRITES * 4
    bne @next

    ; The flag and markers. Each belongs to a view, and shows if that view is what is
    ; under it: during a wipe, the new one left of the last strip written.
    ldx #0
@extra:
    lda state
    cmp #WIPING
    bne @current
    lda extras+3,x
    lsr a
    lsr a
    lsr a
    lsr a                   ; which strip it stands in
    cmp strip
    bcs @current
    lda next_view
    jmp @compare
@current:
    lda view
@compare:
    cmp extras+4,x
    beq @show
    lda #$FF
    bne @first              ; always
@show:
    lda extras,x
@first:
    sta oam,y
    lda extras+1,x
    sta oam+1,y
    lda extras+2,x
    sta oam+2,y
    lda extras+3,x
    sta oam+3,y
    iny
    iny
    iny
    iny
    txa
    clc
    adc #5
    tax
    cpx #EXTRAS * 5
    bne @extra
    rts

nmi:
    pha
    txa
    pha                     ; the loops here use X and Y, and so does the main loop
    tya
    pha
    lda #0
    sta OAMADDR
    lda #>oam
    sta OAMDMA              ; copy the sprite table (the CPU waits)

    lda queue_ready
    beq @colours
    ldx #0
@write:
    lda queue,x
    sta PPUADDR
    lda queue+1,x
    sta PPUADDR
    lda queue+2,x
    sta PPUDATA
    inx
    inx
    inx
    cpx queue_len
    bne @write
    lda #0
    sta queue_len
    sta queue_ready

@colours:
    ; The four background palettes, at PPU $3F00. Colour 0 of the first is the backdrop,
    ; which every background and sprite palette shares, so the rough darkens too. This
    ; comes before the strip, which leaves the address counting down the screen.
    lda colours_ready
    beq @strip
    lda #$3F
    sta PPUADDR
    lda #$00
    sta PPUADDR
    tay
@colour:
    lda (colours),y
    sta PPUDATA
    iny
    cpy #16
    bne @colour
    lda #0
    sta colours_ready

@strip:
    lda strip_ready
    beq @scroll
    ; A strip of the wipe: two columns, each written top to bottom from one address.
    lda #PPUCTRL_RUN | PPUCTRL_DOWN
    sta PPUCTRL
    ldx #0
    lda #$20
    sta PPUADDR
    lda strip_col
    sta PPUADDR
@left:
    lda strip_buf,x
    sta PPUDATA
    inx
    cpx #ROWS
    bne @left
    lda #$20
    sta PPUADDR
    ldy strip_col
    iny
    sty PPUADDR
@right:
    lda strip_buf,x
    sta PPUDATA
    inx
    cpx #ROWS * 2
    bne @right
    ldy strip_attr          ; its 8 attribute bytes are 8 apart, so each needs an address
@attributes:
    lda #$23
    sta PPUADDR
    sty PPUADDR
    lda strip_buf,x
    sta PPUDATA
    inx
    tya
    clc
    adc #8
    tay
    cpx #STRIP_BYTES
    bne @attributes
    lda #0
    sta strip_ready

@scroll:
    ; Setting PPUADDR moved the PPU's scroll position, so put it back.
    lda #PPUCTRL_RUN
    sta PPUCTRL
    lda #0
    sta PPUSCROLL
    sta PPUSCROLL
    lda #1
    sta nmi_flag
    pla
    tay
    pla
    tax
    pla
    rti

irq:
    rti

.segment "RODATA"
.include "course.inc"

; How far each heading moves per tick: up, down, right, left, up-right, down-left.
step_x: .byte 0, 0, 1, 256-1, 1, 256-1
step_y: .byte 256-1, 1, 0, 0, 256-1, 1

; One entry for each close view: tee, fairway, green.
view_map:    .word tee_map, fairway_map, green_map
view_route:  .word tee_route, fairway_route, green_route
view_events: .word tee_events, fairway_events, green_events
view_x:      .byte TEE_START_X, FAIRWAY_START_X, GREEN_START_X
view_y_lo:   .byte <TEE_START_Y, <FAIRWAY_START_Y, <GREEN_START_Y
view_y_hi:   .byte >TEE_START_Y, >FAIRWAY_START_Y, >GREEN_START_Y

; Where each walk starts, and its route.
walk_x:      .byte WALK1_X, WALK2_X
walk_y:      .byte WALK1_Y, WALK2_Y
walk_routes: .word walk1_route, walk2_route

; The overview after each section.
done_maps:   .word done_tee_map, done_fairway_map, done_map

; Sprites that stand still: Y (one less than where it shows), tile, attribute, X, view.
extras:
    .byte FLAG_Y - 1, FLAG_TILE, 0, FLAG_X, OVERVIEW
    .byte FLAG_Y + 7, FLAG_TILE + 1, 0, FLAG_X, OVERVIEW
    .byte MARKER1_Y - 1, MARKER_TILE, 1, MARKER1_X, TEE
    .byte MARKER2_Y - 1, MARKER_TILE, 1, MARKER2_X, TEE
    .byte GREEN_FLAG_Y - 1, FLAG_TILE, 0, GREEN_FLAG_X, GREEN
    .byte GREEN_FLAG_Y + 7, FLAG_TILE + 1, 0, GREEN_FLAG_X, GREEN

.include "palette.inc"

.segment "VECTORS"
    .word nmi
    .word reset
    .word irq

.segment "CHARS"
    .incbin "bg.chr"
    .incbin "sprites.chr"
