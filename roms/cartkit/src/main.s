; Boot, load palettes, draw the sky, hills and brick floor, show the ship and move it with the d-pad.
; The ship is 16x16 pixels, made of four 8x8 sprites, with a fifth sprite behind it for
; the flame. The background drifts left the whole time, the floor twice as fast as the
; sky and hills, by changing the scroll partway down the picture (ADR 0020). The frame
; loop (ADR 0009): the NMI handler (fired by the PPU at the start of every vertical blank)
; copies the sprite table to the PPU and reads the controller; the main loop waits for
; that, moves the ship, then waits for the PPU to reach the floor.
;
; Hardware facts here come from general knowledge and are UNVERIFIED until the tests and
; a run in Mesen have confirmed them. Registers used:
;   PPUCTRL   $2000  bit 7 = NMI at vblank, bit 4 = background tiles from table 1,
;                    bit 3 = sprite tiles from table 1 ($1000), bits 0-1 = nametable
;   PPUMASK   $2001  bit 1/2 = show background/sprites in the leftmost 8 px,
;                    bit 3 = show background, bit 4 = show sprites
;   PPUSTATUS $2002  bit 7 = "in vertical blank" (cleared when read)
;                    bit 6 = "sprite 0 hit" (cleared when the PPU starts a new picture)
;   OAMADDR   $2003  where in sprite memory the next write goes
;   PPUSCROLL $2005  scroll position (two writes: X then Y)
;   PPUADDR   $2006  VRAM address (two writes: high then low)
;   PPUDATA   $2007  read/write the byte at that VRAM address
;   DMC_FREQ  $4010  bit 7 = DMC sample IRQ enable
;   OAMDMA    $4014  write a page number N: copies CPU $NN00-$NNFF into sprite memory
;   JOY1      $4016  write 1 then 0 to latch controller 1; each read gives the next button
;   APU_FRAME $4017  bit 6 = 1 inhibits the APU frame-counter IRQ

PPUCTRL   = $2000
PPUMASK   = $2001
PPUSTATUS = $2002
OAMADDR   = $2003
PPUSCROLL = $2005
PPUADDR   = $2006
PPUDATA   = $2007
DMC_FREQ  = $4010
OAMDMA    = $4014
JOY1      = $4016
APU_FRAME = $4017

PPUCTRL_RUN  = %10001000    ; NMI on; sprites from pattern table 1; background from table 0
PPUMASK_SHOW = %00011110    ; show background and sprites, including the leftmost 8 pixels

; Controller bits as left in `buttons` by read_controller (A is the first button read
; and ends up in bit 7; Right is the last and ends up in bit 0).
BTN_RIGHT  = %00000001
BTN_LEFT   = %00000010
BTN_DOWN   = %00000100
BTN_UP     = %00001000

; A sprite is 4 bytes in sprite memory (OAM).
OAM_Y     = 0               ; top edge of the sprite, minus 1 (so it is drawn at Y+1)
OAM_TILE  = 1               ; tile number within the sprite pattern table
OAM_ATTR  = 2               ; bits 0-1 palette, bit 5 behind background, bit 6/7 flip
OAM_X     = 3               ; left edge

; Where the ship starts and how far it may go, as the top-left of its 16x16 box. The
; flame sits FLAME_DX pixels to the left of that box, so X stops short of 0 to keep it on
; screen. The floor starts at y = 208 and a sprite is drawn one line below its Y byte, so
; Y stops at 191 (lines 192-207).
SHIP_START_X = 120
SHIP_START_Y = 111
FLAME_DX = 7
FLAME_DY = 4                ; lines the flame up with the middle of the ship
X_MIN = FLAME_DX
X_MAX = 240                 ; 256 - 16
Y_MIN = 7                   ; top edge at y = 8, clear of the top overscan lines
Y_MAX = 191

SCREEN_PAGES = 4            ; the screen is 1024 bytes: four lots of 256
SHIP_TILE  = 1              ; tiles 1-4 of roms/cartkit/assets/sprites.png: top left,
                            ; top right, bottom left, bottom right
FLAME_TILE = 5              ; tiles 5 and 6: the two frames of the flame
FLAME_ATTR = 1              ; sprite palette 1
FLAME_RATE = %00001000      ; this bit of the frame counter picks the flame's frame, so
                            ; it changes every 8 frames

