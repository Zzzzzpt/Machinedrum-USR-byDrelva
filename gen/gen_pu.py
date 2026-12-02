"""Writes usr/Synths/SYN-PU_Pulso/drv_pu.asm56k and .json: PULSO, a pulse voice with hard sync and ring mod for bleeps
(run from the repository root). v0.1 (2026-11-21), with RING as parameter 6.
ROUND (2026-11-21, after an A/B): a one-pole low-pass at 8 x the pulse frequency (the note x the SYNC ratio),
falling to 2 x as the envelope decays, so plain bleeps are round and SYNC opens it again.
`python gen/gen_pu.py raw` writes the version without it to usr/archive/drv_pu_v01_ab/drv_pu_raw (A/B reference);
`bell` writes the one-bell RING (before the zones) there as drv_pu_one_bell.
The scale snap (NOTE, RATIO, SCALE) and the DEC law (DECAY) are copied from DRV-BL's .asm56k when this runs."""
import os, sys, json, re

def q(v): return '$%06x' % (int(round(v * 8388608)) & 0xFFFFFF) if v < 1 else '$7fffff'
PWM_S = (8.0, 2.0, 0.5)                                   # one PWM round in the three zones
PWM_INC = [round(2 ** 24 / (t * 44100 / 32)) for t in PWM_S]
RING_RATIO = 7 ** 0.5                                     # the ring oscillator, inharmonic: a bell
LEVEL = 0.2                                               # the pulse is +/- 0.2 before the envelope
D_LO, D_SPAN = 0.10, 0.41                                 # PWM depth inside a zone: 0.10 ... 0.51 (threshold units)
PW_SPAN, TH_MAX = 0.94, 0.97                              # PW 127 = threshold -0.94 (duty 3 %); never past 0.97

FLAGS = set(sys.argv[1:])
ROUND = 'raw' not in FLAGS
ZONES = 'bell' not in FLAGS       # RING in three zones, each its own ratio (1.5, sqrt 7, sqrt 19) (2026-11-21); `bell` = one bell
ATK_K = 1 / 14.7                  # declick: the envelope rises with tau 0.33 ms, ~1.5 ms in all (2 blocks)
RING_ZONES = (1.5, 7 ** 0.5, 19 ** 0.5)
bl = open('usr/Synths/SYN-BL_Drelva_Bleep_FM/syn_fm.asm56k', encoding='utf-8').read()
shared = bl[bl.index('; Half the frequency ratio'):bl.index('RENDER:')]
assert 'NOTE:' in shared and 'DECAY:' in shared

