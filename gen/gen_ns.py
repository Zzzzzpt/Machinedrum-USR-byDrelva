"""Writes usr/Synths/SYN-NS_Noise_Riser/drv_ns.asm56k and .json: DRV-NS 'NOISE RISER' (2026-11-13),
or with NS_LITE=1 usr/Synths/SYN-NL_Noise_Lite/: DRV-NL 'NOISE LITE', the light one.

Risers and noise for transitions. The DSP does not know the tempo, so LEN counts the gaps between trigs: put one
trig per bar (or beat) under the riser; each trig measures the gap and re-aims the sweep so it reaches the next
step exactly on the next trig, and it reaches the top on trig LEN + 1 (the drop). If that trig never comes, it
goes on at the measured pace and ends by itself. It never sounds forever: at the top it cuts (SWEL, HIT) or
fades in 200 ms (RISE, FALL).

DRV-NS: MODE (RISE, FALL, SWEL, HIT) LEN (1 ... 16 gaps; HIT: 50 ms ... 4 s) FROM TO (40 Hz ... 7 kHz, opens
fully near the top) RES COLR (noise ... a saw an octave under the cutoff, which follows it) CURV (bipolar:
fast start ... linear ... speeds up at the end) STUT (gates the riser faster and faster towards the top: 1, 2,
4, 8, 16 per gap). Sound: noise + saw into a resonant state-variable low-pass.
DRV-NL: MODE (RISE, FALL) LEN FROM TO CURV LVL; noise into two one-pole low-passes, nothing else.
Run from the repository root.
"""
import os, json, math

LITE = os.environ.get('NS_LITE') == '1'
def q(v): return '$%06x' % (int(round(v * 8388608)) & 0xFFFFFF) if v < 1 else '$7fffff'
FLO, FHI = 40.0, 7000.0
SPAN = math.log2(FHI / FLO)                                  # 7.45 octaves
F0 = -math.log2(2 * math.pi * FLO / 44100)                   # f = 2^-(F0 - SPAN v)
TAIL = math.exp(-32 / (0.2 * 44100 / 2.3))                   # -20 dB in 200 ms... per block, on the amplitude
P = (['MODE', 'LEN', 'FROM', 'TO', 'CURV', 'LVL'] if LITE else
     ['MODE', 'LEN', 'FROM', 'TO', 'RES', 'COLR', 'CURV', 'STUT'])
subs = {'P_' + n: str(i + 1) for i, n in enumerate(P)}
subs.update(FB=q(F0 / 16), FK=q(SPAN / 16), FMAX=q(0.98), INC=q(1 / (2 * math.pi)), TAIL=q(TAIL),
            HB=q(6.11 / 16), HK=q(6.32 / 16), MSH='262144' if not LITE else '131072',    # mode = raw / 32 or / 64
            LCG='$%06x' % (1664525 & 0xFFFFFF), TOP=q(126.5 / 128))
TB = 32
NT = 2 if LITE else 7                                        # table length - 1

