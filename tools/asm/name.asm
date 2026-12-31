; English 1-byte ASCII Name Entry upgrade for OVERLAY.GRP/NAME.BIN.
; Supports up to 10 ASCII characters (capped at 72 px) each for Given (left) and Family (right),
; Western order, direct letter typing on Circle, pixel-accurate cursor highlight,
; and widened 180 px Name window (moving Tabs to x=200, w=104).
; Original NAME.BIN ends at 0x1FE4 (0x801CF8C4), BSS ends at 0x801CF8DC.
; New buffers & code live at 0x801CFC00..0x801D04E0 (file size 0x2C00, << 48 KB limit).
.psx
.open NAME_IMG, 0x801CD8E0

BUF_GIVEN   equ 0x801CFC00    ; 16 bytes (max 10 chars + NUL), lo = -0x400
BUF_FAMILY  equ 0x801CFC10    ; 16 bytes (max 10 chars + NUL), lo = -0x3F0
FMT_NAME    equ 0x801CFC20    ; widened format string, lo = -0x3E0
WIN_NAME    equ 0x801CF51C
NAME_ARGS   equ 0x801CEEF4    ; [0] = Given ptr, [1] = Family ptr
MAX_LEN     equ 10
MAX_PX      equ 72            ; matches tools/textform.py {"given": 72, "family": 72}
FAMILY_X    equ 90            ; 0x5A

; ---- 1. Arg list for Name window: Given first (left), Family second (right) ----
.org NAME_ARGS
.dw BUF_GIVEN, BUF_FAMILY

; ---- 2. Widen Name window (144 -> 180 px) and shift Tab window (x=200, w=104) ----
.org 0x801CE964
ori t0, zero, 0xB4
.org 0x801CE994
ori a1, zero, 0xB4

.org 0x801CEA8C
ori t0, zero, 0xC8
.org 0x801CEA9C
ori t0, zero, 0x68
.org 0x801CEACC
ori a1, zero, 0x68
.org 0x801CEAD4
ori t0, zero, 0xC8

; ---- 3. Point all 5 Name-window redraws to FMT_NAME (-0x3E0) ----
.org 0x801CDA50
addiu a1, a1, -0x3E0
.org 0x801CDABC
addiu a1, a1, -0x3E0
.org 0x801CE170
addiu a1, a1, -0x3E0
.org 0x801CE5B0
addiu a1, a1, -0x3E0
.org 0x801CE988
addiu a3, a3, -0x3E0

; ---- 4. Init Given (-0xb5c) -> BUF_GIVEN and Family (-0xb60) -> BUF_FAMILY ----
.org 0x801CD974
addiu a1, a1, -0x400
.org 0x801CD97C
lw a0, -0xb5c(a0)
.org 0x801CD98C
addiu a1, a1, -0x3F0
.org 0x801CD994
lw a0, -0xb60(a0)

; ---- 5. Trim & non-empty checks use BUF_GIVEN / BUF_FAMILY ----
.org 0x801CD9DC
addiu a0, a0, -0x400
.org 0x801CD9EC
addiu a0, a0, -0x3F0
.org 0x801CD9FC
lbu t0, -0x400(t0)
.org 0x801CDA04
lbu t1, -0x3F0(t1)

; Also allow single-name mode when default_family (-0xb60) == 0:
; 0x801CDA10 originally checked beqz t1, invalid; if family==0 & default_family==0 it's valid.
.org 0x801CDA10
j name_check_family
nop

; ---- 6. Duplicate-name check uses BUF_GIVEN (-0x400) and BUF_FAMILY (-0x3F0) ----
.org 0x801CE824
addiu a0, a0, -0x400
.org 0x801CE84C
addiu a0, a0, -0x3F0
.org 0x801CE87C
addiu a0, a0, -0x400
.org 0x801CE8A4
addiu a0, a0, -0x3F0

; ---- 7. Save routine writes 0x01 + BUF_GIVEN + NUL + BUF_FAMILY + NUL ----
.org 0x801CDB00
addiu a0, a0, -0x400
.org 0x801CDB1C
addiu a0, a0, -0x3F0

; ---- 8. Hook Cancel re-pad (no-op in 1-byte ASCII mode) ----
.org 0x801CED9C
jr ra
nop

; ---- 9. Hook init_buf, trim_buf, add_char, edit_ops, cursor_draw ----
.org 0x801CED44
j name_init_buf
nop

.org 0x801CE784
j name_trim_buf
nop

.org 0x801CDCF8
j name_add_char
nop

