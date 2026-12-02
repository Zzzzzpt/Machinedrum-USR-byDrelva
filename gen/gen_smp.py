"""SMP-PL "SAMPLE PLAYER" 1.1 (was SMP-GR until 0.8): plays one of the 21 INTERNAL samples (the E12 slots, replaceable through Sample Manager) under
our own machine name, with pitch, start point, decay, reverse and level. Simulator prototype: nothing is built here.
The sample access follows Elektron's public MDS example (refs/MDS/machines/examples/sample_playback/sample_player.inc):
SAMPLE_INFO at every TRIG (length and native step), SAMPLE_READ in RENDER (32 positions in temporary Y -> PCM in
temporary X). Ours adds PTCH (the step is multiplied by P / 32768, so 64 is the original pitch and 16 steps are an
octave) and REV (the step is made negative and the start counted from the end).
0.1 was silent on the unit (2026-11-15) while Elektron's own example played. 0.1 was our only machine with the pitch
parameter not in first place, and it read P at TRIG. 0.2 has PTCH first, as every machine of ours that works, and reads
P in every RENDER (so pitch also follows the knob and the LFO while the sample plays). SMPL shows the sample names.
0.3: DEC uses our own law instead of the MD decay transform
(gen_dec.DECAY, 10 ms x 200^(DEC/126), 126 = 2 s, 127 holds), so at the default the sample plays whole; LEV defaults to 127.
0.6 (2026-11-16): PTCH 64 is the original pitch on every slot (SPEED table), LOOP repeats a piece from the
start (0 off, 127 the whole rest; forward only, ignored with REV) and ATK fades the start in (our DEC law, per block of 32).
0.7 (2026-11-16): LEV defaults to 64; SMPL is a raw 0..127 knob with the 21 slots spread over its first half
(slot = floor(SMPL x 21/64), about 3 settings each over 0..63; from 61 up it stays on the last slot).
0.8 (2026-11-16: 0..63 did not feel linear, the last slot took half the knob): 5 settings per slot, the same for
all 21 (slot = floor(SMPL / 5) over 0..104, 82 % of the knob); from 105 up it stays on the last slot.
0.9 (2026-11-16): renamed SMP-GR SAMPLE GROUP -> SMP-PL SAMPLE PLAYER (murdenihcam's granulator is called SMP-GR). Sound as 0.8.
1.0 (2026-11-16): SPEED table for the new cuts: 01 D1, 06 D2, 11 F3 now stored at 1/4 (were 1/8). Code as 0.9.
1.1 (2026-11-16): also 07 F1, 10 F2 (first 0.85 / 0.74 s) and 21 AC (whole chord) at 1/4. Code as 0.9.
1.2 (2026-11-17): NAMES and SPEED of a new sample bank. Declick fix: a jump of more than full
scale (retrigger of a loud low sound in the middle) saturated in x0 and left a step (0.19 on one sample); the fade now holds
half the jump, added twice per sample (+32 cycles a block while it fades).
1.3 (2026-11-22): LEV out (the track VOL already does it), SCAN in its place: at each trig the start is moved a random
amount further in, up to (frames from STRT to the end) x (SCAN/128)^2 (0 off, 127 anywhere up to the end; with REV it moves
toward the front, as STRT does). The machine's own level is fixed at the old LEV default, 64 = 0.5, so kits keep their loudness.
Also 0.7: no clicks at a retrigger or at the LOOP point. The jump between the last sample before and the first after
is added back to the output and fades out (time constant 16 samples, about 0.4 ms, over 5 blocks), so the wave joins
without a step. An empty slot after a sound fades the old one out the same way.
1.4 (2026-11-25: quicker rebuilds when the samples change): the SPEED code has no branch, so
every NAMES/SPEED set runs the same instructions and the cycles stay the same. tools/smp_rebuild.py fast then patches the
two mask words (SPDW1+1, SPDW2+1) and the names and keeps the stamp of the certified reference (no certifier). Sound as 1.3.
1.5 (2026-11-29): SCAN reaches a third of what it did (rest x (SCAN/128)^2 / 3), so the whole knob starts where
there is sound (1.4: past ~85 the start fell in the tail). REV is a chance per trig instead of a switch: 0 never backwards,
127 always, in between each trig draws (same random state as SCAN). 1.4: gen/history/gen_smp_v14.py, usr/archive/smp_pl_v14.
1.6 (2026-12-01): the same sound as 1.5, fewer cycles: the loop wrap only touches the positions from the jump on (none
when the block has no jump), instead of testing all 32.
Service costs to add to the simulated cycles (MDS standard): SAMPLE_INFO 149, SAMPLE_READ 1258 for 32 frames.
Writes usr/Synths/SMP-PL_Sample_Player/smp_gr.asm56k + .json. Run from the repository root: python gen/gen_smp.py"""
import os, json, math
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Our DEC law: the DECAY routine is taken as text from gen_dec.py (importing that file would run its edits).
def q(v): return '$%06x' % (int(round(v * 8388608)) & 0xFFFFFF)
_SRC = open(os.path.join(ROOT, 'gen', 'gen_dec.py'), encoding='utf-8').read()
DECAY = _SRC.split("DECAY = " + "'" * 3, 1)[1].split("'" * 3 + " % (HOLD, LOGB8)", 1)[0] % (q(126.5 / 128), q(math.log2(200 ** (128 / 126)) / 8))
K1 = q(1 - math.exp(-1 / 441))