src = r'''; DRV-@NAME@: risers and noise for transitions (2026-11-13).
;
; LEN counts the gaps between trigs; each trig re-aims the sweep at the next
; step, the top comes on trig LEN + 1, or by itself at the measured pace.
;
; Y:(r6+1 ...) the parameters: @PLIST@
; Y:(r6+9) stage: 0 quiet, 1 running, 2 tail   Y:(r6+10) progress p
; Y:(r6+11) p per block   Y:(r6+12) trig count k   Y:(r6+13) blocks since the trig
; Y:(r6+14) the last gap (blocks)   Y:(r6+15) 2^23 / gap   Y:(r6+16) level aimed at
; Y:(r6+17) a trig came   Y:(r6+18) gate phase   Y:(r6+19) curved progress c
; Y:(r6+20) v (cutoff, 0 ... 1)   Y:(r6+21) the mode that runs
; Y:(r6+32 ...) the per-sample table   X:(r6+0 ...) noise, filter states, level

        section DRV_@NAME@

INIT:
        clr     a
        move    a,y:(r6+9)
        move    a,y:(r6+10)
        move    a,y:(r6+11)
        move    a,y:(r6+12)
        move    a,y:(r6+13)
        move    a,y:(r6+16)
        move    a,y:(r6+17)
        move    a,y:(r6+18)
        move    a,x:(r6+1)
        move    a,x:(r6+2)
        move    a,x:(r6+3)
        move    a,x:(r6+4)
        move    #>2400,x0               ; a bar at 138 BPM until a gap is measured
        move    x0,y:(r6+14)
        move    #>3495,x0               ; 2^23 / 2400
        move    x0,y:(r6+15)
        move    #>1,x0
        move    x0,x:(r6+0)             ; the noise seed, odd
        rts

TRIG:
        move    #>1,x0
        move    x0,y:(r6+17)
        rts

; 2^g / 2 for g (0 ... 1) in X0, into A.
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
        lsr     #19,b
        add     #1,b
        and     #>$07ffff,a
        lsl     #4,a
        move    a1,x0
        move    #>$7fffff,a
        sub     x0,a
        move    a1,x0
        bsr     POLY
        move    b1,x0
        rep     x0
        asr     a
        asl     a
        rts

; The mode (0 ... 3) into A.
MODE:
        move    y:(r6+@P_MODE@),x0
        move    #>@MSH@,y0
        mpy     x0,y0,a
        move    a1,a
        rts

; N = LEN / 8 + 1 (1 ... 16) into B.
GETN:
        move    y:(r6+@P_LEN@),b
        lsr     #3,b
        add     #1,b
        rts

; The top: RISE and FALL go to their 200 ms tail, SWEL and HIT stop.
END_RUN:
        move    #>$7fffff,x0
        move    x0,y:(r6+10)
        bsr     MODE
        move    #>2,b
        move    b,y:(r6+9)              ; the tail ...
        move    #>$7fffff,x0            ; ... from the top level (RISE)
        tst     a
        beq     <END_SET
        move    #>$080000,x0            ; FALL ends at -24 dB
        sub     #1,a
        beq     <END_SET
        clr     b                       ; SWEL, HIT: stop now
        move    b,y:(r6+9)
        move    b,x0
END_SET:
        move    x0,y:(r6+16)
        rts

; 2^23 / the last gap into Y:(r6+15).
INVI:
        move    y:(r6+14),x0
        clr     a
        move    #>$800000,a0
        asl     a
        rep     #24
        div     x0,a
        move    a0,y:(r6+15)
        rts

RENDER:
        movec   #>$ffffff,m6
        move    y:(r6+13),a             ; blocks since the last trig
        add     #1,a
        move    a,y:(r6+13)

        ; A trig: start, step on, or end.
        move    y:(r6+17),a
        tst     a
        beq     <NO_TRIG
        clr     a
        move    a,y:(r6+17)
        move    a,y:(r6+18)             ; the gate starts again on every trig
@HITTRIG@        move    y:(r6+9),a
        move    #>1,x0
        cmp     x0,a
        bne     <START
        move    y:(r6+13),x0            ; running: the gap just measured
        move    x0,y:(r6+14)
        bsr     INVI
        move    y:(r6+12),a
        add     #1,a
        move    a,y:(r6+12)
        bsr     GETN
        cmp     b,a
        ble     <AIM
        bsr     END_RUN                 ; trig LEN + 1: the top, now ...
        bsr     MODE
        move    y:(r6+21),x0
        cmp     x0,a
        bne     <START                  ; ... and a new mode locked on it starts at once
        bra     <TRIG_DONE
START:
        bsr     MODE
        move    a,y:(r6+21)             ; the mode that runs
        move    #>1,x0
        move    x0,y:(r6+12)
        move    x0,y:(r6+9)
        clr     a
        move    a,y:(r6+10)
AIM:
        ; the next step: k / N (1 at k = N); p per block = (k / N - p) / gap, never below 0
        bsr     GETN
        move    b,x0
        move    y:(r6+12),a
        cmp     x0,a
        move    #>$7fffff,b
        bge     <AIM_TOP
        move    a,b
        clr     a
        move    b,a0
        asl     #23,a,a                 ; k 2^23 in A (k < N <= 16)
        asl     a
        rep     #24
        div     x0,a
        move    a0,b
AIM_TOP:
        move    y:(r6+10),x0
        sub     x0,b
        clr     a
        tst     b
        blt     <AIM_SET
        move    b,a0
        move    y:(r6+14),x0
        asl     a
        rep     #24
        div     x0,a
        move    a0,a
AIM_SET:
        move    a,y:(r6+11)
TRIG_DONE:
        clr     a
        move    a,y:(r6+13)
NO_TRIG:

        ; Running: move on, end at the top.
        move    y:(r6+9),a
        move    #>1,x0
        cmp     x0,a
        bne     <NOT_RUN
        move    y:(r6+10),a
        move    y:(r6+11),x0
        add     x0,a
        move    #>$7fffff,x0
        cmp     x0,a
        blt     <P_SET
        bsr     END_RUN
        bra     <NOT_RUN
P_SET:
        move    a,y:(r6+10)
NOT_RUN:

        ; The curve: c = p + CURV (p^3 - p), or for CURV < 0 towards 1 - (1 - p)^3.
        move    y:(r6+10),x0
        mpy     x0,x0,a
        move    a,y0
        mpy     x0,y0,a                 ; p^3
        move    y:(r6+@P_CURV@),b
        tst     b
        blt     <CURV_LOG
        sub     x0,a
        move    a,y0
        move    b,x1
        mpy     x1,y0,a
        add     x0,a
        bra     <CURV_SET
CURV_LOG:
        move    #>$7fffff,a
        sub     x0,a
        move    a,y0
        mpy     y0,y0,a
        move    a,x1
        mpy     x1,y0,a                 ; (1 - p)^3
        move    a,x1
        move    #>$7fffff,a
        sub     x1,a
        sub     x0,a                    ; 1 - (1 - p)^3 - p
        move    a,y0
        neg     b
        move    b,x1
        mpy     x1,y0,a
        add     x0,a
CURV_SET:
        move    a,y:(r6+19)

        ; v = FROM + c (TO - FROM)@SWELNOTE@
        move    y:(r6+@P_FROM@),a
        move    y:(r6+@P_TO@),b
        sub     a,b
        move    b,y0
        move    y:(r6+19),x0
        mac     x0,y0,a
@SWELV@        move    a,y:(r6+20)
        ; f = 2^-(F0 - 7.45 v), 40 Hz ... 7 kHz
        move    a,x0
        move    #>@FK@,y0
        mpy     x0,y0,a
        move    #>@FB@,b
        sub     a,b
        bsr     EXP2
@FCOEF@
        ; The level aimed at.
        move    y:(r6+9),a
        tst     a
        bne     <LVL_ON
        clr     a                       ; quiet
        bra     <LVL_SET
LVL_ON:
        move    #>2,x0
        cmp     x0,a
        bne     <LVL_RUN
        move    y:(r6+16),x0            ; the tail
        move    #>@TAIL@,y0
        mpy     x0,y0,a
        move    #>$000800,x0            ; under -72 dB: quiet
        cmp     x0,a
        bge     <LVL_SET
        clr     a
        move    a,y:(r6+9)
        bra     <LVL_SET
LVL_RUN:
        ; 2^-y: RISE 4 (1 - c), FALL 4 c, SWEL 8 (1 - c), HIT 8 c (octaves)
        bsr     MODE
        move    a,y1
        move    y:(r6+19),x0
        move    #>$7fffff,b
        sub     x0,b                    ; 1 - c
        move    #>1,y0
        and     y0,a
        beq     <LVL_UP
        move    x0,b                    ; FALL, HIT: c
LVL_UP:
        asr     #2,b,b                  ; 4 octaves, / 16
        tfr     y1,a
        move    #>2,y0
        and     y0,a
        beq     <LVL_EXP
        asl     b                       ; SWEL, HIT: 8
LVL_EXP:
        bsr     EXP2
@GATE@LVL_SET:
        move    a,y:(r6+16)

@TABLE@
        ; The per-sample step of the level: (aimed - now) / 32.
        move    y:(r6+16),a
@LVLSCALE@        move    x:(r6+@XAMP@),x0
        sub     x0,a
        asr     #5,a,a
        move    a,y:(r6+@T_DAMP@)

        move    r6,r4
        move    r6,r0
        move    #@TB@,n4
        move    #@XAMP@,n0
        move    (r4)+n4
        move    #@NT@,n4

BLOCK_LOOP:
@LOOP@SAMPLE_END:
        rts

        endsec
'''

