"""Writes usr/EFXs/EFX-CR_Crusher/efx_cr.asm56k and .json: EFX-CR CRUSHER v0.2 (2026-11-13; v0.1 in usr/archive/efx_cr_v01).

A bit and sample-rate crusher on one of the four tracks before it. Chain per sample:
  DRIV: 0 ... 32 blends in a soft clip (a cubic), above it the gain rises 1x ... 8x into a wavefolder
        (triangle fold, smoothed by the same cubic): soft at first, then bright folds;
  RATE: sample and hold, 44.1 kHz ... about 500 Hz, with the hold length jittered about +-30 % by noise
        (none at RATE 0, so 0 stays clean);
  BITS: 16 ... 2 bits, a blend of two exact-mask rounding quantisers (n and n + 1 bits), so it is continuous;
        TRK 1BKD ... 4BKD add dither (noise of half a step), so quiet tails fade into grain instead of cutting;
  TONE: one-pole low-pass (127 open); MIX: dry ... crushed, the crushed side level-compensated for DRIV and BITS.
Each trig here starts an envelope falling over DEC (10 ms ... 2 s, 127 holds); ENV (bipolar) adds it to BITS and
RATE. Per-sample constants go to a 17-word table read with y:(r4)+ beside the state in x:(r0), so the loads ride
in parallel moves; the last access of each sample rewinds both (no modulo: r6 alignment is not known). Run from the repository root.
"""
import os, json, math

def q(v): return '$%06x' % (int(round(v * 8388608)) & 0xFFFFFF)
LOGBD = q(math.log2(200 ** (128 / 126)) / 8); KD = q(1 - math.exp(-32 / 441))             # DEC 10 ms ... 2 s
RSPAN = math.log2(44100 / 500)                    # RATE: 44.1 kHz ... 500 Hz
JIT = 0.30                                        # hold jitter, +- of the step
# level compensation of the crushed side, in octaves: 2^-(AG_D min(1, 4/3 DRIV) + AG_B bits^8), fitted 2026-11-13
# on a -9 dBFS sine and noise (gen with CR_AG_D=0 CR_AG_B=0 to measure without it)
LITE = os.environ.get('CR_LITE') == '1'          # EFX-CL: no shaper, DRIV = 1x ... 4x into a hard clip (v0.1)
AG_D = float(os.environ.get('CR_AG_D', '1.35' if LITE else '1.55')); AG_B = float(os.environ.get('CR_AG_B', '0.29'))
TB = 32                                           # table at Y:(r6+32)
subs = dict(HOLD=q(126.5 / 128), LOGBD=LOGBD, KD=KD, TOP=q(126.5 / 128),
            BC=q(16 / 32), BK=q(14 / 32),                       # bits = 16 - 14 x, / 32
            IN_C=q(1 / 16), IN_K=q(RSPAN / 16),                # step = 2^-(1 + 6.46 x), 1/2 = every sample
            JIT=q(JIT / 2), AGD=q(AG_D / 16), AGB=q(AG_B / 16),
            LCG='$%06x' % (1664525 & 0xFFFFFF))
ORDER = ['K', 'INC', 'H1', 'JJ', 'G'] + ([] if LITE else ['H2', 'Q3', 'C']) + ['DS', 'HA', 'MA', 'HB', 'MB', 'F', 'T', 'DG', 'WG']
for k in ['K', 'INC', 'H1', 'JJ', 'G', 'H2', 'Q3', 'C', 'DS', 'HA', 'MA', 'HB', 'MB', 'F', 'T', 'DG', 'WG']:
    subs['T_' + k] = str(TB + ORDER.index(k)) if k in ORDER else str(TB + 20)     # unused ones to a spare word
subs['NT'] = str(len(ORDER) - 1)