; Sprite 0 is a single dot that marks where the floor begins. It sits on line 207, the
; last line of the hills, behind the background, so it is never seen.
DOT_TILE   = 7
DOT_X      = 16
DOT_Y      = 206            ; drawn one line lower, on line 207
BEHIND     = %00100000      ; OAM attribute bit 5: behind the background
SHIP_OAM   = 4              ; the ship's sprites start at sprite 1, byte 4 of the table

; How often each part drifts one pixel: when these bits of the frame counter are all 0.
FLOOR_RATE = %00000001      ; every 2nd frame
SKY_RATE   = %00000011      ; every 4th frame

.segment "ZEROPAGE"
buttons:  .res 1            ; controller state, written by the NMI handler
nmi_flag: .res 1            ; set to 1 by the NMI handler, cleared by the main loop
ship_x:   .res 1            ; left edge of the ship
ship_y:   .res 1            ; OAM Y of the ship's top half (drawn one line lower)
frames:   .res 1            ; counts frames, wrapping at 256; times the flame
pointer:  .res 2            ; an address (low byte, high byte) for reading through
sky_x:    .res 1            ; how far the sky and hills have drifted left, in pixels
floor_x:  .res 1            ; the same for the floor

.segment "OAM"
oam:      .res 256          ; shadow sprite table at $0200; sprite 0 is the dot (ADR 0020),
                            ; sprites 1-4 the ship from its top left, sprite 5 the flame

.segment "CODE"

reset:
    sei                 ; ignore maskable IRQs (set interrupt-disable flag)
    cld                 ; clear decimal mode; the NES CPU has no BCD, but be explicit
    ldx #$40
    stx APU_FRAME       ; inhibit the APU frame IRQ
    ldx #$FF
    txs                 ; stack pointer to $FF: the stack lives at $0100-$01FF
    inx                 ; X = 0
    stx PPUCTRL         ; NMI off
    stx PPUMASK         ; rendering off, so the PPU can be written safely
    stx DMC_FREQ        ; DMC IRQs off

    bit PPUSTATUS       ; reading clears the vblank flag so the loop below is honest
@vblank1:
    bit PPUSTATUS       ; BIT copies bit 7 into the N flag
    bpl @vblank1        ; branch while N = 0, i.e. not yet in vertical blank

    ; Clear the 2 KiB of CPU RAM while the PPU finishes warming up.
    lda #0
    tax
@clear:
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
    bpl @vblank2        ; second vblank: the PPU is now ready to accept writes

    ; Copy the 32-byte palette table into the PPU's palette memory at $3F00-$3F1F.
    ; Writing PPUADDR twice sets the address; each PPUDATA write then stores one byte
    ; and moves the address on by one. The first byte ($3F00) is the backdrop colour.
    lda #$3F
    sta PPUADDR         ; high byte first
    lda #$00
    sta PPUADDR         ; then low byte
    ldx #0
@palette:
    lda palette,x       ; palette: generated into build/palette.inc from roms/cartkit/assets/palettes.toml
    sta PPUDATA
    inx
    cpx #32
    bne @palette

    jsr draw_screen

    ; Hide all 64 sprites, then draw the ship where it starts. The PPU draws a sprite
    ; whose Y is $EF or more below the visible screen, so $FF parks it off screen
    ; (unverified).
    lda #$FF
    ldx #0
@hide:
    sta oam,x
    inx
    bne @hide
    lda #DOT_Y
    sta oam+OAM_Y
    lda #DOT_TILE
    sta oam+OAM_TILE
    lda #BEHIND
    sta oam+OAM_ATTR
    lda #DOT_X
    sta oam+OAM_X
    lda #SHIP_START_X
    sta ship_x
    lda #SHIP_START_Y
    sta ship_y
    jsr draw_ship

    lda #$00
    sta PPUADDR         ; point the PPU address back at $0000, away from video memory,
    sta PPUADDR         ; before rendering starts (a common idiom; need unverified)
    sta PPUSCROLL       ; scroll X = 0
    sta PPUSCROLL       ; scroll Y = 0

    lda #PPUMASK_SHOW
    sta PPUMASK         ; rendering on
    lda #PPUCTRL_RUN
    sta PPUCTRL         ; NMI on: from now the PPU interrupts us at every vblank

