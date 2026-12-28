; Slice 3: boot, load palettes, draw a brick floor, show one sprite and move it with the
; d-pad. The frame loop (ADR 0009): the NMI handler (fired by the PPU at the start of
; every vertical blank) copies the sprite table to the PPU and reads the controller; the
; main loop waits for that, then moves the sprite.
;
; Hardware facts here come from general knowledge and are UNVERIFIED until the tests and
; a run in Mesen have confirmed them. Registers used:
;   PPUCTRL   $2000  bit 7 = NMI at vblank, bit 4 = background tiles from table 1,
;                    bit 3 = sprite tiles from table 1 ($1000), bits 0-1 = nametable
;   PPUMASK   $2001  bit 1/2 = show background/sprites in the leftmost 8 px,
;                    bit 3 = show background, bit 4 = show sprites
;   PPUSTATUS $2002  bit 7 = "in vertical blank" (cleared when read)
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

; Where the sprite starts and how far it may go. The floor is the two tile rows
; at y = 208-223, so the sprite's bottom edge (Y + 8) stops at 207.
SPRITE_START_X = 128
SPRITE_START_Y = 119
X_MIN = 0
X_MAX = 248                 ; 256 - 8: the sprite's right edge stays on screen
Y_MIN = 7                   ; top edge at y = 8, clear of the top overscan lines
Y_MAX = 199

BRICK_TILE = 1              ; tile 1 of roms/cartkit/assets/background.png
SHIP_TILE  = 1              ; tile 1 of roms/cartkit/assets/sprites.png

.segment "ZEROPAGE"
buttons:  .res 1            ; controller state, written by the NMI handler
nmi_flag: .res 1            ; set to 1 by the NMI handler, cleared by the main loop

.segment "OAM"
oam:      .res 256          ; shadow sprite table at $0200; sprite 0 is the first 4 bytes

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

    ; Clear the nametables. A nametable is the grid of tile numbers the background draws
    ; (32x30 tiles plus attribute bytes, about 1 KiB each); the PPU's 2 KiB of nametable
    ; RAM at $2000-$27FF is NOT zeroed at power-on (seen in cynes: half the screen showed
    ; tiles once real tiles existed; real hardware unverified). Tile 0 is blank in our art.
    lda #$20
    sta PPUADDR
    lda #$00
    sta PPUADDR         ; PPU address = $2000
    tax                 ; X = 0 (256 writes per page)
    ldy #8              ; 8 pages x 256 bytes = 2 KiB
@nametable:
    sta PPUDATA         ; A = 0; the address advances after every write
    inx
    bne @nametable
    dey
    bne @nametable

    ; Draw the floor: nametable rows 26 and 27 (32 tiles each) of the first nametable.
    ; Row r starts at $2000 + r*32, so row 26 is $2340.
    lda #$23
    sta PPUADDR
    lda #$40
    sta PPUADDR
    lda #BRICK_TILE
    ldx #64             ; 2 rows x 32 tiles
@floor:
    sta PPUDATA
    dex
    bne @floor

    ; Hide all 64 sprites, then set up sprite 0. The PPU draws a sprite whose Y is $EF
    ; or more below the visible screen, so $FF parks it off screen (unverified).
    lda #$FF
    ldx #0
@hide:
    sta oam,x
    inx
    bne @hide
    lda #SPRITE_START_Y
    sta oam+OAM_Y
    lda #SHIP_TILE
    sta oam+OAM_TILE
    lda #0
    sta oam+OAM_ATTR    ; sprite palette 0, in front of the background, no flip
    lda #SPRITE_START_X
    sta oam+OAM_X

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
    jsr update_sprite
    jmp main_loop

; Moves sprite 0 one pixel per frame in each held d-pad direction, within the bounds
; above. Pressing opposite directions cancels out. This is short enough to finish
; long before the next vblank, so the DMA copy never sees a half-updated sprite.
update_sprite:
    lda buttons
    and #BTN_RIGHT
    beq @no_right
    lda oam+OAM_X
    cmp #X_MAX
    bcs @no_right       ; carry set means X >= X_MAX: already at the right edge
    inc oam+OAM_X
@no_right:
    lda buttons
    and #BTN_LEFT
    beq @no_left
    lda oam+OAM_X
    cmp #X_MIN+1
    bcc @no_left        ; carry clear means X < X_MIN+1: already at the left edge
    dec oam+OAM_X
@no_left:
    lda buttons
    and #BTN_UP
    beq @no_up
    lda oam+OAM_Y
    cmp #Y_MIN+1
    bcc @no_up
    dec oam+OAM_Y       ; smaller Y is higher on the screen
@no_up:
    lda buttons
    and #BTN_DOWN
    beq @no_down
    lda oam+OAM_Y
    cmp #Y_MAX
    bcs @no_down
    inc oam+OAM_Y
@no_down:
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
    jsr read_controller
    lda #1
    sta nmi_flag        ; tell the main loop a frame has passed
    pla
    rti

irq:
    rti

.segment "RODATA"
.include "palette.inc"

.segment "VECTORS"
    .word nmi           ; $FFFA: NMI (vertical blank)
    .word reset         ; $FFFC: reset (power on / reset button)
    .word irq           ; $FFFE: IRQ/BRK

.segment "CHARS"
    ; The PPU sees 8 KiB of tiles as two 4 KiB pattern tables (ADR 0008): the first holds
    ; background tiles, the second sprite tiles. Each file is padded to 4096 bytes.
    .incbin "bg.chr"
    .incbin "sprites.chr"
