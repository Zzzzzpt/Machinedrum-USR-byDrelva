"""Writes usr/EFXs/EFX-SC_Sidechain/efx_sc.asm56k and .json: EFX-SC SIDECHAIN (2026-11-13).

The tracks before it (up to four back, levels L1...L4 as on EFX-RV) are played through a gain that every trig
on this track pulls down: DPTH how far, HOLD how long it stays down (0 ... 100 ms), REL how long it takes to
come back (time constant 20 ms ... 1 s, continuous, the DEC law of DRV-AT), CURV from an exponential return
(0, gentle) to a linear one (127, the hard pump). The source tracks are meant to sit at level 0 so only the
ducked copy is heard (a USR machine hears its neighbours before their level). Run from the repository root.
"""
import os, json, math

def q(v): return '$%06x' % (int(round(v * 8388608)) & 0xFFFFFF)
B = 50 ** (128 / 126)                                   # REL 0 = 20 ms, 126 = 1 s
LOGB8 = q(math.log2(B) / 8)
K32 = q(1 - math.exp(-32 / (0.02 * 44100)))

DECAY = '''; The envelope multiplier for B (a fraction, setting / 128) in A: 1 - k, where
; k is A on entry (the step at 20 ms) times 2^-(B log2 B0).
DECAY:
        asl     a                       ; 2 K, as the shift below is one more
        move    a,y1
        move    b1,x0
        move    #>%s,y0                 ; log2(B0) / 8
        mpy     x0,y0,a                 ; y / 8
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
''' % LOGB8

