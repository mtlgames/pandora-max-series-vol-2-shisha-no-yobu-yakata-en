; English build EXE patches for Shisha no Yobu Yakata (SLPS-02551 Rev 1).
; Image is 0x80000 bytes mapped at 0x80010000..0x80090000:
;   0x80010000..0x80075A50  original .text / .rodata / .data
;   0x80075A50..0x8008D8E0  original .bss (zeroed at boot by 0x800133D4)
;   0x8008D8E0..0x8008E000  new patch code + movie overlay state
;   0x8008E000..0x80090000  relocated English strings (packed by tools/insert.py)
.psx
.open EXE_IMG, 0x80010000

MOV_STATE   equ 0x8008DE00
MOV_DKG     equ 0x8008DE20
MOV_RIS     equ 0x8008DE40

; ---- 1. Shift SDK & game heap base from 0x8008D8E0 to 0x80090000 ----
; BSS clear loop at 0x800133D4..0x800133F4 stops at 0x8008D8E0 (preserved).
.org 0x80013410
lui a0, 0x8009
addiu a0, a0, 0

.org 0x8001D350
lui a0, 0x8009
lui a1, 0x13
ori a1, a1, 0xD8E0
jal 0x8001816C
nop

; ---- 2. Mixed 1-byte ASCII (0x20-0x7E) + 2-byte glyphs (0x80+) ----
.org 0x80016810
addiu at, t0, -0x1f

.org 0x80016988
nop

.org 0x800169E0
nop

.org 0x80016C00
.area 0x58, 0
j glyph_lookup
nop
.endarea

; ---- 3. E1[1] unsigned 8-bit width hook (2-byte choice frames 128..255 only) ----
.org 0x800285B8
j e1_hook

; ---- 3b. Backlog / 12 0B string walker: step 1 byte for ASCII (<0x80), 2 for SJIS (>=0x80) ----
.org 0x8003C840
j backlog_step
addiu t5, zero, 1

; ---- 3c. Data Converter Slot 1/2 digit writer: write ASCII '1'/'2' (0x31) at EN '1' offsets ----
.org 0x80039C94
addiu a0, a0, 0x31
lui at, 0x8004
sb a0, -0x5c90(at)          ; SLPS_025_2A36B ("Slot 1" +5)
lui at, 0x8004
sb a0, -0x5b56(at)          ; SLPS_025_2A487 ("...Slot 1" +35)
lui at, 0x8004
sb a0, -0x5b3b(at)          ; SLPS_025_2A4AE ("No Memory Card in Slot 1." +23)
lui at, 0x8004
sb a0, -0x5af3(at)          ; SLPS_025_2A4F5 ("...Slot 1" +24)
lui at, 0x8004
sb a0, -0x5a80(at)          ; SLPS_025_2A54E ("...Slot 1." +50)
lui at, 0x8004
sb a0, -0x5a26(at)          ; SLPS_025_2A5A7 ("...Slot 1." +51)
lui at, 0x8004
sb a0, -0x59d2(at)          ; SLPS_025_2A5F8 ("...Slot 1." +54)

; Data Convert guide ($s1 != 0 branch): point to start of SLPS_025_2A6EF (0x8003A6EF), not +38
.org 0x8003A104
addiu a3, a3, -0x5911

; ---- 4. Save list Western name order (Given first at 0xa4, Family at 0xa8) ----
.org 0x80029AEC
sw v1, 0xa4(s1)

.org 0x80029B00
sw v1, 0xa8(s1)

; ---- 5. Trailer movie runtime overlay hooks (DKG.STR, RISUTORA.STR) ----
.org 0x80017BF4
jal mov_open

.org 0x80017DFC
jal mov_draw

.org 0x80017E84
jal mov_submit

.org 0x80017FCC
jal mov_close

.org 0x80018114
j mov_hdr
nop

; ---- New code & data in 0x8008D8E0..0x8008E000 ----
.org 0x8008D8E0
.area 0x520, 0

