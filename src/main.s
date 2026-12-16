; Slice 1: boot, set one background colour, stop. No sprites, no NMI work yet.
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

BG_COLOR  = $21         ; a light blue in the NES palette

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

    ; Set the universal background colour: palette RAM $3F00 in the PPU's space.
    lda #$3F
    sta PPUADDR         ; high byte first
    lda #$00
    sta PPUADDR         ; then low byte
    lda #BG_COLOR
    sta PPUDATA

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

.segment "VECTORS"
    .word nmi           ; $FFFA: NMI (vertical blank)
    .word reset         ; $FFFC: reset (power on / reset button)
    .word irq           ; $FFFE: IRQ/BRK

.segment "CHARS"
    .res $2000, $00     ; 8 KiB of blank tiles; real art arrives in slice 2
