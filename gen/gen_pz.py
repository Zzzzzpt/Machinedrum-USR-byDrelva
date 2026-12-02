"""Writes usr/Synths/SYN-PZ_Drelva_Pizza/drv_pz.asm56k and .json: PIZZA, a phase-modulation voice with a sine
wavefolder, inspired by the Bastl Pizza (an idea, not a copy). v0.2 (2026-11-24), layout:
PTCH RATI FM FOLD | LPF WAVE EMOD DEC (no SCAL/KEY; no SUB, the low end comes from the kick and DRV-SI).
0.2: FDBK became WAVE, the modulator shape sine -> saw -> square as on the Pizza's modulators, and the top
of FOLD (RING_FROM ... 127) ring-modulates the carrier by the modulator before the folder. 0.1 is in
usr/archive/drv_pz_v01 (its generator gen/history/gen_pz_v01.py).
Run from the repository root: python gen/gen_pz.py
The DEC law (DECAY) is copied from DRV-BL's .asm56k when this runs; the declick is DRV-PU's."""
import os, json

def q(v): return '$%06x' % (int(round(v * 8388608)) & 0xFFFFFF) if v < 1 else '$7fffff'
RATIOS = (0.5, 1, 1.5, 2, 3, 4, 5, 7, 2 ** 0.5, 2.757, 5.14, 7.23)   # 8 harmonic, then 4 metallic
RTEXT = ('.5', '1', '1.5', '2', '3', '4', '5', '7', '1.41', '2.76', '5.14', '7.23')
RING_FROM = 0.85           # FOLD above this ring-modulates (0 ... 1 at FOLD 127)
PREF_HZ = 250.0
G_LO, G_HI = 0.6, 8.0      # the folder gain: sin(pi/2 x G x carrier)
K_LO = 0.01                # LPF 0: one-pole k 0.01 (~70 Hz); 127: open
LEVEL_SHIFT = 2            # out = folded x env / 4
ATK_K = 1 / 14.7           # declick as in DRV-PU: rise tau 0.33 ms, ~1.5 ms

bl = open('usr/Synths/SYN-BL_Drelva_Bleep_FM/syn_fm.asm56k', encoding='utf-8').read()
decay = bl[bl.index('; The envelope multiplier for DEC'):bl.index('RENDER:')]
assert 'DECAY:' in decay and 'DECAY_HOLD' in decay

ratio_chain = '        move    #>%s,a             ; ratio / 8 of setting 0 (%s)\n' % (q(RATIOS[0] / 8), RTEXT[0])
for r, t in zip(RATIOS[1:], RTEXT[1:]):
    ratio_chain += '        move    #>%s,x0            ; %s\n        sub     #1,b\n        teq     x0,a\n' % (q(r / 8), t)

