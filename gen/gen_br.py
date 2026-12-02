"""Writes usr/Synths/SYN-BR_Drelva_Breath/drv_br.asm56k and .json: BREATH, six oscillators for dark breathing drones (run from the repository root).
v0.1 (2026-11-19/20): grew out of DRV-SW 0.2 (written as "SW 0.3" after a drone listening test),
split into its own machine on 2026-11-20 so that SWARM 0.2 stays as it is. Against SW 0.2: PTCH one octave lower (~21 Hz at 0);
INTV UNIS -> BEAT (six oscillators a fixed number of Hz apart, SPRD = the pulse rate, up to 6 Hz); WAVE gains SINE
(5 choices SAW PULS SINE FOLD XOR); ATK -> BRTH (an internal breath in 3 zones 8 / 5 / 3 s, pulling level and low-pass
down together; the attack is fixed at ~0.4 s); the WAVE value inside a zone is the SEED of the detune; the track number
offsets the breath and oscillator phases. SWARM 0.2 lives in usr/Synths/SYN-SW_Drelva_Swarm (generator gen/gen_sw.py)."""
import os, json, re

def q(v): return '$%06x' % (int(round(v * 8388608)) & 0xFFFFFF) if v < 1 else '$7fffff'
INTV = [('BEAT', 1.0, 1.0), ('OCT', 2.0, 2.0), ('5TH', 2 ** (7 / 12), 2 ** (7 / 12)), ('4TH', 2 ** (5 / 12), 2 ** (5 / 12)), ('CLST', 2 ** (1 / 12), 2 ** (2 / 12))]
WAVES = ['SAW', 'PULS', 'SINE', 'FOLD', 'XOR']
BEAT_MAX_HZ = 6.0                                   # pulse rate at SPRD 127 (s = 0.03)
BEAT_C = BEAT_MAX_HZ * 2 ** 24 / 44100 / 0.03 / 2 ** 23
BREATH_S = (8.0, 5.0, 3.0)                          # one breath, rise and fall, in the three BRTH zones
BR_INC = [round(2 ** 24 / (t * 44100 / 32)) for t in BREATH_S]
ATK_STEP = 1 / (0.4 * 44100 / 32)                   # fixed rise, about 0.4 s

r3 = '        move    #>%s,a\n' % q(INTV[0][1] / 4)
r4 = '        move    #>%s,a\n' % q(INTV[0][2] / 4)
for i, (n, a, b) in enumerate(INTV[1:], 1):
    r3 += '        move    #>%s,x0\n        move    #>%d,y0\n        cmp     y0,b\n        teq     x0,a\n' % (q(a / 4), i)
    r4 += '        move    #>%s,x0\n        move    #>%d,y0\n        cmp     y0,b\n        teq     x0,a\n' % (q(b / 4), i)