main_loop:
@wait:
    lda nmi_flag
    beq @wait           ; spin until the NMI handler has run for this frame
    lda #0
    sta nmi_flag
    inc frames
    jsr drift
    jsr update_ship
    jsr draw_ship
    jsr split_screen
    jmp main_loop

; Moves the two parts of the background on. Each byte wraps from 255 to 0, which is
; exactly one screen further on.
drift:
    lda frames
    and #FLOOR_RATE
    bne @sky
    inc floor_x
@sky:
    lda frames
    and #SKY_RATE
    bne @done
    inc sky_x
@done:
    rts

; The PPU draws the picture top to bottom. The NMI set the scroll for the sky; this waits
; until the PPU is drawing line 207 and then sets the scroll for the floor below it.
;
; It knows where the PPU is from "sprite 0 hit": PPUSTATUS bit 6 goes to 1 when a solid
; pixel of sprite 0 is drawn over a solid background pixel, which here is the dot on line
; 207. The flag from the last picture stays set until the PPU starts the next one, so
; wait for it to clear first. A new X scroll takes partial effect at once, in the middle
; of the line; line 207 is one solid green, so that cannot be seen, and line 208 starts
; with the floor's scroll. (Timing: checked in cynes and Mesen, not on hardware.)
;
; If there is no hit (rendering partly off), the next NMI ends the wait, so the program
; cannot hang here.
split_screen:
@clear:
    lda nmi_flag
    bne @done
    bit PPUSTATUS       ; BIT copies bit 6 into the V flag
    bvs @clear
@hit:
    lda nmi_flag
    bne @done
    bit PPUSTATUS
    bvc @hit
    lda floor_x
    sta PPUSCROLL       ; X
    lda #0
    sta PPUSCROLL       ; Y: ignored partway down, but keeps the two writes in step
@done:
    rts

; Copies the background into the first nametable, PPU $2000: 960 tile numbers and then
; the 64 bytes of the attribute table, which picks a palette for each 16x16 block. The
; nametable is not zeroed at power-on, and this overwrites all of it. Rendering must be
; off: it takes far longer than one vertical blank.
;
; 1024 bytes is more than the 8-bit X or Y register can count, so the source address is
; kept in two zero-page bytes. `lda (pointer),y` reads from that address plus Y; after
; every 256 bytes the high byte goes up by one.
draw_screen:
    lda #$20
    sta PPUADDR         ; high byte first
    lda #$00
    sta PPUADDR         ; PPU address = $2000
    lda #<screen        ; < is the low byte of an address, > the high byte
    sta pointer
    lda #>screen
    sta pointer+1
    ldx #SCREEN_PAGES
    ldy #0
@byte:
    lda (pointer),y
    sta PPUDATA         ; the PPU address moves on by one after every write
    iny
    bne @byte           ; Y wraps to 0 after 256 bytes
    inc pointer+1
    dex
    bne @byte
    rts

; Moves the ship one pixel per frame in each held d-pad direction, within the bounds
; above. Pressing opposite directions cancels out.
update_ship:
    lda buttons
    and #BTN_RIGHT
    beq @no_right
    lda ship_x
    cmp #X_MAX
    bcs @no_right       ; carry set means X >= X_MAX: already at the right edge
    inc ship_x
@no_right:
    lda buttons
    and #BTN_LEFT
    beq @no_left
    lda ship_x
    cmp #X_MIN+1
    bcc @no_left        ; carry clear means X < X_MIN+1: already at the left edge
    dec ship_x
@no_left:
    lda buttons
    and #BTN_UP
    beq @no_up
    lda ship_y
    cmp #Y_MIN+1
    bcc @no_up
    dec ship_y          ; smaller Y is higher on the screen
@no_up:
    lda buttons
    and #BTN_DOWN
    beq @no_down
    lda ship_y
    cmp #Y_MAX
    bcs @no_down
    inc ship_y
@no_down:
    rts