src = r'''; DRV-PULSO: a pulse voice with hard sync and ring mod, for bleeps (v0.1 2026-11-21).
;
; One pulse wave. Its phase is the master phase times the SYNC ratio, so it
; restarts every master cycle (hard sync) and the note stays on PTCH. PW sets the
; width (0 square, 127 thin), PWM moves it with an internal triangle in three zones
; (1-42 slow ~8 s, 43-84 medium ~2 s, 85-127 fast ~0.5 s, deeper towards the top of
; each zone; 0 off); the triangle runs on between notes. RING multiplies the pulse
; by a square at sqrt(7) times the note (a bell). DEC as in DRV-BL, 127 holds.
; SCAL and KEY hold PTCH to a scale, the same code as DRV-BL. No filter: the track has one.
;
; Y:(r6+1) PTCH  Y:(r6+8) DEC  Y:(r6+4) PW  Y:(r6+7) PWM  Y:(r6+5) SYNC  Y:(r6+6) RING
; Y:(r6+2) SCAL  Y:(r6+3) KEY
; Y:(r6+9) master phase  Y:(r6+10) ring phase  Y:(r6+11) envelope  Y:(r6+12) DC
; Y:(r6+13), (r6+14) scale and key (NOTE)  Y:(r6+15) the increment that sounds (NOTE)
; Y:(r6+16) PWM phase  Y:(r6+17) the pulse threshold of this block  Y:(r6+18) the low-pass
; Y:(r6+19) 1 while the envelope rises (declick)  (aneis: Y:(r6+20) the ring amount of the zone)

        section DRV_PU

INIT:
        clr     a
        move    a,y:(r6+9)
        move    a,y:(r6+10)
        move    a,y:(r6+11)             ; silent until the first trigger
        move    a,y:(r6+12)
        move    a,y:(r6+19)
@RINIT@        move    r1,a                    ; the track number moves the PWM triangle
        asl     #20,a,a
        move    a1,x0
        move    x0,a
        asl     #2,a,a
        add     x0,a                    ; 5/16 of a round per track
        move    a1,y:(r6+16)
        rts

TRIG:
        ; Declick: the envelope rises over ~1.5 ms instead of jumping, and the phases only
        ; restart when the note has died away (under -24 dB), so a retrigger never breaks the wave.
        move    #>1,x0
        move    x0,y:(r6+19)            ; rising
        move    y:(r6+11),a
        move    #>$080000,x0
        cmp     x0,a
        bge     <TRIG_ON
        clr     a
        move    a,y:(r6+9)
        move    a,y:(r6+10)
TRIG_ON:
        rts

@SHARED@RENDER:
        ; PWM, every block, also between notes: three zones, the depth grows inside a zone.
        move    y:(r6+7),x0             ; PWM
        move    #>$600000,y0
        mpy     x0,y0,a                 ; 0.75 PWM
        move    #>@INC0@,x1
        move    #>$200000,y0            ; one zone = 0.25
        cmp     y0,a
        blt     <PZ_DONE
        sub     y0,a
        move    #>@INC1@,x1
        cmp     y0,a
        blt     <PZ_DONE
        sub     y0,a
        move    #>@INC2@,x1
PZ_DONE:
        asl     #2,a,a                  ; where in the zone, 0 ... 1
        move    a,x0
        move    #>@DSPAN@,y0
        mpy     x0,y0,b
        add     #>@DLO@,b               ; the depth D
        move    y:(r6+7),a
        tst     a
        bne     <PZ_ON
        clr     b                       ; PWM 0: none
PZ_ON:
        move    y:(r6+16),a             ; the triangle
        add     x1,a
        move    a1,y:(r6+16)
        move    a1,a
        abs     a                       ; 0 ... 1
        sub     #>$400000,a
        asl     a                       ; -1 ... 1
        move    a,x0
        move    b,y0
        mpy     x0,y0,a                 ; D x triangle
        move    y:(r6+4),x0             ; PW
        move    #>@PWSPAN@,y0
        mpy     x0,y0,b
        sub     b,a                     ; -0.94 PW + D x triangle
        abs     a                       ; a width and its mirror sound the same
        move    #>@THMAX@,x0
        cmp     x0,a
        tgt     x0,a
        neg     a
        move    a,y:(r6+17)             ; the threshold: the pulse is high below it

        move    y:(r6+11),a             ; envelope
        tst     a
        bne     <SOUNDING
        move    y:(r6+19),a             ; silent only when it is 0 and not rising
        tst     a
        beq     SILENCE
SOUNDING:
        bsr     NOTE

        move    y:(r6+15),a             ; P
        asl     #3,a,a                  ; master step = 8 x P
        move    a1,n1
        move    a1,x0
@RINGSTEP@        move    y:(r6+8),b              ; DEC: the DRV-BL law
        move    #>$004a38,a
        bsr     DECAY
        move    a,n2
        clr     a
        move    a,r0                    ; falling: env x DEC + 0
        move    y:(r6+19),b
        tst     b
        beq     <ENV_FALL
        move    #>@ATKM@,x0             ; rising: env x (1 - k) + k
        move    x0,n2
        move    #>@ATKK@,x0
        move    x0,r0
ENV_FALL:
@RINGAMT@        move    y:(r6+17),x0
        move    x0,n4
        move    #>@LEVEL@,x0
        move    x0,n5
        move    y:(r6+5),x0             ; SYNC: ratio = 1 + 7 SYNC^2, kept as ratio / 8
        mpy     x0,x0,a
        move    a,x0
        move    #>$700000,y0
        mpy     x0,y0,a
        add     #>$100000,a
        move    a,y1
        move    y:(r6+9),r1
        move    y:(r6+10),r3
        move    y:(r6+12),r4
        move    y:(r6+11),x1
@RCOEF@
BLOCK_LOOP:
        do      #32,SAMPLE_END
        move    n5,x0                   ; +/- LEVEL
        move    x0,b
        neg     b
        move    r1,a                    ; the pulse phase = master phase x ratio
        lsr     a                       ; the master phase as a fraction, 0 ... 1
        move    a1,y0
        mpy     y1,y0,a                 ; x ratio / 8
        asl     #4,a,a                  ; back to whole cycles: a1 = the pulse phase
        move    a1,a
        move    n4,y0
        sub     y0,a
        tlt     x0,b                    ; high below the threshold
        move    r3,a                    ; ring: 1 or 1 - 2 RING, by the ring square
        and     #>$800000,a
        move    a1,y0
        move    n0,x0
        mpy     x0,y0,a
        asl     a
        add     #>$7fffff,a
        move    a,y0
        move    b,x0
        mpy     x0,y0,b
        move    (r1)+n1
        move    (r3)+n3
@RLOOP@        move    r4,x0                   ; no DC: a high-pass at 14 Hz
        sub     x0,b
        move    b,y0
        asr     #9,b,b
        add     x0,b
        move    b1,r4
        mpy     y0,x1,a                 ; x the envelope
        move    a,y:(r7)+
        move    n2,x0
        mpy     x0,x1,a                 ; the envelope falls (dropping the low
        move    r0,y0                   ; word makes it reach zero) or rises
        add     y0,a
        move    a,x1
SAMPLE_END:

        move    r1,y:(r6+9)
        move    r3,y:(r6+10)
        move    r4,y:(r6+12)
        move    x1,y:(r6+11)
        move    x1,a
        move    #>$7d70a4,x0            ; risen to 0.98: fall from now on
        cmp     x0,a
        blt     <STILL_RISING
        clr     a
        move    a,y:(r6+19)
STILL_RISING:
@RSAVE@
        rts

SILENCE:
        rep     #32
        move    a,y:(r7)+
        rts

        endsec
'''
RCOEF = """        ; ROUND: a one-pole low-pass at 8 x the pulse (the note x the SYNC ratio) while the
        ; envelope is full, falling to 2 x as it decays, so SYNC opens it again:
        ; c = 4 pi f ratio / SR x (0.25 + 0.75 env), at most 0.95.
        move    n1,x0
        move    #>$6487ed,y0            ; 4 pi / 16
        mpy     x0,y0,a
        move    a,x0
        mpy     x0,y1,a                 ; x ratio / 8
        asl     #7,a,a
        move    #>$79999a,x0
        cmp     x0,a
        tgt     x0,a
        move    #>$600000,y0
        mpy     x1,y0,b                 ; 0.75 env
        add     #>$200000,b
        move    b,y0
        move    a,x0
        mpy     x0,y0,a
        move    a1,r2
        move    y:(r6+18),r5
"""
RLOOP = """        move    r5,a                    ; ROUND: y += c (x - y)
        sub     a,b
        move    b,x0
        move    r2,y0
        mpy     x0,y0,b
        add     a,b
        move    b1,r5
"""
for k, v in {'@RCOEF@': RCOEF, '@RLOOP@': RLOOP, '@RSAVE@': '        move    r5,y:(r6+18)\n', '@RINIT@': '        move    a,y:(r6+18)\n'}.items():
    src = src.replace(k, v if ROUND else '')