OSC = '''        move    (r0)+n0
        move    (r1)+n1
        move    (r2)+n2
        move    (r3)+n3
        move    (r4)+n4
        move    (r5)+n5
'''
SUM6 = '''        move    r0,a
        move    r1,x0
        add     x0,a
        move    r2,x0
        add     x0,a
        move    r3,x0
        add     x0,a
        move    r4,x0
        add     x0,a
        move    r5,x0
        add     x0,a
        asr     #3,a,a                  ; the sum x 5 / 32: six in step just reach 0.94
        move    a,x0
        asr     #2,a,a
        add     x0,a
'''
DCB = '''        move    y:(r6+20),x0            ; no DC: a high-pass at 14 Hz
        sub     x0,a
        move    a,y0
        asr     #9,a,a
        add     x0,a
        move    a,y:(r6+20)
        move    y0,a
'''
TAIL = '''        sub     b,a                     ; the low-pass
        move    a,x0
        mpy     x0,x1,a
        add     b,a
        tfr     a,b
        move    a,x0
        mpy     x0,y1,a                 ; x the envelope
        move    a,y:(r7)+
'''
PULSE = '''        move    %s,a
        and     #>$800000,a
        asr     #3,a,a
        add     y0,a
        move    a,y0
'''
SINE1 = '''        move    %s,x0                    ; p - p|p|: a parabolic sine, at most 1/4
        tfr     x0,b
        abs     b
        move    b,y0
        %s     -x0,y0,a
        add     x0,a
'''
loops = {
 'SAW': OSC + SUM6,
 'SINE': OSC + '''        move    b,y:(r6+16)             ; b (the low-pass) is free while the sines are summed
''' + SINE1 % ('r0', 'mpy') + ''.join(SINE1 % (r, 'mac') for r in ('r1', 'r2', 'r3', 'r4', 'r5')) + '''        asr     #3,a,a                  ; x 5 / 8: six in step just reach 0.94
        move    a,x0
        asl     #2,a,a
        add     x0,a
        move    y:(r6+16),b
''',
 'PULS': OSC + '''        move    r0,a                    ; each pulse is -1/8 or 0
        and     #>$800000,a
        asr     #3,a,a
        move    a,y0
''' + ''.join(PULSE % r for r in ('r1', 'r2', 'r3', 'r4')) + '''        move    r5,a
        and     #>$800000,a
        asr     #3,a,a
        add     y0,a
        add     #>$300000,a             ; six pulses, centred: -0.375 ... 0.375
        move    a,x0
        asr     #2,a,a
        add     x0,a                    ; x 1.25
''',
 'FOLD': OSC + SUM6 + '''        move    a,x0                    ; x, folded: 0.5 - |1.5 x|
        asr     a
        add     x0,a
        abs     a
        neg     a
        add     #>$400000,a
''' + DCB,
 'XOR': OSC + '''        move    r0,a                    ; neighbours mixed at one bit: a ring mod, three pairs
        move    r1,x0
        eor     x0,a
        move    a1,y0
        move    r2,a
        move    r3,x0
        eor     x0,a
        move    a1,a
        asr     #2,a,a
        move    a,x0
        move    y0,a
        asr     #2,a,a
        add     x0,a
        move    a,y0
        move    r4,a
        move    r5,x0
        eor     x0,a
        move    a1,a
        asr     #2,a,a
        add     y0,a
        move    a,x0
        asr     #2,a,a
        add     x0,a                    ; x 1.25
''' + DCB,
}

# v0.3 SEED: the WAVE value (0...127) picks how each of oscillators 2-6 detunes: c_i = frac(2 (v + 1) G_i) as a
# signed fraction (-1 ... 1), so oscillator i sits at B_i (1 + c_i s), B = 1, 1, R3, R4, 1, R3. Oscillator 1 stays on PTCH.
G = [0.6180339887, 0.4142135624, 0.7320508076, 0.2360679775, 0.6457513111]
GQ = [int(round(g * 8388608)) for g in G]
BADDR = [29, 19, 27, 29, 19]
steps = """        move    y0,x0
        move    x0,y:(r6+17)            ; s
        move    y:(r6+1),a
        asl     #2,a,a                  ; v0.3: 4 P, one octave under v0.2
        move    a1,n0
        move    a1,x1                   ; 4 P
        move    y:(r6+3),x0             ; INTV: 5 choices
        move    #>327680,y0
        mpy     x0,y0,b
        move    b1,b
        move    b1,y:(r6+18)
@R3@        move    a,y:(r6+19)             ; R3 / 4
        move    y:(r6+18),b
@R4@        move    a,y:(r6+27)             ; R4 / 4
        move    #>$200000,x0
        move    x0,y:(r6+29)            ; 1 / 4
        move    y:(r6+4),a              ; WAVE, also the seed
        add     #1,a
        move    a1,y:(r6+28)            ; v + 1
"""
for i in range(5):
    steps += """        move    y:(r6+28),x0          ; oscillator %d
        move    #>$%06x,y0
        mpy     x0,y0,a
        move    a0,x0                   ; c, -1 ... 1
        move    y:(r6+17),y0
        mpy     x0,y0,a                 ; c s
        move    a,x0
        move    y:(r6+%d),y0
        mpy     x0,y0,a
        add     y0,a                    ; B (1 + c s) / 4
        move    a,x0
        mpy     x0,x1,a
        asl     #2,a,a
        move    a1,n%d
""" % (i + 2, GQ[i], BADDR[i], i + 1)
body = ''
for w in WAVES:
    body += 'LOOP_%s:\n        do      #32,END_%s\n' % (w, w) + loops[w] + TAIL + 'END_%s:\n        bra     SAVE\n' % w