; Writes the ship's five sprites (sprites 1-5) into the shadow table from ship_x and ship_y. The NMI
; handler copies that table to the PPU at the next vertical blank (OAMDMA). Moving and
; drawing are short enough to finish long before then, so it never copies half a ship.
draw_ship:
    ; The four ship sprites: X counts bytes into the table (4 per sprite), Y counts
    ; sprites. Their tiles are in a row in the sheet, in the same order as `ship_dx`.
    ldx #SHIP_OAM
    ldy #0
@part:
    lda ship_y
    clc                 ; ADC also adds the carry flag, so clear it first
    adc ship_dy,y
    sta oam+OAM_Y,x
    tya
    clc
    adc #SHIP_TILE
    sta oam+OAM_TILE,x
    lda #0
    sta oam+OAM_ATTR,x  ; sprite palette 0, in front of the background, no flip
    lda ship_x
    clc
    adc ship_dx,y
    sta oam+OAM_X,x
    inx
    inx
    inx
    inx
    iny
    cpy #4
    bne @part

    ; The flame, sprite 5: X is now 20, its place in the table.
    lda ship_y
    clc
    adc #FLAME_DY
    sta oam+OAM_Y,x
    ldy #FLAME_TILE
    lda frames
    and #FLAME_RATE
    beq @tile
    iny                 ; the other frame
@tile:
    tya
    sta oam+OAM_TILE,x
    lda #FLAME_ATTR
    sta oam+OAM_ATTR,x
    lda ship_x
    sec                 ; SBC borrows when carry is clear, so set it first
    sbc #FLAME_DX       ; cannot go below 0: ship_x never goes below X_MIN
    sta oam+OAM_X,x
    rts

; Reads controller 1 into `buttons`. Writing 1 then 0 to JOY1 latches the current button
; state; each following read of JOY1 returns the next button in bit 0, in the order
; A, B, Select, Start, Up, Down, Left, Right. The loop shifts each bit into `buttons`;
; the 1 stored first is a marker that falls out into the carry after 8 shifts.
read_controller:
    lda #1
    sta buttons
    sta JOY1            ; latch on
    lsr a               ; A = 0
    sta JOY1            ; latch off: reads now shift the latched buttons out
@read:
    lda JOY1
    lsr a               ; bit 0 (the button) into the carry flag
    rol buttons         ; carry into bit 0 of buttons; bits move up; old bit 7 into carry
    bcc @read           ; carry is 0 until the marker 1 has been shifted all the way out
    rts

; NMI: the PPU raises it at the start of every vertical blank, the short window when it
; is not drawing and its memory can be changed. Only fixed work is done here.
nmi:
    pha                 ; save A; nothing below touches X or Y
    lda #0
    sta OAMADDR         ; start writing sprite memory at its first byte
    lda #>oam           ; high byte of the shadow table's address = page 2
    sta OAMDMA          ; copy the 256 bytes at $0200 to sprite memory (CPU is stalled)
    ; Where in the background the PPU starts drawing this frame: PPUSCROLL takes X and
    ; then Y. It is written here, in vertical blank, so it cannot change halfway down the
    ; picture. Past the right edge of our screen the PPU reads the next nametable, $2400,
    ; which the cartridge's mirroring (shared/header.s) makes the same memory as $2000,
    ; so the screen wraps round.
    lda sky_x           ; the floor's scroll is set later, by split_screen
    sta PPUSCROLL
    lda #0
    sta PPUSCROLL
    jsr read_controller
    lda #1
    sta nmi_flag        ; tell the main loop a frame has passed
    pla
    rti

irq:
    rti

.segment "RODATA"
; Where each of the four ship sprites sits inside the ship's 16x16 box.
ship_dx:
    .byte 0, 8, 0, 8
ship_dy:
    .byte 0, 0, 8, 8

.include "palette.inc"
; The background screen, from roms/cartkit/assets/scene.png (tools/png2screen.py).
screen:
    .incbin "screen.bin"

.segment "VECTORS"
    .word nmi           ; $FFFA: NMI (vertical blank)
    .word reset         ; $FFFC: reset (power on / reset button)
    .word irq           ; $FFFE: IRQ/BRK

.segment "CHARS"
    ; The PPU sees 8 KiB of tiles as two 4 KiB pattern tables (ADR 0008): the first holds
    ; background tiles, the second sprite tiles. Each file is padded to 4096 bytes.
    .incbin "bg.chr"
    .incbin "sprites.chr"
