# gen/: generators, tests and demos

Run everything from the repository root, with `gen` as the first argument: `python gen/wttest.py gen`.
**The `.asm56k` in `usr/` is the truth.** A generator writes it; where there is none, edit the `.asm56k`.
The tests run each machine in the simulator (`tools/dsp56k.py`) and print `ALL OK` when every check passes.

| Machine | Generator | Test | Demo |
|---|---|---|---|
| DRV-SI Sismo Rumble | none | `si8test`, `smoketest` | `rbdemo` |
| DRV-AT Mini Atlantis | none | `ma4test` | `ma4demo` |
| DRV-BL FM Bleeps | none | `spread_test`, `smoketest` | `bldemo` |
| DRV-ER Errant Voice | none | `smoketest` | |
| DRV-ST Dub Stab | none | `st5test` | `synthdemos` |
| DRV-SW Swarm | `gen_sw` | `smoketest` | |
| DRV-BR Breath | `gen_br` | `brtest` | `brdemo1`, `brdemo2`, `brdemo3` |
| DRV-PU Pulso | `gen_pu` | `putest` | `pudemo` |
| DRV-PZ Pizza | `gen_pz` | `pztest` | `pzdemo` |
| DRV-RS Reese | none | `smoketest` | `synthdemos` |
| DRV-NS Noise Riser / DRV-NL Noise Lite | `gen_ns` (`NS_LITE=1` for NL) | `nstest` | `nsdemo` |
| DRV-WT Wavetable (banks in `wt04_banks`) | `gen_wt` | `wttest` | |
| SMP-PL Sample Player | `gen_smp` | `smptest` | `smptest gen <wav>` |
| EFX-EC Dirty Echo | none | `ectest` | `ec4demo` |
| EFX-RV Dirty Reverb | none | `rvtest` | `rvdemo` |
| EFX-SC Sidechain | `gen_sc` | `sctest` | `scdemo` |
| EFX-FG Groove Filter | `gen_fg` | `fgtest` | `fgdemo` |
| EFX-CR Crusher / EFX-CL Crusher Lite | `gen_cr` (`CR_LITE=1` for CL) | `crtest` | `crdemo` |
| EFX-RN Ressonator | `gen_rn` | `rntest` | |
| All decays (DEC law) | `gen_dec` | `dectest` | `decdemo`, `deccompare` |

`ec4test.py` and `swtest.py` compare with old versions that are not in this repository; they stop with a message.
`spread_test.py` also holds the test harness (`T.M`) that the other tests import. `smptest` uses your own sample
bank when you point `SMP_BANCO` at a folder of `NN_name.syx` files, and a synthetic tone otherwise.