glyph_lookup:
lbu t0, 0(s1)
move t8, ra
sltiu t1, t0, 0x80
bnez t1, @@ascii
ori a1, t0, 0x8000
lbu t1, 1(s1)
sll t0, t0, 8
or a1, t0, t1
addiu s1, s1, 2
b @@slot_ok
move a2, a0
@@ascii:
addiu s1, s1, 1
bgez a0, @@slot_ok
move a2, a0
move a2, zero               ; 1-byte ASCII under {font:FF} (-1) uses slot 0
@@slot_ok:
lui t9, 0x8006
@@retry:
sll a0, a2, 2
addu a0, a0, t9
lw a0, 0xf0(a0)
jal 0x80015A50
nop
beqz v0, @@retry
addiu a2, a2, -1
jr t8
nop

e1_hook:
addiu at, a2, -1
bnez at, @@done
nop
bgez a3, @@done
nop
lui t0, 0x8007
lw t0, 0x598c(t0)
nop
beqz t0, @@done
nop
lw t1, 0x148(t0)
nop
sll t1, t1, 2
addu t0, t0, t1
lw t0, 0x24(t0)
nop
lbu t1, -4(t0)
lbu t2, -3(t0)
addiu at, t1, -8
bnez at, @@done
nop
bnez t2, @@done
nop
andi a3, a3, 0xff
@@done:
j 0x800285CC
nop

backlog_step:
sltiu at, v1, 0x80
bnez at, @@ascii
addiu a0, a0, 1
addiu a0, a0, 1
addiu t0, t0, 1
@@ascii:
j 0x8003C84C
addiu t0, t0, 1

; Hook A: load movie overlay pack before streaming starts
mov_open:
addiu sp, sp, -0x20
sw ra, 0x10(sp)
sw a0, 0x14(sp)
sw a1, 0x18(sp)
sw s2, 0x1c(sp)

lui s2, hi(MOV_STATE)
addiu s2, s2, lo(MOV_STATE)
sw zero, 0x00(s2)          ; ovl_buf = 0
sw zero, 0x04(s2)          ; strip_buf = 0
addiu t0, zero, -1
sw t0, 0x08(s2)            ; frame_vlc[0] = -1
sw t0, 0x0c(s2)            ; frame_vlc[1] = -1
sw t0, 0x10(s2)            ; frame_vram = -1

; Match "DKG." or "RISU" case-insensitively on a0 (movie filename)
lbu t0, 0(a0)
lbu t1, 1(a0)
lbu t2, 2(a0)
lbu t3, 3(a0)
ori t0, t0, 0x20
ori t1, t1, 0x20
ori t2, t2, 0x20

addiu at, t0, -'d'
bnez at, @@try_ris
nop
addiu at, t1, -'k'
bnez at, @@no_ovl
nop
addiu at, t2, -'g'
bnez at, @@no_ovl
nop
addiu at, t3, -'.'
bnez at, @@no_ovl
nop
lui a0, hi(MOV_DKG)
j @@load_ovl
addiu a0, a0, lo(MOV_DKG)

@@try_ris:
addiu at, t0, -'r'
bnez at, @@no_ovl
nop
addiu at, t1, -'i'
bnez at, @@no_ovl
nop
addiu at, t2, -'s'
bnez at, @@no_ovl
nop
ori t3, t3, 0x20
addiu at, t3, -'u'
bnez at, @@no_ovl
nop
lui a0, hi(MOV_RIS)
addiu a0, a0, lo(MOV_RIS)

@@load_ovl:
jal 0x800198C0             ; load_file(path) -> malloc'd buffer
nop
beqz v0, @@no_ovl
sw v0, 0x00(s2)            ; ovl_buf
jal 0x800181DC             ; malloc(0x3c00) = 320 * 3 * 16 strip buffer
ori a0, zero, 0x3c00
sw v0, 0x04(s2)            ; strip_buf

@@no_ovl:
lw a0, 0x14(sp)
lw a1, 0x18(sp)
jal 0x80019FD4             ; original movie file lookup
nop
lw ra, 0x10(sp)
lw s2, 0x1c(sp)
addiu sp, sp, 0x20
jr ra
nop

; Hook B: capture StHEADER.frameCount - 1 into frame_vlc[0x36(fp)]
mov_hdr:
lw t0, 0x14(sp)            ; StHEADER *
lbu t1, 0x36(fp)
lw a0, 0x10(sp)            ; original 0x80018118 (also covers load delay)
lw t2, 8(t0)               ; frameCount (1-based)
sll t1, t1, 2
lui at, hi(MOV_STATE)
addiu at, at, lo(MOV_STATE)
addu at, at, t1
addiu t2, t2, -1           ; 0-based frame
j 0x8001811C
sw t2, 8(at)

