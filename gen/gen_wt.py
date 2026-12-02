"""Writes usr/Synths/SYN-WT_Wavetable/drv_wt.asm56k and .json: DRV-WT WAVETABLE 0.3 (2026-11-16).
0.1 / 0.2 (path A, computed from the sine): gen/history/gen_wt_v01.py, gen_wt_v02.py. On 0.2 the POS sweep
was dull and the banks too alike -> path B.

0.5 (2026-11-17): TRIG starts the second oscillator in phase with the first (atlas 11b: with a small DTUN the slow
beat left each note at a random level, up to 15-23 dB down). 0.4: gen/history/gen_wt_v04.py.
0.4 (2026-11-16): 8 banks VOX METL ADDT LFSR CHIP ODSA VRBS LQ-P (gen/wt04_banks.py), equal-loudness gains, CUT default 127.
0.3 = a real wavetable. BANK picks one of the banks; each bank is 11 waves of 128 points kept in the track memory
(11 x 128 = 1,408 words), the last 128 words hold the wave that is playing. The waves are BUILT on the DSP when BANK
changes (and after INIT), from a recipe kept in the program: the signed amplitudes of harmonics 1 ... 42 of each
wave, 8 bits each (s, played as x|x|, x = s/128) plus a gain word (gen/wt03_proto.py: recipes + quantise).
Building takes 89 blocks (about 65 ms, silent): 8 blocks per wave (16 points a block, 42 harmonics each, one
multiply-accumulate per harmonic), then one block that mixes the playing wave.
POS (with DRFT) morphs: the playing wave = wave i + m (wave i+1 - wave i), i + m = 10 POS; half of it (64 points)
is refreshed every block. Two oscillators read the playing wave with linear interpolation (DTUN detunes the second),
then a 14 Hz high-pass, CUT low-pass and the ATK/DEC envelope, as in 0.2.
Banks: VOX (vowels A E I O U), ORGAN (drawbars), DIGI (a narrow band jumping up, PPG-like), PULSE (50 % -> 3 %),
ACID (saw through a resonant low-pass opening), METAL (sparse climbing spectra).
0.7 (2026-11-29): PTCH goes to the nearest semitone (the DRV-ST 0.6 code), so every note is in tune,
not only the root and its octaves. 0.6: gen/history/gen_wt_v06.py, usr/archive/drv_wt_v06.
0.8 (2026-12-01): the same notes as 0.7 for every PTCH value, with fewer cycles: the octave without a loop,
the semitone from a 24-bin table plus one compare (checked against 0.7 over all 2^24 inputs).
Run from the repository root.
"""
import os, sys, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import wt04_banks as P

def q(v):
    assert -1 <= v < 1, v
    return '$%06x' % (int(round(v * 8388608)) & 0xFFFFFF)
LOGBD = q(math.log2(200 ** (128 / 126)) / 8); KD = q(1 - math.exp(-32 / 441))             # DEC 10 ms ... 2 s
KA_V = 0.3; BA = 220 ** (128 / 126)                                                        # ATK about 4 ms ... 0.9 s
LOGBA = q(math.log2(BA) / 8); KA = q(KA_V)
HOLD = q(126.5 / 128); ATK_MAX = q(126 / 128)
H, F = 42, 11
SHORT = P.SHORT   # the unit shows 4 letters