src = r'''; DRV-PIZZA: phase modulation into a sine wavefolder (v0.2 2026-11-24), inspired by the Bastl Pizza.
;
; A modulator at RATI times the note, its shape set by WAVE (0 sine, 64 saw, 127 square, crossfaded),
; phase-modulates a sine carrier (FM). Above FOLD @RINGPCT@ % the carrier is also ring-modulated by the
; modulator. Then a sine wavefolder, sin(pi/2 x G x carrier), G from 0.6 (round) to 8 (many folds) by FOLD, then a
; one-pole low-pass (LPF, 127 = open). The envelope (DEC, the DRV-BL law, 127 holds) squared
; is the modulation envelope: EMOD adds it to FM and to FOLD, so a note starts bright and settles.
; Declick as DRV-PU: the envelope rises over ~1.5 ms, the phases restart only below -24 dB.
;
; Y:(r6+1) PTCH  Y:(r6+2) RATI  Y:(r6+3) FM (squared)  Y:(r6+4) FOLD
; Y:(r6+5) LPF (squared)  Y:(r6+6) WAVE  Y:(r6+7) EMOD  Y:(r6+8) DEC
; Y:(r6+9) carrier phase  Y:(r6+10) modulator phase  Y:(r6+11) envelope
; Y:(r6+14) the low-pass  Y:(r6+15) 1 while the envelope rises  Y:(r6+16) the low-pass k of this block
; Y:(r6+17) ring amount  Y:(r6+18) minus the square weight  Y:(r6+19) 1 - ring

        section DRV_PZ

INIT:
        clr     a
        move    a,y:(r6+9)
        move    a,y:(r6+10)
        move    a,y:(r6+11)             ; silent until the first trigger
        move    a,y:(r6+14)
        move    a,y:(r6+15)
        rts

TRIG:
        move    #>1,x0
        move    x0,y:(r6+15)            ; rising
        move    y:(r6+11),a
        move    #>$080000,x0
        cmp     x0,a
        bge     <TRIG_ON
        clr     a                       ; the note had died away: restart the phases
        move    a,y:(r6+9)
        move    a,y:(r6+10)
TRIG_ON:
        rts

; The modulator ratio / 8 for RATI setting B1 (0...11) in A1.
RATIO:
@RCHAIN@        rts

@DECAY@RENDER:
        move    y:(r6+11),a             ; envelope
        tst     a
        bne     <SOUNDING
        move    y:(r6+15),a             ; silent only when it is 0 and not rising
        tst     a
        beq     SILENCE
SOUNDING:
        ; the steps: carrier 8 x P, modulator 8 x P x ratio
        move    y:(r6+2),x0             ; RATI: twelve settings
        move    #>786432,y0             ; 12 / 128
        mpy     x0,y0,a
        move    a1,b
        bsr     RATIO
        move    a1,y0
        move    y:(r6+1),a              ; P
        asl     #3,a,a
        move    a1,n1
        move    a1,x0
        mpy     x0,y0,a                 ; 8 P x ratio / 8
        asl     #3,a,a
        move    a1,n2

        ; the modulation envelope e = EMOD x env^2, added to FM and FOLD (each held to 1)
        move    y:(r6+11),x0
        mpy     x0,x0,a
        move    a,x0
        move    y:(r6+7),y0             ; EMOD
        mpy     x0,y0,b                 ; e
        move    y:(r6+3),x0             ; FM (squared)
        move    b,a
        add     x0,a
        move    a,x0                    ; limited to 1
        move    x0,n4                   ; the index: 1.0 = +/-2 cycles
        move    y:(r6+4),x0             ; FOLD
        add     x0,b
        move    b,y1                    ; limited to 1
        ; against aliasing the fold is scaled by PREF / P above PREF (@PREFHZ@ Hz)
        move    y:(r6+1),x0
        move    #>@PREF@,a
        cmp     x0,a
        move    #>$7fffff,b
        bge     <LIM_SET
        asr     a                       ; PREF / 2, and the carry is 0
        rep     #24
        div     x0,a
        move    a0,b
        asl     b                       ; PREF / P
LIM_SET:
        move    b,x0
        mpy     x0,y1,a
        move    a,x0
        move    #>@GSPAN@,y0
        mpy     x0,y0,a
        add     #>@GLO@,a               ; G / 16
        move    a1,n5
        move    y:(r6+5),x0             ; LPF (squared)
        move    #>@KSPAN@,y0
        mpy     x0,y0,a
        add     #>@KLO@,a
        move    a,y:(r6+16)

        move    y:(r6+8),b              ; DEC: the DRV-BL law
        move    #>$004a38,a
        bsr     DECAY
        move    a,n3
        clr     a
        move    a,n0                    ; falling: env x DEC + 0
        move    y:(r6+15),b
        tst     b
        beq     <ENV_FALL
        move    #>@ATKM@,x0             ; rising: env x (1 - k) + k
        move    x0,n3
        move    #>@ATKK@,x0
        move    x0,n0
ENV_FALL:
        ; WAVE: weights sine / saw / square (after DECAY: it uses y1); y1 sine, r3 saw, r4 square
        move    y:(r6+6),a
        asl     a                       ; k = 2 WAVE
        move    #>$7fffff,x0
        move    #>$400000,y0
        move    y:(r6+6),b
        cmp     y0,b
        bge     <WAVE_HI
        move    a,b                     ; low half: sine 1 - k, saw k, square 0
        move    x0,a
        sub     b,a
        move    a,y1
        move    b,r3
        clr     a
        move    a,r4
        bra     <WAVE_SET
WAVE_HI:
        sub     x0,a                    ; high half: k = 2 WAVE - 1; sine 0, saw 1 - k, square k
        move    a,b
        move    x0,a
        sub     b,a
        move    a,r3
        move    b,r4
        clr     a
        move    a,y1
WAVE_SET:
        move    r4,b
        neg     b
        move    b,y:(r6+18)
        ; ring = (FOLD - @RINGFROM@) / @RINGSPAN@, at most 1
        move    y:(r6+4),a
        move    #>@RINGFROMQ@,x0
        sub     x0,a
        bge     <RING_ON
        clr     a
RING_ON:
        move    a,x0
        move    #>@RINGMUL@,y0
        mpy     x0,y0,a
        asl     #3,a,a
        move    a,x0                    ; limited to 1
        move    x0,y:(r6+17)
        move    #>$7fffff,a
        sub     x0,a
        move    a,y:(r6+19)
        move    y:(r6+9),r1
        move    y:(r6+10),r2
        move    y:(r6+14),r5
        move    y:(r6+11),x1

BLOCK_LOOP:
        do      #32,SAMPLE_END
        move    r2,b                    ; the modulator phase, signed: the saw
        move    b1,a
        asr     #9,a,a
        and     #>$7fff,a
        move    a1,r0
        move    (r2)+n2
        move    r4,a                    ; square: + weight in the first half, - in the second
        move    y:(r6+18),x0
        tst     b
        tlt     x0,a
        move    b,y0
        move    r3,x0
        mac     x0,y0,a                 ; + saw x its weight
MOD_READ:
        move    x:(r0+>$000000),y0      ; symbol 1: the sine table
        mac     y0,y1,a                 ; + sine x its weight
        move    a,y0                    ; the modulator
        move    n4,x0
        mpy     x0,y0,a                 ; FM x the modulator
        asl     #2,a,a                  ; 1.0 = two cycles
        move    r1,b                    ; the carrier
        add     a,b
        move    b1,a
        asr     #9,a,a
        and     #>$7fff,a
        move    a1,r0
        move    (r1)+n1
        move    y:(r6+17),x0            ; ring: g = 1 - ring + ring x the modulator
        mpy     x0,y0,b
        move    y:(r6+19),x0
        add     x0,b
        move    b,x0
CAR_READ:
        move    x:(r0+>$000000),y0
        mpy     x0,y0,a                 ; the carrier x g
        move    a,y0
        move    n5,x0                   ; the folder: phase = G / 2 x carrier half cycles
        mpy     x0,y0,a
        asl     #3,a,a
        move    a1,a                    ; it wraps: the sine keeps folding
        asr     #9,a,a
        and     #>$7fff,a
        move    a1,r0
        move    r5,b
FOLD_READ:
        move    x:(r0+>$000000),y0
        mpy     y0,x1,a                 ; x the envelope
        asr     #@LSH@,a,a
        sub     b,a                     ; the low-pass: y += k (x - y)
        move    a,y0
        move    y:(r6+16),x0
        mac     x0,y0,b
        move    b1,r5
        move    b,y:(r7)+
        move    n3,x0
        mpy     x0,x1,a                 ; the envelope falls (dropping the low
        move    n0,y0                   ; word makes it reach zero) or rises
        add     y0,a
        move    a,x1
SAMPLE_END:

        move    r1,y:(r6+9)
        move    r2,y:(r6+10)
        move    r5,y:(r6+14)
        move    x1,y:(r6+11)
        move    x1,a
        move    #>$7d70a4,x0            ; risen to 0.98: fall from now on
        cmp     x0,a
        blt     <STILL_RISING
        clr     a
        move    a,y:(r6+15)
STILL_RISING:
        rts

SILENCE:
        clr     a
        move    a,y:(r6+14)
        rep     #32
        move    a,y:(r7)+
        rts

        endsec
'''
for k, v in {'@RCHAIN@': ratio_chain, '@DECAY@': decay, '@GSPAN@': q((G_HI - G_LO) / 16), '@GLO@': q(G_LO / 16),
             '@RINGFROMQ@': q(RING_FROM), '@RINGMUL@': q(1 / (1 - RING_FROM) / 8), '@RINGFROM@': '%.2f' % RING_FROM,
             '@RINGSPAN@': '%.2f' % (1 - RING_FROM), '@RINGPCT@': '%d' % round(100 * RING_FROM), '@KSPAN@': q(1 - K_LO), '@KLO@': q(K_LO), '@ATKM@': q(1 - ATK_K), '@ATKK@': q(ATK_K),
             '@LSH@': str(LEVEL_SHIFT), '@PREF@': '$%06x' % round(PREF_HZ * 2 ** 21 / 44100), '@PREFHZ@': '%d' % PREF_HZ,
             }.items():
    src = src.replace(k, v)
