"""DEC in time and a bass pitch for the reese (2026-11-13).

DEC on DRV-AT, DRV-ST, DRV-RS and DEC/FDEC on DRV-BL stop using the MD 'decay' transform (its law is not
documented and DEC 35 turned out to be a tick): the machine reads the setting 0...127 and computes its own
envelope, a time constant of 10 ms x 200^(DEC/126), continuous (LFOs and slides give every time in between), so 0 = 10 ms, 64 = about 150 ms, 126 = 2 s, 127 holds.
DRV-RS PTCH becomes the DRV-SI curve, f = G0 (24.5 Hz) x 2^(PTCH/48) up to 153 Hz, four settings a semitone,
with SCAL and KEY snapping to semitones as before. Run from the repository root; old sources go to usr/archive.
"""
import os, json, math, shutil

def q(v): return '$%06x' % (int(round(v * 8388608)) & 0xFFFFFF)
# DEC arrives as a fraction x = setting / 128 (unipolar), so LFOs and slides give every time in between.
# tau = 10 ms x B^x with B = 200^(128/126), so 126 is 2 s; from 126.5 up it holds. The short form:
# k = K x 2^-y with y = x log2 B, split into n + f; 2^-f = 2^(1-f) / 2 with the DRV-SI cubic.
B = 200 ** (128 / 126)
LOGB8 = q(math.log2(B) / 8)
HOLD = q(126.5 / 128)
K32 = q(1 - math.exp(-32 / 441)); K1 = q(1 - math.exp(-1 / 441))

DECAY = '''; The envelope multiplier for DEC = B (a fraction, setting / 128) in A: 1 - k,
; where k is A on entry (the step at 10 ms) times 2^-(B log2 217.6); from 126.5 it holds.
DECAY:
        move    #>%s,x0
        cmp     x0,b
        bge     <DECAY_HOLD
        asl     a                       ; 2 K, as the shift below is one more
        move    a,y1
        move    b1,x0
        move    #>%s,y0                 ; log2(B) / 8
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
        mpy     x0,y1,a                 ; 2 K x 2^g / 2 = K x 2^(1 - f)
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

''' % (HOLD, LOGB8)
OLD_BLOCK = '''        ; The level falls by DEC^32 per block, the filter envelope twice as fast.
        move    y:(r6+8),y0
SQUARE_LOOP:
        do      #5,SQUARE_END
        mpy     y0,y0,a
        move    a,y0
SQUARE_END:
'''
NEW_BLOCK = '''        ; The level falls by DEC per block (10 ms ... 2 s), the filter envelope twice as fast.
        move    y:(r6+8),b
        move    #>%s,a
        bsr     DECAY
        move    a,y0
''' % K32

def edit(path, pairs):
    s = open(path, encoding='utf-8').read()
    for a, b in pairs:
        assert s.count(a) == 1, (path, a[:50], s.count(a))
        s = s.replace(a, b)
    open(path, 'w', encoding='utf-8', newline='\n').write(s)

def archive(folder, stem, tag):
    dst = os.path.join('usr', 'archive', tag)
    os.makedirs(dst, exist_ok=True)
    for ext in ('.asm56k', '.json'):
        shutil.copy(os.path.join('usr', folder, stem + ext), dst)

def set_json(path, version, changes):
    d = json.load(open(path, encoding='utf-8'))
    d['machine_version'] = version
    for name, upd in changes.items():
        p = [x for x in d['params'] if x['name'] == name][0]
        for k in ('transform', 'max', 'min', 'control'): p.pop(k, None)
        p.update(upd)
    if 'PTCH' in changes: d['tonal'] = False
    src = open(path.replace('.json', '.asm56k'), encoding='utf-8').read()
    pr = d['program']                                   # do-loops that are gone need no relocation
    pr['relocations'] = [r for r in pr.get('relocations', []) if (r if isinstance(r, str) else r['symbol']) + ':' in src]
    open(path, 'w', encoding='utf-8', newline='\n').write(json.dumps(d, indent=2, ensure_ascii=False) + '\n')

DEC_IDX = {'transform': 'unipolar_q23'}

# DRV-AT, DRV-ST: the per-block decay
for folder, stem, ver, tag in (('Synths/SYN-AT_Drelva_MiniAtlantis', 'syn_ma', '0.7', 'drv_at_v06'), ('Synths/SYN-ST_DUB_Stab', 'drv_ch', '0.3', 'drv_st_v02')):
    archive(folder, stem, tag)
    edit('usr/%s/%s.asm56k' % (folder, stem), [(OLD_BLOCK, NEW_BLOCK), ('\nRENDER:\n', '\n' + DECAY + 'RENDER:\n')])
    set_json('usr/%s/%s.json' % (folder, stem), ver, {'DEC': DEC_IDX})