.org 0x801CE07C
j name_edit_ops
nop

.org 0x801CEC90
j name_cursor_draw
nop

; ---- New data & routines at 0x801CFC00 ----
.org BUF_GIVEN
.area 0x20, 0
.endarea

.org FMT_NAME
.area 0x40, 0
; {clear}{spacing:00}{xy:0004} 5x(86 5F) {xy:5A04} 5x(86 5F) {spacing:01}{xy:0000}{string}{xy:5A00}{string}\0
.db 0x01, 0x08
.db 0x02, 0x0F, 0x00
.db 0x03, 0x19, 0x00, 0x04
.db 0x86, 0x5F, 0x86, 0x5F, 0x86, 0x5F, 0x86, 0x5F, 0x86, 0x5F
.db 0x03, 0x19, FAMILY_X, 0x04
.db 0x86, 0x5F, 0x86, 0x5F, 0x86, 0x5F, 0x86, 0x5F, 0x86, 0x5F
.db 0x02, 0x0F, 0x01
.db 0x03, 0x19, 0x00, 0x00, 0x01, 0x1F
.db 0x03, 0x19, FAMILY_X, 0x00, 0x01, 0x1F
.db 0x00
.endarea

.org 0x801CFC60
.area 0x880, 0

; Check t1 (BUF_FAMILY[0]) non-zero unless default_family (-0xb60) is NULL
name_check_family:
bnez t1, @@ok
nop
lui t2, 0x801D
lw t2, -0xb60(t2)
nop
beqz t2, @@ok
nop
j 0x801CDA28               ; invalid name
nop
@@ok:
j 0x801CDA18               ; proceed to dup check
nop

; Copy 1-byte ASCII default name a0 into 16-byte buffer a1 (max MAX_LEN chars)
name_init_buf:
sb zero, 0(a1)
beqz a0, @@done
move t0, zero
@@loop:
sltiu at, t0, MAX_LEN
beqz at, @@term
nop
lbu t1, 0(a0)
addiu a0, a0, 1
beqz t1, @@term
nop
addu t2, a1, t0
sb t1, 0(t2)
j @@loop
addiu t0, t0, 1
@@term:
addu t2, a1, t0
sb zero, 0(t2)
@@done:
jr ra
nop

; Trim leading and trailing ASCII spaces (0x20) in-place on 1-byte string a0
name_trim_buf:
move t0, a0
@@skip_lead:
lbu t1, 0(t0)
nop
addiu at, t1, -0x20
beqz at, @@next_lead
nop
j @@copy_init
move t2, a0
@@next_lead:
j @@skip_lead
addiu t0, t0, 1
@@copy_init:
move t3, a0                ; t3 = one past last non-space
@@copy:
lbu t1, 0(t0)
addiu t0, t0, 1
sb t1, 0(t2)
beqz t1, @@trim_end
addiu t2, t2, 1
addiu at, t1, -0x20
beqz at, @@copy
nop
j @@copy
move t3, t2
@@trim_end:
sb zero, 0(t3)
jr ra
nop

; Helper: map slot a0 (0..19) -> v0 = buf ptr, v1 = idx (0..9), t8 = strlen(buf)
slot_info:
sltiu at, a0, MAX_LEN
beqz at, @@fam
nop
lui v0, 0x801D
addiu v0, v0, -0x400       ; BUF_GIVEN
j @@len
move v1, a0
@@fam:
lui v0, 0x801D
addiu v0, v0, -0x3F0       ; BUF_FAMILY
addiu v1, a0, -MAX_LEN
@@len:
move t8, zero
@@len_loop:
addu at, v0, t8
lbu t9, 0(at)
nop
beqz t9, @@len_done
nop
j @@len_loop
addiu t8, t8, 1
@@len_done:
jr ra
nop

; Helper: redraw Name window
redraw_name:
addiu sp, sp, -0x10
sw ra, 0x0(sp)
lui a0, 0x801D
addiu a0, a0, -0xAE4       ; WIN_NAME
lui a1, 0x801D
addiu a1, a1, -0x3E0       ; FMT_NAME
lui a2, 0x801D
addiu a2, a2, -0x110C      ; NAME_ARGS
jal 0x800159C8
nop
lw ra, 0x0(sp)
addiu sp, sp, 0x10
jr ra
nop

