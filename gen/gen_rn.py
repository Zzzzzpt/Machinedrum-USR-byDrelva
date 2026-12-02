"""Writes usr/EFXs/EFX-RN_Ressonator/efx_rn.asm56k and .json: EFX-RN RESSONATOR (2026-11-14).

Three tuned strings (feedback combs in the track's own 1,536 words, 512 each) that ring with whatever a track
before plays: a kick or a hat becomes a note or a chord, and with a long DEC a drone in tune. PTCH is the root
(below 87 Hz a string sounds an octave or more up), CHRD the three notes (UNIS, OCT, 5TH, 4TH, MIN, MAJ), DEC how
long they ring (0.16 ... 22 s; 127 = HOLD: nothing more goes in and the strings keep what they have), DAMP how
fast the top dies, DTUN pulls strings 2 and 3 apart (beating), IN how hard the source hits them, MIX dry ... wet,
TRK which track before (1 ... 4 back). One string is retuned every block, in turn. Run from the repository root.
"""
import os, json, math

def q(v):
    assert -1 <= v < 1, v
    return '$%06x' % (int(round(v * 8388608)) & 0xFFFFFF)
T60_MIN_K = 0.49                                   # loss per pass at DEC 0 for a 512-sample string: T60 = 0.164 s
B0 = 133                                           # ... x 133 at DEC 126: 21.8 s
LOGB = q(math.log2(B0 ** (128 / 126)) / 8)
HOLD = q(126.5 / 128)
CHORDS = [('UNIS', 1.0, 1.0), ('OCT', 2.0, 1.0), ('5TH', 2 ** (7 / 12), 2.0), ('4TH', 2 ** (5 / 12), 2.0),
          ('MIN', 2 ** (3 / 12), 2 ** (7 / 12)), ('MAJ', 2 ** (4 / 12), 2 ** (7 / 12))]
def chain(col):
    s = '        move    #>%s,a\n' % q(CHORDS[0][col] / 4)
    for i, c in enumerate(CHORDS[1:], 1):
        s += '        move    #>%s,x0\n        move    #>%d,y0\n        cmp     y0,b\n        teq     x0,a\n' % (q(c[col] / 4), i)
    return s

COMB = '''        move    y:(@R@),x0              ; one lap ago
        move    y:(r4)+,y0
        mpy     x0,y0,a       y:(r4)+,y0
        move    y:(r4),y1
        mac     y1,y0,a       x0,y:(r4)+
        move    y:(r4)+,y0
        move    y:(r4),x0
        mac     x0,y0,a       y1,y:(r4)+
        add     x1,a                    ; + the source
        move    a,y:(@R@)+              ; clips
        add     a,b
        move    @R@,a
        move    y:(r4)+n4,x0            ; the end of this ring
        cmp     x0,a
        bne     <@L@
        move    @N@,@R@
@L@:
'''