# DRV-BL: per-sample DEC and FDEC
archive('Synths/SYN-BL_Drelva_Bleep_FM', 'syn_fm', 'drv_bl_v02')
edit('usr/Synths/SYN-BL_Drelva_Bleep_FM/syn_fm.asm56k', [
    ('''        move    y:(r6+9),r1
        move    y:(r6+10),r2
        move    y:(r6+11),x1            ; carrier envelope
''', '''        move    y:(r6+2),b              ; DEC: 10 ms ... 2 s
        move    #>%s,a
        bsr     DECAY
        move    a,n3
        move    y:(r6+5),b              ; FDEC: the same law
        move    #>%s,a
        bsr     DECAY
        move    a,n5
        move    y:(r6+9),r1
        move    y:(r6+10),r2
        move    y:(r6+11),x1            ; carrier envelope
''' % (K1, K1)),
    ('''        move    y:(r6+2),n3             ; DEC
        move    y:(r6+5),n5             ; FDEC
''', ''),
    ('\nRENDER:\n', '\n' + DECAY + 'RENDER:\n')])
set_json('usr/Synths/SYN-BL_Drelva_Bleep_FM/syn_fm.json', '0.3', {'DEC': DEC_IDX, 'FDEC': DEC_IDX})

# DRV-RS: the decay and the bass pitch
archive('Synths/SYN-RS_Reese', 'drv_rs', 'drv_rs_v01')
OLD_NOTE_HEAD = '''        ; The note. SCAL 0 plays PTCH as it is.
        move    y:(r6+1),a
        move    y:(r6+17),b
        tst     b
        beq     NOTE_SET
'''
i0 = open('usr/Synths/SYN-RS_Reese/drv_rs.asm56k', encoding='utf-8').read()
old_oct = i0[i0.index('        ; The octave: P is doubled until it lies'):i0.index('        move    b1,r0\n')]
NEW_NOTE = '''        ; The note: PTCH 0...127 is f = G0 (24.5 Hz) x 2^(PTCH / 48), four settings
        ; a semitone, as on DRV-SI. SCAL 0 plays it as it is.
        move    y:(r6+17),b
        tst     b
        bne     <NOTE_SCALE
        move    y:(r6+1),a
        move    #>48,x0
        clr     b
        cmp     x0,a
        blt     <OCT_SET
        sub     x0,a
        add     #1,b
        cmp     x0,a
        blt     <OCT_SET
        sub     x0,a
        add     #1,b
OCT_SET:
        move    a1,x0                   ; the rest, 0 ... 47
        move    #>174763,y0             ; 2^23 / 48
        mpy     x0,y0,a
        asr     a
        move    a0,x0                   ; x = rest / 48, Q23
        move    #>$04f3ce,a             ; 2^x / 2 = 0.5 + x (c1 + x (c2 + x c3)) / 2
        move    a,y0
        mpy     x0,y0,a
        add     #>$0e8630,a
        move    a,y0
        mpy     x0,y0,a
        add     #>$2c81ed,a
        move    a,y0
        mpy     x0,y0,a
        add     #>$400000,a
        move    a,y0
        move    #>2330,x0               ; 2 x the increment of G0
        mpy     x0,y0,a
        tst     b
        beq     <NOTE_SET
        asl     a
        sub     #1,b
        beq     <NOTE_SET
        asl     a
        bra     <NOTE_SET
NOTE_SCALE:
        ; The nearest semitone: (PTCH + 2) / 4 above G0, i.e. + 7 above C0;
        ; R2 counts the octaves below the top one (C8).
        move    y:(r6+1),a
        add     #2,a
        asr     #2,a,a
        add     #7,a
        move    #>8,r2
        move    #>12,x0
        cmp     x0,a
        blt     <SEMI_SET
        sub     x0,a
        move    (r2)-
        cmp     x0,a
        blt     <SEMI_SET
        sub     x0,a
        move    (r2)-
        cmp     x0,a
        blt     <SEMI_SET
        sub     x0,a
        move    (r2)-
SEMI_SET:
        move    a1,b
'''
edit('usr/Synths/SYN-RS_Reese/drv_rs.asm56k', [(OLD_NOTE_HEAD + old_oct, NEW_NOTE), (OLD_BLOCK, NEW_BLOCK), ('\nRENDER:\n', '\n' + DECAY + 'RENDER:\n'),
    ('; Y:(r6+1) PTCH  Y:(r6+2) SCAL  Y:(r6+3) KEY   as in DRV-AT\n',
     '; Y:(r6+1) PTCH  0...127: f = 24.5 Hz x 2^(PTCH/48), as DRV-SI  Y:(r6+2) SCAL  Y:(r6+3) KEY\n'),
    ('Y:(r6+8) DEC (127 holds)  as in DRV-AT', 'Y:(r6+8) DEC 10 ms ... 2 s, 127 holds')])
set_json('usr/Synths/SYN-RS_Reese/drv_rs.json', '0.2', {'DEC': DEC_IDX, 'PTCH': {'transform': 'index', 'max': 127, 'default': 48}})
print('written: DRV-AT 0.7, DRV-ST 0.3, DRV-BL 0.3, DRV-RS 0.2')