src = r'''; DRV-BREATH: six oscillators that breathe, for dark drones
; (v0.1 2026-11-20, grew out of DRV-SW 0.2: one octave lower, BEAT, SINE,
; BRTH in place of ATK, SEED in WAVE, phase offset per track).
;
; Three oscillators sit around PTCH (on it, a little sharp, a little flat) and
; three around the interval INTV above; SPRD sets how far apart they sit and MOVE how
; much a slow drift (about 12 s) pulls them together and apart again. INTV BEAT:
; the six sit a fixed number of Hz apart (PTCH, +d, +2d ... +5d), so the sum
; pulses d times a second; SPRD sets d, up to 6 Hz. WAVE: SAW, PULS (pulses),
; SINE, FOLD (the sum folded back: metallic), XOR (neighbours mixed at one bit,
; like a ring mod). A trigger starts the envelope: it rises in about 0.4 s and
; falls over REL; REL at 127 holds forever, a drone; a new trigger does not
; restart it. BRTH: a slow breath that pulls the level (down to 0.15) and the
; low-pass down together; 0 = off, 1-42 slow (~8 s), 43-84 medium (~5 s), 85-127
; fast (~3 s), deeper towards the top of each zone. SEED: the exact WAVE value
; inside a wave's zone picks how oscillators 2-6 detune (a different drone).
;
; Y:(r6+1) PTCH  Y:(r6+2) SPRD  Y:(r6+3) INTV (5 choices)  Y:(r6+4) WAVE (5 choices)
; Y:(r6+7) BRTH  Y:(r6+8) REL   Y:(r6+5) CUT   Y:(r6+6) MOVE
; Y:(r6+9...12) the phases   Y:(r6+13) envelope   Y:(r6+14) 1 while it rises
; Y:(r6+15) drift phase      Y:(r6+16) low-pass
; Y:(r6+17) s   Y:(r6+18) INTV choice   Y:(r6+19) R3 / 4   Y:(r6+20) DC of FOLD, XOR
; Y:(r6+21), (r6+22) the phases of oscillators 5 and 6
; Y:(r6+23) breath phase   Y:(r6+24) envelope x breath   Y:(r6+25) breath gain
; Y:(r6+26) breath depth D  Y:(r6+27) R4 / 4   Y:(r6+28) WAVE + 1 (the seed)   Y:(r6+29) 1 / 4

        section DRV_SW

INIT:
        clr     a
        move    a,y:(r6+13)             ; silent until the first trigger
        move    a,y:(r6+14)
        move    a,y:(r6+15)
        move    a,y:(r6+16)
        move    a,y:(r6+20)
        move    a,y:(r6+24)
        ; v0.3: the track number moves the breath and the six phases, so two SW
        ; on different tracks never breathe or beat in step (wider when panned).
        move    r1,a                    ; the track number, 0...15
        asl     #20,a,a
        move    a1,x0
        move    x0,a
        asl     #2,a,a
        add     x0,a                    ; 5/16 of a round per track
        move    a1,y:(r6+23)            ; the breath phase
        move    a1,x0
        move    x0,b
        move    b1,y:(r6+9)
        add     x0,b
        move    #>$3f1a2b,a
        add     b,a
        move    a1,y:(r6+10)
        add     x0,b
        move    #>$8c4d1e,a
        add     b,a
        move    a1,y:(r6+11)
        add     x0,b
        move    #>$d22a7f,a
        add     b,a
        move    a1,y:(r6+12)
        add     x0,b
        move    #>$5b90c3,a
        add     b,a
        move    a1,y:(r6+21)
        add     x0,b
        move    #>$a6e158,a
        add     b,a
        move    a1,y:(r6+22)
        rts

TRIG:
        move    #>1,x0
        move    x0,y:(r6+14)
        rts

RENDER:
        movec   #>$ffffff,m4
        movec   #>$ffffff,m5
        ; The envelope, once a block.
        move    y:(r6+13),a
        move    y:(r6+14),b
        tst     b
        beq     <FALLING
        add     #>@ATK@,a              ; fixed rise, about 0.4 s
        move    #>$7fffff,x0
        cmp     x0,a
        blt     <ENV_SET
        move    x0,a
        clr     b
        move    b,y:(r6+14)
        bra     <ENV_SET
FALLING:
        move    y:(r6+8),x0             ; fall: x (1 - 0.06 x (1 - REL)^3), none at 127
        move    #>$7fffff,b
        sub     x0,b
        move    b,x0
        mpy     x0,x0,b
        move    b,y0
        mpy     x0,y0,b
        move    b,x0
        move    #>$07ae14,y0
        mpy     x0,y0,b
        move    a,x0
        move    #>$7fffff,a
        sub     b,a
        move    a,y0
        mpy     x0,y0,a
ENV_SET:
        move    a,y:(r6+13)
        move    a,y1

        ; The breath: g = 1 - D x smooth(triangle), on level and low-pass. BRTH in three
        ; zones (slow ~8 s, medium ~5 s, fast ~3 s); inside a zone D grows from 0.17 to 0.85.
        move    y:(r6+7),x0             ; BRTH
        move    #>$600000,y0
        mpy     x0,y0,a                 ; 0.75 BRTH
        move    #>@BR0@,x1
        move    #>$200000,y0            ; one zone = 0.25
        cmp     y0,a
        blt     <BZ_DONE
        sub     y0,a
        move    #>@BR1@,x1
        cmp     y0,a
        blt     <BZ_DONE
        sub     y0,a
        move    #>@BR2@,x1
BZ_DONE:
        asl     #2,a,a                  ; where in the zone, 0 ... 1
        move    a,x0
        move    #>$570a3d,y0            ; 0.68
        mpy     x0,y0,a
        add     #>$15c28f,a             ; D = 0.17 + 0.68 x that
        move    y:(r6+7),b
        tst     b
        bne     <BZ_ON
        clr     a                       ; BRTH 0: no breath
BZ_ON:
        move    a,y:(r6+26)             ; D
        move    y:(r6+23),a
        add     x1,a
        move    a1,y:(r6+23)
        move    a1,a
        abs     a                       ; t, 0 ... 1
        move    a,x0
        mpy     x0,x0,b                 ; t^2
        asr     a
        neg     a
        add     #>$600000,a             ; 0.75 - t / 2
        move    a,y0
        move    b,x0
        mpy     x0,y0,a
        asl     #2,a,a                  ; t^2 (3 - 2 t): a smooth rise and fall
        move    a,x0
        move    y:(r6+26),y0            ; D
        mpy     x0,y0,a
        move    #>$7fffff,b
        sub     a,b
        move    b,y:(r6+25)             ; g
        move    b,x0
        mpy     x0,y1,a
        move    a,y:(r6+24)             ; envelope x g

        ; The drift: a triangle 0 ... 1, about 7 s round.
        move    y:(r6+15),a
        add     #>$0003e8,a
        move    a1,y:(r6+15)
        move    a1,a
        abs     a                       ; 0 ... 1
        move    a,x0
        move    y:(r6+6),y0             ; MOVE
        mpy     x0,y0,a
        move    #>$73333,x0             ; 0.9 of it
        move    a,y0
        move    #>$7fffff,b
        move    #>$733333,x0
        mpy     x0,y0,a
        sub     a,b                     ; 1 - 0.9 x MOVE x drift
        move    b,x0
        move    y:(r6+2),y0             ; SPRD x 0.03
        mpy     x0,y0,a
        move    a,x0
        move    #>$03d70a,y0
        mpy     x0,y0,a
        move    a,y0                    ; s, at most 0.03
@STEPS@        ; BEAT: the six a fixed d apart, d = s x 6 Hz / 0.03.
        move    y:(r6+18),a
        tst     a
        bne     <NOBEAT
        move    y:(r6+17),x0
        move    #>@BEATC@,y0
        mpy     x0,y0,a
        move    a1,x0                   ; d, in phase steps
        move    n0,a
        add     x0,a
        move    a1,n1
        add     x0,a
        move    a1,n2
        add     x0,a
        move    a1,n3
        add     x0,a
        move    a1,n4
        add     x0,a
        move    a1,n5
NOBEAT:
        move    y:(r6+24),y1            ; the envelope x the breath
        ; Low-pass coefficient (0.02 + 0.98 x CUT^2) x g.
        move    y:(r6+5),x0
        mpy     x0,x0,a
        move    a,x0
        move    #>$7d70a4,y0
        mpy     x0,y0,a
        add     #>$028f5c,a
        move    a,x0
        move    y:(r6+25),y0
        mpy     x0,y0,a
        move    a,x1
        move    y:(r6+9),r0
        move    y:(r6+10),r1
        move    y:(r6+11),r2
        move    y:(r6+12),r3
        move    y:(r6+21),r4
        move    y:(r6+22),r5
        move    y:(r6+16),b
        ; WAVE: 5 choices.
        move    y:(r6+4),x0
        move    #>327680,y0
        mpy     x0,y0,a
        move    a1,a
        tst     a
        beq     LOOP_SAW
        sub     #1,a
        beq     LOOP_PULS
        sub     #1,a
        beq     LOOP_SINE
        sub     #1,a
        beq     LOOP_FOLD
        bra     LOOP_XOR

@BODY@SAVE:
        move    r0,y:(r6+9)
        move    r1,y:(r6+10)
        move    r2,y:(r6+11)
        move    r3,y:(r6+12)
        move    r4,y:(r6+21)
        move    r5,y:(r6+22)
        move    b,y:(r6+16)
        rts

        endsec
'''
src = src.replace('@STEPS@', steps)
src = src.replace('@R3@', r3).replace('@R4@', r4).replace('@BODY@', body)
src = src.replace('@ATK@', q(ATK_STEP)).replace('@BR0@', '$%06x' % BR_INC[0]).replace('@BR1@', '$%06x' % BR_INC[1]).replace('@BR2@', '$%06x' % BR_INC[2]).replace('@BEATC@', q(BEAT_C))
src = src.replace('        move    #>$73333,x0             ; 0.9 of it\n', '')
os.makedirs('usr/Synths/SYN-BR_Drelva_Breath', exist_ok=True)
open('usr/Synths/SYN-BR_Drelva_Breath/drv_br.asm56k', 'w', encoding='utf-8', newline='\n').write(src)
lo5 = lambda i: -(-128 * i // 5)
d = {'id': 'pt.rafa.usr.drv-br', 'display_name': 'BREATH', 'category': 'DRV', 'short_label': 'BR', 'tonal': True, 'machine_version': '0.2',
     'retrigger': 'continuous',
     'params': [{'name': 'PTCH', 'default': 40, 'transform': 'pitch'},
                {'name': 'SPRD', 'default': 45, 'transform': 'unipolar_q23'},
                {'name': 'INTV', 'default': 64, 'transform': 'index',
                 'value_text': [{'min': lo5(i), 'max': lo5(i + 1) - 1 if i < 4 else 127, 'text': t[0]} for i, t in enumerate(INTV)]},
                {'name': 'WAVE', 'default': 16, 'transform': 'index',
                 'value_text': [{'min': lo5(i), 'max': lo5(i + 1) - 1 if i < 4 else 127, 'text': t} for i, t in enumerate(WAVES)]},
                {'name': 'CUT', 'default': 70, 'transform': 'unipolar_q23'},     # knob layout 2026-11-23
                {'name': 'MOVE', 'default': 64, 'transform': 'unipolar_q23'},
                {'name': 'BRTH', 'default': 0, 'transform': 'unipolar_q23'},
                {'name': 'REL', 'default': 100, 'transform': 'unipolar_q23'}],
     'program': {'x_workset_words': 0, 'y_workset_words': 30,
                 'relocations': ['LOOP_' + w for w in WAVES], 'imports': []}}
open('usr/Synths/SYN-BR_Drelva_Breath/drv_br.json', 'w', encoding='utf-8', newline='\n').write(json.dumps(d, indent=2) + '\n')
print('written')
