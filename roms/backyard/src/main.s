; A backyard seen from above (docs/backyard-spec.md): a fire in the pit, and its smoke
; drifting over the fence to the neighbour's. The yard is the background; the tractor,
; dog, fire and smoke are sprites. It reads no controller.
;
; The PPU (picture chip) draws the background from a 32x30 grid of tile numbers in its
; own memory, the nametable, and draws sprites on top from a separate 256-byte sprite
; memory (OAM). We fill the nametable once with the screen off. Sprite memory forgets
; its contents if left alone (unverified), so it is copied again every frame.
;
; Hardware facts here come from general knowledge; what has been checked is that this
; draws as intended in cynes. Registers used:
;   PPUCTRL   $2000  bit 7 = NMI at vblank, bit 3 = sprite tiles from table 1 ($1000)
;   PPUMASK   $2001  bit 1/2 = show background/sprites in the leftmost 8 px,
;                    bit 3 = show background, bit 4 = show sprites
;   PPUSTATUS $2002  bit 7 = "in vertical blank" (cleared when read)
;   OAMADDR   $2003  where in sprite memory the next write goes
;   PPUSCROLL $2005  scroll position (two writes: X then Y)
;   PPUADDR   $2006  VRAM address (two writes: high then low)
;   PPUDATA   $2007  read/write the byte at that VRAM address
;   DMC_FREQ  $4010  bit 7 = DMC sample IRQ enable
;   OAMDMA    $4014  write a page number N: copies CPU $NN00-$NNFF into sprite memory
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
APU_FRAME = $4017

PPUCTRL_RUN  = %10001000    ; NMI on; sprites from pattern table 1; background from table 0
PPUMASK_SHOW = %00011110    ; show background and sprites, including the leftmost 8 pixels

SCREEN_PAGES = 4            ; the screen is 1024 bytes: four lots of 256

; The fire is 16x16 (four sprites) in the pit, with two frames.
FIRE_LEFT  = 120
FIRE_TOP   = 116
FIRE_TILE  = 27             ; tiles 27-30, then the second frame, 31-34
FIRE_ATTR  = 2              ; sprite palette 2
FIRE_RATE  = %00010000      ; this bit of the frame counter picks the frame: 16 frames each

