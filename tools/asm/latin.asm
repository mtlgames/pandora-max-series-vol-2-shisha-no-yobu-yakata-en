; Mixed ASCII and original double-byte glyphs. The only two callers
; (lookahead and draw) now get s1 advanced by lookup itself.
.psx
.open "work/marker/image.bin", 0x80010000
.org 0x80016810
addiu at,t0,-0x1f             ; space is printable (no 32-byte controls)
.org 0x80016988
nop
.org 0x800169e0
nop
.org 0x80016c00
.area 0x58, 0
; 15a50 uses only at,t0..t3,v0,v1 and preserves a1,a2,t8,t9
lbu t0,0(s1)
move t8,ra
sltiu t1,t0,0x80
bnez t1,lookup
ori a1,t0,0x8000              ; ASCII -> 80 xx
lbu t1,1(s1)
sll t0,t0,8
or a1,t0,t1
addiu s1,s1,1
lookup:
addiu s1,s1,1
move a2,a0
lui t9,0x8006
retry:
sll a0,a2,2
addu a0,a0,t9
lw a0,0xf0(a0)
jal 0x80015a50
nop
beqz v0,retry
addiu a2,a2,-1
jr t8
nop
.endarea
.close
