; A backyard seen from above (docs/backyard-spec.md). So far it is still: the yard is the
; background, and the tractor and dog are sprites standing in it. It reads no controller.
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

.segment "ZEROPAGE"
pointer: .res 2             ; an address (low byte, high byte) for reading through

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

    lda #$00
    sta PPUADDR         ; point the PPU address away from video memory before rendering
    sta PPUADDR         ; starts (a common idiom; need unverified)
    sta PPUSCROLL       ; scroll X = 0
    sta PPUSCROLL       ; scroll Y = 0

    lda #PPUMASK_SHOW
    sta PPUMASK         ; rendering on
    lda #PPUCTRL_RUN
    sta PPUCTRL         ; NMI on: from now the PPU interrupts us at every vblank

forever:
    jmp forever         ; nothing moves yet; the NMI handler does the per-frame work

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
    pla
    rti

irq:
    rti

.segment "RODATA"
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
