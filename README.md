⚠️ Note: This patch is 100% vibecoded ⚠️

# Street Fighter Zero 2 Dash - QOL improvements patch

A quality-of-life patch for **Street Fighter Zero 2 Dash / Alpha 2 Gold** on the
**Sega Saturn**, as found on **Street Fighter Collection (Japan), Disc 2**
(T-1223G, V1.001). It makes button mapping fully flexible, including L and R,
removes menu friction for long versus sessions, and adds an optional loading
cache for the 4 MB RAM cartridge. Tested on a real Saturn and in the Ymir
emulator.

Current version: **v18**

## Changes

### Button config (OPTION and pause menu)
- BUTTON CONFIG has 12 action rows: LP, MP, HP, LK, MK, HK, PUNCH×2, KICK×2,
  PUNCH×3, KICK×3, C.COMBO and TAUNT. (The original button config in this port was horrendous when players used any controllers other than the original ones. This change should make it much easier, as one does not have to remember what buttons from their Xbox/PlayStation controllers/hitboxes match which Saturn buttons)
- To assign a row, put the cursor on it and press any of X, Y, Z, A, B, C,
  **L or R**. If another row already uses that button, the two rows swap.
- To clear a row, hold **RIGHT** for about 1 second. (This behavior is based on how contemporary fighters clear bindings)
- The same screen is used in the pause menu.
- The original labels ORICOM and CHOHATSU now read **C.COMBO** (custom combo)
  and **TAUNT**.

### ARCADE and VERSUS
- There are no MODE (MANUAL/AUTO) or SPEED prompts. Players always use MANUAL,
  and game speed comes from OPTION → SPEED. (No one is using auto mode anyway, and if you do, you should stop. The speed prompt on character select was removed, so speed is now set only in the OPTION menu. This prevents accidental selection of normal mode, which nobody uses anyway)
- In VERSUS, the VS / handicap screen is skipped (the default handicap is
  used), and the game goes straight from character select to stage select.
  (No one is using handicap, so I removed it)
  **Both players** can move the stage cursor and confirm.

### Character select
- The colour is chosen by the **attack** assigned to the button you press, as
  on the arcade machine. L and R pick colours too when they hold attacks.
  Buttons without an attack no longer confirm. (This change was made to make it easier to play for people used to playing Alpha 2 on Fightcade)

### OPTION
- SPEED (formerly TURBO) has the values NORMAL, NORMAL+, NORMAL++, TURBO,
  TURBO+, TURBO++, TURBO+++ and TURBO++++. TURBO is the default and matches
  the arcade's turbo speed. (These other speeds are mostly left for laughs, but I changed their indicators from star icons to these names, so it is always clear which one you should use for regular play)
- The S-COMBO entry is removed, and BUTTON CONFIG takes its place. (S-COMBO is an option that is useful only in auto-mode, which has been removed anyway. New placement of button config seems easier to spot to new players)
- The names of TIME LIMIT, ROUNDS, DAMAGE and SPEED turn **red** when their
  values differ from the factory default. (This change makes it easier to see whether any setting was changed by accident)

### Other
- The logo movie at boot is skipped. (There is another instance of the Capcom logo being displayed later, so it's not a big loss, and it saves time as this video could not be skipped)
- Rolento's stage: the standing barrels read **B-2137** instead of B-2157.
  This is a small easter egg.

### 4 MB RAM cartridge loading cache (optional)
If a **4 MB RAM cartridge** is inserted, files read from the disc are kept in
the cartridge and reused:
- At boot, the character select data is preloaded, so boot takes a little
  longer.
- Character select, your own character, common effects and the most recently
  used stages and opponents load from the cartridge instead of the disc. (This change was made with prolonged sessions of arcade mode or versus mode in mind. It makes the character select, and next games with the same characters load faster)
- New opponents and stages still have to be read from the disc the first time.
- Music streams and movies are not cached.

Without the cartridge, the game loads normally. In Ymir, insert the 4 MB
cartridge manually and untick *"Automatically switch to recommended
cartridges"*. Otherwise Ymir runs this game without the cartridge. (No idea how to change this default behavior in ymir emulator, let me know if you know how)

## How to apply

You need your own copy of Street Fighter Collection Disc 2 as a Redump-style
BIN/CUE. Only **Track 1** changes. Track 2 and the .cue file stay as they
are.

The original Track 1 must match:

| File | Size | CRC32 | MD5 | SHA-1 |
|---|---|---|---|---|
| `Street Fighter Collection (Japan) (Disc 2) (Track 1).bin` | 474668880 | `DD17EE68` | `823ff944fd3f4046f56f569b1bae62c8` | `1973e90df13af0997140df9b92079a6f0b2ada45` |

1. Make a copy of the whole game folder. Keep the original untouched.
2. Apply `patch/Street Fighter Collection (Japan) (Disc 2) (Track 1) - QOL v18.bps`
   to `Street Fighter Collection (Japan) (Disc 2) (Track 1).bin` in the copy,
   using one of:
   - [Rom Patcher JS](https://www.marcrobledo.com/RomPatcher.js/) (in a browser),
   - [Floating IPS (Flips)](https://github.com/Alcaro/Flips),
   - the script in this repository (Python 3, no extra packages):
     `python tools/bps.py apply "<original Track 1.bin>" "<patch.bps>" "<output Track 1.bin>"`
3. Save the result under the original file name so the .cue still finds it.
   Load the .cue in an emulator, or put the folder on an ODE or burn it to a
   CD-R.

The patched Track 1 should be: CRC32 `414D2682`, MD5
`1053a89d8d02a412fc418d081773eef3`, SHA-1
`891e54012cf6c17f6f3f1b03a549c34a197c1c3e`.

BPS checks the CRC32 of the input, so a wrong or modified track is refused
instead of being patched incorrectly.

## Bugs and feedback

Please open an [issue](../../issues) if something does not work as described.
Say whether you played on real hardware (which ODE or CD-R, and whether a
RAM cartridge was inserted) or in an emulator (which one and which version),
and what you did right before the problem.

## Source

- `src/make_patch_vN.py`: the patch builder for each version, with the
  changed addresses in the docstrings. Later versions import earlier ones.
  Rebuild the release with
  `python src/make_patch_v18.py "<original Track 1.bin>" "<output Track 1.bin>"`.
  The output is byte-identical to the released patch. The builder also writes
  the patched game files into `src/`.
- `src/sim_v*.py`: SH-2 simulation tests run on the new code during
  development. `src/extract_all.py` extracts the disc files that some of them
  read.
- `tools/`: helpers used during development: ISO9660 listing and extraction,
  an SH-2 disassembler (`shdis.py`, needs `pip install capstone`), an SH-2
  assembler and simulator, cross-reference search, and the BPS tool.

No game data is included in this repository.

## Disclaimer

This is an unofficial fan patch. It is not affiliated with or endorsed by
Capcom or Sega. Street Fighter is a trademark of Capcom.