src = r'''; DRV-WT: WAVETABLE 0.8, a wavetable voice for leads, basses and drones (2026-11-16).
;
; BANK picks eight banks of 11 waves (VOX METL ADDT LFSR CHIP ODSA VRBS LQ-P). The waves
; are built in this track's memory when BANK changes (about 33 ms of silence),
; from the harmonic recipes at the end of the program. POS morphs through the
; 11 waves; DRFT lets POS wander by itself (two slow triangles, 9 s and 15 s).
; Two oscillators read the morphed wave; DTUN detunes the second (0 = one voice).
; A trigger starts the envelope: ATK 4 ms ... 0.9 s, DEC 10 ms ... 2 s, 127 holds.
; CUT is a gentle low-pass.
;

; Y:(r6+1) PTCH  Y:(r6+3) POS   Y:(r6+4) DRFT  Y:(r6+6) DTUN
; Y:(r6+2) BANK  Y:(r6+7) ATK   Y:(r6+8) DEC   Y:(r6+5) CUT
; Y:(r6+9) envelope   Y:(r6+10) 1 while it rises   Y:(r6+11), (r6+12) the phases
; Y:(r6+13) first word of the track memory
; Y:(r6+14), (r6+15) the two drifts   Y:(r6+16) low-pass  Y:(r6+17) POS, smoothed  Y:(r6+18) DC
; Y:(r6+19) the bank in memory   Y:(r6+20) building: the wave (0 ... 10), 11 = mix, 12 = ready
; Y:(r6+21) building: the first point of this block; playing: the half to refresh (0 / 64)
; Y:(r6+22 ... 63) the amplitudes of the wave being built
; Track memory: waves 0 ... 10 at +0, +128, ... ; the playing wave at +1408.

        section DRV_WT

INIT:
        clr     a
        move    a,y:(r6+9)
        move    a,y:(r6+10)
        move    a,y:(r6+11)
        move    a,y:(r6+12)
        move    a,y:(r6+14)
        move    a,y:(r6+16)
        move    a,y:(r6+17)
        move    a,y:(r6+18)
        move    a,y:(r6+20)
        move    a,y:(r6+21)
        move    #>$2aaaaa,x0
        move    x0,y:(r6+15)
        move    #>$ffffff,x0            ; no bank yet: the first block builds one
        move    x0,y:(r6+19)
        move    r1,a                    ; the track number, 0...15
        move    a1,x0
        asl     a
        add     x0,a
        asl     #9,a,a                  ; 1,536 x track
TRACK_MEMORY:
        move    #>$000000,x0            ; symbol 6: track 1's first word
        add     x0,a
        move    a1,y:(r6+13)
        rts

TRIG:
        move    #>1,x0
        move    x0,y:(r6+10)
        move    y:(r6+11),x0            ; the second oscillator starts with the first:
        move    x0,y:(r6+12)            ; every note the same, whatever DTUN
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

; The playing wave, 64 points from Y:(r6+21): wave i + m (wave i+1 - wave i), i + m = 10 POS.
MIX:
        move    y:(r6+17),x0
        move    #>10,y0
        mpy     x0,y0,a                 ; A1 = i, A0 = m
        move    a0,b
        lsr     #1,b
        move    b1,y1                   ; m
        move    #>$7fffff,b
        sub     y1,b
        move    b1,y0                   ; 1 - m
        lsl     #7,a                    ; 128 i
        move    y:(r6+21),x0
        add     x0,a
        move    y:(r6+13),x0
        add     x0,a
        move    a1,r2                   ; wave i
        move    #>128,x0
        add     x0,a
        move    a1,r3                   ; wave i + 1
        move    y:(r6+13),a
        move    #>1408,x0
        add     x0,a
        move    y:(r6+21),x0
        add     x0,a
        move    a1,r4                   ; the playing wave
        move    y:(r2)+,x0
MIX_LOOP:
        do      #64,MIX_END
        mpy     x0,y0,a         y:(r3)+,x1
        mac     x1,y1,a         y:(r2)+,x0
        move    a,y:(r4)+
MIX_END:
        rts

; P (PTCH) on the nearest semitone, in A1 (0.7, the code of DRV-ST 0.6). The knob has
; 16 steps an octave; the octave: P is doubled until it lies in the top one, which
; starts a quarter tone below C8. Uses A B X0 Y0 R2 R3.
SNAP:
        move    y:(r6+1),a
        move    #>$05e6e8,x0
        cmp     x0,a
        tgt     x0,a
        ; The octave without a loop (0.8): k doublings (R2), 9 at most, in steps 9 | 4 2 1 1.
        move    #>0,r2
        move    #>$0002f4,x0            ; below this, 9 doublings
        cmp     x0,a
        bge     <OCT_4
        asl     #9,a,a
        move    #>9,r2
        bra     <OCT_DONE
OCT_4:
        move    #>$002f38,x0
        cmp     x0,a
        bge     <OCT_2
        asl     #4,a,a
        move    #>4,r2
OCT_2:
        move    #>$00bcdd,x0
        cmp     x0,a
        bge     <OCT_1
        asl     #2,a,a
        move    (r2)+
        move    (r2)+
OCT_1:
        move    #>$02f374,x0
        cmp     x0,a
        bge     <OCT_1B
        asl     a
        move    (r2)+
OCT_1B:
        cmp     x0,a
        bge     <OCT_DONE
        asl     a
        move    (r2)+
OCT_DONE:
        ; The nearest semitone, 0...11 above C (0.8): a bin of 8192 holds at most one
        ; step, so a table of 24 bins and one compare with the next step.
        move    #>$02f374,x0
        cmp     x0,a
        tlt     x0,a
        move    a1,y0
        sub     x0,a
        asr     #13,a,a
SEMI_TAB:
        move    #>BINS,x0
        add     x0,a
        move    a1,r3
        nop
        movem   p:(r3),b
SEMI_NEXT:
        move    #>NEXTS,x0
        tfr     b,a
        add     x0,a
        move    a1,r3
        move    y0,a
        movem   p:(r3),x0
        cmp     x0,a
        blt     <SEMI_OK
        add     #1,b
SEMI_OK:
RATIO_TAB:
        move    #>RATIOS,x0             ; half the frequency ratio of the semitone, from a table
        add     x0,b
        move    b1,r3
        nop
        movem   p:(r3),a
        move    a1,y0
        move    #>$030997,x0            ; C8
        mpy     x0,y0,a
        asl     a
        move    r2,b
        tst     b
        beq     <NOTE_SET
        move    b1,x0
        rep     x0
        asr     a
NOTE_SET:
        rts

RENDER:
        movec   #>$ffffff,m0
        movec   #>$ffffff,m1
        movec   #>$ffffff,m2
        movec   #>$ffffff,m3
        movec   #>$ffffff,m4
        movec   #>$ffffff,m5
        ; The envelope, once a block.
        move    y:(r6+10),a
        tst     a
        beq     <FALL
        move    y:(r6+7),b              ; rising: env += k (1.25 - env)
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
        move    y:(r6+8),b
        move    #>@LOGBD@,x1
        move    #>@KD@,a
        bsr     DECAY
        move    a,x0
        move    y:(r6+9),y0
        mpy     x0,y0,a
ENV_SET:
        move    a,y:(r6+9)

        ; The drift: two triangles 0 ... 1, about 9 s and 15 s round; their mean, -0.5 ... 0.5.
        move    y:(r6+14),a
        add     #>1361,a
        move    a1,y:(r6+14)
        move    a1,a
        abs     a
        move    a,x0
        move    y:(r6+15),a
        add     #>811,a
        move    a1,y:(r6+15)
        move    a1,a
        abs     a
        move    a,y0
        move    x0,a
        asr     a
        move    a,x0
        move    y0,a
        asr     a
        add     x0,a
        sub     #>$400000,a
        move    a,x0
        move    y:(r6+4),y0             ; x DRFT
        mpy     x0,y0,a
        move    y:(r6+3),x0             ; + POS, kept in 0 ... 1
        add     x0,a
        clr     b
        cmp     b,a
        tlt     b,a
        move    #>$7fffff,y0
        cmp     y0,a
        tgt     y0,a
        move    y:(r6+17),b             ; moving there over a few ms
        sub     b,a
        asr     #2,a,a
        add     b,a
        move    a,y:(r6+17)

        ; BANK: 8 banks. A new one is built first.
        move    y:(r6+2),x0
        move    #>524288,y0
        mpy     x0,y0,b
        move    y:(r6+19),x0
        move    b1,b
        cmp     x0,b
        beq     <SAME
        move    b1,y:(r6+19)
        clr     a
        move    a,y:(r6+20)
        move    a,y:(r6+21)
SAME:
        move    y:(r6+20),a
        move    #>12,x0
        cmp     x0,a
        bge     PLAY
        move    #>11,x0
        cmp     x0,a
        bne     <BUILD
        clr     a                       ; all waves built: the playing wave, whole
        move    a,y:(r6+21)
        bsr     MIX
        move    #>64,x0
        move    x0,y:(r6+21)
        bsr     MIX
        clr     a
        move    a,y:(r6+21)
        move    #>12,x0
        move    x0,y:(r6+20)
        bra     SILENT

BUILD:
        move    y:(r6+21),b
        tst     b
        bne     <POINTS
        ; A new wave: its recipe, at RECIPES + 15 (11 bank + wave).
        move    y:(r6+19),a
        move    a1,x0
        lsl     #3,a                    ; 8 bank
        add     x0,a
        add     x0,a
        add     x0,a                    ; 11 bank
        move    y:(r6+20),x0
        add     x0,a
        move    a1,x0
        lsl     #4,a
        sub     x0,a                    ; x 15
RECIPE:
        move    #>RECIPES,x0
        add     x0,a
        move    a1,r2
        move    r6,a
        add     #22,a
        move    a1,r4
        movem   p:(r2)+,y1              ; the gain
UNP_LOOP:
        do      #14,UNP_END
        movem   p:(r2)+,a               ; three amplitudes, 8 bits each
@BYTES@UNP_END:
POINTS:
        ; 16 points: y(n) = sum over h of amp(h) sin(2 pi h n / 128), the sine table read every 256 n.
        move    y:(r6+20),a
        lsl     #7,a
        move    y:(r6+21),x0
        add     x0,a
        move    y:(r6+13),x0
        add     x0,a
        move    a1,r5
        move    y:(r6+21),b
        lsl     #8,b
SINE:
        move    #>$000000,x1            ; symbol 1: the sine table
        move    #>256,y1
        move    r6,a
        add     #22,a
        move    a1,r1
        movec   #>$7fff,m3              ; the table is 32,768 words: read it round
BLD_LOOP:
        do      #16,BLD_END
        move    b1,n3
        add     x1,b
        move    b1,r3
        sub     x1,b
        add     y1,b
        move    r1,r4
        clr     a               x:(r3)+n3,x0    y:(r4)+,y0
        rep     #@HM1@
        mac     x0,y0,a         x:(r3)+n3,x0    y:(r4)+,y0
        macr    x0,y0,a
        move    a,y:(r5)+
BLD_END:
        movec   #>$ffffff,m3
        move    y:(r6+21),a
        add     #16,a
        move    #>128,x0
        cmp     x0,a
        blt     <NEXT_POINTS
        move    y:(r6+20),b             ; the wave is done
        add     #1,b
        move    b1,y:(r6+20)
        clr     a
NEXT_POINTS:
        move    a1,y:(r6+21)
SILENT:
        clr     a
        rep     #32
        move    a,y:(r7)+
        rts

PLAY:
        bsr     MIX                     ; half of the playing wave
        move    y:(r6+21),a
        move    #>64,x0
        eor     x0,a
        move    a1,y:(r6+21)
        ; The steps: 8 P, 8 P (1 + 0.03 DTUN^2).
        bsr     SNAP                    ; P on the nearest semitone (0.7)
        asl     #3,a,a
        move    a1,n0
        move    a1,x1                   ; 8 P
        move    y:(r6+6),x0
        mpy     x0,x0,a
        move    a,x0
        move    #>$03d70a,y0
        mpy     x0,y0,a
        move    a,y0
        mpy     x1,y0,a
        move    x1,b
        add     b,a
        move    a1,n1
        move    y:(r6+6),a              ; DTUN 0: the second oscillator rides on the first
        tst     a
        bne     <TWO
        move    y:(r6+11),x0
        move    x0,y:(r6+12)
TWO:
        ; Low-pass coefficient 0.02 + 0.98 x CUT^2.
        move    y:(r6+5),x0
        mpy     x0,x0,a
        move    a,x0
        move    #>$7d70a4,y0
        mpy     x0,y0,a
        add     #>$028f5c,a
        move    a,x1
        move    y:(r6+9),y1             ; the envelope
        move    y:(r6+11),r0
        move    y:(r6+12),r1
        move    y:(r6+16),r4
        move    y:(r6+13),a
        move    #>1408,x0
        add     x0,a
        move    a1,r2                   ; the playing wave
        add     #1,a
        move    a1,r3                   ; and one point on, round the wave
        movec   #>127,m2
        movec   #>127,m3
OSC_LOOP:
        do      #32,OSC_END
@OSC1@        move    b,n4
@OSC2@        move    n4,x0
        add     x0,b                    ; the two oscillators
        tfr     b,a
        move    y:(r6+18),x0            ; no DC: a high-pass at 14 Hz
        sub     x0,a
        move    a,y0
        asr     #9,a,a
        add     x0,a
        move    a,y:(r6+18)
        move    y0,a
        move    r4,b                    ; the low-pass
        sub     b,a
        move    a,x0
        mpy     x0,x1,a
        add     b,a
        move    a1,r4
        move    a,x0
        mpy     x0,y1,a                 ; x the envelope
        move    a,y:(r7)+
OSC_END:
        movec   #>$ffffff,m2
        movec   #>$ffffff,m3
        move    r0,y:(r6+11)
        move    r1,y:(r6+12)
        move    r4,y:(r6+16)
        rts

BINS:
        dc      $000000
        dc      $000000
        dc      $000001
        dc      $000002
        dc      $000002
        dc      $000003
        dc      $000003
        dc      $000004
        dc      $000005
        dc      $000005
        dc      $000006
        dc      $000006
        dc      $000007
        dc      $000007
        dc      $000008
        dc      $000008
        dc      $000008
        dc      $000009
        dc      $000009
        dc      $00000a
        dc      $00000a
        dc      $00000b
        dc      $00000b
        dc      $00000b
NEXTS:
        dc      $032060
        dc      $034ff8
        dc      $038264
        dc      $03b7d0
        dc      $03f069
        dc      $042c60
        dc      $046be7
        dc      $04af36
        dc      $04f685
        dc      $054211
        dc      $05921c
        dc      $7fffff
RATIOS:
        dc      $400000
        dc      $43ce3e
        dc      $47d66b
        dc      $4c1bf8
        dc      $50a28c
        dc      $556e04
        dc      $5a827a
        dc      $5fe443
        dc      $6597fb
        dc      $6ba27e
        dc      $7208f8
        dc      $78d0e0
RECIPES:
@RECIPES@
        endsec
'''
BYTE = '''        move    a1,b
        and     #>$ff0000,b
        move    b1,x0                   ; x = s / 128
        abs     b
        move    b,y0
        mpy     x0,y0,b
        move    b,x0
        mpy     x0,y1,b                 ; x |x| gain
        move    b,y:(r4)+
        lsl     #8,a
'''
OSC = '''        move    (@R@)+@N@
        move    @R@,b
        lsr     #17,b                   ; the point, 0 ... 127
        move    b1,n2
        move    b1,n3
        move    @R@,a
        lsl     #7,a
        lsr     #1,a
        move    a1,x0                   ; between it and the next, 0 ... 1
        move    y:(r2+n2),b
        move    y:(r3+n3),a
        sub     b,a
        move    a,y0
        mac     x0,y0,b
'''
# the recipes: per wave a gain word and 14 words of three signed bytes (harmonic 1 in the top byte)
words, maxgain = [], 0
for b, bank in enumerate(P.recipes(H, F)):
    for f, amps in enumerate(bank):
        s, gain, _ = P.quantise(amps); maxgain = max(maxgain, gain)
        words.append('        dc      %s                 ; %s wave %d' % (q(gain), P.NAMES[b], f))
        by = [int(v) & 0xFF for v in s]
        for i in range(0, H, 3):
            words.append('        dc      $%02x%02x%02x' % tuple(by[i:i + 3]))
