"""Writes usr/Synths/SYN-SW_Drelva_Swarm/drv_sw.asm56k and .json: SWARM, six detuned oscillators for drones and pads (run from the repository root).
v0.2 (2026-11-14): six oscillators instead of four (denser), and FOLD and XOR lose their DC (v0.1 FOLD sat at +0.15).
v0.1 is kept in usr/archive/drv_sw_v01."""
import os, json, re

def q(v): return '$%06x' % (int(round(v * 8388608)) & 0xFFFFFF) if v < 1 else '$7fffff'
INTV = [('UNIS', 1.0, 1.0), ('OCT', 2.0, 2.0), ('5TH', 2 ** (7 / 12), 2 ** (7 / 12)), ('4TH', 2 ** (5 / 12), 2 ** (5 / 12)), ('CLST', 2 ** (1 / 12), 2 ** (2 / 12))]
WAVES = ['SAW', 'PULS', 'FOLD', 'XOR']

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
loops = {
 'SAW': OSC + SUM6,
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
body = ''
for w in WAVES:
    body += 'LOOP_%s:\n        do      #32,END_%s\n' % (w, w) + loops[w] + TAIL + 'END_%s:\n        bra     SAVE\n' % w

src = r'''; DRV-SWARM: six oscillators that drift apart and back, for drones and pads
; (2026-11-12, after the Drelvarom program Swarm Engine; v0.2 2026-11-14: six
; oscillators instead of four, FOLD and XOR without DC).
;
; Three oscillators sit around PTCH (on it, a little sharp, a little flat) and
; three around the interval INTV above; SPRD sets how far apart they sit and MOVE how
; much a slow drift (about 7 s) pulls them together and apart again. WAVE:
; SAW, PULS (pulses), FOLD (the sum folded back: metallic), XOR (neighbours
; mixed at one bit, like a ring mod). A trigger starts the envelope: it rises
; over ATK and falls over REL; REL at 127 holds forever, a drone.
;
; Y:(r6+1) PTCH  Y:(r6+2) SPRD  Y:(r6+3) INTV (5 choices)  Y:(r6+4) WAVE (4 choices)
; Y:(r6+7) ATK   Y:(r6+8) REL   Y:(r6+5) CUT   Y:(r6+6) MOVE
; Y:(r6+9...12) the phases   Y:(r6+13) envelope   Y:(r6+14) 1 while it rises
; Y:(r6+15) drift phase      Y:(r6+16) low-pass
; Y:(r6+17) s   Y:(r6+18) INTV choice   Y:(r6+19) R3 / 4   Y:(r6+20) DC of FOLD, XOR
; Y:(r6+21), (r6+22) the phases of oscillators 5 and 6

        section DRV_SW

INIT:
        clr     a
        move    a,y:(r6+13)             ; silent until the first trigger
        move    a,y:(r6+14)
        move    a,y:(r6+15)
        move    a,y:(r6+16)
        move    a,y:(r6+20)
        move    a,y:(r6+9)
        move    #>$3f1a2b,x0
        move    x0,y:(r6+10)
        move    #>$8c4d1e,x0
        move    x0,y:(r6+11)
        move    #>$d22a7f,x0
        move    x0,y:(r6+12)
        move    #>$5b90c3,x0
        move    x0,y:(r6+21)
        move    #>$a6e158,x0
        move    x0,y:(r6+22)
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
        move    y:(r6+7),x0             ; rise step = 0.0003 + 0.5 x (1 - ATK)^4
        move    #>$7fffff,b
        sub     x0,b
        move    b,x0
        mpy     x0,x0,b
        move    b,x0
        mpy     x0,x0,b
        move    b,x0
        move    #>$400000,y0
        mpy     x0,y0,b
        add     #>$000a7c,b
        add     b,a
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
        ; The six steps: 8 P x (1, 1 + s, R3 (1 - s), R4 (1 + s / 2), 1 - 0.62 s, R3 (1 + 0.75 s)).
        move    y:(r6+1),a
        asl     #3,a,a
        move    a1,n0
        move    a1,x1                   ; 8 P
        move    y0,a
        asr     a
        add     #>$400000,a             ; (1 + s) / 2
        move    a,x0
        mpy     x0,x1,a
        asl     a
        move    a1,n1
        move    y0,x0                   ; keep s
        move    x0,y:(r6+17)
        move    #>$27ae14,x0            ; 0.31 s
        mpy     x0,y0,a
        move    #>$400000,b
        sub     a,b                     ; (1 - 0.62 s) / 2
        move    b,x0
        mpy     x0,x1,a
        asl     a
        move    a1,n4
        move    y:(r6+3),x0             ; INTV: 5 choices
        move    #>327680,y0
        mpy     x0,y0,b
        move    b1,b
        move    b1,y:(r6+18)
@R3@        move    a,x0                    ; R3 / 4
        move    x0,y:(r6+19)
        move    y:(r6+17),y0
        mpy     x0,y0,a                 ; R3 s / 4
        move    x0,b
        sub     a,b                     ; R3 (1 - s) / 4
        move    b,x0
        mpy     x0,x1,a
        asl     #2,a,a
        move    a1,n2
        move    y:(r6+18),b
@R4@        move    a,x0                    ; R4 / 4
        move    y:(r6+17),y0
        mpy     x0,y0,a
        asr     a                       ; R4 s / 8
        add     x0,a                    ; R4 (1 + s / 2) / 4
        move    a,x0
        mpy     x0,x1,a
        asl     #2,a,a
        move    a1,n3
        move    y:(r6+19),x0            ; R3 / 4
        move    y:(r6+17),y0
        mpy     x0,y0,a
        move    a,y0
        move    #>$600000,a
        move    a,y1
        mpy     y0,y1,a                 ; 0.75 R3 s / 4
        add     x0,a
        move    a,x0
        mpy     x0,x1,a
        asl     #2,a,a
        move    a1,n5
        move    y:(r6+13),y1            ; the envelope again
        ; Low-pass coefficient 0.02 + 0.98 x CUT^2.
        move    y:(r6+5),x0
        mpy     x0,x0,a
        move    a,x0
        move    #>$7d70a4,y0
        mpy     x0,y0,a
        add     #>$028f5c,a
        move    a,x1
        move    y:(r6+9),r0
        move    y:(r6+10),r1
        move    y:(r6+11),r2
        move    y:(r6+12),r3
        move    y:(r6+21),r4
        move    y:(r6+22),r5
        move    y:(r6+16),b
        ; WAVE: 4 choices, 32 settings to each.
        move    y:(r6+4),a
        asr     #5,a,a
        move    a1,a
        tst     a
        beq     LOOP_SAW
        sub     #1,a
        beq     LOOP_PULS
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
src = src.replace('@R3@', r3).replace('@R4@', r4).replace('@BODY@', body)
src = src.replace('        move    #>$73333,x0             ; 0.9 of it\n', '')
os.makedirs('usr/Synths/SYN-SW_Drelva_Swarm', exist_ok=True)
open('usr/Synths/SYN-SW_Drelva_Swarm/drv_sw.asm56k', 'w', encoding='utf-8', newline='\n').write(src)
lo5 = lambda i: -(-128 * i // 5)
d = {'id': 'pt.rafa.usr.drv-sw', 'display_name': 'SWARM', 'category': 'DRV', 'short_label': 'SW', 'tonal': True, 'machine_version': '0.3',
     'retrigger': 'continuous',
     'params': [{'name': 'PTCH', 'default': 40, 'transform': 'pitch'},
                {'name': 'SPRD', 'default': 45, 'transform': 'unipolar_q23'},
                {'name': 'INTV', 'default': 64, 'transform': 'index',
                 'value_text': [{'min': lo5(i), 'max': lo5(i + 1) - 1 if i < 4 else 127, 'text': t[0]} for i, t in enumerate(INTV)]},
                {'name': 'WAVE', 'default': 16, 'transform': 'index',
                 'value_text': [{'min': 32 * i, 'max': 32 * i + 31, 'text': t} for i, t in enumerate(WAVES)]},
                {'name': 'CUT', 'default': 70, 'transform': 'unipolar_q23'},     # knob layout 2026-11-23
                {'name': 'MOVE', 'default': 64, 'transform': 'unipolar_q23'},
                {'name': 'ATK', 'default': 70, 'transform': 'unipolar_q23'},
                {'name': 'REL', 'default': 100, 'transform': 'unipolar_q23'}],
     'program': {'x_workset_words': 0, 'y_workset_words': 23,
                 'relocations': ['LOOP_' + w for w in WAVES], 'imports': []}}
open('usr/Synths/SYN-SW_Drelva_Swarm/drv_sw.json', 'w', encoding='utf-8', newline='\n').write(json.dumps(d, indent=2) + '\n')
print('written')
