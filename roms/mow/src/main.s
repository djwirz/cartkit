; mow, slice 1: a person with a mower drives up and down a plain fairway with nobody at
; the controls, leaving light and dark stripes, then parks. docs/mow-spec.md.
;
; The frame loop is the one from ADR 0009: the NMI handler (fired by the PPU when
; vertical blank starts) does the PPU work, the main loop does the thinking. New here is
; the tile queue (ADR 0012): the background can only be changed during vertical blank,
; so the main loop writes down which tiles to change and the NMI handler changes them.
;
; Hardware registers used (see docs/mow-spec.md section 4 for sources):
;   PPUCTRL   $2000  bit 7 = NMI at vblank, bit 3 = sprite tiles from table 1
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
PPUMASK_SHOW = %00011110    ; show background and sprites, including the leftmost 8 px

; Background tiles (roms/mow/assets/background.png). Tile 0 is the plain rough.
T_UNCUT = 1
T_LIGHT = 2                 ; left behind when driving up the screen
T_DARK  = 3                 ; left behind when driving down
T_TUFT  = 4                 ; a tuft in the rough

; The fairway, in tiles: 24 wide (12 lanes of 2) and 24 high.
FAIR_LEFT = 4
FAIR_TOP  = 3
FAIR_SIZE = 24

; The mower's position is the centre of its deck, in pixels.
START_X = 40                ; middle of the first lane: (4 + 1) * 8
START_Y = 224               ; just below the fairway

; Frames per pixel of travel. 7 makes a full mow take about five minutes at about 60
; frames a second. It lives in RAM (`pace`) so that tests can speed it up.
PACE = 7

; Legs of the route: a direction and a length in pixels.
END   = 0
UP    = 1
DOWN  = 2
RIGHT = 3
LANE_LENGTH = 208           ; from y = 224 to y = 16, clear of the fairway at both ends
LANE_WIDTH  = 16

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
heading:     .res 1         ; UP or DOWN: which way the sprites face and the stripe tone
leg:         .res 1         ; offset of the current leg in `route`
leg_left:    .res 1         ; pixels left in this leg
finished:    .res 1         ; 1 once the route is done
tile_hi:     .res 1         ; video memory address being built
tile_lo:     .res 1

.segment "OAM"
oam:   .res 256             ; shadow sprite table at $0200

.segment "BSS"
queue: .res QUEUE_MAX * 3   ; entries of: address high, address low, tile number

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

    ; Clear both nametables and their attribute bytes (2 KiB at $2000): all rough,
    ; all background palette 0.
    lda #$20
    sta PPUADDR
    lda #$00
    sta PPUADDR
    tax
    ldy #8
@nametable:
    sta PPUDATA
    inx
    bne @nametable
    dey
    bne @nametable

    jsr draw_tufts
    jsr draw_fairway

    lda #$FF                ; park all 64 sprites off screen
    ldx #0
@hide:
    sta oam,x
    inx
    bne @hide

    lda #START_X
    sta mower_x
    lda #START_Y
    sta mower_y
    lda #UP
    sta heading
    lda route+1
    sta leg_left            ; leg 0; `leg` is already 0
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

; Moves the mower one pixel every `pace` frames along the route, and queues the two
; tiles it has just reached.
drive:
    lda finished
    bne @done
    dec tick
    bne @done
    lda pace
    sta tick

    ldx leg
    lda route,x             ; this leg's direction
    cmp #RIGHT
    beq @right
    sta heading
    cmp #UP
    beq @up
    inc mower_y             ; down: larger Y is lower on the screen
    lda mower_y
    and #7
    beq @cut                ; just entered the top line of a tile row
    bne @advance
@up:
    dec mower_y
    lda mower_y
    and #7
    cmp #7
    bne @advance            ; not yet on the bottom line of a tile row
@cut:
    jsr cut_row
    jmp @advance
@right:
    inc mower_x             ; turns are in the rough, so nothing is cut

@advance:
    dec leg_left
    bne @done
    inx                     ; next leg: each is two bytes
    inx
    stx leg
    lda route,x
    beq @finish             ; END
    lda route+1,x
    sta leg_left
@done:
    rts
@finish:
    lda #1
    sta finished
    rts