src = r'''; EFX-RN: RESSONATOR, three tuned strings that ring with a track before (2026-11-14).
;
; The track TRK back (1 ... 4) is fed, at the level IN, into three feedback
; combs kept in this track's own memory (512 words each). Each comb is one
; period of its note long, so it rings at that note: a kick or a hat turns
; into a note or a chord, and with a long DEC into a drone in tune.
; PTCH is the root; a string cannot go below 87 Hz, a lower note sounds an
; octave or more up. CHRD picks the notes of strings 2 and 3. DEC is how long
; they ring, 0.16 ... 22 s for every note alike; at 127 (HOLD) nothing more
; goes in and the strings keep ringing, slowly losing their top. DAMP darkens each lap (0 = the
; brightest), DTUN pulls strings 2 and 3 apart, up to 17 cents each way, so
; they beat. MIX goes from the source alone to the strings alone.
; One string is retuned every block, in turn.
;
; Y:(r6+1) PTCH  Y:(r6+2) CHRD (6)  Y:(r6+3) DEC  Y:(r6+4) DAMP
; Y:(r6+5) DTUN  Y:(r6+6) IN        Y:(r6+7) MIX  Y:(r6+8) TRK (4)
; Y:(r6+9) first word of the memory   Y:(r6+10) words still to clear
; Y:(r6+11) where the clearing is
; The strings, from Y:(r6+12), (r6+20), (r6+28):
;   +0 +1 +3 the three loop coefficients, newest lap first
;   +2 +4    the last two words read
;   +5 the word after the ring   +6 its first word   +7 the position
; Y:(r6+36) the string to tune next   Y:(r6+37) 256 x DAMP / 2
; Y:(r6+38) DAMP / 2   Y:(r6+39) CHRD choice   Y:(r6+40) f   Y:(r6+41) length

        section EFX_RN

INIT:
        movec   #>$ffffff,m6
        move    r1,a                    ; the track number, 0...15
        move    a1,x0
        asl     a
        add     x0,a
        asl     #9,a,a                  ; 1,536 x track
TRACK_MEMORY:
        move    #>$000000,x0            ; symbol 6: track 1's first word
        add     x0,a
        move    a1,y:(r6+9)
        move    a1,y:(r6+11)
        move    a1,y:(r6+18)
        move    a1,y:(r6+19)
        move    #>100,x0
        add     x0,a
        move    a1,y:(r6+17)
        move    #>412,x0
        add     x0,a
        move    a1,y:(r6+26)
        move    a1,y:(r6+27)
        move    #>100,x0
        add     x0,a
        move    a1,y:(r6+25)
        move    #>412,x0
        add     x0,a
        move    a1,y:(r6+34)
        move    a1,y:(r6+35)
        move    #>100,x0
        add     x0,a
        move    a1,y:(r6+33)
        move    #>1536,x0
        move    x0,y:(r6+10)            ; the memory is not cleared for us
        clr     a
        move    a,y:(r6+12)
        move    a,y:(r6+13)
        move    a,y:(r6+14)
        move    a,y:(r6+15)
        move    a,y:(r6+16)
        move    a,y:(r6+20)
        move    a,y:(r6+21)
        move    a,y:(r6+22)
        move    a,y:(r6+23)
        move    a,y:(r6+24)
        move    a,y:(r6+28)
        move    a,y:(r6+29)
        move    a,y:(r6+30)
        move    a,y:(r6+31)
        move    a,y:(r6+32)
        move    a,y:(r6+36)
        rts

TRIG:
        rts

; The multiplier for B (a fraction, setting / 128) in A: 1 - k, where k is A
; on entry (the loss at the shortest time) times 2^-(B log2 B0), with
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
        movec   #>$ffffff,m0
        movec   #>$ffffff,m2
        movec   #>$ffffff,m3
        movec   #>$ffffff,m4
        movec   #>$ffffff,m5
        ; After INIT: the memory is cleared, 512 words a block, in silence.
        move    y:(r6+10),a
        tst     a
        ble     <READY
        sub     #>512,a
        move    a1,y:(r6+10)
        move    y:(r6+11),r0
        clr     a
CLEAR_LOOP:
        do      #512,CLEAR_END
        move    a,y:(r0)+
        nop
CLEAR_END:
        move    r0,y:(r6+11)
        rep     #32
        move    a,y:(r7)+
        rts

READY:
        move    y:(r6+4),a              ; DAMP / 2: the share of the lap before
        asr     a
        move    a,y:(r6+38)
        move    y:(r6+4),x0
        move    #>128,y0
        mpy     x0,y0,a
        move    a1,y:(r6+37)            ; and what it delays, in 256ths of a sample
        move    y:(r6+2),x0             ; CHRD: 6 choices
        move    #>393216,y0
        mpy     x0,y0,b
        move    b1,b
        move    b1,y:(r6+39)
        move    y:(r6+1),x1             ; P
        move    r6,r4

        ; The string to tune in this block, and its step.
        move    y:(r6+36),a
        tst     a
        beq     <TUNE_ONE
        sub     #1,a
        beq     <TUNE_TWO
        clr     a                       ; string 3: a little flat
        move    a,y:(r6+36)
        move    #28,n4
@R3@        move    a,x0
        move    y:(r6+5),y0             ; d = 0.01 DTUN^2
        mpy     y0,y0,a
        move    a,y0
        move    #>$0147ae,y1
        mpy     y1,y0,a
        move    a,y0
        mpy     x0,y0,a
        move    x0,b
        sub     a,b
        move    b,x0
        bra     <TUNE_STEP
TUNE_TWO:
        move    #>2,x0                  ; string 2: a little sharp
        move    x0,y:(r6+36)
        move    #20,n4
@R2@        move    a,x0
        move    y:(r6+5),y0
        mpy     y0,y0,a
        move    a,y0
        move    #>$0147ae,y1
        mpy     y1,y0,a
        move    a,y0
        mpy     x0,y0,a
        add     x0,a
        move    a,x0
TUNE_STEP:
        mpy     x0,x1,a                 ; P x ratio / 4
        asl     #2,a,a
        move    a1,a
        bra     <TUNE
TUNE_ONE:
        move    #>1,x0                  ; string 1: the root
        move    x0,y:(r6+36)
        move    #12,n4
        move    x1,a
TUNE:
        move    (r4)+n4                 ; this string's words
        move    #>$040000,x0            ; at most 5.5 kHz
        cmp     x0,a
        tgt     x0,a
        move    #>65,x0
        cmp     x0,a
        tlt     x0,a
        move    #>4125,x0               ; the longest ring: up an octave until it fits
FOLD_LOOP:
        do      #6,FOLD_END
        cmp     x0,a
        bge     <FOLD_NEXT
        asl     a
FOLD_NEXT:
        nop
        nop                             ; 0.2: keeps the bge 3 words from the loop end (DSP56300FM A.3.1, certifier)
FOLD_END:
        move    a1,x0                   ; P
        clr     a
        move    #>32,a                  ; 2^29 as a 48-bit integer
        asl     a                       ; integer division, as in the PLUCK example:
        rep     #24                     ; A0 = 2^29 / P = 256 x period
        div     x0,a
        move    a0,a
        move    y:(r6+37),x0
        sub     x0,a                    ; less what DAMP delays
        move    a1,b
        and     #>$ff,a
        move    a1,a
        asl     #15,a,a
        move    a,y:(r6+40)             ; f, the part of a sample still missing
        asr     #8,b,b
        move    b1,b                    ; the whole samples
        move    b1,y:(r6+41)
        move    y:(r4+6),a
        add     b,a
        move    a1,y:(r4+5)             ; the word after the ring
        move    a1,y0
        move    y:(r4+7),b
        cmp     y0,b
        blt     <INSIDE
        move    y:(r4+6),y0             ; the ring got shorter: start again
        move    y0,y:(r4+7)
INSIDE:
        ; The loss per lap: longer rings lose more, so every note rings as long.
        move    y:(r6+41),a
        asl     #14,a,a
        move    a,y0
        move    #>@KMIN@,y1
        mpy     y1,y0,a
        move    y:(r6+3),b
        move    #>@LOGB@,x1
        bsr     DECAY
        move    a,y1                    ; the gain of a lap
        ; Coefficients: (1 - c, c) and (1 - f, f) in a row, x the gain.
        move    y:(r6+40),x0
        move    y:(r6+38),y0
        mpy     x0,y0,a
        move    a,x1
        mpy     x1,y1,a
        move    a,y:(r4+3)
        move    #>$7fffff,a
        sub     x0,a
        move    a,x1                    ; 1 - f
        move    #>$7fffff,b
        sub     y0,b
        move    b,y0                    ; 1 - c
        mpy     x1,y0,a
        move    a,x1
        mpy     x1,y1,a
        move    a,y:(r4)
        move    y1,b
        sub     a,b
        move    y:(r4+3),x0
        sub     x0,b
        move    b,y:(r4+1)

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
        move    r6,r5                   ; the strings' words
        move    #12,n5
        nop
        move    (r5)+n5
        ; IN^2 into the strings (nothing while HOLD), MIX.
        move    y:(r6+6),x0
        mpy     x0,x0,a
        move    y:(r6+3),b
        move    #>@HOLD@,y0
        cmp     y0,b
        blt     <OPEN
        clr     a
OPEN:
        move    a,n5
        move    y:(r6+7),x0             ; MIX x 128 / 127, so 127 is the strings alone
        move    #>$010204,y0
        mpy     x0,y0,a
        add     x0,a
        move    a,x0                    ; clips at 1
        move    x0,n7
        move    #>$7fffff,a
        sub     x0,a
        move    a,n6
        move    y:(r6+19),r0
        move    y:(r6+27),r2
        move    y:(r6+35),r3
        move    y:(r6+18),x0
        move    x0,n0
        move    y:(r6+26),x0
        move    x0,n2
        move    y:(r6+34),x0
        move    x0,n3
        move    #3,n4
        move    r5,r4

BLOCK_LOOP:
        do      #32,SAMPLE_END
        move    y:(r1),y0               ; the source
        move    n5,x0
        mpy     x0,y0,a
        move    a,x1
        clr     b
@COMB1@@COMB2@@COMB3@        asr     b
        move    b,x0                    ; clips
        move    n7,y0
        mpy     x0,y0,a
        move    y:(r1)+,x0
        move    n6,y0
        mac     x0,y0,a
        move    a,y:(r7)+
        move    r5,r4
SAMPLE_END:
        move    r0,y:(r6+19)
        move    r2,y:(r6+27)
        move    r3,y:(r6+35)
        movec   #>$ffffff,m1
        rts

        endsec
'''
comb = lambda r, n, l: COMB.replace('@R@', r).replace('@N@', n).replace('@L@', l)
src = src.replace('@COMB1@', comb('r0', 'n0', 'SAME1')).replace('@COMB2@', comb('r2', 'n2', 'SAME2')).replace('@COMB3@', comb('r3', 'n3', 'SAME3'))
src = src.replace('@R2@', '        move    y:(r6+39),b\n' + chain(1)).replace('@R3@', '        move    y:(r6+39),b\n' + chain(2))
for k, v in dict(HOLD=HOLD, LOGB=LOGB, KMIN=q(T60_MIN_K)).items():
    src = src.replace('@%s@' % k, v)
