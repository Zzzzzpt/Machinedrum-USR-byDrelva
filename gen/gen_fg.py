"""Writes usr/EFXs/EFX-FG_Groove_Filter/efx_fg.asm56k and .json: EFX-FG GROOVE FILTER (2026-11-13).

A resonant state-variable filter (the DRV-AT one) on one of the four tracks before it (TRK), opened by an
envelope that every trig on this track starts: the groove of the filter is the pattern of trigs and their locks.
CUT, RES, MODE (LP, BP, HP), ENV (bipolar: + opens, - closes), ATK (about 2 ... 50 ms), DEC (10 ms ... 2 s, the
DRV-AT law, 127 holds), DRIV (input 1x ... 4x into a clip), TRK (1 ... 4 tracks back). The source track is
meant to sit at level 0 so only the filtered copy is heard. Run from the repository root.
"""
import os, json, math

def q(v): return '$%06x' % (int(round(v * 8388608)) & 0xFFFFFF)
LOGBD = q(math.log2(200 ** (128 / 126)) / 8); KD = q(1 - math.exp(-32 / 441))             # DEC 10 ms ... 2 s
# ATK: the rise steps k = 0.45 x 19.5^-x per block towards 1.25 and stops at 1: about 2 ms at 0, 12 ms at 64, 50 ms at 126
KA_V = 0.45; BA = 19.5 ** (128 / 126)              # K under 0.5: DECAY doubles it
LOGBA = q(math.log2(BA) / 8); KA = q(KA_V)
HOLD = q(126.5 / 128); ATK_MAX = q(126 / 128)

src = r'''; EFX-FG: GROOVE FILTER, a filter on a track before it, opened by its own trigs (2026-11-13).
;
; The track TRK back (1 ... 4) goes through DRIV (1x ... 4x, clipped) into a
; resonant state-variable filter; MODE picks the low-, band- or high-pass. Each
; trig on this track starts an envelope: it rises over ATK (about 2 ... 50 ms) and
; falls over DEC (10 ms ... 2 s, 127 holds); ENV is how far it moves the cutoff,
; up (+) or down (-). So the groove is the trigs and their locks. Set the source
; track to level 0 to hear only the filtered copy.
;
; Y:(r6+1) CUT  Y:(r6+2) RES  Y:(r6+3) MODE (3)  Y:(r6+4) ENV (bipolar)
; Y:(r6+5) ATK  Y:(r6+6) DEC  Y:(r6+7) DRIV     Y:(r6+8) TRK (4)
; Y:(r6+9) envelope  Y:(r6+10) 1 while it rises  Y:(r6+11) cutoff, smoothed
; Y:(r6+12) band     X:(r6+0) low

        section EFX_FG

INIT:
        clr     a
        move    a,y:(r6+9)
        move    a,y:(r6+10)
        move    a,y:(r6+12)
        move    a,x:(r6+0)
        move    #>$100000,x0
        move    x0,y:(r6+11)
        rts

TRIG:
        move    #>1,x0
        move    x0,y:(r6+10)
        rts

; The envelope multiplier for B (a fraction, setting / 128) in A: 1 - k, where
; k is A on entry (the step at the shortest time) times 2^-(B log2 B0), with
; log2(B0) / 8 in X1; from 126.5 it holds.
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
        move    #>$04f3ce,a             ; 2^g / 2 = 0.5 + g (c1 + g (c2 + g c3)) / 2
        move    a,y0
        mpy     x0,y0,a
        add     #>$0e8630,a
        move    a,y0
        mpy     x0,y0,a
        add     #>$2c81ed,a
        move    a,y0
        mpy     x0,y0,a
        add     #>$400000,a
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

RENDER:
        movec   #>$ffffff,m6
        ; The envelope, once a block.
        move    y:(r6+10),a
        tst     a
        beq     <FALL
        move    y:(r6+5),b              ; rising: env += k (1.25 - env)
        move    #>@ATK_MAX@,x0          ; ATK never holds
        cmp     x0,b
        tgt     x0,b
        move    #>@LOGBA@,x1
        move    #>@KA@,a
        bsr     DECAY
        move    a,x0
        move    #>$7fffff,a
        sub     x0,a
        move    a,x1                    ; k
        move    y:(r6+9),b
        move    #>$7fffff,a
        sub     b,a
        move    a,y0
        mpy     x1,y0,a                 ; k (1 - env)
        move    x1,y0
        move    #>$200000,x0
        mac     x0,y0,a                 ; + k / 4
        add     b,a
        move    #>$7fffff,x0
        cmp     x0,a
        blt     <ENV_SET
        move    x0,a                    ; at the top it starts to fall
        clr     b
        move    b,y:(r6+10)
        bra     <ENV_SET
FALL:
        move    y:(r6+6),b
        move    #>@LOGBD@,x1
        move    #>@KD@,a
        bsr     DECAY
        move    a,x0
        move    y:(r6+9),y0
        mpy     x0,y0,a
ENV_SET:
        move    a,y:(r6+9)

        ; Damping = 1 - 0.92 x RES; input gain (0.25 + 0.75 DRIV^2) (0.3 + 0.7 damping), / 4.
        move    y:(r6+2),x0
        move    #>$75c28f,y0
        mpy     x0,y0,a
        move    #>$7fffff,b
        sub     a,b
        move    b,y1                    ; the damping, kept for the loop
        move    b,x0
        move    #>$59999a,y0
        mpy     x0,y0,a
        add     #>$266666,a
        move    a,x1
        move    y:(r6+7),y0
        mpy     y0,y0,b
        move    b,y0
        move    #>$600000,x0
        mpy     x0,y0,b
        add     #>$200000,b
        move    b,y0
        mpy     x1,y0,b
        move    b,n4

        ; MODE: low, band or high out (n2, n0, n5).
        move    y:(r6+3),x0
        move    #>196608,y0             ; 3 / 128
        mpy     x0,y0,a
        move    a1,a
        move    #>$7fffff,x0
        clr     b
        move    b,n0
        move    b,n5
        move    x0,n2
        tst     a
        beq     <MODE_SET
        move    b,n2
        move    x0,n0
        sub     #1,a
        beq     <MODE_SET
        move    b,n0
        move    x0,n5
MODE_SET:

        ; TRK: which track before (1 ... 4 back).
        move    y:$7f0,r5               ; this track's descriptor
        movec   #>$ffffff,m1
        move    y:(r6+8),x0
        move    #>262144,y0             ; 1 / 32
        mpy     x0,y0,a
        move    a1,a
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

        ; Cutoff = 0.012 + 0.6 x CUT^2 + 0.6 x ENV x envelope, 0.003 ... 0.85,
        ; moving there over a few ms.
        move    y:(r6+1),x0
        mpy     x0,x0,a
        move    a,x0
        move    #>$4ccccd,y0
        mpy     x0,y0,a
        add     #>$018937,a
        move    y:(r6+9),x0
        move    y:(r6+4),y0
        mpy     x0,y0,b
        move    b,x0
        move    #>$4ccccd,y0
        mac     x0,y0,a
        move    #>$6ccccd,y0
        cmp     y0,a
        tgt     y0,a
        move    #>$00624e,y0
        cmp     y0,a
        tlt     y0,a
        move    y:(r6+11),b
        sub     b,a
        asr     #2,a,a
        add     b,a
        move    a,y:(r6+11)
        move    a,x1                    ; f, kept for the loop

        move    r6,r4                   ; low
        move    r6,r3
        move    #12,n3
        nop
        move    (r3)+n3                 ; band

BLOCK_LOOP:
        do      #32,SAMPLE_END
        move    y:(r1)+,x0
        move    n4,y0
        mpy     x0,y0,a
        asl     #2,a,a
        move    a,x0                    ; the drive clips here
        tfr     x0,b
        move    y:(r3),y0               ; band
        move    x:(r4),a
        mac     x1,y0,a                 ; low += f x band
        move    a,x:(r4)
        sub     a,b
        mpy     y1,y0,a
        sub     a,b                     ; high = in - low - damping x band
        move    b,x0
        mpy     x1,x0,a
        add     y0,a                    ; band += f x high
        move    a,y:(r3)
        move    a,y0
        move    n0,x0
        mpy     x0,y0,a                 ; band out
        move    x:(r4),y0
        move    n2,x0
        mac     x0,y0,a                 ; low out
        move    b,y0
        move    n5,x0
        mac     x0,y0,a                 ; high out
        move    a,y:(r7)+
SAMPLE_END:
        movec   #>$ffffff,m1
        rts

        endsec
'''
for k, v in dict(HOLD=HOLD, ATK_MAX=ATK_MAX, LOGBA=LOGBA, KA=KA, LOGBD=LOGBD, KD=KD).items():
    src = src.replace('@%s@' % k, v)
