# The machines

Every machine here is a USR machine for the Elektron Machinedrum SPS-1 MKII running the [MDX X20 firmware](https://github.com/jmamma/MDX), version C (no UW needed). Synths first, then effects.

- On the unit the synths are called **DRV-xx**, the sample player **SMP-PL** and the effects **EFX-xx**. The synth folders use the prefix `SYN-`.
- Each folder holds the source (`.asm56k`), the parameter description (`.json`) and, for built machines, the package (`.mds`) and the SysEx to send (`.syx`).
- "Default" is what the unit shows when you pick the machine on an empty track.
- Folders with `Drelva` in the name come from other Drelva projects.

| Synths | | Effects | |
|---|---|---|---|
| [DRV-SI](#drv-si--sismo-rumble) | Sismo Rumble | [EFX-EC](#efx-ec--dirty-echo) | Dirty Echo |
| [DRV-AT](#drv-at--mini-atlantis) | Mini Atlantis | [EFX-RV](#efx-rv--dirty-reverb) | Dirty Reverb |
| [DRV-BL](#drv-bl--fm-bleeps) | FM Bleeps | [EFX-SC](#efx-sc--sidechain) | Sidechain |
| [DRV-ER](#drv-er--errant-voice) | Errant Voice | [EFX-FG](#efx-fg--groove-filter) | Groove Filter |
| [DRV-ST](#drv-st--dub-stab) | Dub Stab | [EFX-CR](#efx-cr--crusher) | Crusher |
| [DRV-SW](#drv-sw--swarm) | Swarm | [EFX-CL](#efx-cl--crusher-lite) | Crusher Lite |
| [DRV-RS](#drv-rs--reese) | Reese | [EFX-RN](#efx-rn--ressonator) | Ressonator |
| [DRV-NS](#drv-ns--noise-riser) | Noise Riser | | |
| [DRV-NL](#drv-nl--noise-lite) | Noise Lite | | |
| [DRV-PU](#drv-pu--pulso) | Pulso | | |
| [DRV-PZ](#drv-pz--pizza) | Pizza | | |
| [DRV-BR](#drv-br--breath) | Breath | | |
| [DRV-WT](#drv-wt--wavetable) | Wavetable | | |
| [SMP-PL](#smp-pl--sample-player) | Sample Player | | |

---

# Synths

## DRV-SI · Sismo Rumble

Folder: [`Synths/SYN-SI_Drelva_Sismo_Rumble`](Synths/SYN-SI_Drelva_Sismo_Rumble) · v0.9

**What it is**
The Sismo rumble. It takes one trig per beat and plays the 16ths in between by itself, at the levels of the chosen groove. It listens to the track before it and ducks when that track plays (the pump).

**Track:** right after the kick, with a trig on every beat (steps 1, 5, 9, 13). A gap longer than a beat and a half restarts at bar 1. Trigs closer than a beat at 200 BPM (a bass line on 16ths) play, but do not change the measured beat (v0.9: before, they shrank it and the next kits lost their 16ths until a kit without an SI on that track).

| Parameter | What it does | Default |
|---|---|---|
| **PTCH** | Pitch, from G0 (24.5 Hz) to 153 Hz. One semitone is 4 values (table at the end). | 48 = G1 |
| **TAIL** | How long each hit lasts. | 64 |
| **WEIG** | How far the low-passes open; a strong step opens them more. | 64 |
| **GRIT** | Saturation, from 1x to 4x. | 45 |
| **BRT** | Brightness left after the saturation. | 48 |
| **PUMP** | How much the track before pushes the rumble down. | 90 |
| **GRV** | TRIG (your trigs only), ROLL, OFFB, GALL, TRIP, WARE, EV4, EV8, EV16, EV32, RND. EV alternates two fixed variations A/B every 4, 8, 16 or 32 bars; RND stays on one. | ROLL |
| **VAR** | On the fixed grooves: a variation every 2, 4 or 8 bars. On EV and RND: the seed, which picks the groove and the A/B pair. | 0 |

## DRV-AT · Mini Atlantis

Folder: [`Synths/SYN-AT_Drelva_MiniAtlantis`](Synths/SYN-AT_Drelva_MiniAtlantis) · v0.8

**What it is**
The SH-101-style voice from Drelvarom, without a sequencer: you draw the line by hand with PTCH locks. Saw and pulse with a square sub, a resonant 12 dB low-pass and an envelope that closes the level and opens the filter.

| Parameter | What it does | Default |
|---|---|---|
| **PTCH** | Normal MD tuning. | 40 |
| **SCAL** | OFF or a scale (see Scales). | OFF |
| **KEY** | Root of the scale, C to B. | G |
| **WAVE** | From saw to pulse; the sub comes in over the first half. | 32 |
| **CUT** | Filter cutoff. | 48 |
| **RES** | Resonance. | 64 |
| **ENV** | How much the envelope opens the filter. High locks act as accents. | 80 |
| **DEC** | Note length: 10 ms (0) to 2 s (126), continuous, 64 ≈ 150 ms; 127 holds the note. | 64 |

## DRV-BL · FM Bleeps

Folder: [`Synths/SYN-BL_Drelva_Bleep_FM`](Synths/SYN-BL_Drelva_Bleep_FM) · v0.5

**What it is**
Two-operator FM: each note starts bright and metallic and ends as a sine. For echoed bleeps, put EFX-EC on the next track.

v0.5: knobs in the shared voice order (1 PTCH · 2-3 SCAL KEY · 4 character | 5 brightness · 6 partner · 7 envelope · 8 length).

| Parameter | What it does | Default |
|---|---|---|
| **PTCH** | Normal MD tuning. | 72 |
| **SCAL** | OFF or a scale. | OFF |
| **KEY** | Root of the scale. | G |
| **RATI** | Modulator ratio: (RATI + 1) / 2 times the carrier, 0 to 15. | 3 |
| **FM** | Modulation amount. | 64 |
| **DTUN** | Detunes the modulator ±5 Hz; gives beating. | 64 = 0 |
| **FDEC** | How long the metallic shine lasts, on the same curve as DEC. | 48 |
| **DEC** | Note length: 10 ms (0) to 2 s (126), continuous, 64 ≈ 150 ms; 127 holds the note. | 64 |

## DRV-ER · Errant Voice

Folder: [`Synths/SYN-ER_Drelva_Errant_Voice`](Synths/SYN-ER_Drelva_Errant_Voice) · v0.1

**What it is**
The Errant voice: a saturated sine and a sub an octave below, a 50 Hz wobble on the pitch and four low-passes in series with feedback. No scales.

| Parameter | What it does | Default |
|---|---|---|
| **PTCH** | Normal MD tuning. | 48 |
| **SUB** | Level of the oscillator an octave below. | 27 |
| **SHAP** | Saturation of the main oscillator, 1x to 10x. | 127 |
| **GRIT** | 50 Hz wobble on the pitch (the Errant "grit"). | 0 |
| **LPF** | Filter cutoff. The filter is low on purpose: only FENV opens it on the attack. With a low LPF, notes above about 130 Hz (PTCH ~25) vanish once the filter closes; for higher notes raise LPF (35 to 60 works with PTCH 28 to 48). | 16 |
| **RESO** | Resonance. | 80 |
| **FENV** | How much the envelope opens the filter. | 96 |
| **DEC** | Length; the filter closes twice as fast. It uses the MD's own decay curve: above about 72 it lasts much longer on the unit (90 ≈ 2x, 126 goes past 30 s). | 64 |

## DRV-ST · Dub Stab

Folder: [`Synths/SYN-ST_DUB_Stab`](Synths/SYN-ST_DUB_Stab) · v0.6

**What it is**
A four-voice dub chord with a sub, drive before the filter, a key click and a 24 dB low-pass, for deep dub techno stabs. The upper voices retune slightly on every trig and drift slowly (like tape), so no two hits beat the same. Works very well into EFX-EC and EFX-RV. Since v0.6 there is no SCAL/KEY: PTCH always goes to the nearest semitone.

| Parameter | What it does | Default |
|---|---|---|
| **PTCH** | Chord root, on the nearest semitone (16 encoder steps per octave, every semitone F1-B8 reachable). | 40 |
| **CHRD** | Open 4-voice voicings, semitones above the root: MIN7 (0 7 10 15), MIN9 (0 10 14 15), MI11 (0 7 10 17), SUS9 (0 5 7 14), 5TH (0 7 12 19), MIN (0 7 12 15), MAJ9 (0 11 14 16), DIM (0 6 9 15). | MIN7 |
| **SHPE** | From 0 (parabola, warm, organ-like) to 127 (saw, with a sub one octave under the root). | 48 |
| **DRIV** | Soft saturation before the filter, plus a ~8 ms noise key click at the attack. | 40 |
| **CUT** | Cutoff of the 24 dB filter. | 40 |
| **RES** | Resonance (liquid, no self-oscillation). | 50 |
| **ENV** | How much the envelope opens the filter; shuts fast, leaves a tail. | 90 |
| **DEC** | Stab length, on the DRV-AT DEC curve; the filter falls faster. | 40 |

## SMP-PL · Sample Player

Folder: [`Synths/SMP-PL_Sample_Player`](Synths/SMP-PL_Sample_Player) · v1.6

**What it is**
Plays one of the Machinedrum's 21 INTERNAL samples (those of the E12 machines, including replaced ones) through the MDS sample services, with pitch, start point, loop, attack and reverse, and no clicks on a retrigger or at the loop point. Based on Elektron's `sample_player.inc` example. Own samples go in through Sample Manager › INTERNAL (12 bits, mono, 44.1 kHz only, about 7.6 s fit in all); `tools/os/sds.py` converts a WAV and `tools/os/sds_send.py` sends it (Windows). A sample stored at 1/2, 1/4 or 1/8 speed takes that fraction of the room; the machine knows each slot's speed, so PTCH 64 is the original pitch on every slot.

v0.1 was silent on the unit: its pitch parameter was second and was read at TRIG. Keep the pitch parameter first and read it in RENDER, as every working machine does. The SMPL names and slot speeds are built into the package (`NAMES` and `SPEED` in `gen/gen_smp.py`). The package here is generic: SMPL shows the slot numbers 01-21 and every slot plays at 1/1, so PTCH 64 is the original pitch for samples stored at full speed (the factory samples are). To show your own names or use slowed-down samples: `python tools/smp_rebuild.py write --names K1,R1,... --speed 0,3,... --tag MYBANK` (21 of each; speed 0 = 1/1, 1 = 1/2, 2 = 1/4, 3 = 1/8), then `python tools/smp_rebuild.py build --tag MYBANK`. It rebuilds SMP-PL and SMP-G2 in seconds (the cycle stamp of the certified reference is kept) and writes both to `output/`.

v1.2: a declick fix: retriggering a loud low sound in the middle could make a jump bigger than full scale and leave a step (a click); the fade now holds half the jump and adds it twice.

v1.3: knobs in the shared voice order (1 PTCH · 2-3 SCAL KEY · 4 character | 5 brightness · 6 partner · 7 envelope · 8 length); it has no scale, so knobs 2-3 are SMPL and STRT. LEV made way for SCAN: the machine's own level is fixed (the old LEV 64); set the loudness with the track LEVEL and VOL.

v1.5: SCAN reaches a third of what it did, so the whole knob starts where there is sound (before, above about 85 the start fell in the tail). REV is a chance on every trig (0 never, 127 always) instead of a switch. Kits made with v1.4: SCAN × 1.7 gives the same start point; REV on becomes 127.

v1.6: sounds exactly like v1.5 (checked sample for sample in the simulator), with fewer cycles: the loop wrap only touches the positions after the loop point. Certified at 4462 cycles (MKII), v1.5 at 4587.

| Parameter | What it does | Default |
|---|---|---|
| **PTCH** | Playback speed: 64 is the original on every slot, 16 steps an octave. Live while the sample plays. | 64 |
| **SMPL** | The sample, by Sample Manager number: 01 to 21 (the generic package shows only the number; see above for your own names). 5 settings per sample, the same for all (0-4 = 01, 5-9 = 02 … 100-104 = 21); from 105 up it stays on 21. | 03 |
| **STRT** | Start point inside the sample. | 0 |
| **SCAN** | Random start on every trig: 0 off; the higher, the further after STRT it may start (at 127, up to a third of what is left of the sample). | 0 |
| **REV** | The chance that a trig reads the sample backwards: 0 never, 64 about half, 127 always. | 0 |
| **LOOP** | Repeats a piece from the start: 0 off, 127 the whole rest. Forward only, ignored with REV. | 0 |
| **ATK** | Fades the start in, on the DEC law; 0 = hard attack. | 0 |
| **DEC** | Volume decay on our own law (as DRV-AT: 0 = 10 ms, 64 = 150 ms, 126 = 2 s); 127 holds, so the sample plays whole. | 127 |

## DRV-SW · Swarm

Folder: [`Synths/SYN-SW_Drelva_Swarm`](Synths/SYN-SW_Drelva_Swarm) · v0.3

**What it is**
Oscillators that drift apart and line up again, for background drones and pads. With REL at maximum, one trig leaves it sounding forever. Six oscillators (v0.1 had four, and a DC offset on FOLD and XOR that v0.2 removes).

v0.3: knobs in the shared voice order (1 PTCH · 2-3 SCAL KEY · 4 character | 5 brightness · 6 partner · 7 envelope · 8 length); it has no scale, so knobs 2-3 are SPRD and INTV.

| Parameter | What it does | Default |
|---|---|---|
| **PTCH** | Pitch of the centre oscillator. | 40 |
| **SPRD** | How far apart the oscillators drift, up to 3 %. | 45 |
| **INTV** | Interval of the other oscillators: UNIS, OCT, 5TH, 4TH, CLST (a cluster of 1 and 2 semitones). | 5TH |
| **WAVE** | SAW, PULS, FOLD (the sum folded back, metallic), XOR (neighbours mixed at 1 bit, like a ring mod). | SAW |
| **CUT** | Gentle low-pass. | 70 |
| **MOVE** | How much a slow drift (about 12 s) pulls them together and apart. | 64 |
| **ATK** | Envelope rise on each trig. | 70 |
| **REL** | Fall; 127 never falls (drone). | 100 |

## DRV-RS · Reese

Folder: [`Synths/SYN-RS_Reese`](Synths/SYN-RS_Reese) · v0.4

**What it is**
Two saws detuned against each other, through the Mini Atlantis filter and envelope, for bass lines wider than a sub. Since v0.4 the saws restart together on every trig, and a sine on the note, 90° from the saws, sits under them so their beating never cancels the low end; its level rises with DTUN (none at 0, half the saws at 127).

| Parameter | What it does | Default |
|---|---|---|
| **PTCH** | Pitch on the DRV-SI curve: G0 (24.5 Hz) to 153 Hz, a semitone every 4 (E1 36, E2 84); snapped by SCAL and KEY. | 48 = G1 |
| **SCAL** | OFF or a scale. | OFF |
| **KEY** | Root of the scale. | G |
| **DTUN** | Distance between the two saws, 0 to 25 cents; also the level of the sine underneath. | 50 |
| **CUT** | Filter cutoff. | 40 |
| **RES** | Resonance. | 40 |
| **ENV** | How much the envelope opens the filter. | 40 |
| **DEC** | Length, on the DRV-AT DEC curve; 127 holds the note. | 110 |

## DRV-NS · Noise Riser

Folder: [`Synths/SYN-NS_Noise_Riser`](Synths/SYN-NS_Noise_Riser) · v0.2

**What it is**
Noise risers, falls and hits for transitions. The Machinedrum does not tell the DSP the tempo, so LEN counts the gaps between trigs: the machine measures each gap and aims the sweep to reach the next step on the next trig.

**How to use it:** one trig per bar (or per beat) under the riser. With LEN 8 and a trig per bar it reaches the top on the 9th trig, the drop. If that trig never comes, it ends by itself at the same pace. On the drop trig you can lock MODE = FALL: the fall starts at once, with no cut. Do not put extra trigs on this track during the rise: each trig counts as a step.

| Parameter | What it does | Default |
|---|---|---|
| **MODE** | RISE goes up in pitch and level. FALL is RISE reversed (starts at TO, ends at FROM). SWEL: only the level grows and it cuts dry at the top, like a reverse. HIT: a noise hit with a tail on every trig. | RISE |
| **LEN** | 1 to 16 gaps to the top. In HIT it is the length: 50 ms to 4 s. | 8 |
| **FROM** | Filter (and tone) at the start, 40 Hz to 7 kHz. | 20 |
| **TO** | Filter at the end. Near the top it opens fully. | 120 |
| **RES** | Resonance: high values make the noise whistle. | 40 |
| **COLR** | Blends the noise with a tone (a saw an octave under the cutoff, following it). 127 = tone only. | 0 |
| **CURV** | Shape of the rise: under 64 it starts fast, 64 linear, above it speeds up at the end. | 64 |
| **STUT** | Gates the sound faster and faster towards the top (1, 2, 4, 8, 16 per gap), like a snare roll. 0 = off. | 0 |

RISE and FALL end with a 200 ms tail; SWEL and HIT cut dry. Recipes: sub drop = FALL with COLR 127, TO ~64 and FROM 0. Reverse = SWEL with a high CURV.

## DRV-NL · Noise Lite

Folder: [`Synths/SYN-NL_Noise_Lite`](Synths/SYN-NL_Noise_Lite) · v0.1

**What it is**
The simple version of DRV-NS: RISE and FALL only, noise only, through two simple filters (no resonance, tone or stutter). Same LEN and ending logic. It costs less DSP: it is certified at 2061 cycles against 2702 for the NS. Use it as DRV-NS.

| Parameter | What it does | Default |
|---|---|---|
| **MODE** | RISE or FALL. | RISE |
| **LEN** | 1 to 16 gaps to the top. | 8 |
| **FROM** | Filter at the start, 40 Hz to 7 kHz. | 20 |
| **TO** | Filter at the end. | 120 |
| **CURV** | Under 64 it starts fast, 64 linear, above it speeds up at the end. | 64 |
| **LVL** | Level. | 110 |

## DRV-PU · Pulso

Folder: [`Synths/SYN-PU_Pulso`](Synths/SYN-PU_Pulso) · v0.2

**What it is**
A pulse wave with hard sync and ring mod, for rough bleeps in the style of old sound chips. Each note starts bright and rounds off as it decays (a gentle low-pass that follows the note and the envelope); SYNC opens it again. It has no other filter: use the track's. Thin pulses (high PW) sound quieter: make up for it with the track level. It certified at 3484 cycles (MKII).

v0.2: knobs in the shared voice order (1 PTCH · 2-3 SCAL KEY · 4 character | 5 brightness · 6 partner · 7 envelope · 8 length).

| Parameter | What it does | Default |
|---|---|---|
| **PTCH** | Normal MD tuning, held to SCAL and KEY. | 72 |
| **SCAL** | OFF or a scale (see [Scales](#scales-scal)). | OFF |
| **KEY** | Key of the scale. | G |
| **PW** | Pulse width: 0 = square (hollow), 127 = a thin 3 % pulse (nasal). | 40 |
| **SYNC** | Hard sync: 0 off; going up, the pulse runs from 1x to 8x the note and stays in tune. It also opens the rounding. | 0 |
| **RING** | Ring mod with a square: 0 off, 1-42 at 1.5x the note (a fifth), 43-84 at √7 (bell), 85-127 at √19 (high metal); the amount grows inside each zone. | 0 |
| **PWM** | Moves PW with an internal triangle: 0 off, 1-42 slow (~8 s), 43-84 medium (~2 s), 85-127 fast (~0.5 s); deeper towards the top of each zone. It keeps running between notes. | 0 |
| **DEC** | Note length, with DRV-BL's curve: 10 ms to 2 s; 127 holds the note. A trig while the note still sounds does not restart the wave, so it does not click. | 64 |

## DRV-PZ · Pizza

Folder: [`Synths/SYN-PZ_Drelva_Pizza`](Synths/SYN-PZ_Drelva_Pizza) · v0.2

**What it is**
Phase modulation into a sine wavefolder, inspired by the Bastl Pizza (the idea, not a copy). A modulator at RATI times the note moves the phase of a sine; the result goes through a folder and a one-pole low-pass. The squared envelope adds to FM and FOLD (EMOD), so each note starts bright and settles. No scale: it tunes like the MD. Above 250 Hz the folder folds less, against aliasing. It certified at 3536 cycles (MKII).

| Parameter | What it does | Default |
|---|---|---|
| **PTCH** | Normal MD tuning. | 72 |
| **RATI** | Modulator/note ratio: harmonic .5 1 1.5 2 3 4 5 7, then metallic 1.41 2.76 5.14 7.23. | 2 |
| **FM** | How much the modulator moves the phase (squared curve: gentle at the bottom). | 48 |
| **FOLD** | Folder gain, from 0.6 (round) to 8 (many folds). From ~108 to 127 the carrier is also ring-modulated by the modulator, before the folder. | 20 |
| **LPF** | One-pole low-pass: 0 ≈ 70 Hz, 127 open. | 96 |
| **WAVE** | Modulator shape, crossfaded: 0 sine, 64 saw, 127 square. | 0 |
| **EMOD** | How much the envelope adds to FM and FOLD (0 = fixed timbre). | 64 |
| **DEC** | Note length, with DRV-BL's curve; 127 holds the note. No click on repeats: the phases restart only once the note has died away. | 56 |

## DRV-BR · Breath

Folder: [`Synths/SYN-BR_Drelva_Breath`](Synths/SYN-BR_Drelva_Breath) · v0.2

**What it is**
Six oscillators for dark drones that breathe. It grew out of DRV-SW, which stays as it is: one octave lower, a BEAT interval that pulses, more waves and an internal breath in place of the attack. With REL at the top, one trig leaves it sounding for ever; a new trig does not restart it. Two BRs on different tracks never breathe or pulse in step, so they get wider when panned. It certified at 3183 cycles (MKII).

v0.2: knobs in the shared voice order (1 PTCH · 2-3 SCAL KEY · 4 character | 5 brightness · 6 partner · 7 envelope · 8 length); it has no scale, so knobs 2-3 are SPRD and INTV.

| Parameter | What it does | Default |
|---|---|---|
| **PTCH** | Pitch of the centre oscillator, one octave below DRV-SW (about 21 Hz at 0). | 40 |
| **SPRD** | How far the oscillators drift apart, up to 3 %; in BEAT it is the pulse rate, up to 6 Hz. | 45 |
| **INTV** | BEAT (the six a fixed number of Hz apart: the sum pulses), OCT, 5TH, 4TH, CLST (a cluster of 1 and 2 semitones). | 5TH |
| **WAVE** | SAW, PULS, SINE, FOLD (the sum folded back, metallic), XOR (like a ring mod). Inside each zone the exact value is a seed: it picks how oscillators 2 to 6 detune. | SAW |
| **CUT** | Gentle low-pass. | 70 |
| **MOVE** | How much a slow drift (about 12 s) pulls them together and apart. | 64 |
| **BRTH** | A breath that pulls the level and the low-pass down together: 0 off, 1-42 slow (~8 s), 43-84 medium (~5 s), 85-127 fast (~3 s); deeper towards the top of each zone (6 to 17 dB). | 0 |
| **REL** | Release; 127 never falls (drone). The attack is fixed, about 0.4 s. | 100 |

## DRV-WT · Wavetable

Folder: [`Synths/SYN-WT_Wavetable`](Synths/SYN-WT_Wavetable) · v0.8

**What it is**
A wavetable voice for leads, basses and drones. Eight banks of 11 waves, built in the track's memory from harmonic recipes when BANK changes (about 33 ms of silence while it builds); POS morphs from wave to wave. Two oscillators read the same wave, the second one detuned by DTUN. Every wave is made here (`gen/wt04_banks.py`); no data is copied from any module.

**Banks:** VOX (vowels A E I O U), METL (sparse metallic spectra), ADDT (additive formations: odd only, even only, primes, octaves), LFSR (bit patterns from a noise register), CHIP (console voices: pulses, 4-bit triangle and saw), ODSA (the harmonic series under a tilt and a comb, in the manner of the Odessa), VRBS (a folded sine, then square, saw and double saw, in the manner of the Verbos), LQ-P (phase modulation by a damped oscillator B, in the manner of the Loquelic).

v0.5: both oscillators start in phase on every note. Before, with a small DTUN the slow beat between them left each note at a random level (up to 15-23 dB down).

v0.6: knobs in the shared voice order (1 PTCH · 2-3 SCAL KEY · 4 character | 5 brightness · 6 partner · 7 envelope · 8 length); it has no scale, so knobs 2-3 are BANK and POS.

v0.7: PTCH goes to the nearest semitone, so every note is in tune, not only the root and its octaves (on v0.6 some notes were up to 29 cents off).

v0.8: the same notes as v0.7 (checked against it for every possible PTCH value) with fewer cycles: the octave is found without a loop and the semitone from a small table. Certified at 3669 cycles (MKII), v0.7 at 3766.

| Parameter | What it does | Default |
|---|---|---|
| **PTCH** | MD tuning, always on the nearest semitone. | 40 |
| **BANK** | VOX, METL, ADDT, LFSR, CHIP, ODSA, VRBS, LQ-P; 16 values each. | VOX |
| **POS** | Position in the bank: from the first to the last of the 11 waves, always morphing. | 50 |
| **DRFT** | Lets POS wander by itself (two slow triangles, 9 s and 15 s), so a held note keeps changing. | 0 |
| **CUT** | Gentle low-pass; 127 = open. | 127 |
| **DTUN** | Detunes the second oscillator; 0 = one voice. | 40 |
| **ATK** | Attack, about 4 ms to 0.9 s. | 0 |
| **DEC** | 10 ms to 2 s; 127 holds (a drone). | 80 |

---

# Effects

The effects process tracks that come **before** them: a USR machine can hear up to 4 tracks back, so track order matters.

## EFX-EC · Dirty Echo

Folder: [`EFXs/EFX-EC_Dirty_Echo`](EFXs/EFX-EC_Dirty_Echo) · v0.7

**What it is**
Lo-fi echo of one of the tracks before it (TRK). It gives only the repeats; the dry sound still comes from the source track. The longer the time, the darker the repeats: at 1/16 they reach 5 kHz, at 1/4 they stay below 2 kHz.

**Track:** after the sound it repeats (TRK picks 1 to 4 back). A trig on every beat, to measure the tempo.

| Parameter | What it does | Default |
|---|---|---|
| **TIME** | 1/16, 1/8, 3/16, 1/4 of a bar. | 3/16 |
| **FB** | Repeats, up to 1.1. From about 116 they stop dying and keep circling, darker each round; the clip stops them running away. | 64 |
| **LOFI** | Darker and dirtier, from 0 to 16. | 0 |
| **DRIV** | How hard the sound goes into the clip. | 32 |
| **DAMP** | Low-pass inside the feedback: each repeat comes out darker than the last (dub). 0 = off, 127 ≈ 400 Hz. Progressive curve: 42 gentle, 84 medium, 127 darkens almost everything. | 0 |
| **LOW** | High-pass inside the feedback: each repeat loses more lows, so the echo does not muddy the kick and rumble. 0 = off, 127 ≈ 300 Hz. | 0 |
| **FEEL** | STR, STRH, TRI, TRIH, DOT, DOTH. STR, TRI, DOT: TIME straight, triplet (x 2/3) or dotted (x 3/2); for example 1/8 TRI = 1/8T, 1/4 DOT = 3/8. The H zones add HOLD: the echo freezes, no new sound goes in and what is in the ring keeps circling at full level. Each H zone sits next to its feel, so a per-step lock one zone up gives a stutter. | STR |
| **TRK** | Which track it echoes: 1BK (the track just before) to 4BK. | 1BK |

v0.7 puts HOLD and FEEL on one knob and adds TRK. With TRK at 1BK it sounds exactly like v0.6.

## EFX-RV · Dirty Reverb

Folder: [`EFXs/EFX-RV_Dirty_Reverb`](EFXs/EFX-RV_Dirty_Reverb) · v0.7

**What it is**
A small, dark reverb over the four tracks before it, each with its own level. It gives only the reverb; the tracks stay dry. The MD's own reverb is still there for big, clean rooms.

**Track:** after the tracks you want in the reverb. Give it a trig on step 1 after loading the kit, to start it. With DEC and DIRT at max and a lot of signal, the tail stays saturated at full level for about 2 to 3 s before it falls.

| Parameter | What it does | Default |
|---|---|---|
| **L4** | Level of the track four back (the farthest). | 0 |
| **L3** | Level of the track three back. | 0 |
| **L2** | Level of the track two back. | 0 |
| **L1** | Level of the track just before. | 100 |
| **SIZE** | XS, S, M, L, XL. Bigger is a larger, darker room (XS up to 5.5 kHz, XL up to 2.7 kHz). | M |
| **DEC** | Tail length: from half a second to several seconds. | 80 |
| **TONE** | Bipolar. 0 to 63 darkens inside the rings (at 0 the tail darkens and shortens in the highs); 64 is open (no filter); 65 to 127 cuts the lows inside the rings, up to about 350 Hz at 127, for thin dub tails. v0.5: the new 0 to 64 is v0.4's whole range, so old values are halved. | 64 |
| **DIRT** | Saturates the input. | 32 |

v0.6 renames knobs 1 to 4 L4 L3 L2 L1, so L1 is always the track just before (as 1BK on the other effects). The knobs stay in track order, left to right, and the sound is v0.5's.

v0.7: sounds exactly like v0.6 (checked sample for sample in the simulator), with fewer cycles: the values that stay the same for a whole block are read once per block into free registers, and independent register moves ride in parallel with the arithmetic. Certified at 4249 cycles (MKII), v0.6 at 4786.

## EFX-SC · Sidechain

Folder: [`EFXs/EFX-SC_Sidechain`](EFXs/EFX-SC_Sidechain) · v0.3

**What it is**
Ducks the tracks before it on every trig on its own track: put trigs on the kick steps and the pad, stabs or reese "breathe". The source tracks sit at level 0; you hear only the copy that goes through the sidechain (the MD lets a machine hear a track before its level).

**Track:** after the sounds to duck (up to 4 back). Trigs where you want the pump: on the kick, only on the off-beats, or with different DPTH locks per step.

| Parameter | What it does | Default |
|---|---|---|
| **L4** | Level of the track four back (the farthest). | 0 |
| **L3** | Level of the track three back. | 0 |
| **L2** | Level of the track two back. | 0 |
| **L1** | Level of the track just before. | 127 |
| **DPTH** | How far it ducks: nothing (0) to silence (127). | 100 |
| **HOLD** | How long it stays down before coming back, 0 to 100 ms. | 20 |
| **REL** | How long it takes to come back: 20 ms to 1 s, continuous. To hear the pump under a loud kick, 90 to 127. | 100 |
| **CURV** | Shape of the return: 0 gentle (exponential), 127 hard pump (linear). | 32 |

v0.3 renames knobs 1 to 4 L4 L3 L2 L1, as on EFX-RV 0.6. The sound is v0.2's.
## EFX-FG · Groove Filter

Folder: [`EFXs/EFX-FG_Groove_Filter`](EFXs/EFX-FG_Groove_Filter) · v0.1

**What it is**
A resonant filter on one of the tracks before it, opened by an envelope on every trig on its own track: the filter groove is your trigs and locks. The source track sits at level 0.

**Track:** after the sound to filter (TRK picks 1 to 4 back). Trigs where the filter should open; ENV locks give accents.

| Parameter | What it does | Default |
|---|---|---|
| **CUT** | Filter cutoff. | 40 |
| **RES** | Resonance. | 50 |
| **MODE** | LP, BP or HP. | LP |
| **ENV** | How far the envelope moves the cutoff: above 64 opens, below closes. | 96 |
| **ATK** | Envelope rise, 2 to 50 ms. | 0 |
| **DEC** | Envelope fall: 10 ms to 2 s, continuous; 127 holds. | 50 |
| **DRIV** | Input drive, 1x to 4x. | 20 |
| **TRK** | Which track it hears: 1BK to 4BK. | 1BK |

## EFX-CR · Crusher

Folder: [`EFXs/EFX-CR_Crusher`](EFXs/EFX-CR_Crusher) · v0.2

**What it is**
Cuts the bits and the sample rate of one of the tracks before it, with a drive that folds the wave (wavefolder) at high DRIV. The source track stays at level 0. The crushed side is level-compensated: DRIV and BITS barely change the volume (±2 dB).

**Track:** after the sound to crush (TRK picks 1 to 4 back). Trigs on this track fire the envelope (ENV, DEC); with no trigs the effect stays fixed.

| Parameter | What it does | Default |
|---|---|---|
| **TRK** | Which track it hears: 1BK to 4BK. 1BKD to 4BKD add dither: quiet tails fade into grain instead of cutting off. | 1BK |
| **BITS** | 16 down to 2 bits, continuous: an LFO can sweep it. | 64 |
| **RATE** | 44.1 kHz down to 500 Hz. Each held sample lasts ±30 % at random (jitter); at 0 it stays clean. | 40 |
| **DRIV** | 0 to 32: soft clip. Above that the wave folds (up to 8x), brighter and brighter. | 20 |
| **TONE** | Low-pass after the crush. 127 = open. | 110 |
| **MIX** | Dry to crushed. 127 = crushed only. | 127 |
| **ENV** | On each trig it pushes BITS and RATE: above 64 it crushes more on the hit and cleans up; below, it cleans on the hit and crushes back. | 64 |
| **DEC** | Envelope fall: 10 ms to 2 s, continuous; 127 holds. | 50 |

## EFX-CL · Crusher Lite

Folder: [`EFXs/EFX-CL_Crusher_Lite`](EFXs/EFX-CL_Crusher_Lite) · v0.2

**What it is**
EFX-CR without the wavefolder: DRIV is just a 1x to 4x gain into a hard clip, level-compensated. All other parameters are the same as EFX-CR. It costs less DSP: it is certified at 2544 cycles against 3229 for the CR. Pick it in a full kit (with DRV-SI or EFX-RV), or when you do not need the folded sound.

## EFX-RN · Ressonator

Folder: [`EFXs/EFX-RN_Ressonator`](EFXs/EFX-RN_Ressonator) · v0.2

v0.2 adds one instruction so that no branch sits 2 words before the end of a DO loop (DSP56300 Family Manual, A.3.1; found by the MDS 1.1 certifier). The sound and parameters are the same as v0.1.

**What it is**
Three tuned strings that ring with whatever a track before plays: a kick or a hat becomes a note or a chord, and with a long DEC a drone in tune.

| Parameter | What it does | Default |
|---|---|---|
| **PTCH** | Root note. Below 87 Hz a string sounds an octave or more up. | 40 |
| **CHRD** | The three notes: UNIS, OCT, 5TH, 4TH, MIN, MAJ. | 5TH |
| **DEC** | How long the strings ring, 0.16 to 22 s. 127 = HOLD: nothing more goes in and the strings keep what they have. | 90 |
| **DAMP** | How fast the top dies. | 30 |
| **DTUN** | Pulls strings 2 and 3 apart (beating). | 30 |
| **IN** | How hard the source hits the strings. | 64 |
| **MIX** | Dry to wet. | 127 |
| **TRK** | Which track before, 1 to 4 back. | 1BK |

---

# Reference

## Scales (SCAL)

On DRV-AT, DRV-BL and DRV-RS (DRV-ST has no scale since v0.6). With a scale on, PTCH goes to the nearest semitone and from there down to the scale note, counted from KEY. Since DRV-AT v0.8, DRV-BL v0.4, DRV-ST v0.4 and DRV-RS v0.3 the scale code has one more instruction, so that no branch sits 2 words before the end of a DO loop (DSP56300 Family Manual, A.3.1); the sound is the same.

| SCAL | Notes (semitones above KEY) |
|---|---|
| OFF | normal MD tuning |
| CHRO | every semitone |
| MIN | 0 2 3 5 7 8 10 |
| PHRY | 0 1 3 5 7 8 10 |
| HARM | 0 2 3 5 7 8 11 |
| PHRD | 0 1 4 5 7 8 10 |
| DOR | 0 2 3 5 7 9 10 |
| LOC | 0 1 3 5 6 8 10 |
| PENT | 0 3 5 7 10 |
| R5 | 0 7 (root and fifth) |
| DARK | 0 1 7 |

## DRV-SI and DRV-RS pitch

The rumble's own curve: 24.5 × 2^(v/48) Hz. One semitone is 4 values.

| Note | PTCH | Hz |
|---|---|---|
| G0 | 0 | 24.5 |
| D1 | 28 | 36.7 |
| E1 | 36 | 41.2 |
| G1 | 48 | 49.0 |
| A1 | 56 | 55.0 |
| B1 | 64 | 61.7 |
| D2 | 76 | 73.4 |
| E2 | 84 | 82.4 |
| G2 | 96 | 98.0 |
| — | 127 | 153 |

## Other folders

- [`third_party/SMP-G2_mod/`](third_party/SMP-G2_mod): murdenihcam's SMP-G2 0.6 granulator, modified (SMPL with the SMP-PL names, PTCH 64 = original pitch). GPL-3.0, credits in its `NOTICE.md`.

Made by Rafael Cruz, November 2026.
