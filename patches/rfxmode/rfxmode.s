| RFXMODE (test build only, tools/build_rfxmode.py): choose at run time how EOS writes the RFX sends, to find a repair for the pan
| glide (issue #15).
|
| SysEx parameter 195:  32 = stock   33 = park   34 = +0x46   35 = park and +0x46     18 = latch the mode for reading
|   park   when a voice ends (0x10DD04), its sends go to pan 0 with bit 15 set, so the next note starts from the centre
|   +0x46  at note-on the command +0x46 = 1 goes before each send word: once before left, twice before right, as the writer for the
|          main outputs (0x60784) does for notes with a sample start offset (its form 1; ordinary notes use form 2,
|          which writes other registers and no +0x46). Here it goes before the sends in both forms
| The other commands of build 4's probe (patches/rfxprobe/rfxprobe.s) stay, except that 17 no longer counts live orphans (reads 0).
| MODE holds MAGIC + mode. Anything else (random RAM at power-on) means stock.
| ColdFire 5206e: no cmpi.b / cmp.b #imm; no byte ops on memory.

        .equ    LATCH,  0x1029E390           | probe latch; piece counter at +4 (far end of the malloc heap)
        .equ    MODE,   LATCH + 8
        .equ    MAGIC,  0x52465830           | "RFX0"
        .equ    VOICES, 0x102E9298
        .equ    CNT,    0x100071C0
        .equ    RFX,    0x10004D88           | not 0 = RFX fitted
        .equ    BLOCKS, 0x1030DDC4           | RFX voice blocks, 66 bytes each
        .equ    KEYON,  0x00095F2C
        .equ    WRITER, 0x0010E280
        .equ    VOLEND, 0x0010E970

| ---- header padding: replaces the call of 0x10E970 in 0x10DD04. 4(sp) = chip registers, 8(sp) = channel
        .section .park,"ax"
park:   tst.l   RFX
        beq.s   9f
        jsr     mode
        btst    #0,%d0
        beq.s   9f
        move.l  8(%sp),%d0
        mulu.w  #66,%d0
        addi.l  #BLOCKS,%d0
        movea.l %d0,%a1
        clr.w   2(%a1)                       | pan 0; the writer skips the sends if they are there already
        moveq   #1,%d1
        move.l  %d1,4(%a1)                   | note-on write: bit 15 set
        lea     -0x74(%sp),%sp               | the writer's volume part goes to the stack, not to the chip
        move.l  %sp,0x36(%a1)
        move.l  %a1,-(%sp)
        jsr     WRITER
        movea.l (%sp)+,%a1
        move.l  0x78(%sp),0x36(%a1)          | before the stack is freed: a tick in between may call the writer
        lea     0x74(%sp),%sp
9:      jmp     VOLEND

| ---- in the writer 0x10E280, note-on branch: a1 = block, a4 = send, a5 = send data, d6 / d5 = gains
        .section .hook,"ax"
hook:   bset    #15,%d6
        bset    #15,%d5
        jsr     cmd46
        bra.s   hook - 0x14                  | 0x10E3BC writes both words
        .globl  hook_end
hook_end:

| ---- the start pass 0x1948F4, same logic as stock, shorter; cmd46 in the room this frees
        .section .sp,"ax"
start:  move.l  %a5,-(%sp)
        move.l  %a4,-(%sp)
        movea.l 12(%sp),%a4
        movea.l 520(%a4),%a5
        move.l  %a5,%d0
        beq.s   9f
1:      move.l  %a5,-(%sp)                   | start callbacks
        movea.l 14(%a5),%a0
        jsr     (%a0)
        addq.l  #4,%sp
        movea.l (%a5),%a5
        move.l  %a5,%d0
        bne.s   1b
        movea.l 520(%a4),%a5                 | key-ons
        bra.s   7f
5:      moveq   #8,%d0
        cmp.l   26(%a5),%d0
        beq.s   6f
        pea     74(%a5)
        jsr     KEYON
        addq.l  #4,%sp
6:      movea.l (%a5),%a5
7:      move.l  %a5,%d0
        bne.s   5b
        clr.l   520(%a4)
        clr.l   524(%a4)
9:      movea.l (%sp)+,%a4
        movea.l (%sp)+,%a5
        rts
cmd46:  jsr     mode
        btst    #1,%d0
        beq.s   1f
        movea.l 0x36(%a1),%a0
        moveq   #1,%d0
        move.w  6(%a5),%d1
        or.l    %d1,%d6
        move.w  8(%a5),%d1
        or.l    %d1,%d5
        move.w  %d0,0x46(%a0)
        move.w  %d6,(%a4)
        move.w  %d0,0x46(%a0)
        move.w  %d0,0x46(%a0)
        move.w  %d5,2(%a4)
        move.l  #0x10E3EA,(%sp)              | both words are written: skip the writer's own
1:      rts

| ---- the probe
        .section .rfxp,"ax"
        .globl  xp_get, xp_set
xp_get: lea     LATCH,%a0
        move.l  4(%a0),%d1
        addq.l  #1,4(%a0)
        move.l  (%a0),%d0
        mulu.w  #11,%d1
        lsr.l   %d1,%d0
        andi.l  #0x7FF,%d0
        rts
xp_set: move.l  8(%sp),%d0
        lea     LATCH,%a1
        clr.l   4(%a1)
        lea     VOICES,%a0
        moveq   #16,%d1
        sub.l   %d1,%d0
        bne.s   1f
        move.l  CNT,(%a1)                    | 16
        rts
1:      subq.l  #1,%d0
        bne.s   3f
        clr.l   (%a1)                        | 17
        move.w  CNT+4,(%a1)
        rts
3:      subq.l  #1,%d0
        bne.s   31f
        move.l  8(%a1),(%a1)                 | 18
        rts
31:     moveq   #14,%d1                      | 32 + mode
        sub.l   %d1,%d0
        moveq   #3,%d1
        cmp.l   %d1,%d0
        bhi.s   32f
        addi.l  #MAGIC,%d0
        move.l  %d0,8(%a1)
        rts
32:     moveq   #32,%d1                      | 64 + n -> n
        sub.l   %d1,%d0
        bcs.s   9f
        moveq   #127,%d1
        cmp.l   %d1,%d0
        bhi.s   9f
        clr.l   (%a1)
        lsl.l   #2,%d0
        movea.l (%a0,%d0.l),%a0
        move.l  %a0,%d0
        beq.s   9f
        move.l  0x1A(%a0),%d0
        moveq   #28,%d1
        lsl.l   %d1,%d0
        movea.l 0x72(%a0),%a0
        move.w  0x0C(%a0),%d1
        andi.l  #0xFFF,%d1
        swap    %d1
        or.l    %d1,%d0
        move.w  0x32(%a0),%d0
        move.l  %d0,(%a1)
9:      rts
| d0 = mode 0..3, uses d1
mode:   move.l  MODE,%d0
        subi.l  #MAGIC,%d0
        moveq   #3,%d1
        cmp.l   %d1,%d0
        bls.s   1f
        moveq   #0,%d0
1:      rts
