# Port to firmware build v012 (OmniVision OV9732 cameras)

**Status: installed and running on one camera** (a Charmera Millennium Edition, 2026-12-03). Every address was mapped and checked statically, the build passes the emulator checks below, and the camera's `HACKLOG.TXT` matched the emulator's prediction.

## Builds
All builds carry the same stamp, `202505201029`, so the stamp can't tell them apart. `tools/fwaddrs.py`
identifies the build in two ways:
- from the SHA-1 of the factory region 0x000000–0x168FFF (`build.py`);
- from one word that differs between builds (the emulators, and the payload itself at start-up).

| Build | Sensor | Factory SHA-1 (0x000000–0x168FFF) | ID word |
|---|---|---|---|
| v008 (v006 / v008_test) | SuperPix SP140A-class | `91499bd3…3e33` | `[0xDE760] = 0x000DA8E5` |
| v012 (2026-01-12) | OmniVision OV9732 | `2cc13517…5fce` | `[0xDEB88] = 0x000DAD0D` |

The ID word is the Thumb target of the firmware's `sprintf` veneer. A `HACK.BIN` built for one
build returns at once on the other, before it calls any firmware code.

## What differs in v012
- **Code below about 0x39f90 is at the same addresses.** This covers the updater and update check
  (0x2117c, 0x21624), the SD mount handler, start-up, photo mode, the live preview, the color setter
  and sound init.
- **0x3a000–0x55000 is rewritten:** this is the sensor driver.
- **Later code moves by +0x37c to +0x428**, for example the file functions, sprintf and the image
  processor commands.
- **RAM variables move by −0x300**, for example the filter mode byte 0x10fc85 → 0x10f985.
- **Sensor config rodata moves by +8.**
- **Flash layout is unchanged:** the firmware plus resources still end at 0x168e99, and the resource
  pack at 0x120000 is byte-identical. So the 0x169000-byte SD update file and the settings-block
  erase work as on v008.
- **Color calibration differs.** In v012 the stock normal mode sends chroma gains 54/54 and 48/48,
  where v008 sends 40/40 and 32/32. The film looks are written for 32 = normal, so on v012 every gain
  is scaled by 48/32 (`FW_GAIN`, `gain_normal` in fwaddrs.py). That factor is an estimate from the
  stock values and has not been judged on photos.

## How the addresses were found
1. **Anchor matching:** windows of 8 instructions are compared, with branch offsets and PC-relative
   load offsets masked. A window counts as an anchor if it is unique in both images, giving 291k
   anchors. Each v008 address maps through its nearest anchor. Every mapped function's first 16 masked
   words were checked to be equal.
2. **Patch sites:**
   - Each plain-instruction site holds the same instruction in v012.
   - Each BL site in v012 branches to the mapped target. Two BL encodings change:
     - capture overlay call: `0xEBFE8228`;
     - tone-table load call: `0xEB00C71B`.
3. **RAM variables:** mapped through the literal pools of the instructions that load them. Every
   variable votes for the same −0x300.
4. **Whole-function equivalence:** each patched function was compared word by word. Every difference
   had to be a branch to the mapped target, a RAM literal moved by −0x300, a mapped code literal, or a
   PC-relative offset. The only real differences are:
   - the v012 color calibration immediates in the setter's mode 0;
   - a small change at the end of the capture set-up function 0x6db50, away from the patched gate.

The one-off matching scripts (`addrmap.py`, `port_v012.py`, `semeq.py`) are not part of this repository; they need both dumps and can be shared on request. `tools/fwaddrs.py` holds their result.

## Emulator checks (done 2026-11-30)
Built with Arm GNU Toolchain 15.2.rel1; the v008 release was built with 9-2019q4. Checks used
unicorn 2.1.4 and the v012 dump `charmera-v012-2026-01-12-clean.bin`.

| Check | Result |
|---|---|
| `build.py` on the v012 dump | recognized as v012. The loader (160/172 bytes) calls open 0xe3270, malloc 0x544, read 0xe32d0, close 0xe2d08 and free 0x560; `LOADER_RESULT` 0x216ac is `mov r0, #0` |
| Install file vs the loader image | differs only in the 12-digit version at 0x218d0 |
| `emulate_updater.py` install, on the factory v012 image | finishes. Writes 0x000000–0x168FFF and the final erase hits 0x170000. Changed sectors: 0x0e000 (JPEG quality), 0x21000 (loader and version), and settings. Photos from 0x180000 are unchanged |
| `emulate_updater.py` restore, on the image after install | finishes. The firmware region is back to factory byte for byte, and photos are unchanged |
| Loader run in unicorn (`tools/emulate_loader.py`): no `HACK.BIN`, `HACK.BIN`, second call | exactly open → malloc(64 KB) → read → close → jump to the buffer with r0 = buffer, then returns 0. With no file it only calls open, and the second call returns at once. No stray firmware calls |
| `emulate.py` start-up with the default `HACK.INI` | same 23 patches as v008, none skipped, at the mapped addresses. The log matches v008 apart from the addresses and the gain factor |
| Setter calls with modes 0, 9 and 11 | same command sequence as v008. Gains are scaled by 48/32 (38 → 57, 30 → 45, 0 → 0) |
| Menu keys (play, up, shutter) | menu opens, exposure changes, menu closes |
| Restore request (factory file on the card) | patches 0x216ac to `mov r0, #1` and applies nothing else |
| Capture border with mode 2 | output byte-identical to v008 |

Emulator change: `emulate.py` now points the image-processor context pointer (`EDGE_CTX_PTR + 0xC`)
at a zeroed fake context. The firmware sets this pointer at run time, and in the v012 image that
slot holds unrelated flash bytes.

RAM note: every variable the mods use lies in 0x10a000–0x152000, where hundreds of code
references agree on −0x300. Above 0x1a0000, some sensor-related variables move differently. For
example, the low-light flag photo mode reads is 0x1a1604 in v012. The mods only pass that pointer
through, as the firmware loads it.

## Camera test (2026-12-03)
One Charmera Millennium Edition, which originally had a blue UI, an OV9732-family sensor and a
624-byte no-EXIF photo header:
- The stock SD updater accepted the install file, and Upgrade ran to 100 %.
- Live view works after the install.
- A photo taken with UltraMax 400 saved at 1440x1080, with the film border and name. Colors
  look plausible on first sight; the gain factor still needs a proper look.
- The PLAY menu changed a setting and saved it to `HACK.INI`, and the next boot read it back.
- `HACKLOG.TXT` matched the emulator line for line. The only differences were run-time values:
  load address 0x2e1398, the click sound id (6) and the stored language. No `skip` lines.
- The install replaces the resource pack too, so a Millennium camera ends up with the standard
  yellow UI and frames. No Millennium dump is public to restore its own look.

## Still open
- **Choosing the build.** Confirm the sensor family before installing: v012 on an SP140A camera
  should freeze live view, as v006/v008 do on OV9732 cameras. The photo header tells them apart.
  In code, v006/v008 photos use a 1,424-byte header with EXIF and v012 photos a 624-byte header
  without.
- **Color factor.** The 48/32 gain factor still needs judging on photos; edit `gain_normal` to
  tune it.
- **Restore.** Keep the v012 restore file and a v012 `HACK.BIN` together, because the restore path
  needs a working `HACK.BIN`.
- **If the payload misbehaves,** delete `HACK.BIN` from the card or boot without a card. With no
  `HACK.BIN`, the loader only calls open and returns.

## Restore on a v012 camera
The restore file must be made from a **v012** image. A v008 restore file would put the wrong sensor
driver on the camera, and live view would freeze.