; Helper: pixel advance (glyph_width + 1) of ASCII byte a1 in font slot 0 -> v0
; Clobbers only a0, a1, a2, v0, v1, t0..t3, at. Preserves t4..t9, a3, and all s*.
char_px:
addiu sp, sp, -0x10
sw ra, 0x0(sp)
lui a0, 0x8006
lw a0, 0x00F0(a0)          ; font slot 0 (NAMEFONT.BIN)
ori a1, a1, 0x8000
ori a2, zero, 1
jal 0x80015A50
nop
beqz v0, @@def
nop
lbu v0, 2(v0)              ; glyph width
nop
j @@done
addiu v0, v0, 1
@@def:
addiu v0, zero, 6
@@done:
lw ra, 0x0(sp)
addiu sp, sp, 0x10
jr ra
nop

; Helper: total pixel width of NUL-terminated 1-byte string a0 -> v0
; Clobbers a0, a1, a2, v0, v1, t0..t5, at. Preserves t6..t9, a3, and all s*.
buf_px:
addiu sp, sp, -0x10
sw ra, 0x0(sp)
move t4, a0                ; ptr
move t5, zero              ; total px
@@loop:
lbu a1, 0(t4)
nop
beqz a1, @@done
nop
jal char_px
nop
addu t5, t5, v0
j @@loop
addiu t4, t4, 1
@@done:
move v0, t5
lw ra, 0x0(sp)
addiu sp, sp, 0x10
jr ra
nop

; Direct letter typing on Circle (from 0x801CDCF8): v0 = (ascii << 8) | 0x85
name_add_char:
srl t7, v0, 8              ; t7 = ASCII char
lui t0, 0x801D
lhu a0, -0x1094(t0)        ; current slot (0..19)
nop
jal slot_info              ; v0 = buf, v1 = idx, t8 = len
nop
; Clamp idx <= len so we never leave NUL gaps
sltu at, t8, v1
beqz at, @@idx_ok
nop
move v1, t8
@@idx_ok:
sltiu at, v1, MAX_LEN
beqz at, @@add_done        ; field full (10 chars)
nop
; Reject if resulting pixel width exceeds MAX_PX (72 px)
move t6, v0                ; t6 = buf
move t9, v1                ; t9 = idx
move a3, a0                ; a3 = slot
jal buf_px
move a0, t6
move s1, v0                ; s1 = current buf_px (dead at 0x801CDCF8, restored at 0x801CDE28)
jal char_px
move a1, t7
addu s1, s1, v0            ; s1 = current + new_char_px
beq t9, t8, @@chk_px       ; appending: no replaced char
nop
addu t0, t6, t9
lbu a1, 0(t0)
nop
jal char_px
nop
subu s1, s1, v0            ; s1 -= old_char_px
@@chk_px:
sltiu at, s1, MAX_PX + 1
beqz at, @@add_done        ; over MAX_PX (72 px)
nop
move v0, t6
move v1, t9
move a0, a3
addu t1, v0, v1
sb t7, 0(t1)               ; store char
bne v1, t8, @@advance      ; overwriting existing char
nop
sb zero, 1(t1)             ; appending -> write new NUL terminator
@@advance:
; Advance slot within field (if < MAX_LEN-1), or if at MAX_LEN-1 stay
sltiu at, v1, MAX_LEN - 1
beqz at, @@stay
nop
addiu a0, a0, 1
lui at, 0x801D
sh a0, -0x1094(at)
@@stay:
ori a1, zero, 1
jal 0x8001BF04             ; SFX confirm
move a0, zero
jal redraw_name
nop
@@add_done:
j 0x801CDE1C               ; return 0 from 0x801CDC6C
move v0, zero

; Edit buttons (from 0x801CE07C): X=Back, Square=Del, Triangle=Insert space, L1/R1=Cursor
name_edit_ops:
addiu sp, sp, -0x10
sw ra, 0x0(sp)
lui s4, 0x801D
lhu s4, -0x1094(s4)        ; s4 = slot (0..19)
lui s0, 0x8008
lhu s0, -0x7AB6(s0)        ; pad edge
move s1, zero

andi t0, s0, 0x4000        ; Cross = Backspace
bnez t0, @@do_back
andi t0, s0, 0x8000        ; Square = Delete at cursor
bnez t0, @@do_del
andi t0, s0, 0x1000        ; Triangle = Insert space
bnez t0, @@do_ins
nop
j @@check_lr
nop

@@do_back:
jal slot_info
move a0, s4
beqz v1, @@back_try_prev
nop
; Clamp v1 <= len
sltu at, t8, v1
beqz at, @@back_step
nop
move v1, t8
@@back_step:
addiu v1, v1, -1
; Compute new slot = (s4 < 10 ? v1 : 10 + v1)
sltiu at, s4, MAX_LEN
bnez at, @@back_g
move s4, v1
addiu s4, v1, MAX_LEN
@@back_g:
lui at, 0x801D
sh s4, -0x1094(at)
j @@shift_left
nop