os.makedirs('usr/EFXs/EFX-FG_Groove_Filter', exist_ok=True)
open('usr/EFXs/EFX-FG_Groove_Filter/efx_fg.asm56k', 'w', encoding='utf-8', newline='\n').write(src)
lo3 = lambda i: -(-128 * i // 3)
d = {'id': 'pt.rafa.usr.efx-fg', 'display_name': 'GROOVE FILTER', 'category': 'EFX', 'short_label': 'FG',
     'retrigger': 'continuous', 'neighbour': True, 'machine_version': '0.1',
     'params': [{'name': 'CUT', 'default': 40, 'transform': 'unipolar_q23'},
                {'name': 'RES', 'default': 50, 'transform': 'unipolar_q23'},
                {'name': 'MODE', 'default': 0, 'transform': 'index',
                 'value_text': [{'min': lo3(i), 'max': lo3(i + 1) - 1 if i < 2 else 127, 'text': t} for i, t in enumerate(['LP', 'BP', 'HP'])]},
                {'name': 'ENV', 'default': 96, 'transform': 'bipolar_q23'},
                {'name': 'ATK', 'default': 0, 'transform': 'unipolar_q23'},
                {'name': 'DEC', 'default': 50, 'transform': 'unipolar_q23'},
                {'name': 'DRIV', 'default': 20, 'transform': 'unipolar_q23'},
                {'name': 'TRK', 'default': 0, 'transform': 'index',
                 'value_text': [{'min': 32 * i, 'max': 32 * i + 31, 'text': '%d BK' % (i + 1)} for i in range(4)]}],
     'program': {'x_workset_words': 1, 'y_workset_words': 13, 'relocations': ['BLOCK_LOOP'], 'imports': []}}
open('usr/EFXs/EFX-FG_Groove_Filter/efx_fg.json', 'w', encoding='utf-8', newline='\n').write(json.dumps(d, indent=2) + '\n')
print('written')