; Hook C: record frame submitted to DecDCTin -> frame_vram
mov_submit:
lbu t0, 0x36(fp)           ; already flipped; old = t0 ^ 1
lui at, hi(MOV_STATE)
addiu at, at, lo(MOV_STATE)
xori t0, t0, 1
sll t0, t0, 2
addu t0, at, t0
lw t1, 8(t0)
nop
j 0x8005CBAC               ; tail-call DecDCTin(a0, a1)
sw t1, 0x10(at)

; Hook E: free overlay and strip buffers at movie end
mov_close:
addiu sp, sp, -0x18
sw ra, 0x10(sp)
sw s2, 0x14(sp)
jal 0x80018498             ; original free(0x20(fp))
nop
lui s2, hi(MOV_STATE)
addiu s2, s2, lo(MOV_STATE)
lw a0, 0x00(s2)
nop
beqz a0, @@free_strip
nop
jal 0x80018498
sw zero, 0x00(s2)
@@free_strip:
lw a0, 0x04(s2)
nop
beqz a0, @@close_done
nop
jal 0x80018498
sw zero, 0x04(s2)
@@close_done:
lw ra, 0x10(sp)
lw s2, 0x14(sp)
addiu sp, sp, 0x18
jr ra
nop

; Hook D: composite active overlay onto completed 24bpp VRAM frame before PutDispEnv(a0)
; Overlay pack format:
;   +0x00: u32 count
;   +0x04: count * 16B: { u16 first, u16 last, u16 x0, u16 y0, u16 w, u16 h, u32 data_off }
;   At ovl_buf + data_off:
;     u16 ncolors, u16 flags (bit0=opaque), u8 pal[ncolors*3] (padded to 4B), RLE bytes
mov_draw:
addiu sp, sp, -0x50
sw ra, 0x10(sp)
sw a0, 0x14(sp)
sw s0, 0x18(sp)
sw s1, 0x1c(sp)
sw s2, 0x20(sp)
sw s3, 0x24(sp)
sw s4, 0x28(sp)
sw s5, 0x2c(sp)
sw s6, 0x30(sp)
sw s7, 0x34(sp)

lui t0, hi(MOV_STATE)
addiu t0, t0, lo(MOV_STATE)
lw s0, 0x00(t0)            ; s0 = ovl_buf
lw s1, 0x04(t0)            ; s1 = strip_buf
lw t1, 0x10(t0)            ; t1 = frame_vram
beqz s0, @@draw_exit
nop
beqz s1, @@draw_exit
nop
bltz t1, @@draw_exit
nop

; Linear scan range table
lw t2, 0(s0)               ; count
addiu t3, s0, 4            ; entry ptr
@@scan:
beqz t2, @@draw_exit
nop
lhu t4, 0(t3)              ; first
lhu t5, 2(t3)              ; last
nop
sltu at, t1, t4
bnez at, @@next
nop
sltu at, t5, t1
beqz at, @@found
nop
@@next:
addiu t2, t2, -1
j @@scan
addiu t3, t3, 16

@@found:
; t3 = matched entry
lhu t4, 4(t3)              ; x0 (even)
lhu t5, 6(t3)              ; y0
lhu s6, 8(t3)              ; s6 = w (even)
lhu s7, 10(t3)             ; s7 = h (remaining rows)
lw t6, 12(t3)              ; data_off
lhu t7, 0(a0)              ; vram_x (halfwords)
lhu t8, 2(a0)              ; vram_y (lines)

srl at, t4, 1
addu t4, t4, at            ; x0 * 3 / 2
addu t7, t7, t4            ; rect.x
sh t7, 0x38(sp)
addu t8, t8, t5            ; cur_y = vram_y + y0
sh t8, 0x3a(sp)
srl at, s6, 1
addu t4, s6, at            ; rect.w = w * 3 / 2
sh t4, 0x3c(sp)