FULL_DRIVE = r'''        ; DRIV: C = min(1, 4 D) blends the shaper in; G = gain / 8 = 1/8 + 7/8 ((D - 1/4) / (3/4))^2.
        move    y:(r6+4),a
        asl     #2,a,a
        move    a,x0                    ; clipped at 1
        move    x0,y:(r6+@T_C@)
        move    y:(r6+4),a
        move    #>$200000,x0
        sub     x0,a
        clr     b
        cmp     b,a
        tlt     b,a
        move    a,x0
        mpy     x0,x0,a
        move    a,x0
        move    #>$638e39,y0            ; 7/8 x 16/9 / 2
        mpy     x0,y0,a
        asl     a
        add     #>$100000,a
        move    a,y:(r6+@T_G@)

'''
LITE_DRIVE = r'''        ; DRIV (lite): G = gain / 4 = 1/4 + 3/4 DRIV^2, 1x ... 4x into a hard clip.
        move    y:(r6+4),y0
        mpy     y0,y0,b
        move    b,y0
        move    #>$600000,x0
        mpy     x0,y0,b
        add     #>$200000,b
        move    b,y:(r6+@T_G@)

'''
FULL_SHAPER = r'''        mpy     x1,y0,a       y:(r4)+,y0        ; w = in G / 8 ; 1/2
        asl     #2,a,a
        sub     y0,a                            ; the fold phase, wrapping
        move    a1,b
        abs     b
        neg     b
        add     y0,b          y:(r4)+,y0        ; t = 1/2 - |phase| ; 3/4
        move    b,x0
        mpy     x0,x0,b
        tfr     y0,a
        sub     b,a
        move    a,y0
        mpy     x0,y0,a
        asl     #2,a,a                          ; 4 t (3/4 - t^2): soft clip, folds
        sub     x1,a          y:(r4)+,y0        ; ; C
        move    a,x0
        mpy     x0,y0,a       y:(r4)+,y0        ; ; DS
        add     x1,a                            ; driven
'''
LITE_SHAPER = r'''        mpy     x1,y0,a       y:(r4)+,y0        ; in drive / 4 ; DS
        asl     #2,a,a                          ; driven 1x ... 4x, clipped below
'''
src = r'''; EFX-CR: CRUSHER v0.2, drive / fold, sample rate and bits of a track before it.
;
; The track TRK back goes through DRIV (soft clip, then a wavefolder 1x ... 8x),
; a jittered sample and hold (RATE: 44.1 kHz ... 500 Hz) and a rounding
; quantiser (BITS: 16 ... 2 bits, continuous; TRK nBKD adds dither), then TONE
; (one-pole low-pass, 127 open) and MIX (dry ... crushed, level-compensated).
; Each trig starts an envelope falling over DEC; ENV (bipolar) adds it to BITS
; and RATE.
;
; Y:(r6+1) TRK (8)  Y:(r6+2) BITS  Y:(r6+3) RATE  Y:(r6+4) DRIV  Y:(r6+5) TONE
; Y:(r6+6) MIX      Y:(r6+7) ENV (bipolar)        Y:(r6+8) DEC
; Y:(r6+9) envelope Y:(r6+10) ENV x envelope  Y:(r6+11) bits x  Y:(r6+12) rate x
; Y:(r6+32 ... 48) the per-sample table, in the order the loop reads it:
;   K INC 1/2 JJ G 1/2 3/4 C DS HA MA HB MB F T DG WG
; X:(r6+0) noise  X:(r6+1) phase  X:(r6+2) held  X:(r6+3) tone  X:(r6+4) spare

        section EFX_CR

INIT:
        clr     a
        move    a,y:(r6+9)
        move    a,x:(r6+1)
        move    a,x:(r6+2)
        move    a,x:(r6+3)
        move    a,x:(r6+4)
        move    #>1,x0
        move    x0,x:(r6+0)             ; the noise seed, odd
        rts

TRIG:
        move    #>$7fffff,x0
        move    x0,y:(r6+9)
        rts

; The envelope multiplier for B (a fraction, setting / 128) in A: 1 - k, where
; k is A on entry (the step at the shortest time) times 2^-(B log2 B0), with
; log2(B0) / 8 in X1; from 126.5 it holds. (The EFX-FG routine.)
DECAY:
        move    #>@HOLD@,x0
        cmp     x0,b
        bge     <DECAY_HOLD
        asl     a                       ; 2 K, as the shift below is one more
        move    a,y1
        move    b1,x0
        mpy     x0,x1,a                 ; y / 8
        move    a1,b
        lsr     #20,b                   ; n = the whole part of y
        add     #1,b
        and     #>$0fffff,a
        lsl     #3,a                    ; f = the rest
        move    a1,x0
        move    #>$7fffff,a
        sub     x0,a                    ; g = 1 - f
        move    a1,x0
        bsr     POLY
        move    a,x0
        mpy     x0,y1,a                 ; 2 K x 2^g / 2
        move    b1,x0
        rep     x0                      ; / 2^(n + 1), never a count of 0
        asr     a
        move    a,x0
        move    #>$7fffff,a
        sub     x0,a
        rts
DECAY_HOLD:
        move    #>$7fffff,a
        rts

; 2^g / 2 for g (0 ... 1) in X0, into A: 0.5 + g (c1 + g (c2 + g c3)) / 2.
POLY:
        move    #>$04f3ce,a
        move    a,y0
        mpy     x0,y0,a
        add     #>$0e8630,a
        move    a,y0
        mpy     x0,y0,a
        add     #>$2c81ed,a
        move    a,y0
        mpy     x0,y0,a
        add     #>$400000,a
        rts

; 2^-y for y / 16 (0 ... 0.99) in B, into A.
EXP2:
        tfr     b,a
        lsr     #19,b                   ; n = the whole part of y
        add     #1,b
        and     #>$07ffff,a
        lsl     #4,a                    ; f = the rest
        move    a1,x0
        move    #>$7fffff,a
        sub     x0,a                    ; g = 1 - f
        move    a1,x0
        bsr     POLY                    ; 2^g / 2 = 2^-(f - 1) / 2
        move    b1,x0
        rep     x0                      ; / 2^(n + 1)
        asr     a
        asl     a                       ; x 2 = 2^-(n + f)
        rts

; A + ENV x envelope, kept to 0 ... 1, into B.
WITH_ENV:
        move    y:(r6+10),x0
        add     x0,a
        clr     b
        cmp     b,a
        tlt     b,a
        move    #>$7fffff,x0
        cmp     x0,a
        tgt     x0,a
        tfr     a,b
        rts

RENDER:
        movec   #>$ffffff,m6
        ; The envelope, once a block.
        move    y:(r6+8),b
        move    #>@LOGBD@,x1
        move    #>@KD@,a
        bsr     DECAY
        move    a,x0
        move    y:(r6+9),y0
        mpy     x0,y0,a
        move    a,y:(r6+9)
        move    a,x0
        move    y:(r6+7),y0
        mpy     x0,y0,a
        move    a,y:(r6+10)             ; ENV x envelope

        ; Constants of the loop.
        move    #>@LCG@,x0
        move    x0,y:(r6+@T_K@)          ; K, the noise multiplier
        move    #>$400000,x0
        move    x0,y:(r6+@T_H2@)
        move    x0,y:(r6+@T_H1@)
        move    #>$600000,x0
        move    x0,y:(r6+@T_Q3@)

@DRIVE@        ; BITS: b = 16 - 14 x bits, between n = whole part and n + 1 by the rest f:
        ; masks keep the top n (n + 1) bits, after half a step for rounding.
        move    y:(r6+2),a
        bsr     WITH_ENV
        move    b,y:(r6+11)
        move    b,x0
        move    #>@BK@,y0
        mpy     x0,y0,a
        move    #>@BC@,b
        sub     a,b                     ; b / 32
        tfr     b,a
        lsr     #18,b                   ; n (2 ... 16)
        and     #>$03ffff,a
        lsl     #5,a                    ; f
        move    a1,y:(r6+@T_F@)
        move    #>24,a
        sub     b,a
        move    a1,x0                   ; 24 - n
        move    #>$ffffff,a
        rep     x0
        lsl     a
        move    a1,y:(r6+@T_MA@)          ; mask, n bits
        move    a1,x1
        move    #>$800000,a
        lsr     a
        move    x1,y0
        or      y0,a
        move    a1,y:(r6+@T_MB@)          ; mask, n + 1 bits
        move    #>23,a
        sub     b,a
        move    a1,x0                   ; 23 - n
        move    #>1,a
        rep     x0
        lsl     a
        move    a1,y:(r6+@T_HA@)          ; half a step, n bits
        move    a1,x1
        lsr     a
        move    a1,y:(r6+@T_HB@)          ; half a step, n + 1 bits

        ; TRK: 0 ... 7 = 1 ... 4 back, then 1 ... 4 back with dither.
        move    y:(r6+1),x0
        move    #>524288,y0             ; 1 / 16
        mpy     x0,y0,a
        move    a1,a
        clr     b
        move    #>4,x0
        cmp     x0,a
        tge     x1,b                    ; dither: noise x half a step
        move    b,y:(r6+@T_DS@)
        move    #>3,x0
        and     x0,a
        move    y:$7f0,r5               ; this track's descriptor
        movec   #>$ffffff,m1
        move    y:(r5+1),r1             ; one back
        tst     a
        beq     <TRK_SET
        move    y:(r5+2),r1
        sub     #1,a
        beq     <TRK_SET
        move    y:(r5+3),r1
        sub     #1,a
        beq     <TRK_SET
        move    r7,r1                   ; four back is still in this buffer
        movec   #>$1f,m1
TRK_SET:

        ; RATE: the step = 2^-(1 + 6.46 x); the hold takes a sample each time it passes 1/2.
        ; Jitter: each new hold starts JJ x noise off, JJ = 0.3 / 2 x min(1, 8 x): +-30 % of the hold.
        move    y:(r6+3),a
        bsr     WITH_ENV
        move    b,y:(r6+12)
        move    b,x0
        move    #>@IN_K@,y0
        mpy     x0,y0,b
        add     #>@IN_C@,b
        bsr     EXP2
        add     #>$000400,a             ; so RATE 0 reaches 1/2 every sample
        move    a,y:(r6+@T_INC@)
        move    y:(r6+12),a
        asl     #3,a,a
        move    a,x0                    ; min(1, 8 x)
        move    #>@JIT@,y0
        mpy     x0,y0,a
        move    a,y:(r6+@T_JJ@)

        ; TONE: 0.03 + 0.97 TONE^2, 127 = no filter.
        move    y:(r6+5),y0
        mpy     y0,y0,b
        move    b,y0
        move    #>$7c28f6,x0
        mpy     x0,y0,b
        add     #>$03d70a,b
        move    #>@TOP@,x0
        move    y:(r6+5),a
        cmp     x0,a
        move    #>$7fffff,a
        tge     a,b
        move    b,y:(r6+@T_T@)

        ; Level of the crushed side: 2^-(AG_D min(1, 4/3 DRIV) + AG_B x^8), x = bits crush (measured: the
        ; drive adds up to about 9 dB from DRIV 96 on, the bits about 1 ... 2.6 dB only near 127).
        move    y:(r6+4),x0
        move    #>$555555,y0            ; 2/3
        mpy     x0,y0,a
        asl     a
        move    a,x0                    ; min(1, 4/3 DRIV)
        move    #>@AGD@,y0
        mpy     x0,y0,b
        move    y:(r6+11),x0
        mpy     x0,x0,a
        move    a,x0
        mpy     x0,x0,a
        move    a,x0
        mpy     x0,x0,a
        move    a,x0                    ; x^8
        move    #>@AGB@,y0
        mac     x0,y0,b
        bsr     EXP2
        add     #>$000400,a             ; so 0 gives 1 (clipped there)
        move    a,x1

        ; MIX: m (127 = 1); DG = 1 - m, WG = m x level.
        move    #>@TOP@,x0
        move    y:(r6+6),a
        move    #>$7fffff,b
        cmp     x0,a
        tge     b,a
        move    a,x0
        sub     x0,b
        move    b,y:(r6+@T_DG@)
        mpy     x0,x1,a
        move    a,y:(r6+@T_WG@)

        ; The pointers: the table and the state, rewound by the last access of each sample.
        move    r6,r4
        move    r6,r0
        move    #@T_K@,n4
        movec   #>$ffffff,m0
        movec   #>$ffffff,m4
        move    #3,n0
        move    (r4)+n4
        move    #@NT@,n4
        move    r6,r2                   ; X: held
        move    (r2)+
        move    (r2)+
        move    r6,r5                   ; X: the spare word
        move    #4,n5
        nop
        move    (r5)+n5

BLOCK_LOOP:
        do      #32,SAMPLE_END
        move    x:(r0),x0     y:(r4)+,y0        ; noise ; K
        mpy     x0,y0,a       y:(r4)+,y0        ; ; INC
        asr     a             y:(r1)+,x1        ; ; the dry sample
        move    a0,y1                           ; r, the next noise
        move    y1,x:(r0)+
        move    x:(r0),b                        ; phase
        add     y0,b          y:(r4)+,y0        ; + INC ; 1/2
        tfr     b,a           y:(r4)+,x0        ; ; JJ
        sub     y0,a
        move    r5,r3                           ; r3: the spare word ...
        mac     x0,y1,a                         ; the next phase if it takes one: - 1/2 + r JJ
        cmp     y0,b          y:(r4)+,y0        ; ; G
        tge     a,b,r2,r3                       ; ... or held, if it takes one now
        move    b,x:(r0)+
@SHAPER@        mac     y1,y0,a       y:(r4)+,y0        ; + dither ; HA
        tfr     a,b
        add     y0,a          y:(r4)+,y0        ; ; MA
        and     y0,a          y:(r4)+,y0        ; n bits ; HB
        add     y0,b          y:(r4)+,y0        ; ; MB
        and     y0,b                            ; n + 1 bits
        move    a,x0
        move    b,y0
        tfr     y0,b
        sub     x0,b
        tfr     x0,a
        move    b,x0          y:(r4)+,y0        ; ; F
        mac     x0,y0,a       y:(r4)+,y0        ; crushed ; T
        move    a,x:(r3)                        ; into held only if it took one
        move    x:(r0)+,a                       ; held
        move    x:(r0),b                        ; tone
        sub     b,a
        move    a,x0
        mac     x0,y0,b       y:(r4)+,y0        ; ; DG
        move    b,x:(r0)-n0                     ; back to the noise
        mpy     x1,y0,a       y:(r4)-n4,y0      ; dry DG ; WG, back to K
        move    b,x0
        mac     x0,y0,a
        move    a,y:(r7)+
SAMPLE_END:
        movec   #>$ffffff,m1
        rts

        endsec
'''
for k, v in subs.items():
    src = src.replace('@%s@' % k, v)