assert maxgain < 1, maxgain
src = (src.replace('@BYTES@', BYTE * 3).replace('@OSC1@', OSC.replace('@R@', 'r0').replace('@N@', 'n0'))
       .replace('@OSC2@', OSC.replace('@R@', 'r1').replace('@N@', 'n1')).replace('@RECIPES@', '\n'.join(words)))
for k, v in dict(HOLD=HOLD, ATK_MAX=ATK_MAX, LOGBA=LOGBA, KA=KA, LOGBD=LOGBD, KD=KD, HM1=str(H - 1)).items():
    src = src.replace('@%s@' % k, v)
assert '@' not in src, src[src.index('@') - 40:src.index('@') + 40]
os.makedirs('usr/Synths/SYN-WT_Wavetable', exist_ok=True)
open('usr/Synths/SYN-WT_Wavetable/drv_wt.asm56k', 'w', encoding='utf-8', newline='\n').write(src)
d = {'id': 'pt.rafa.usr.drv-wt', 'display_name': 'WAVETABLE', 'category': 'DRV', 'short_label': 'WT', 'tonal': True,
     'machine_version': '0.8', 'retrigger': 'continuous',
     'params': [{'name': 'PTCH', 'default': 40, 'transform': 'pitch'},
                {'name': 'BANK', 'default': 0, 'transform': 'index',     # knob layout 2026-11-23
                 'value_text': [{'min': lo, 'max': hi, 'text': t} for lo, hi, t in zip(range(0, 128, 16), range(15, 128, 16), SHORT)]},
                {'name': 'POS', 'default': 50, 'transform': 'unipolar_q23'},
                {'name': 'DRFT', 'default': 0, 'transform': 'unipolar_q23'},
                {'name': 'CUT', 'default': 127, 'transform': 'unipolar_q23'},
                {'name': 'DTUN', 'default': 40, 'transform': 'unipolar_q23'},
                {'name': 'ATK', 'default': 0, 'transform': 'unipolar_q23'},
                {'name': 'DEC', 'default': 80, 'transform': 'unipolar_q23'}],
     'program': {'x_workset_words': 0, 'y_workset_words': 64,
                 'relocations': ['SEMI_TAB', 'SEMI_NEXT', 'RATIO_TAB', 'RECIPE', 'MIX_LOOP', 'UNP_LOOP', 'BLD_LOOP', 'OSC_LOOP'],
                 'imports': [{'symbol': 'TRACK_MEMORY', 'abi_symbol': 6}, {'symbol': 'SINE', 'abi_symbol': 1}]}}
open('usr/Synths/SYN-WT_Wavetable/drv_wt.json', 'w', encoding='utf-8', newline='\n').write(json.dumps(d, indent=2) + '\n')
print('written: %d recipe words, max gain %.3f' % (len(words), maxgain))