RINGSTEP_PLAIN = """        move    #>@RINGQ@,y0            ; ring step = sqrt(7) x the master step
        mpy     x0,y0,a
        asl     #2,a,a
        move    a1,n3
"""
RINGAMT_PLAIN = """        move    y:(r6+6),x0             ; RING: the bell half of the time is 1 - 2 RING
        move    x0,n0
"""
# ZONES: RING 0 off; 1-42 ratio 1.5 (a fifth: tonal), 43-84 sqrt 7 (bell), 85-127 sqrt 19 (high metal);
# inside a zone the amount grows 0.1 ... 1.0. The zone is picked here, from the master step still in x0.
RINGSTEP_ZONES = """        move    x0,x1                   ; the master step
        move    y:(r6+6),x0             ; RING in three zones, each its own ratio
        move    #>$600000,y0
        mpy     x0,y0,a                 ; 0.75 RING
        move    #>@RQ0@,b
        move    #>$200000,y0
        cmp     y0,a
        blt     <RZ_DONE
        sub     y0,a
        move    #>@RQ1@,b
        cmp     y0,a
        blt     <RZ_DONE
        sub     y0,a
        move    #>@RQ2@,b
RZ_DONE:
        asl     #2,a,a                  ; where in the zone, 0 ... 1
        move    a,x0
        move    #>$733333,y0            ; 0.9
        mpy     x0,y0,a
        add     #>$0ccccd,a             ; amount 0.1 ... 1.0
        move    a,y:(r6+20)
        move    b,y0
        mpy     x1,y0,a
        asl     #3,a,a                  ; the ratios are kept / 8
        move    a1,n3
"""
RINGAMT_ZONES = """        move    y:(r6+6),a              ; RING 0: none
        tst     a
        beq     <RA_SET
        move    y:(r6+20),a
RA_SET:
        move    a,n0
"""
src = src.replace('@RINGSTEP@', RINGSTEP_ZONES if ZONES else RINGSTEP_PLAIN).replace('@RINGAMT@', RINGAMT_ZONES if ZONES else RINGAMT_PLAIN)
src = src.replace('@RQ0@', q(RING_ZONES[0] / 8)).replace('@RQ1@', q(RING_ZONES[1] / 8)).replace('@RQ2@', q(RING_ZONES[2] / 8))
src = src.replace('@ATKM@', q(1 - ATK_K)).replace('@ATKK@', q(ATK_K))
src = src.replace('@SHARED@', shared)
for k, v in {'@INC0@': '$%06x' % PWM_INC[0], '@INC1@': '$%06x' % PWM_INC[1], '@INC2@': '$%06x' % PWM_INC[2],
             '@DSPAN@': q(D_SPAN), '@DLO@': q(D_LO), '@PWSPAN@': q(PW_SPAN), '@THMAX@': q(TH_MAX),
             '@RINGQ@': q(RING_RATIO / 4), '@LEVEL@': q(LEVEL)}.items():
    src = src.replace(k, v)
