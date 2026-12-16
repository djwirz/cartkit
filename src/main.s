; Slices 1-2: boot, load the palettes, stop. The tiles from assets/*.png are linked into
; the tile ROM but nothing draws them yet (slice 3). No NMI work yet.
;
; Hardware facts here come from general knowledge and are UNVERIFIED until the
; boot test in the PR has run them. Register names:
;   PPUCTRL   $2000  bit 7 = NMI on at vertical blank
;   PPUMASK   $2001  bit 3 = show background, bit 1 = show it in the leftmost 8 px
;   PPUSTATUS $2002  bit 7 = "in vertical blank" (cleared when read)
;   PPUSCROLL $2005  scroll position (two writes: X then Y)
;   PPUADDR   $2006  VRAM address (two writes: high then low)
;   PPUDATA   $2007  read/write the byte at that VRAM address
;   DMC_FREQ  $4010  bit 7 = DMC sample IRQ enable
;   APU_FRAME $4017  bit 6 = 1 inhibits the APU frame-counter IRQ

PPUCTRL   = $2000
PPUMASK   = $2001
PPUSTATUS = $2002
PPUSCROLL = $2005
PPUADDR   = $2006
PPUDATA   = $2007
DMC_FREQ  = $4010
APU_FRAME = $4017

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
    lda palette,x       ; palette: generated into build/palette.inc from assets/palettes.toml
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

    lda #$00
    sta PPUADDR         ; point the PPU address back at $0000, away from video memory,
    sta PPUADDR         ; before rendering starts (a common idiom; need unverified)

    lda #0
    sta PPUSCROLL       ; scroll X = 0
    sta PPUSCROLL       ; scroll Y = 0
    lda #%00001010      ; show background, including the leftmost 8 pixels
    sta PPUMASK

forever:
    jmp forever         ; nothing else to do; NMI work arrives in slice 3

nmi:
    rti                 ; not enabled (PPUCTRL bit 7 = 0), but the vector must point somewhere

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