assert '@' not in src, src[src.index('@') - 40:src.index('@') + 40]
os.makedirs('usr/EFXs/EFX-RN_Ressonator', exist_ok=True)
open('usr/EFXs/EFX-RN_Ressonator/efx_rn.asm56k', 'w', encoding='utf-8', newline='\n').write(src)
lo6 = lambda i: -(-128 * i // 6)
d = {'id': 'pt.rafa.usr.efx-rn', 'display_name': 'RESSONATOR', 'category': 'EFX', 'short_label': 'RN', 'tonal': True,
     'retrigger': 'continuous', 'neighbour': True, 'machine_version': '0.2',
     'params': [{'name': 'PTCH', 'default': 40, 'transform': 'pitch'},
                {'name': 'CHRD', 'default': 50, 'transform': 'index',
                 'value_text': [{'min': lo6(i), 'max': lo6(i + 1) - 1 if i < 5 else 127, 'text': t[0]} for i, t in enumerate(CHORDS)]},
                {'name': 'DEC', 'default': 90, 'transform': 'unipolar_q23'},
                {'name': 'DAMP', 'default': 30, 'transform': 'unipolar_q23'},
                {'name': 'DTUN', 'default': 30, 'transform': 'unipolar_q23'},
                {'name': 'IN', 'default': 64, 'transform': 'unipolar_q23'},
                {'name': 'MIX', 'default': 127, 'transform': 'unipolar_q23'},
                {'name': 'TRK', 'default': 0, 'transform': 'index',
                 'value_text': [{'min': 32 * i, 'max': 32 * i + 31, 'text': '%dBK' % (i + 1)} for i in range(4)]}],
     'program': {'x_workset_words': 0, 'y_workset_words': 42, 'relocations': ['CLEAR_LOOP', 'FOLD_LOOP', 'BLOCK_LOOP'],
                 'imports': [{'symbol': 'TRACK_MEMORY', 'abi_symbol': 6}]}}
open('usr/EFXs/EFX-RN_Ressonator/efx_rn.json', 'w', encoding='utf-8', newline='\n').write(json.dumps(d, indent=2) + '\n')
print('written')
