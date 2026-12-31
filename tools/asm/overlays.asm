; Overlay code patches for ADVMAIN.BIN and DKGD_0.BIN.
.psx
; ---- ADVMAIN.BIN: use 1-byte strlen (0x8003DC58) instead of 2-byte pair count ----
.open ADV_IMG, 0x801CD8E0

.org 0x801CE400
jal 0x8003DC58
.org 0x801CE408
nop

.org 0x801CE494
jal 0x8003DC58
.org 0x801CE49C
nop

.close

; ---- DKGD_0.BIN: widen all 16 preview text boxes to 300 px (0x12C) ----
.open DKGD_IMG, 0x801CD8E0

; 0x160..0x8C0: w = 250 -> 300, x = 20 -> 10
.org 0x801D01E4
addiu a1, zero, 0x12C
.org 0x801D01F4
addiu v0, zero, 0x0A

.org 0x801D094C
addiu a1, zero, 0x12C
.org 0x801D095C
addiu v0, zero, 0x0A

.org 0x801D1138
addiu a1, zero, 0x12C
.org 0x801D1148
addiu v0, zero, 0x0A

.org 0x801D24E0
addiu a1, zero, 0x12C
.org 0x801D24F0
addiu v0, zero, 0x0A

.org 0x801D2F74
addiu a1, zero, 0x12C
.org 0x801D2F84
addiu v0, zero, 0x0A

.org 0x801D3018
addiu a1, zero, 0x12C
.org 0x801D3028
addiu v0, zero, 0x0A

.org 0x801D3968
addiu a1, zero, 0x12C
.org 0x801D3978
addiu v0, zero, 0x0A

.org 0x801D3E78
addiu a1, zero, 0x12C
.org 0x801D3E88
addiu v0, zero, 0x0A

; 0xAF8, 0xBD0: w = 256 -> 300, keep h = 240 (not 300!), x = 16 -> 10
.org 0x801D4BF0
addiu a1, zero, 0x12C
.org 0x801D4BF8
addiu a2, zero, 0xF0
.org 0x801D4C1C
addiu v0, zero, 0x0A

.org 0x801D5198
addiu a1, zero, 0x12C
.org 0x801D519C
addiu a2, zero, 0xF0
.org 0x801D51A8
addiu v0, zero, 0x0A

; 0xDAC, 0xF74..0x1274: w = 255 -> 300
.org 0x801D5E18
addiu a1, zero, 0x12C

.org 0x801D6938
addiu a1, zero, 0x12C

.org 0x801D7014
addiu a1, zero, 0x12C

.org 0x801D7690
addiu a1, zero, 0x12C

.org 0x801D7D74
addiu a1, zero, 0x12C

.org 0x801D83D4
addiu a1, zero, 0x12C

; Y0008.TIM "Terror" stamp sprite: widen 50 -> 112 px (x=4..107), pivot cx=56, screen x=253
.org 0x801D4D88
addiu v0, zero, 0xFD
.org 0x801D4D98
addiu v0, zero, 0x38
.org 0x801D4DA8
addiu v0, zero, 0x70

.close