; Smoke: four puffs, each with an age from 0 (just left the fire) to 255 (over the
; neighbour's roof), a quarter of a trip apart. Age goes up every second frame, so a
; trip is 512 frames, about 8 seconds. A puff rises age/4 pixels and moves left 7/16 of
; its age, and grows twice on the way.
PUFFS       = 4
PUFF_APART  = 64            ; 256 / PUFFS: in height, 16 lines
PUFF_LEFT   = 120           ; where a puff starts
PUFF_TOP    = 104
PUFF_MIDDLE = 46            ; the age at which it becomes the middle size
PUFF_BIG    = 115           ; and the big one
SMALL_TILE  = 35            ; one sprite
MIDDLE_TILE = 36            ; four: 36-39
BIG_TILE    = 40            ; four: 40-43
SMOKE_ATTR  = 3             ; sprite palette 3

OFFSCREEN = $FF             ; a sprite with this Y is below the picture

; Places in the sprite table, in bytes (4 a sprite). The first 26 sprites never change.
FIRE_OAM  = 26 * 4
SMOKE_OAM = FIRE_OAM + 4 * 4

.segment "ZEROPAGE"
pointer:  .res 2            ; an address (low byte, high byte) for reading through
nmi_flag: .res 1            ; set to 1 by the NMI handler, cleared by the main loop
frames:   .res 1            ; counts frames, wrapping at 256
clock:    .res 1            ; counts every second frame: the age of the first puff
age:      .res 1            ; the age of the puff being drawn
puffs:    .res 1            ; how many puffs are left to draw
left:     .res 1            ; for draw_block: where the 16x16 block goes
top:      .res 1            ; (its OAM Y, one less than the line it is drawn on)
tile:     .res 1            ; its first tile
attr:     .res 1            ; its sprite palette

.segment "OAM"
oam:     .res 256           ; shadow sprite table at $0200: 64 sprites of 4 bytes, which
                            ; are Y (one less than drawn), tile, attributes, X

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

    ; Clear the zero page while the PPU finishes warming up: RAM is not zeroed for us.
    lda #0
    tax
@clear:
    sta $00,x
    inx
    bne @clear

@vblank2:
    bit PPUSTATUS
    bpl @vblank2        ; second vblank: the PPU is now ready to accept writes

    ; The 32-byte palette table goes to the PPU's palette memory at $3F00-$3F1F.
    lda #$3F
    sta PPUADDR         ; high byte first
    lda #$00
    sta PPUADDR         ; then low byte
    ldx #0
@palette:
    lda palette,x       ; generated from roms/backyard/assets/palettes.toml
    sta PPUDATA         ; the PPU address moves on by one after every write
    inx
    cpx #32
    bne @palette

    jsr draw_screen

    ; Fill the shadow sprite table: first hide all 64 (a sprite whose Y is $FF is below
    ; the screen), then copy the tractor and dog over the start of it.
    lda #$FF
    ldx #0
@hide:
    sta oam,x
    inx
    bne @hide
@sprite:
    lda sprites,x       ; X is 0 again after the loop above
    sta oam,x
    inx
    cpx #sprites_end - sprites
    bne @sprite
    jsr draw_fire
    jsr draw_smoke

    lda #$00
    sta PPUADDR         ; point the PPU address away from video memory before rendering
    sta PPUADDR         ; starts (a common idiom; need unverified)
    sta PPUSCROLL       ; scroll X = 0
    sta PPUSCROLL       ; scroll Y = 0

    lda #PPUMASK_SHOW
    sta PPUMASK         ; rendering on
    lda #PPUCTRL_RUN
    sta PPUCTRL         ; NMI on: from now the PPU interrupts us at every vblank

; Once a frame: wait for the NMI, then move the fire and smoke on in the shadow table.
; That is done long before the next vertical blank copies the table to the PPU.
main_loop:
@wait:
    lda nmi_flag
    beq @wait
    lda #0
    sta nmi_flag
    inc frames
    lda frames
    and #1
    bne @draw
    inc clock
@draw:
    jsr draw_fire
    jsr draw_smoke
    jmp main_loop

draw_fire:
    lda #FIRE_LEFT
    sta left
    lda #FIRE_TOP - 1
    sta top
    lda #FIRE_ATTR
    sta attr
    lda #FIRE_TILE
    sta tile
    lda frames
    and #FIRE_RATE
    beq @draw
    lda #FIRE_TILE + 4  ; the other frame
    sta tile
@draw:
    ldx #FIRE_OAM
    jmp draw_block      ; its RTS returns for us

; Writes all four puffs, four sprites each. X runs on through the sprite table.
draw_smoke:
    lda #SMOKE_ATTR
    sta attr
    lda clock
    sta age
    lda #PUFFS
    sta puffs
    ldx #SMOKE_OAM
@puff:
    ; left = PUFF_LEFT - (age/4 + age/8 + age/16). LSR halves A.
    lda age
    lsr a
    lsr a
    sta tile            ; borrowed as scratch: age/4
    lsr a
    sta left            ; age/8
    lsr a               ; age/16
    clc
    adc left
    adc tile            ; at most 15 + 31 + 63, so the carry stays clear
    sta left
    lda #PUFF_LEFT
    sec
    sbc left
    sta left
    lda #PUFF_TOP - 1
    sec
    sbc tile            ; up by age/4
    sta top

    lda #BIG_TILE
    ldy age
    cpy #PUFF_BIG
    bcs @sized          ; carry set means age >= PUFF_BIG
    lda #MIDDLE_TILE
    cpy #PUFF_MIDDLE
    bcs @sized
    lda #SMALL_TILE
@sized:
    sta tile
    jsr draw_block      ; leaves X after its four sprites
    lda age
    cmp #PUFF_MIDDLE
    bcs @next
    lda #OFFSCREEN      ; the small puff is one sprite: hide the other three
    sta oam-12,x
    sta oam-8,x
    sta oam-4,x
@next:
    lda age
    clc
    adc #PUFF_APART     ; wraps past 255: that is the next puff round
    sta age
    dec puffs
    bne @puff
    rts

; Writes a 16x16 block as four sprites into the shadow table at byte X, from `left`,
; `top`, `tile` (and the three after it) and `attr`. X is left after them.
draw_block:
    ldy #0
@part:
    lda top
    clc
    adc block_dy,y
    sta oam,x           ; Y
    tya
    clc
    adc tile
    sta oam+1,x         ; tile
    lda attr
    sta oam+2,x         ; attributes
    lda left
    clc
    adc block_dx,y
    sta oam+3,x         ; X
    inx
    inx
    inx
    inx
    iny
    cpy #4
    bne @part
    rts

; Copies the background into the first nametable, PPU $2000: 960 tile numbers and then
; the 64 bytes of the attribute table, which picks a palette for each 16x16 block.
; Rendering must be off: this takes far longer than one vertical blank. 1024 bytes is
; more than the 8-bit Y register can count, so the source address is kept in two
; zero-page bytes and its high byte goes up after every 256.
draw_screen:
    lda #$20
    sta PPUADDR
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
    sta PPUDATA
    iny
    bne @byte
    inc pointer+1
    dex
    bne @byte
    rts

; NMI: the PPU raises it at the start of every vertical blank, the short window when it
; is not drawing and its memory can be changed.
nmi:
    pha                 ; save A; nothing below touches X or Y
    lda #0
    sta OAMADDR         ; start writing sprite memory at its first byte
    lda #>oam           ; page 2
    sta OAMDMA          ; copy the 256 bytes at $0200 to sprite memory
    lda #0
    sta PPUSCROLL       ; keep the picture unscrolled
    sta PPUSCROLL
    lda #1
    sta nmi_flag        ; tell the main loop a frame has passed
    pla
    rti

irq:
    rti

.segment "RODATA"
; Where each of a block's four sprites sits inside its 16x16.
block_dx:
    .byte 0, 8, 0, 8
block_dy:
    .byte 0, 0, 8, 8

; The tractor is 32x40 (4x5 sprites) with its top left at (160, 90); the dog is 16x24
; (2x3) at (82, 140). Tiles are numbered left to right, top to bottom, after the blank
; tile 0 of roms/backyard/assets/sprites.png. Attributes bits 0-1 pick the sprite palette.
.macro spriterow top, tile, pal, left, count
    .repeat count, i
        .byte top - 1, tile + i, pal, left + i * 8
    .endrepeat
.endmacro

sprites:
    spriterow  90,  1, 0, 160, 4      ; tractor
    spriterow  98,  5, 0, 160, 4
    spriterow 106,  9, 0, 160, 4
    spriterow 114, 13, 0, 160, 4
    spriterow 122, 17, 0, 160, 4
    spriterow 140, 21, 1,  82, 2      ; dog
    spriterow 148, 23, 1,  82, 2
    spriterow 156, 25, 1,  82, 2
sprites_end:

.include "palette.inc"
; The yard, from roms/backyard/assets/scene.png (tools/png2screen.py).
screen:
    .incbin "screen.bin"

.segment "VECTORS"
    .word nmi           ; $FFFA: NMI (vertical blank)
    .word reset         ; $FFFC: reset (power on / reset button)
    .word irq           ; $FFFE: IRQ/BRK

.segment "CHARS"
    ; Two 4 KiB pattern tables (ADR 0008): background tiles, then sprite tiles.
    .incbin "bg.chr"
    .incbin "sprites.chr"