assert '@' not in src
# ---- warmth experiments (2026-11-24: the sound felt a little cold); all off = 0.2 as is ----
LIFE = os.environ.get('PZ_LIFE') == '1'     # B: per-note random detune (+/-DET_CENTS) and random start phases
SAT = os.environ.get('PZ_SAT') == '1'       # C: even-harmonic saturation x + c x^2 before the low-pass, DC removed
AA = os.environ.get('PZ_AA') == '1'         # D: the FM index (FM + EMOD) scaled by PREF_FM / f above PREF_FM
DET_CENTS, SAT_C, PREF_FM = 5.0, 0.8, 330.0
def sub1(a, b):
    global src
    assert src.count(a) == 1, a[:60]
    src = src.replace(a, b)
extra = 0
if LIFE:
    sub1("""        move    a,y:(r6+15)
        rts

TRIG:""", """        move    a,y:(r6+15)
        move    a,y:(r6+21)             ; LIFE: no detune yet
        move    r1,a                    ; LIFE: the seed, from the track number
        add     #>$2b1e5,a
        move    a1,y:(r6+20)
        rts

; LIFE: a pseudo-random fraction in A1 (and Y:(r6+20)), a multiply-and-add step
RAND:
        move    y:(r6+20),x0
        move    #>$5bd1e9,y0
        mpy     x0,y0,a
        move    a0,x0
        move    x0,a
        add     #>$3c6ef3,a
        move    a1,y:(r6+20)
        rts

TRIG:""")
    sub1("""        move    x0,y:(r6+15)            ; rising
""", """        move    x0,y:(r6+15)            ; rising
        bsr     RAND                    ; LIFE: this note's detune, +/-@DETC@ cents
        move    a1,x0
        move    #>@DETQ@,y0
        mpy     x0,y0,a
        move    a,y:(r6+21)
""")
    sub1("""        clr     a                       ; the note had died away: restart the phases
        move    a,y:(r6+9)
        move    a,y:(r6+10)""", """        bsr     RAND                    ; the note had died away: restart the phases, LIFE: at random
        move    a1,y:(r6+9)
        bsr     RAND
        move    a1,y:(r6+10)""")
    sub1("""        move    y:(r6+1),a              ; P
        asl     #3,a,a
        move    a1,n1""", """        move    y:(r6+1),a              ; P
        asl     #3,a,a
        move    a1,x0                   ; LIFE: x (1 + detune)
        move    y:(r6+21),y1
        mac     x0,y1,a
        move    a1,n1""")
    src = src.replace('@DETC@', '%g' % DET_CENTS).replace('@DETQ@', q(2 ** (DET_CENTS / 1200) - 1))
    extra = max(extra, 2)