src = r'''; EFX-SC: SIDECHAIN, ducks the tracks before it on every trig (2026-11-13).
;
; L1...L4 are the levels of the track four, three, two and one back (L1 the
; farthest), as on EFX-RV; their mix comes out through a gain. A trig pulls the
; gain down by DPTH, holds it for HOLD (0 ... 100 ms) and lets it come back over
; REL (time constant 20 ms ... 1 s); CURV turns the return from exponential (0)
; to linear (127, over three time constants). The gain glides per sample, about
; 0.4 ms, so the drop does not click. Set the source tracks to level 0.
;
; Y:(r6+1...4) L1...L4  Y:(r6+5) DPTH  Y:(r6+6) HOLD  Y:(r6+7) REL  Y:(r6+8) CURV
; Y:(r6+9) exponential envelope  Y:(r6+10) linear envelope  (1 = fully down)
; Y:(r6+11) blocks still held     Y:(r6+12) 1 after a trig
; Y:(r6+14) the gain now          Y:(r6+15) exp. multiplier  Y:(r6+16) linear step

        section EFX_SC

INIT:
        clr     a
        move    a,y:(r6+9)
        move    a,y:(r6+10)
        move    a,y:(r6+11)
        move    a,y:(r6+12)
        move    #>$7fffff,x0
        move    x0,y:(r6+14)
        rts

TRIG:
        move    #>$7fffff,x0
        move    x0,y:(r6+9)
        move    x0,y:(r6+10)
        move    #>1,x0
        move    x0,y:(r6+12)
        rts

@DECAY@RENDER:
        movec   #>$ffffff,m6
        ; The release, per block: exponential multiplier and linear step.
        move    y:(r6+7),b
        move    #>@K32@,a
        bsr     DECAY
        move    a,y:(r6+15)
        move    a,x0
        move    #>$7fffff,a
        sub     x0,a                    ; k
        move    a,x0
        move    #>$2aaaab,y0            ; the line takes three time constants
        mpy     x0,y0,a
        move    a,y:(r6+16)
        ; After a trig: hold for HOLD x 138 blocks (100 ms at most).
        move    y:(r6+12),a
        tst     a
        beq     <NO_NEW
        clr     a
        move    a,y:(r6+12)
        move    y:(r6+6),x0
        move    #>138,y0
        mpy     x0,y0,a
        add     #2,a                    ; at least two blocks, so the full depth is reached
        move    a1,y:(r6+11)
NO_NEW:
        move    y:(r6+11),a
        tst     a
        ble     <RELEASE
        sub     #1,a
        move    a1,y:(r6+11)
        bra     <DUCK
RELEASE:
        move    y:(r6+9),x0
        move    y:(r6+15),y0
        mpy     x0,y0,a
        move    a,y:(r6+9)
        move    y:(r6+10),a
        move    y:(r6+16),x0
        sub     x0,a
        bge     <LINE_SET
        clr     a
LINE_SET:
        move    a,y:(r6+10)
DUCK:
        ; Down = exp + CURV x (line - exp); the gain to reach = 1 - DPTH x down.
        move    y:(r6+9),b
        move    y:(r6+10),a
        sub     b,a
        move    a,x0
        move    y:(r6+8),y0
        mpy     x0,y0,a
        add     b,a
        move    a,x0
        move    y:(r6+5),y0
        mpy     x0,y0,a
        move    #>$7fffff,b
        sub     a,b
        move    b,x1                    ; the gain to reach
        move    y:(r6+14),y1            ; the gain now
        ; The four tracks before.
        move    y:$7f0,r4               ; this track's descriptor
        nop
        move    y:(r4+1),r1             ; one back
        move    y:(r4+2),r2             ; two back
        move    y:(r4+3),r3             ; three back
        move    r7,r5                   ; four back is still in this buffer
        movec   #>$1f,m5
        move    y:(r6+4),n1             ; L4: the track just before
        move    y:(r6+3),n2
        move    y:(r6+2),n3
        move    y:(r6+1),n4             ; L1: four tracks back

BLOCK_LOOP:
        do      #32,SAMPLE_END
        move    n1,x0
        move    y:(r1)+,y0
        mpy     x0,y0,a
        move    n2,x0
        move    y:(r2)+,y0
        mac     x0,y0,a
        move    n3,x0
        move    y:(r3)+,y0
        mac     x0,y0,a
        move    n4,x0
        move    y:(r5)+,y0
        mac     x0,y0,a
        move    a,x0                    ; the mix (clips at full scale)
        tfr     x1,b                    ; the gain glides: g += (target - g) / 16
        sub     y1,b
        asr     #4,b,b
        add     y1,b
        move    b,y1
        mpy     x0,y1,a
        move    a,y:(r7)+
SAMPLE_END:
        move    y1,y:(r6+14)
        rts

        endsec
'''
src = src.replace('@DECAY@', DECAY).replace('@K32@', K32)
os.makedirs('usr/EFXs/EFX-SC_Sidechain', exist_ok=True)
open('usr/EFXs/EFX-SC_Sidechain/efx_sc.asm56k', 'w', encoding='utf-8', newline='\n').write(src)
d = {'id': 'pt.rafa.usr.efx-sc', 'display_name': 'SIDECHAIN', 'category': 'EFX', 'short_label': 'SC',
     'retrigger': 'continuous', 'neighbour': True, 'machine_version': '0.1',
     'params': [{'name': 'L1', 'default': 0, 'transform': 'unipolar_q23'},
                {'name': 'L2', 'default': 0, 'transform': 'unipolar_q23'},
                {'name': 'L3', 'default': 0, 'transform': 'unipolar_q23'},
                {'name': 'L4', 'default': 127, 'transform': 'unipolar_q23'},
                {'name': 'DPTH', 'default': 100, 'transform': 'unipolar_q23'},
                {'name': 'HOLD', 'default': 10, 'transform': 'unipolar_q23'},
                {'name': 'REL', 'default': 50, 'transform': 'unipolar_q23'},
                {'name': 'CURV', 'default': 32, 'transform': 'unipolar_q23'}],
     'program': {'x_workset_words': 0, 'y_workset_words': 17, 'relocations': ['BLOCK_LOOP'], 'imports': []}}
open('usr/EFXs/EFX-SC_Sidechain/efx_sc.json', 'w', encoding='utf-8', newline='\n').write(json.dumps(d, indent=2) + '\n')
print('written')