src = src.replace('@SHAPER@', LITE_SHAPER if LITE else FULL_SHAPER).replace('@DRIVE@', LITE_DRIVE if LITE else FULL_DRIVE)
for k, v in subs.items():
    src = src.replace('@%s@' % k, v)
assert '@' not in src
STEM = 'efx_cl' if LITE else 'efx_cr'
DIR = 'usr/EFXs/EFX-CL_Crusher_Lite' if LITE else 'usr/EFXs/EFX-CR_Crusher'
os.makedirs(DIR, exist_ok=True)
open('%s/%s.asm56k' % (DIR, STEM), 'w', encoding='utf-8', newline='\n').write(src)
TXT = ['1 BK', '2 BK', '3 BK', '4 BK', '1BKD', '2BKD', '3BKD', '4BKD']
d = {'id': 'pt.rafa.usr.efx-cl' if LITE else 'pt.rafa.usr.efx-cr', 'display_name': 'CRUSHER LITE' if LITE else 'CRUSHER',
     'category': 'EFX', 'short_label': 'CL' if LITE else 'CR',
     'retrigger': 'continuous', 'neighbour': True, 'machine_version': '0.2',
     'params': [{'name': 'TRK', 'default': 0, 'transform': 'index',
                 'value_text': [{'min': 16 * i, 'max': 16 * i + 15, 'text': t} for i, t in enumerate(TXT)]},
                {'name': 'BITS', 'default': 64, 'transform': 'unipolar_q23'},
                {'name': 'RATE', 'default': 40, 'transform': 'unipolar_q23'},
                {'name': 'DRIV', 'default': 20, 'transform': 'unipolar_q23'},
                {'name': 'TONE', 'default': 110, 'transform': 'unipolar_q23'},
                {'name': 'MIX', 'default': 127, 'transform': 'unipolar_q23'},
                {'name': 'ENV', 'default': 64, 'transform': 'bipolar_q23'},
                {'name': 'DEC', 'default': 50, 'transform': 'unipolar_q23'}],
     'program': {'x_workset_words': 5, 'y_workset_words': TB + 21, 'relocations': ['BLOCK_LOOP'], 'imports': []}}
open('%s/%s.json' % (DIR, STEM), 'w', encoding='utf-8', newline='\n').write(json.dumps(d, indent=2) + '\n')
print('written')