FULL_HIT = r'''        bsr     MODE                    ; HIT: a burst on every trig, 50 ms ... 4 s
        move    #>3,x0
        cmp     x0,a
        bne     <NOT_HIT
        move    a,y:(r6+21)
        move    #>99,x0
        move    x0,y:(r6+12)
        move    #>1,x0
        move    x0,y:(r6+9)
        clr     a
        move    a,y:(r6+10)
        move    y:(r6+@P_LEN@),a        ; the raw 0 ... 127 as a fraction
        lsl     #16,a
        move    a1,x0
        move    #>@HK@,y0
        mpy     x0,y0,b
        add     #>@HB@,b
        bsr     EXP2
        move    a,y:(r6+11)
        bra     <TRIG_DONE
NOT_HIT:
'''
FULL_SWELV = r'''        move    a,x1
        bsr     MODE
        move    #>2,x0
        cmp     x0,a
        tfr     x1,a
        bne     <V_SET
        move    y:(r6+@P_TO@),a         ; SWEL: the filter stays at TO
V_SET:
'''
FULL_FCOEF = r'''        move    a,x0                    ; the saw: an octave under, inc = f / 2 pi
        move    #>@INC@,y0
        mpy     x0,y0,b
        move    b,y:(r6+@T_INC@)
        move    #>@FMAX@,x0
        cmp     x0,a
        tgt     x0,a
        move    a,y:(r6+@T_F@)
        ; W: opens fully over the top 15 % of v
        move    y:(r6+20),a
        move    #>$6ccccd,x0            ; 0.85
        sub     x0,a
        clr     b
        cmp     b,a
        tlt     b,a
        move    a,x0
        move    #>$6aaaab,y0            ; 6.667 / 8
        mpy     x0,y0,a
        asl     #3,a,a
        move    a,x0
        move    x0,y:(r6+@T_W@)
        ; RES: damping q = 1 - 0.92 RES, input (0.3 + 0.7 q) / 2 shared by noise and saw by COLR
        move    y:(r6+@P_RES@),x0
        move    #>$75c28f,y0
        mpy     x0,y0,a
        move    #>$7fffff,b
        sub     a,b
        move    b,x1
        neg     b
        move    b,y:(r6+@T_NQ@)
        move    x1,x0
        move    #>$59999a,y0
        mpy     x0,y0,a
        add     #>$266666,a
        asr     a
        move    a,x1                    ; the input level
        move    y:(r6+@P_COLR@),x0
        mpy     x0,x1,a
        move    a,y:(r6+@T_COL@)
        move    #>$7fffff,a
        sub     x0,a
        move    a,x0
        mpy     x0,x1,a
        move    a,y:(r6+@T_NCOL@)
'''
LITE_FCOEF = r'''        move    #>@FMAX@,x0
        cmp     x0,a
        tgt     x0,a
        move    a,y:(r6+@T_A@)
'''
FULL_GATE = r'''        ; STUT: off in the gate's closed half; 1, 2, 4, 8, 16 openings per gap as c x STUT x 5 grows.
        move    a,x1
        move    y:(r6+@P_STUT@),a
        move    #>$010000,x0
        cmp     x0,a
        blt     <GATE_OFF
        move    a,x0
        move    y:(r6+19),y0
        mpy     x0,y0,a
        move    a,x0
        move    #>$500000,y0            ; 5 / 8
        mpy     x0,y0,a
        move    a1,a
        lsr     #20,a                   ; e = 0 ... 4
        move    #>4,x0
        cmp     x0,a
        tgt     x0,a
        add     #1,a
        move    a1,x0
        move    y:(r6+15),a             ; 2^23 / gap
        rep     x0
        lsl     a                       ; x 2^(e + 1): 2^e openings per gap of 2^24
        move    a1,x0
        move    y:(r6+18),a
        add     x0,a
        move    a1,y:(r6+18)
        move    a1,a
        tst     a
        bge     <GATE_OFF                ; the open half
        clr     a
        bra     <LVL_SET
GATE_OFF:
        tfr     x1,a
'''
LITE_LVLSCALE = r'''        move    a,x0                    ; LVL
        move    y:(r6+@P_LVL@),y0
        mpy     x0,y0,a
'''
FULL_TABLE = r'''        move    #>@LCG@,x0
        move    x0,y:(r6+@T_K@)
'''
LITE_TABLE = FULL_TABLE
FULL_LOOP = r'''        do      #32,SAMPLE_END
        move    x:(r0),x0     y:(r4)+,y0        ; noise ; K
        mpy     x0,y0,a       y:(r4)+,y0        ; ; INC
        asr     a
        move    a0,x1                           ; the noise
        move    x1,x:(r0)+
        move    x:(r0),b                        ; the saw phase
        add     y0,b          y:(r4)+,y0        ; ; COL
        move    b1,x:(r0)+                      ; wrapping
        move    b1,x0
        mpy     x0,y0,a       y:(r4)+,y0        ; saw COL ; NCOL
        mac     x1,y0,a       y:(r4)+,y0        ; + noise NCOL ; F
        move    a,x1                            ; in
        move    x:(r0)+,a                       ; low
        move    x:(r0),x0                       ; band
        mac     x0,y0,a       y:(r4)+,y1        ; low += F band ; -q
        tfr     x1,b
        sub     a,b
        mac     x0,y1,b                         ; high = in - low - q band
        move    b,y1
        tfr     x0,b
        mac     y1,y0,b                         ; band += F high
        move    b,x:(r0)-
        move    a,x:(r0)+
        move    (r0)+                           ; the level
        tfr     x1,b          y:(r4)+,y0        ; ; W
        sub     a,b
        move    b,x0
        mac     x0,y0,a       y:(r4)-n4,y0      ; low + W (in - low) ; DAMP, back to K
        move    x:(r0),b
        add     y0,b
        move    b,x:(r0)-n0                     ; back to the noise
        move    a,x0
        move    b,y0
        mpy     x0,y0,a
        move    a,y:(r7)+
'''
LITE_LOOP = r'''        do      #32,SAMPLE_END
        move    x:(r0),x0     y:(r4)+,y0        ; noise ; K
        mpy     x0,y0,a       y:(r4)+,y0        ; ; A
        asr     a
        move    a0,x1                           ; the noise
        move    x1,x:(r0)+
        move    x:(r0),a                        ; low-pass 1
        tfr     x1,b
        asr     b
        sub     a,b
        move    b,x0
        mac     x0,y0,a
        move    a,x:(r0)+
        move    a,x1
        move    x:(r0),a                        ; low-pass 2
        tfr     x1,b
        sub     a,b
        move    b,x0
        mac     x0,y0,a       y:(r4)-n4,y0      ; ; DAMP, back to K
        move    a,x:(r0)+
        move    x:(r0),b                        ; the level
        add     y0,b
        move    b,x:(r0)-n0                     ; back to the noise
        move    a,x0
        move    b,y0
        mpy     x0,y0,a
        move    a,y:(r7)+
'''
ORDER = ['K', 'A', 'DAMP'] if LITE else ['K', 'INC', 'COL', 'NCOL', 'F', 'NQ', 'W', 'DAMP']
for n in ['K', 'A', 'INC', 'COL', 'NCOL', 'F', 'NQ', 'W', 'DAMP']:
    subs['T_' + n] = str(TB + ORDER.index(n)) if n in ORDER else str(TB + 20)