# SMPL names by Sample Manager slot (display numbers 01-21): up to two capitals or digits each, shown after the
# number ('K1' shows 01K1); empty = the number only. Set yours with tools/smp_rebuild.py write, then build.
NAMES = ['', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '']
NAMES = ['%02d%s' % (i + 1, n) for i, n in enumerate(NAMES)]
# 0.6: how slowed down each slot is stored (display order): 0 = 1/1, 1 = 1/2, 2 = 1/4, 3 = 1/8. The machine divides the
# step by 2^k, so PTCH 64 is the original pitch on every slot. Change with NAMES when the samples change, then rebuild.
SPEED = [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]
SPD1 = sum(1 << i for i, k in enumerate(SPEED) if k & 1)
SPD2 = sum(1 << i for i, k in enumerate(SPEED) if k & 2)
# 0.8: SMPL settings of each slot (display order): 5 each, slot i from 5 i, the last one up to 127.
SMPW = 5
SMPL_LO = [SMPW * i for i in range(21)]
SMPL_HI = [SMPL_LO[i + 1] - 1 for i in range(20)] + [127]
KSMP = '$%06x' % -(-8388608 // SMPW)   # 1/5 rounded up, so 5 k x KSMP is never below k
KDC = q(math.exp(-1 / 16))      # declick: the jump falls by 1/e every 16 samples
NDC = 5                         # blocks it is applied after the jump (160 samples: e^-10)

ASM = '''; SMP-PL: SAMPLE PLAYER 1.6 (gen/gen_smp.py). Plays an INTERNAL sample slot (the E12 samples, also the replaced ones).
; Parameters: Y+1 PTCH (P, 32768 = original) / Y+2 SMPL (raw 0..127, slot = floor(SMPL / 5), at most 20) / Y+3 STRT / Y+4 DEC (setting / 128, our law) / Y+5 REV / Y+6 SCAN (0 off)
;             Y+7 LOOP (0 off) / Y+8 ATK (0 instant, our law)
; State: Y+9 position (integer) / Y+10 position (fraction) / Y+11 envelope / Y+12 active / Y+14 slot of this voice /
;        Y+15 length / Y+16 step at PTCH 64 (Q16.16: SAMPLE_INFO's, divided by the stored speed) / Y+17 direction (0 forward) /
;        Y+18 loop end (0 = no loop) / Y+19 loop length / Y+20 rest of the attack (falls from 1 to 0) / Y+21 level of this block
;        Y+22 declick: what is still added / Y+23 blocks of it left / Y+24 last output / Y+25 jump before this block's
;        first sample (retrigger, or the loop wrapped at the block edge) / Y+26 index of a loop jump inside the block (0 none) /
;        Y+27 the loop wrapped at the end of this block (becomes Y+25 for the next one) / Y+28 random state (SCAN)
        section SMP_GR
INIT:
        movec   #>$ffffff,m6
        clr     a
        move    a,y:(r6+9)
        move    a,y:(r6+10)
        move    a,y:(r6+11)
        move    a,y:(r6+12)
        move    a,y:(r6+14)
        move    a,y:(r6+15)
        move    a,y:(r6+16)
        move    a,y:(r6+17)
        move    a,y:(r6+18)
        move    a,y:(r6+19)
        move    a,y:(r6+20)
        move    a,y:(r6+21)
        move    a,y:(r6+22)
        move    a,y:(r6+23)
        move    a,y:(r6+24)
        move    a,y:(r6+25)
        move    a,y:(r6+26)
        move    a,y:(r6+27)
        move    r6,a                    ; 1.3: random state seeded from this track's own address, so two tracks differ
        move    #>$2b7e15,x0
        add     x0,a
        move    a1,y:(r6+28)
        rts

TRIG:
        movec   #>$ffffff,m6
        clr     a                       ; declick: the old voice's fade is dropped, the jump is measured in the next RENDER
        move    a,y:(r6+22)
        move    a,y:(r6+23)
        move    #>1,a
        move    a,y:(r6+25)
        move    y:(r6+2),y0             ; SMPL: 5 settings per slot over 0..104
        move    #>@KSMP@,x0             ; 1/5
        mpy     x0,y0,a                 ; A1 = floor(SMPL / 5)
        move    #>20,b
        cmp     b,a
        tgt     b,a                     ; 105 and up: the last slot
        move    a1,y0
        move    #>0,x0                  ; bank 0: INTERNAL
        move    y0,y:(r6+14)
TRIG_INFO:
        jsr     >$000000                ; SAMPLE_INFO: A1 = length, B1 = native step Q16.16
        tst     a
        beq     <TRIG_EMPTY
        tst     b
        beq     <TRIG_EMPTY
        move    a1,y:(r6+15)
        move    b1,y:(r6+16)
        move    y:(r6+14),a             ; the stored speed of this slot: one bit per slot in two masks
        add     #1,a
        move    a1,x1                   ; shifts that put this slot's bit in the carry (never 0)
        move    y:(r6+16),b             ; 1.4: no branch, the same instructions for every SPEED (cycles do not depend on it)
        tfr     b,a
        asr     a
        move    a1,x0                   ; half the step
SPDW1:
        move    #>@SPD1@,a
        rep     x1
        lsr     a
        tcs     x0,b                    ; bit 0: half the step
        tfr     b,a
        asr     #2,a,a
        move    a1,x0                   ; a quarter of that
SPDW2:
        move    #>@SPD2@,a
        rep     x1
        lsr     a
        tcs     x0,b                    ; bit 1: a quarter of the step
        move    b1,y:(r6+16)
SPEED_SET:
        move    y:(r6+15),a
        move    a1,x0                   ; start = floor(length * STRT)
        move    y:(r6+3),y0
        mpy     x0,y0,a
        move    a1,y:(r6+9)
        move    y:(r6+4),y0             ; 1.3 SCAN: a random start up to (frames from the start to the end) x (SCAN/128)^2 further in
        move    y0,b
        tst     b
        beq     <SCAN_SET
        mpy     y0,y0,b
        move    b1,y1                   ; (SCAN/128)^2
        move    y:(r6+9),y0
        tfr     x0,b
        sub     y0,b                    ; frames from the start to the end
        move    b1,x1
        mpy     x1,y1,b                 ; the range
        move    b1,x1                   ; 1.5: a third of it, so the top of the knob still starts where there is sound
        move    #>$2aaaab,y1
        mpy     x1,y1,b
        move    b1,y:(r6+21)
        move    y:(r6+28),x1
        bsr     RAND                    ; X0 = 0..1
        move    x1,y:(r6+28)
        move    y:(r6+21),y0
        mpy     x0,y0,b                 ; how far in
        move    b1,y0
        move    y:(r6+9),a
        add     y0,a
        move    a1,y:(r6+9)
SCAN_SET:
        move    y:(r6+5),b              ; 1.5 REV: the chance that this trig plays backwards (0 never, 127 always)
        tst     b
        beq     <REV_SET
        move    #>$7f0000,x1
        cmp     x1,b
        bge     <REV_ALL
        move    b1,y:(r6+17)            ; the chance, for a moment
        move    y:(r6+28),x1
        bsr     RAND                    ; X0 = 0..1
        move    x1,y:(r6+28)
        move    y:(r6+17),y0
        tfr     x0,a
        clr     b                       ; (clr sets the flags: before the cmp)
        move    #>1,y1
        cmp     y0,a                    ; the draw under the chance: backwards
        tlt     y1,b
        bra     <REV_SET
REV_ALL:
        move    #>1,b
REV_SET:
        move    b1,y:(r6+17)            ; 1 = backwards, kept for this voice
        move    y:(r6+15),x0            ; length again
        move    y:(r6+9),a              ; start
        tst     b
        beq     <FORWARD
        move    a1,y0                   ; backwards: the start is counted from the last frame
        move    x0,a
        sub     #1,a
        sub     y0,a
FORWARD:
        move    a1,y:(r6+9)
        clr     b                       ; LOOP, forward only: from the start, rest x (LOOP/128)^2, 256 frames at least
        move    b,y:(r6+18)
        move    y:(r6+17),b
        tst     b
        bne     <LOOP_OFF
        move    y:(r6+6),y0
        move    y0,b
        tst     b
        beq     <LOOP_OFF
        move    y:(r6+15),b
        move    y:(r6+9),x1
        sub     x1,b                    ; frames from the start to the end
        ble     <LOOP_OFF
        move    b1,x0
        mpy     y0,y0,a
        move    a1,y1
        mpy     x0,y1,a                 ; loop length in A1
        move    #>256,b
        cmp     b,a
        tlt     b,a
        tfr     x0,b
        cmp     b,a
        tgt     b,a
        move    a1,y:(r6+19)
        add     x1,a
        move    a1,y:(r6+18)            ; loop end
LOOP_OFF:
        clr     a                       ; ATK: the attack starts silent unless ATK is 0
        move    y:(r6+7),b
        tst     b
        beq     <ATK_SET
        move    #>$7fffff,a
ATK_SET:
        move    a,y:(r6+20)
        clr     a
        move    a,y:(r6+10)
        move    #>$7fffff,a
        move    a,y:(r6+11)
        move    #>1,a
        move    a,y:(r6+12)
        rts
TRIG_EMPTY:
        clr     a
        move    a,y:(r6+12)
        move    a,y:(r6+15)
        rts

; The next random number (as SYN-SI): X1 is the state, X0 the result, 0...1.
RAND:
        move    #>$41c64d,y0
        mpy     x1,y0,a
        asr     a
        move    a0,a
        add     #>$003039,a
        move    a1,x1
        lsr     a
        move    a1,x0
        rts

@DECAY@RENDER:
        movec   #>$ffffff,m6
        clr     a
        move    a,y:(r6+26)
        move    a,y:(r6+27)
        move    y:(r6+12),a
        tst     a
        beq     >SILENCE
        move    y:(r6+15),y1            ; length of this voice
        move    y:(r6+9),a
        tst     a
        bmi     >SILENCE                ; ran off the start (reverse)
        cmp     y1,a
        bge     >SILENCE                ; ran off the end
        move    y:(r6+16),x0            ; step = native * P / 128, 48 bits with the whole frames in B1
        move    y:(r6+1),y0
        mpy     x0,y0,b
        asr     #8,b,b
        move    y:(r6+17),a
        tst     a
        beq     <STEP_SET
        neg     b                       ; backwards
STEP_SET:
        move    b1,x1                   ; X = the 48-bit step, A = the 48-bit position
        move    b0,x0
        move    y:(r6+18),a             ; looping: no end in the first pass, the wrap below keeps it inside
        tst     a
        beq     <NO_LOOP_END
        move    #>$7fffff,y1
NO_LOOP_END:
        move    y:(r6+9),a
        move    y:(r6+10),a0
        move    #>$ffffff,y0
POSITIONS:
        move    #>$000000,r0            ; temporary Y: the 32 positions to read
        movec   #>$ffffff,m0
POSITION_LOOP:
        do      #32,POSITION_END
        move    a1,b
        cmp     y1,a
        tfr     y0,b ifge               ; past the end: position -1 reads as silence
        move    b1,y:(r0)+
        add     x,a
POSITION_END:
        move    a1,y:(r6+9)
        move    a0,y:(r6+10)
        move    y:(r6+18),b             ; LOOP: at or past the loop end goes back by its length (once is enough:
        tst     b                       ; a block moves at most 128 frames, a loop is 256 or more)
        beq     <NO_WRAP
        move    b1,y1
        move    y:(r6+19),x1
WRAP_POS:
        move    #>$000000,r0            ; temporary Y again
        movec   #>$ffffff,m0
        move    #31,n0                  ; does the loop jump inside this block? (positions only rise before the wrap)
        move    y:(r0+n0),a
        cmp     y1,a
        blt     <SEAM_NONE
        move    #15,n0
        move    y:(r0+n0),a
        cmp     y1,a
        bge     <SEAM_8
        move    #16,n0
        move    (r0)+n0
SEAM_8:
        move    #7,n0
        move    y:(r0+n0),a
        cmp     y1,a
        bge     <SEAM_4
        move    #8,n0
        move    (r0)+n0
SEAM_4:
        move    #3,n0
        move    y:(r0+n0),a
        cmp     y1,a
        bge     <SEAM_2
        move    #4,n0
        move    (r0)+n0
SEAM_2:
        move    #1,n0
        move    y:(r0+n0),a
        cmp     y1,a
        bge     <SEAM_1
        move    #2,n0
        move    (r0)+n0
SEAM_1:
        move    y:(r0),a                ; binary search done: r0 at the first position at or past the loop end
        cmp     y1,a
        bge     <SEAM_FOUND
        move    (r0)+
SEAM_FOUND:
        move    r0,a
SEAM_BASE:
        move    #>$000000,x0            ; temporary Y
        sub     x0,a
        move    a1,y:(r6+26)            ; index of the jump, 1..31
        neg     a                       ; 1.6: only the positions from the jump on go back (they rise, so all of
        add     #32,a                   ; them are at or past the loop end); none when there is no jump
        move    a1,y0
WRAP_LOOP:
        do      y0,WRAP_END
        move    y:(r0),a
        sub     x1,a
        move    a1,y:(r0)+
WRAP_END:
SEAM_NONE:
        move    y:(r6+9),a              ; and the position the next block starts from
        move    y:(r6+10),a0
        tfr     a,b
        sub     x1,b
        cmp     y1,a
        blt     <EDGE_DONE
        tfr     b,a
        move    y:(r6+26),b             ; wrapped exactly at the block edge: the jump is before the next block
        tst     b
        bne     <EDGE_DONE
        move    #>1,b
        move    b1,y:(r6+27)
EDGE_DONE:
        move    a1,y:(r6+9)
        move    a0,y:(r6+10)
NO_WRAP:
        move    #>0,x0
        move    y:(r6+14),y0
        move    #32,n0
READ_SAMPLES:
        jsr     >$000000                ; SAMPLE_READ: temporary X = 32 words of PCM, A1 = 1 if the slot is valid
        tst     a
        beq     >SILENCE
PCM:
        move    #>$000000,r0            ; temporary X
        movec   #>$ffffff,m0
        move    #>$400000,a             ; the level of this block = 0.5 (1.3: fixed, was LEV) x (1 - rest of the attack)
        move    a1,y:(r6+21)
        move    y:(r6+20),a
        tst     a
        beq     <LEVEL_SET
        move    y:(r6+7),b              ; ATK, at most 126 (127 would never arrive)
        move    #>$7e0000,x0
        cmp     x0,b
        tgt     x0,b
        move    #>@K1@,a
        bsr     DECAY                   ; the fall for one sample
        move    a,x0                    ; to the power 32: one block
        mpy     x0,x0,a
        move    a,x0
        mpy     x0,x0,a
        move    a,x0
        mpy     x0,x0,a
        move    a,x0
        mpy     x0,x0,a
        move    a,x0
        mpy     x0,x0,a
        move    a,x0
        move    y:(r6+20),y0
        mpy     x0,y0,a
        move    a,y:(r6+20)             ; the rest for the next block
        move    #>$7fffff,a
        sub     y0,a
        move    a1,x0
        move    #>$400000,y0
        mpy     x0,y0,a
        move    a1,y:(r6+21)
LEVEL_SET:
        move    y:(r6+8),b              ; DEC: the multiplier for one sample, 127 holds
        move    #>@K1@,a
        bsr     DECAY
        move    a,x1
        move    y:(r6+11),y1            ; envelope
        move    y:(r6+21),y0            ; level of this block
OUTPUT_LOOP:
        do      #32,OUTPUT_END
        move    x:(r0)+,x0
        mpy     x0,y1,a
        move    a1,x0
        mpy     x0,y0,a
        move    a1,y:(r7)+
        mpy     x1,y1,a
        move    a1,y1
OUTPUT_END:
        move    y1,y:(r6+11)
        bra     <DECLICK

SILENCE:
        clr     a
        move    a,y:(r6+12)
        rep     #32
        move    a,y:(r7)+

DECLICK:                                ; 0.7: joins the wave across a retrigger or the loop point
        move    r7,r1                   ; r1 walks this block's output, which is circular in 32
        movec   #>$1f,m1
        move    y:(r6+23),a             ; a jump still fading: add the rest of it to the whole block
        tst     a
        bne     <DC_FADE
        clr     b
        move    b,y:(r6+22)
        bra     <DC_SEAM
DC_FADE:
        sub     #1,a
        move    a1,y:(r6+23)
        move    y:(r6+22),x0
        move    #>@KDC@,y0
DC_LOOP:
        do      #32,DC_END
        move    y:(r1),a
        add     x0,a                    ; 1.2: the fade is kept as half the jump (a jump can pass full scale)
        add     x0,a
        move    a,y:(r1)+
        mpy     x0,y0,b
        move    b,x0
DC_END:
        move    x0,y:(r6+22)
DC_SEAM:
        move    y:(r6+25),a             ; jump before the first sample: from the last output of the block before
        tst     a
        beq     <DC_INNER
        move    y:(r6+24),a
        move    y:(r1),x0
        sub     x0,a
        move    #>32,x1
        bra     <DC_APPLY
DC_INNER:
        move    y:(r6+26),b             ; loop jump inside the block, at index i (1..31)
        tst     b
        beq     <DC_SAVE
        move    b1,n1
        move    (r1)+n1
        move    (r1)-
        move    y:(r1)+,a               ; the sample before the jump
        move    y:(r1),x0               ; the first one after
        sub     x0,a
        neg     b
        add     #32,b
        move    b1,x1                   ; samples left in the block
DC_APPLY:
        asr     a                       ; 1.2: half the jump: from +0.45 to -0.74 is 1.19, and 1.0 is the most x0 holds
        move    a,x0                    ; the jump, added back and fading
        move    #>@KDC@,y0
DC_LOOP2:
        do      x1,DC_END2
        move    y:(r1),a
        add     x0,a
        add     x0,a
        move    a,y:(r1)+
        mpy     x0,y0,b
        move    b,x0
DC_END2:
        move    y:(r6+22),a             ; with what is left of an older jump
        add     x0,a
        move    a,y:(r6+22)
        move    #>@NDC@,a
        move    a1,y:(r6+23)
DC_SAVE:
        move    r7,r1                   ; the last output, for a jump at the start of the next block
        move    (r1)-
        move    y:(r1),a
        move    a,y:(r6+24)
        movec   #>$ffffff,m1
        move    y:(r6+27),a
        move    a,y:(r6+25)
        rts
        endsec
'''.replace('@DECAY@', DECAY).replace('@K1@', K1).replace('@SPD1@', '$%06x' % SPD1).replace('@SPD2@', '$%06x' % SPD2).replace('@KSMP@', KSMP).replace('@KDC@', KDC).replace('@NDC@', str(NDC))

SPEC = {
    'id': 'pt.rafa.usr.smp-pl', 'display_name': 'SAMPLE PLAYER', 'category': 'SMP', 'short_label': 'PL', 'tonal': True,
    'machine_version': '1.6',
    'params': [
        {'name': 'PTCH', 'default': 64, 'transform': 'pitch'},
        {'name': 'SMPL', 'default': 12, 'transform': 'index',
         'value_text': [{'min': SMPL_LO[i], 'max': SMPL_HI[i], 'text': n} for i, n in enumerate(NAMES)]},
        {'name': 'STRT', 'default': 0, 'transform': 'unipolar_q23'},
        {'name': 'SCAN', 'default': 0, 'transform': 'unipolar_q23'},     # knob layout 2026-11-23
        {'name': 'REV', 'default': 0, 'transform': 'unipolar_q23'},   # 1.5: a chance, was a switch
        {'name': 'LOOP', 'default': 0, 'transform': 'unipolar_q23'},
        {'name': 'ATK', 'default': 0, 'transform': 'unipolar_q23'},
        {'name': 'DEC', 'default': 127, 'transform': 'unipolar_q23'},
    ],
    'program': {
        'y_workset_words': 29,
        'relocations': ['POSITION_LOOP', 'WRAP_LOOP', 'OUTPUT_LOOP', 'DC_LOOP', 'DC_LOOP2'],
        'imports': [{'symbol': 'TRIG_INFO', 'abi_symbol': 9}, {'symbol': 'POSITIONS', 'abi_symbol': 8},
                    {'symbol': 'WRAP_POS', 'abi_symbol': 8}, {'symbol': 'SEAM_BASE', 'abi_symbol': 8},
                    {'symbol': 'READ_SAMPLES', 'abi_symbol': 10}, {'symbol': 'PCM', 'abi_symbol': 7}],
    },
}

if __name__ == '__main__':
    assert len(SPEED) == 21 and all(0 <= k <= 3 for k in SPEED)
    assert len(NAMES) == 21 and all(1 <= len(n) <= 4 and n.isalnum() for n in NAMES)
    out = os.path.join(ROOT, 'usr', 'Synths', 'SMP-PL_Sample_Player'); os.makedirs(out, exist_ok=True)
    open(os.path.join(out, 'smp_gr.asm56k'), 'w', encoding='utf-8', newline='\n').write(ASM)
    json.dump(SPEC, open(os.path.join(out, 'smp_gr.json'), 'w', encoding='utf-8'), indent=2)
    print('wrote usr/Synths/SMP-PL_Sample_Player/smp_gr.asm56k + .json')