@@back_try_prev:
; If at start of Family (slot 10), jump to end of Given
sltiu at, s4, MAX_LEN
bnez at, @@ret_zero
nop
jal slot_info
move a0, zero              ; len of Given in t8
sltiu at, t8, MAX_LEN
bnez at, @@set_s4
move s4, t8
addiu s4, zero, MAX_LEN - 1
@@set_s4:
lui at, 0x801D
sh s4, -0x1094(at)
j @@ret_zero
nop

@@do_del:
jal slot_info
move a0, s4
sltu at, v1, t8
beqz at, @@ret_zero        ; nothing under cursor
nop

@@shift_left:
addu t1, v0, v1
@@sl_loop:
lbu t2, 1(t1)
nop
sb t2, 0(t1)
bnez t2, @@sl_loop
addiu t1, t1, 1
ori a1, zero, 2
jal 0x8001BF04             ; SFX cancel
move a0, zero
jal redraw_name
nop
j @@ret_one
nop

@@do_ins:
jal slot_info
move a0, s4
sltiu at, t8, MAX_LEN
beqz at, @@ret_zero        ; full
nop
sltu at, t8, v1
beqz at, @@ins_shift
nop
move v1, t8
@@ins_shift:
; Reject if inserting a space (0x20) exceeds MAX_PX (72 px)
move t6, v0                ; t6 = buf
move t9, v1                ; t9 = idx
jal buf_px
move a0, t6
move t7, v0                ; t7 = current buf_px (preserved by char_px)
jal char_px
ori a1, zero, 0x20
addu t7, t7, v0
sltiu at, t7, MAX_PX + 1
beqz at, @@ret_zero        ; over MAX_PX (72 px)
nop
move v0, t6
move v1, t9
addu t1, v0, t8            ; start at NUL
@@sr_loop:
lbu t2, 0(t1)
nop
sb t2, 1(t1)
addu at, v0, v1
beq t1, at, @@sr_done
nop
j @@sr_loop
addiu t1, t1, -1
@@sr_done:
ori t2, zero, 0x20         ; space
sb t2, 0(t1)
ori a1, zero, 1
jal 0x8001BF04
move a0, zero
jal redraw_name
nop
j @@ret_one
nop

@@check_lr:
andi t0, s0, 0x0400        ; L1 = Left
beqz t0, @@check_r1
nop
beqz s4, @@check_r1
nop
addiu at, s4, -MAX_LEN
beqz at, @@l1_jump_given
nop
addiu s4, s4, -1
j @@save_slot
ori s1, s1, 1
@@l1_jump_given:
jal slot_info
move a0, zero
sltiu at, t8, MAX_LEN
bnez at, @@l1_set
move s4, t8
addiu s4, zero, MAX_LEN - 1
@@l1_set:
j @@save_slot
ori s1, s1, 1

@@check_r1:
andi t0, s0, 0x0800        ; R1 = Right
beqz t0, @@save_slot
nop
jal slot_info
move a0, s4
sltiu at, s4, MAX_LEN
beqz at, @@r1_fam
nop
; In Given: if idx < len && idx < MAX_LEN-1 -> slot++, else if default_family != 0 -> slot = MAX_LEN
sltu at, v1, t8
beqz at, @@r1_to_fam
nop
sltiu at, v1, MAX_LEN - 1
beqz at, @@r1_to_fam
nop
addiu s4, s4, 1
j @@save_slot
ori s1, s1, 1
@@r1_to_fam:
lui t1, 0x801D
lw t1, -0xb60(t1)
nop
beqz t1, @@save_slot
nop
addiu s4, zero, MAX_LEN
j @@save_slot
ori s1, s1, 1

@@r1_fam:
sltu at, v1, t8
beqz at, @@save_slot
nop
sltiu at, v1, MAX_LEN - 1
beqz at, @@save_slot
nop
addiu s4, s4, 1
ori s1, s1, 1

@@save_slot:
lui at, 0x801D
sh s4, -0x1094(at)
@@ret_zero:
lw ra, 0x0(sp)
addiu sp, sp, 0x10
jr ra
move v0, zero

@@ret_one:
lw ra, 0x0(sp)
addiu sp, sp, 0x10
jr ra
ori v0, zero, 1