assert len(ORDER) - 1 == NT
XAMP = 3 if LITE else 4
parts = dict(HITTRIG='' if LITE else FULL_HIT, SWELV='' if LITE else FULL_SWELV,
             SWELNOTE='' if LITE else ' (SWEL: TO)', FCOEF=LITE_FCOEF if LITE else FULL_FCOEF,
             GATE='' if LITE else FULL_GATE, LVLSCALE=LITE_LVLSCALE if LITE else '',
             TABLE=LITE_TABLE if LITE else FULL_TABLE, LOOP=LITE_LOOP if LITE else FULL_LOOP)
for k, v in parts.items():
    src = src.replace('@%s@' % k, v)
subs.update(NAME='NL' if LITE else 'NS', PLIST=' '.join(P), TB=str(TB), NT=str(NT), XAMP=str(XAMP))
for k, v in subs.items():
    src = src.replace('@%s@' % k, v)
assert '@' not in src, src[src.index('@') - 40:src.index('@') + 40]
STEM = 'drv_nl' if LITE else 'drv_ns'
DIR = 'usr/Synths/SYN-NL_Noise_Lite' if LITE else 'usr/Synths/SYN-NS_Noise_Riser'
os.makedirs(DIR, exist_ok=True)
open('%s/%s.asm56k' % (DIR, STEM), 'w', encoding='utf-8', newline='\n').write(src)