; Queues the 2 tiles of the lane at the tile row holding mower_y, if that row is on the
; fairway. A tile at (row, column) is at video address $2000 + row * 32 + column.
cut_row:
    lda mower_y
    lsr a
    lsr a
    lsr a                   ; A = row
    cmp #FAIR_TOP
    bcc @done
    cmp #FAIR_TOP + FAIR_SIZE
    bcs @done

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
    lda mower_x
    sec
    sbc #8                  ; left edge of the lane
    lsr a
    lsr a
    lsr a                   ; A = column
    ora tile_lo             ; the low five bits of tile_lo are zero
    sta tile_lo

    ldy #T_LIGHT
    lda heading
    cmp #UP
    beq @queue
    ldy #T_DARK
@queue:
    jsr queue_tile
    inc tile_lo             ; the tile to the right (never crosses a row)
    jsr queue_tile
    lda #1
    sta queue_ready         ; last, so the NMI never sees half a queue
@done:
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

; Writes the six sprites (2 wide, 3 high) of the mower and person into the shadow
; table. Facing up, the person is below the deck; facing down the whole picture is
; mirrored top to bottom, so the person is above it.
place_sprites:
    ldx #0                  ; offset into oam: 4 bytes per sprite
    ldy #0                  ; sprite number 0-5
@next:
    lda heading
    cmp #UP
    bne @down
    lda mower_y
    clc
    adc sprite_up,y
    sta oam,x               ; Y byte (the PPU draws one line lower)
    lda sprite_palette,y
    sta oam+2,x
    jmp @rest
@down:
    lda mower_y
    clc
    adc sprite_down,y
    sta oam,x
    lda sprite_palette,y
    ora #FLIP_V
    sta oam+2,x
@rest:
    tya
    clc
    adc #1                  ; sprite tiles 1-6
    sta oam+1,x
    lda mower_x
    clc
    adc sprite_dx,y
    sta oam+3,x
    inx
    inx
    inx
    inx
    iny
    cpy #6
    bne @next
    rts

nmi:
    pha
    txa
    pha                     ; the queue loop uses X, and so does the main loop
    lda #0
    sta OAMADDR
    lda #>oam
    sta OAMDMA              ; copy the sprite table (the CPU waits)

    lda queue_ready
    beq @scroll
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
    tax
    pla
    rti

irq:
    rti

; Fills the fairway rectangle with uncut grass. Rendering must be off.
draw_fairway:
    ; $2000 + FAIR_TOP * 32 + FAIR_LEFT
    lda #$20
    sta tile_hi
    lda #FAIR_TOP * 32 + FAIR_LEFT
    sta tile_lo
    ldy #FAIR_SIZE          ; rows
@row:
    lda tile_hi
    sta PPUADDR
    lda tile_lo
    sta PPUADDR
    lda #T_UNCUT
    ldx #FAIR_SIZE          ; columns
@column:
    sta PPUDATA
    dex
    bne @column
    lda tile_lo
    clc
    adc #32                 ; one row down
    sta tile_lo
    bcc @same_page
    inc tile_hi
@same_page:
    dey
    bne @row
    rts

; Scatters tufts over the rough: every 23rd tile of the first 960. Rendering must be
; off. (The fairway is drawn over the ones that land on it.)
draw_tufts:
    lda #$20
    sta tile_hi
    lda #5
    sta tile_lo
    ldy #41                 ; 41 tufts * 23 tiles stays within the 960
@tuft:
    lda tile_hi
    sta PPUADDR
    lda tile_lo
    sta PPUADDR
    lda #T_TUFT
    sta PPUDATA
    lda tile_lo
    clc
    adc #23
    sta tile_lo
    bcc @same_page
    inc tile_hi
@same_page:
    dey
    bne @tuft
    rts

.segment "RODATA"
; The route (mow-spec section 5): 12 lanes, up and down in turn, with a 16-pixel move to
; the right between them.
route:
.repeat 5
    .byte UP, LANE_LENGTH,   RIGHT, LANE_WIDTH
    .byte DOWN, LANE_LENGTH, RIGHT, LANE_WIDTH
.endrepeat
    .byte UP, LANE_LENGTH,   RIGHT, LANE_WIDTH
    .byte DOWN, LANE_LENGTH
    .byte END

; Per sprite: offsets from the deck centre. The Y values are one less than where the
; sprite appears. 256 - n is how to write "minus n" in a byte.
sprite_dx:      .byte 256-8, 0, 256-8, 0, 256-8, 0
sprite_up:      .byte 256-9, 256-9, 256-1, 256-1, 7, 7
sprite_down:    .byte 7, 7, 256-1, 256-1, 256-9, 256-9
sprite_palette: .byte 0, 0, 0, 0, 1, 1

.include "palette.inc"

.segment "VECTORS"
    .word nmi
    .word reset
    .word irq

.segment "CHARS"
    .incbin "bg.chr"
    .incbin "sprites.chr"