if AA:
    sub1("""        move    a1,n5
""", """        move    a1,n5
        ; AA: the FM index x PREF_FM / P above @PREFFMHZ@ Hz
        move    y:(r6+1),x0
        move    #>@PREFFM@,a
        cmp     x0,a
        move    #>$7fffff,b
        bge     <LIMF_SET
        asr     a
        rep     #24
        div     x0,a
        move    a0,b
        asl     b
LIMF_SET:
        move    b,x0
        move    n4,y0
        mpy     x0,y0,a
        move    a1,n4
""")
    src = src.replace('@PREFFM@', '$%06x' % round(PREF_FM * 2 ** 21 / 44100)).replace('@PREFFMHZ@', '%d' % PREF_FM)
if SAT:
    sub1("""        mpy     y0,x1,a                 ; x the envelope
        asr     #@LSH@,a,a
""".replace('@LSH@', str(LEVEL_SHIFT)), """        mpy     y0,x1,a                 ; x the envelope
        asr     #@LSH@,a,a
        move    a,x0                    ; SAT: x + c x^2 (even harmonics), then the DC taken out
        mpy     x0,x0,b
        move    b,y0
        move    y:(r6+22),x0
        mac     x0,y0,a
        move    y:(r6+23),b             ; the DC follower h
        sub     b,a
        move    a,x0
        move    #>$004000,y0            ; h += (x - h) / 512
        mac     x0,y0,b
        move    b,y:(r6+23)
        move    r5,b                    ; the low-pass state back in B
""".replace('@LSH@', str(LEVEL_SHIFT)))
    sub1("""        move    a,y:(r6+16)
""", """        move    a,y:(r6+16)
        move    #>@SATC@,x0             ; SAT: the even amount
        move    x0,y:(r6+22)
""")
    sub1("""        move    a,y:(r6+14)
        move    a,y:(r6+15)""", """        move    a,y:(r6+14)
        move    a,y:(r6+23)             ; SAT: the DC follower
        move    a,y:(r6+15)""")
    src = src.replace('@SATC@', q(SAT_C))
    extra = max(extra, 4)