modes = ['RISE', 'FALL'] if LITE else ['RISE', 'FALL', 'SWEL', 'HIT']
w = 128 // len(modes)
params = [{'name': 'MODE', 'default': 0, 'transform': 'index',
           'value_text': [{'min': w * i, 'max': w * i + w - 1, 'text': t} for i, t in enumerate(modes)]},
          {'name': 'LEN', 'default': 56, 'transform': 'index',
           'value_text': [{'min': 8 * i, 'max': 8 * i + 7, 'text': str(i + 1)} for i in range(16)]},
          {'name': 'FROM', 'default': 20, 'transform': 'unipolar_q23'},
          {'name': 'TO', 'default': 120, 'transform': 'unipolar_q23'}]
if LITE:
    params += [{'name': 'CURV', 'default': 64, 'transform': 'bipolar_q23'},
               {'name': 'LVL', 'default': 110, 'transform': 'unipolar_q23'}]
else:
    params += [{'name': 'RES', 'default': 40, 'transform': 'unipolar_q23'},
               {'name': 'COLR', 'default': 0, 'transform': 'unipolar_q23'},
               {'name': 'CURV', 'default': 64, 'transform': 'bipolar_q23'},
               {'name': 'STUT', 'default': 0, 'transform': 'unipolar_q23'}]
d = {'id': 'pt.rafa.usr.drv-nl' if LITE else 'pt.rafa.usr.drv-ns',
     'display_name': 'NOISE LITE' if LITE else 'NOISE RISER', 'category': 'DRV', 'short_label': 'NL' if LITE else 'NS',
     'retrigger': 'continuous', 'machine_version': '0.1', 'params': params,
     'program': {'x_workset_words': 5, 'y_workset_words': TB + 21, 'relocations': ['BLOCK_LOOP'], 'imports': []}}
open('%s/%s.json' % (DIR, STEM), 'w', encoding='utf-8', newline='\n').write(json.dumps(d, indent=2) + '\n')
print('written', STEM)
