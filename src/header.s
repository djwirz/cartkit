; iNES header: 16 bytes at the start of the .nes file. Emulators read it to learn
; what the cartridge contains. The real NES never sees it (see cfg/nrom.cfg).

.segment "HEADER"
    .byte "NES", $1A    ; magic: "NES" then MS-DOS end-of-file
    .byte 2             ; PRG ROM size in 16 KiB units: 2 = 32 KiB
    .byte 1             ; CHR ROM size in 8 KiB units: 1 = 8 KiB
    .byte %00000000     ; flags 6: mapper low nibble 0, horizontal mirroring, no battery
    .byte %00000000     ; flags 7: mapper high nibble 0 (so mapper 0 = NROM, ADR 0003)
    .byte 0, 0, 0, 0, 0, 0, 0, 0  ; rest unused