assert '@' not in src
D, STEM = os.environ.get('PZ_DIR', 'usr/Synths/SYN-PZ_Drelva_Pizza'), os.environ.get('PZ_STEMNAME', 'drv_pz')

os.makedirs(D, exist_ok=True)
open(D + '/' + STEM + '.asm56k', 'w', encoding='utf-8', newline='\n').write(src)
n = len(RATIOS); edges = [(i * 128 + n - 1) // n for i in range(n)] + [128]      # first value with floor(v n / 128) = i
rati_text = [{'min': edges[i], 'max': edges[i + 1] - 1, 'text': RTEXT[i]} for i in range(n)]
d = {'id': 'pt.rafa.usr.drv-pz', 'display_name': 'PIZZA', 'category': 'DRV', 'short_label': 'PZ', 'tonal': True, 'machine_version': '0.2',
     # knob layout of 2026-11-23 without a scale: PTCH RATI FM FOLD | LPF WAVE EMOD DEC
     'params': [{'name': 'PTCH', 'default': 72, 'transform': 'pitch'},
                {'name': 'RATI', 'default': edges[3], 'transform': 'index', 'value_text': rati_text},
                {'name': 'FM', 'default': 48, 'transform': 'unipolar_square_q23'},
                {'name': 'FOLD', 'default': 20, 'transform': 'unipolar_q23'},
                {'name': 'LPF', 'default': 96, 'transform': 'unipolar_square_q23'},
                {'name': 'WAVE', 'default': 0, 'transform': 'unipolar_q23'},
                {'name': 'EMOD', 'default': 64, 'transform': 'unipolar_q23'},
                {'name': 'DEC', 'default': 56, 'transform': 'unipolar_q23'}],
     'program': {'y_workset_words': 20 + extra, 'relocations': ['BLOCK_LOOP'],
                 'imports': [{'symbol': s, 'abi_symbol': 1} for s in ('MOD_READ', 'CAR_READ', 'FOLD_READ')]}}
open(D + '/' + STEM + '.json', 'w', encoding='utf-8', newline='\n').write(json.dumps(d, indent=2) + '\n')
print('written', D + '/' + STEM, '| RATI edges', edges[:-1])