; Pixel-accurate cursor highlight (from 0x801CEC90)
name_cursor_draw:
addiu sp, sp, -0x58
sw ra, 0x40(sp)
sw s0, 0x44(sp)
sw s1, 0x48(sp)
sw s2, 0x4c(sp)
sw s3, 0x50(sp)
sw s4, 0x54(sp)

move s0, a0
lw v0, 0x0c(s0)            ; window ptr
lui at, 0x801D
addiu at, at, -0xAE4       ; WIN_NAME (0x801CF51C)
beq v0, at, @@prop_cursor
nop

; Non-name cursor (keyboard grid / composition bar): original math
lhu t0, 0x68(v0)
lhu t1, 0x6a(v0)
lhu t2, 0x08(s0)
lhu t3, 0x0a(s0)
lbu t4, 0x63(v0)
lbu t5, 0x64(v0)
addiu t4, t4, 0x0f
addiu t5, t5, 0x10
mult t4, t2
mflo t4
mult t5, t3
mflo t5
addu t0, t0, t4
addiu t0, t0, -1
addu t1, t1, t5
addiu t1, t1, -1
lui t2, 0x0011
ori t2, t2, 0x0011         ; 17x17 box
j @@emit_cursor
nop

@@prop_cursor:
; Measure pixel x of slot s0->0x08 inside Given (x=0) or Family (x=FAMILY_X)
lhu a0, 0x08(s0)           ; slot 0..19
nop
jal slot_info              ; v0 = buf, v1 = idx, t8 = len
nop
move s1, v0                ; s1 = buf ptr
move s3, v1                ; s3 = idx (preserved across 0x80015A50!)
sltiu at, a0, MAX_LEN
bnez at, @@start_x
move s2, zero              ; Given field_x = 0
addiu s2, zero, FAMILY_X   ; Family field_x = 90
@@start_x:
; Clamp s3 <= len (t8)
sltu at, t8, s3
beqz at, @@px_sum
nop
move s3, t8
@@px_sum:
; Sum glyph width + 1 for s4 = 0 .. s3-1 using font0 (0x800600F0) -> 0x80015A50
move s4, zero              ; s4 = i
@@sum_loop:
beq s4, s3, @@cur_w
nop
addu t7, s1, s4
lbu a1, 0(t7)
lui t7, 0x8006
lw a0, 0x00F0(t7)          ; font slot 0 (NAMEFONT.BIN)
ori a1, a1, 0x8000
jal 0x80015A50
nop
beqz v0, @@sum_def
nop
lbu t7, 2(v0)              ; glyph width
nop
j @@sum_add
addiu t7, t7, 1
@@sum_def:
addiu t7, zero, 6
@@sum_add:
addu s2, s2, t7
j @@sum_loop
addiu s4, s4, 1

@@cur_w:
; Width of cursor box at char s1[s3] (or 8 px if at end/NUL)
addu t7, s1, s3
lbu a1, 0(t7)
nop
beqz a1, @@empty_w
nop
lui t7, 0x8006
lw a0, 0x00F0(t7)
ori a1, a1, 0x8000
jal 0x80015A50
nop
beqz v0, @@empty_w
nop
lbu t2, 2(v0)
nop
addiu t2, t2, 2
j @@build_xy
nop
@@empty_w:
addiu t2, zero, 8

@@build_xy:
lui t7, 0x0011
or t2, t2, t7              ; (17 << 16) | cur_w
lw v0, 0x0c(s0)            ; reload WIN_NAME
nop
lhu t0, 0x68(v0)           ; win->x
lhu t1, 0x6a(v0)           ; win->y
nop
addu t0, t0, s2
addiu t0, t0, -1
addiu t1, t1, -1

@@emit_cursor:
sll t1, t1, 16
andi t0, t0, 0xFFFF
or t0, t0, t1
sw t0, 0x20(sp)
sw t2, 0x2c(sp)
sw zero, 0x24(sp)
sw zero, 0x28(sp)
lui t0, 0x0100
ori t0, t0, 0x0100
sw t0, 0x30(sp)
lw t0, 0x10(s0)
lhu t1, 0x80(v0)
sw t0, 0x34(sp)
addiu t1, t1, 1
sh t1, 0x38(sp)
jal 0x80034110
addiu a0, sp, 0x20

lw ra, 0x40(sp)
lw s0, 0x44(sp)
lw s1, 0x48(sp)
lw s2, 0x4c(sp)
lw s3, 0x50(sp)
lw s4, 0x54(sp)
addiu sp, sp, 0x58
jr ra
nop

.endarea
.close