addu t6, s0, t6            ; data ptr
lhu t4, 0(t6)              ; ncolors
lhu t5, 2(t6)              ; flags
addiu s5, t6, 4            ; s5 = pal ptr (color 1 at pal+0)
sw t5, 0x40(sp)            ; save flags
sll at, t4, 1
addu t4, t4, at            ; ncolors * 3
addu s2, s5, t4
addiu s2, s2, 3
addiu at, zero, -4
and s2, s2, at             ; s2 = rle stream ptr (4-aligned)

move s3, zero              ; s3 = rem_run
move s4, zero              ; s4 = rem_lit
sw zero, 0x48(sp)          ; saved run_val

@@strip_loop:
beqz s7, @@draw_exit
nop
sltiu at, s7, 16
bnez at, @@use_rem
move t0, s7
addiu t0, zero, 16         ; sh = min(16, s7)
@@use_rem:
sh t0, 0x3e(sp)            ; rect.h = sh
sw t0, 0x44(sp)            ; save sh

lw t5, 0x40(sp)            ; flags
nop
andi at, t5, 1
bnez at, @@decode_strip    ; opaque: skip StoreImage!
nop
addiu a0, sp, 0x38
jal 0x800417C0             ; StoreImage(&rect, strip_buf)
move a1, s1
jal 0x800414B4             ; DrawSync(0)
move a0, zero

@@decode_strip:
lw t0, 0x44(sp)            ; sh
lw t9, 0x48(sp)            ; restore run_val
multu s6, t0
mflo t0                    ; t0 = px_left = w * sh
move t1, s1                ; t1 = dst ptr

@@px_loop:
beqz t0, @@upload_strip
nop
bnez s3, @@do_run
nop
bnez s4, @@do_lit
nop
lbu t2, 0(s2)              ; read RLE control byte
addiu s2, s2, 1
sltiu at, t2, 128
beqz at, @@start_lit
nop
; run of (t2 + 1) of next byte
lbu t9, 0(s2)
addiu s2, s2, 1
move s3, t2                ; remaining after this pixel = t2
j @@emit_px
move t3, t9

@@start_lit:
addiu s4, t2, -128         ; remaining after this pixel = t2 - 128
lbu t3, 0(s2)
j @@emit_px
addiu s2, s2, 1

@@do_run:
addiu s3, s3, -1
j @@emit_px
move t3, t9

@@do_lit:
addiu s4, s4, -1
lbu t3, 0(s2)
addiu s2, s2, 1

@@emit_px:
beqz t3, @@px_skip
nop
addiu t3, t3, -1
sll at, t3, 1
addu t3, t3, at            ; (idx - 1) * 3
addu t3, s5, t3
lbu t4, 0(t3)
lbu t5, 1(t3)
lbu t6, 2(t3)
sb t4, 0(t1)
sb t5, 1(t1)
sb t6, 2(t1)
@@px_skip:
addiu t1, t1, 3
j @@px_loop
addiu t0, t0, -1

@@upload_strip:
sw t9, 0x48(sp)            ; save run_val across SDK calls
addiu a0, sp, 0x38
jal 0x80041760             ; LoadImage(&rect, strip_buf)
move a1, s1
jal 0x800414B4             ; DrawSync(0)
move a0, zero

lw t0, 0x44(sp)            ; sh
lhu t1, 0x3a(sp)           ; rect.y
nop
subu s7, s7, t0
addu t1, t1, t0
j @@strip_loop
sh t1, 0x3a(sp)

@@draw_exit:
lw ra, 0x10(sp)
lw a0, 0x14(sp)
lw s0, 0x18(sp)
lw s1, 0x1c(sp)
lw s2, 0x20(sp)
lw s3, 0x24(sp)
lw s4, 0x28(sp)
lw s5, 0x2c(sp)
lw s6, 0x30(sp)
lw s7, 0x34(sp)
j 0x80041CE4               ; tail-call PutDispEnv(a0)
addiu sp, sp, 0x50

.endarea

; ---- Movie overlay state & archive paths ----
.org MOV_STATE
.area 0x60, 0
.dw 0, 0, 0, 0, 0          ; +00 ovl_buf, +04 strip_buf, +08 vlc0, +0c vlc1, +10 frame_vram
.org MOV_DKG
.asciiz "\SYSG.GRP\MOV_DKG.OVL"
.org MOV_RIS
.asciiz "\SYSG.GRP\MOV_RIS.OVL"
.endarea

.close