assert '@' not in src
D, STEM = ('usr/Synths/SYN-PU_Pulso', 'drv_pu') if ROUND else ('usr/archive/drv_pu_v01_ab', 'drv_pu_raw')
if not ZONES: D, STEM = 'usr/archive/drv_pu_v01_ab', STEM + '_one_bell'
os.makedirs(D, exist_ok=True)
open(D + '/' + STEM + '.asm56k', 'w', encoding='utf-8', newline='\n').write(src)
blj = json.load(open('usr/Synths/SYN-BL_Drelva_Bleep_FM/syn_fm.json'))
scal, key = (next(p for p in blj['params'] if p['name'] == n) for n in ('SCAL', 'KEY'))
d = {'id': 'pt.rafa.usr.drv-pu', 'display_name': 'PULSO', 'category': 'DRV', 'short_label': 'PU', 'tonal': True, 'machine_version': '0.2',
     # knob layout of 2026-11-23 (tools/usr_layout.py): PTCH SCAL KEY PW | SYNC RING PWM DEC
     'params': [{'name': 'PTCH', 'default': 72, 'transform': 'pitch'},
                dict(scal, default=0), dict(key, default=80),
                {'name': 'PW', 'default': 40, 'transform': 'unipolar_q23'},
                {'name': 'SYNC', 'default': 0, 'transform': 'unipolar_q23'},
                {'name': 'RING', 'default': 0, 'transform': 'unipolar_q23'},
                {'name': 'PWM', 'default': 0, 'transform': 'unipolar_q23'},
                {'name': 'DEC', 'default': 64, 'transform': 'unipolar_q23'}],
     'program': {'y_workset_words': 21 if ZONES else 20, 'relocations': ['BLOCK_LOOP', 'OCT_LOOP', 'SNAP_LOOP'], 'imports': []}}
open(D + '/' + STEM + '.json', 'w', encoding='utf-8', newline='\n').write(json.dumps(d, indent=2) + '\n')
print('written', D + '/' + STEM)
