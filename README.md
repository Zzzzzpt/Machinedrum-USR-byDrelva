# Machinedrum USR machines by Drelva

![Machinedrum USR by Drelva](docs/banner.jpg)

**What it is**
USR machines made by **Rafael Cruz** for the Elektron Machinedrum SPS-1 MKII ([MDX X20 firmware](https://github.com/jmamma/MDX), version C, no UW needed): synth voices and effects written in DSP56300 assembly, plus the tools to simulate, build and send them and to make kits.

**Where to start**
- **[The machines](usr/README.md)**: what each one is and what every parameter does, synths first and then effects.
- **Manual**: [the manual as a web page](https://zzzzzpt.github.io/Machinedrum-USR-byDrelva/manual_en.html) (English; the same file is [`docs/manual_en.html`](docs/manual_en.html)).
- **Website**: [Machinedrum USR on drelvaaudio.com](https://drelvaaudio.com/kits/machinedrum-usr/), with the other Drelva plugins and hardware.

## The machines at a glance

On the unit the synths are called **DRV-xx**, the sample player **SMP-PL** and the effects **EFX-xx**. Details and parameters are in [`usr/README.md`](usr/README.md).

### Synths

| Machine | Folder | What it is |
|---|---|---|
| **DRV-SI** Sismo Rumble | [`SYN-SI_Drelva_Sismo_Rumble`](usr/Synths/SYN-SI_Drelva_Sismo_Rumble) | rumble that follows the kick: one trig per beat and it plays the 16ths in between, with grooves, grit and pump |
| **DRV-AT** Mini Atlantis | [`SYN-AT_Drelva_MiniAtlantis`](usr/Synths/SYN-AT_Drelva_MiniAtlantis) | SH-101-style voice (saw/pulse, square sub, resonant filter) played with PTCH locks, with scales |
| **DRV-BL** FM Bleeps | [`SYN-BL_Drelva_Bleep_FM`](usr/Synths/SYN-BL_Drelva_Bleep_FM) | two-operator FM, bright attack settling to a sine, with scales |
| **DRV-ER** Errant Voice | [`SYN-ER_Drelva_Errant_Voice`](usr/Synths/SYN-ER_Drelva_Errant_Voice) | the Errant voice: saturated sine and sub, pitch grit and a 4-pole filter kept low on purpose |
| **DRV-ST** Dub Stab | [`SYN-ST_DUB_Stab`](usr/Synths/SYN-ST_DUB_Stab) | four-voice dub chord with sub, 8 voicings, drive and a 24 dB filter; the voices drift like tape |
| **DRV-SW** Swarm | [`SYN-SW_Drelva_Swarm`](usr/Synths/SYN-SW_Drelva_Swarm) | drifting oscillators for pads and drones |
| **DRV-RS** Reese | [`SYN-RS_Reese`](usr/Synths/SYN-RS_Reese) | two detuned saws for bass, with a sine underneath so the low end holds, with scales |
| **DRV-NS** Noise Riser | [`SYN-NS_Noise_Riser`](usr/Synths/SYN-NS_Noise_Riser) | risers, falls, swells and hits that count your trigs and land on the drop |
| **DRV-NL** Noise Lite | [`SYN-NL_Noise_Lite`](usr/Synths/SYN-NL_Noise_Lite) | lighter riser: rise and fall only, less DSP |
| **DRV-PU** Pulso | [`SYN-PU_Pulso`](usr/Synths/SYN-PU_Pulso) | pulse with hard sync, ring mod and PWM, chiptune-style bleeps, with scales |
| **DRV-BR** Breath | [`SYN-BR_Drelva_Breath`](usr/Synths/SYN-BR_Drelva_Breath) | six oscillators for dark drones that breathe |
| **DRV-PZ** Pizza | [`SYN-PZ_Drelva_Pizza`](usr/Synths/SYN-PZ_Drelva_Pizza) | phase modulation into a sine wavefolder, inspired by the Bastl Pizza |
| **SMP-PL** Sample Player | [`SMP-PL_Sample_Player`](usr/Synths/SMP-PL_Sample_Player) | plays the 21 internal samples, original pitch at PTCH 64, with start, random start, loop, attack and reverse, without clicks |
| **DRV-WT** Wavetable | [`SYN-WT_Wavetable`](usr/Synths/SYN-WT_Wavetable) | wavetable voice: 8 banks of 11 waves, morphing, the position can drift by itself; every note on the semitone |

**SMP-PL** and the SMP-G2 mod come generic: SMPL shows the slot numbers 01-21 and every slot plays at full speed. To show your own sample names, see [SMP-PL](usr/README.md#smp-pl--sample-player).

### Effects

| Machine | Folder | What it is |
|---|---|---|
| **EFX-EC** Dirty Echo | [`EFX-EC_Dirty_Echo`](usr/EFXs/EFX-EC_Dirty_Echo) | lo-fi tempo echo of one of the four tracks before |
| **EFX-RV** Dirty Reverb | [`EFX-RV_Dirty_Reverb`](usr/EFXs/EFX-RV_Dirty_Reverb) | small dark reverb over the four tracks before |
| **EFX-SC** Sidechain | [`EFX-SC_Sidechain`](usr/EFXs/EFX-SC_Sidechain) | ducks the four tracks before on every trig |
| **EFX-FG** Groove Filter | [`EFX-FG_Groove_Filter`](usr/EFXs/EFX-FG_Groove_Filter) | resonant filter opened by your trigs |
| **EFX-CR** Crusher | [`EFX-CR_Crusher`](usr/EFXs/EFX-CR_Crusher) | bit and rate crusher with a wavefolder |
| **EFX-CL** Crusher Lite | [`EFX-CL_Crusher_Lite`](usr/EFXs/EFX-CL_Crusher_Lite) | the crusher without the wavefolder |
| **EFX-RN** Ressonator | [`EFX-RN_Ressonator`](usr/EFXs/EFX-RN_Ressonator) | three tuned strings ringing with a track before |

Folders with `Drelva` in the name come from other Drelva projects. The files inside keep their original short names (for example `usr/Synths/SYN-AT_Drelva_MiniAtlantis/syn_ma.asm56k`).

## Install a machine on your Machinedrum

You need the MDX X20 firmware, a MIDI interface connected both ways, **Windows** 10 or 11 and Python 3 (nothing else to install for sending). `tools/usr_send.py` talks to MIDI through Windows itself, so it does not run on macOS or Linux yet. `python tools/mdlink.py ports` lists the port numbers. Each machine folder has the built package next to its source: the `.syx` is what you send (MDS 1.1, certified, with its icon), the `.mds` is the same package for the MDS tools.

1. Close any program that is using the MIDI ports.
2. On the Machinedrum, erase the USR slot you want to use (GLOBAL > FILE > MACHINE MGR) and go back to the kit screen.
3. Send the package to the slot you erased: `python tools/usr_send.py <file>.syx --in <port> --out <port> --slot <1-16>`. Any machine goes into any slot: each `.syx` carries the slot it was built for, and `--slot` moves it.

If the Machinedrum answers NAK 9 "receiver not ready" right after an erase, it is still in a menu. On NAK 12, power-cycle it.

## Build a machine

1. Source: `usr/<category>/<MACHINE>/<name>.asm56k` + `.json`. The `.asm56k` is the truth.
2. Simulate and test: `python gen/<x>test.py gen` (each machine has its own test).
3. Build: `python tools/usr_build.py usr/<category>/<MACHINE>/<name> <clocks> <slot 0-15>`. Clocks ≈ 1.45 × the worst case in the simulation; the packages in this repo carry the cycles measured by the MDS 1.1 certifier instead.

The build and test tools run on any system with Python 3 and `numpy`. Certifying (measured cycles) and the SMP-G2 build use [mds-tools](https://github.com/jmamma/mds-tools), placed next to this folder as `../mds-tools`.

Value texts cannot have spaces (`1BK`, not `1 BK`): the Machinedrum rejects the machine at the end of the transfer. `mdspack.py` refuses them.

## Folders

| Folder | What |
|---|---|
| `usr/` | the machines (source, parameters, built package), by category: `usr/Synths`, `usr/EFXs`; `usr/third_party/` holds the SMP-G2 mod (below) |
| `gen/` | generators (`gen_*.py`), tests (`*test.py`) and demos (`*demo.py`) per machine; [`gen/README.md`](gen/README.md) says which are current |
| `tools/` | assembler (`asm56k.py`), simulator (`dsp56k.py`, `usr_sim.py`), packager (`mdspack.py`), `usr_build.py`, `usr_send.py`, `usr_query.py`, `usr_check.py`, plus MIDI and sample tools |
| `docs/` | the manual (English), served as a web page by GitHub Pages |

## SMP-G2 (modified)

`usr/third_party/SMP-G2_mod/` is **SMP-G2 0.6 (E12 GRANULAR) by murdenihcam**, from [murdenihcam-usr-machines](https://github.com/murdenihcam/murdenihcam-usr-machines), modified by Rafael Cruz: SMPL is a 0-127 knob with the SMP-PL sample names, and PTCH 64 is the original pitch on every slot. All credit for the granular engine goes to murdenihcam. The untouched original is in `original/`; what changed is listed in its [`NOTICE.md`](usr/third_party/SMP-G2_mod/NOTICE.md).

## Licence

GPL-3.0-or-later (see [`LICENSE`](LICENSE)). You may use, change and share these machines; if you share a changed version, share its source under the same licence and keep the credits.

Made by Rafael Cruz. SMP-G2 by murdenihcam, modified by Rafael Cruz.
