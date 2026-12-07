"""Firmware addresses for each supported Charmera build (RAM addresses; file offset = RAM + 0x200).

This table is the single source of truth: build.py, build_payload.py (which turns it into a C
header for the mods) and the emulators all read it.

Builds (all carry the version stamp 202505201029, so the stamp cannot tell them apart):
  v008  JH5408 v006/v008_test, SuperPix SP140A-class sensor; the build the mods were written and
        tested on.
  v012  JH5408 v012 (compiled 2026-01-12), OmniVision OV9732 sensor. Ported by mapping every
        v008 address with masked-instruction matching and checking each patched function for
        equivalence (see docs/PORTING_V012.md). Installed and working on one camera (2026-12-03).
"""
import hashlib
import struct

HDR = 0x200
FIRMWARE_END = 0x169000          # firmware + resources, both builds (resource pack is identical)

BUILDS = {
    "v008": {
        "sha1": "91499bd3bff3acde053cb8c8255a73cdeb6e3d33",   # file 0x000000-0x168FFF
        # word that differs between builds: the sprintf veneer's Thumb target
        "id": (0xDE760, 0x000DA8E5),
        # chroma gain the stock "normal" mode sends with the second color command;
        # film looks are written for 32 = normal
        "gain_normal": 32,
        "addr": {
            # firmware functions
            "OPEN": 0xE2E48, "READ": 0xE2EA8, "WRITE": 0xE3130, "CLOSE": 0xE28E0, "LSEEK": 0xE2D80,
            "FSTAT": 0xE2A54, "FINDFIRST": 0xE297C, "CHDIR": 0xE27CC, "MKDIR": 0xE2DEC,
            "SPRINTF": 0xDE758, "DELAY": 0x90170, "TICKS": 0x90344, "MALLOC": 0x544, "FREE": 0x560,
            "RECEIVE": 0x25A44, "CDSP_COLOR_A": 0x645E4, "CDSP_COLOR_B": 0x64644,
            "SET_WB": 0x6493C, "EDGE_SEND": 0x648E4, "EDGE_HW": 0x9A050, "EDGE_UPDATE": 0x66698,
            "GAMMA_LOAD": 0x98758, "SET_EV": 0x64768, "STOCK_OVERLAY": 0xED08,
            "EV_GETTER": 0x1F4CC, "WB_GETTER": 0x1FB9C, "FILTER_ICON": 0x21BAC,
            # RAM data
            "MODE_BYTE": 0x10FC85, "SETTINGS": 0x11089C, "EDGE_CTX_PTR": 0x1492DC,
            "PHOTO_PATH": 0x10B568, "CARD_STATE": 0x110DC4, "SOUND_TABLE": 0x110344,
            "DIRENT": 0x110C54, "EDGE_CONFIG": 0xF5ACC,
            # patch sites
            "SETTER": 0x2D374, "EV_READ_CALL": 0x1D084, "WB_READ_CALL": 0x1D08C,
            "EDGE_INIT_CALL": 0x64A58, "CAPTURE_OVERLAY_CALL": 0x6E0E4,
            "FLASH_READ_1": 0x1DF58, "FLASH_READ_2": 0x1DEFC, "GAMMA_LOAD_CALL": 0x66B8C,
            "MODE_CLAMP_DOWN": 0x1DCA0, "MODE_CLAMP_UP": 0x1DD34, "CAPTURE_FRAME_GATE": 0xED1C,
            "CAPTURE_TWOTONE_GATE_1": 0x6DC1C, "CAPTURE_TWOTONE_GATE_2": 0x6E0B0,
            "PREVIEW_TWOTONE_GATE": 0x160F0, "PREVIEW_FRAME_LDRB": 0x1605C,
            "PREVIEW_FRAME_GATE": 0x16060, "FILTER_ICON_CALL": 0x1DCC4, "RECEIVE_CALL": 0x1D614,
            "SOUND_CLICK_STORE": 0x1E250, "SOUND_POWEROFF_STORE": 0x1E268,
            "SOUND_SHUTTER_STORE": 0x1E280, "NEXT_STATE_LITERAL": 0x6514,
            "LOADER": 0x21624, "LOADER_END": 0x216D0, "LOADER_RESULT": 0x216AC,
            # stock updater and what it calls (emulate_updater.py)
            "UPGRADE": 0x2117C, "UPD_FINISHED": 0x30F08, "FLASH_ERASE64K": 0x1B20,
            "FLASH_PROGRAM": 0x1AEC, "FLASH_READ": 0x119C,
            "UPD_NOP_1": 0x208F0, "UPD_NOP_2": 0x2FF88, "UPD_NOP_3": 0x8FC80, "UPD_NOP_4": 0x30B60,
            "UPD_NOP_5": 0x30CF4, "UPD_NOP_6": 0x284B4, "LED": 0x30E00,
        },
        # expected words at the BL patch sites (they encode PC-relative offsets)
        "words": {
            "EV_READ_CALL": 0xEB000910, "WB_READ_CALL": 0xEB000AC2, "EDGE_INIT_CALL": 0xEBFFFFA1,
            "CAPTURE_OVERLAY_CALL": 0xEBFE8307, "GAMMA_LOAD_CALL": 0xEB00C6F1,
            "FILTER_ICON_CALL": 0xEB000FB8, "RECEIVE_CALL": 0xEB00210A,
        },
    },
}

# v012: code below 0x39f90 is at the same address; later code moves (+0x37c ... +0x428);
# RAM variables move by -0x300; rodata near 0xf5000 by +8.
_V012_MOVED = {
    "OPEN": 0xE3270, "READ": 0xE32D0, "WRITE": 0xE3558, "CLOSE": 0xE2D08, "LSEEK": 0xE31A8,
    "FSTAT": 0xE2E7C, "FINDFIRST": 0xE2DA4, "CHDIR": 0xE2BF4, "MKDIR": 0xE3214,
    "SPRINTF": 0xDEB80, "DELAY": 0x90598, "TICKS": 0x9076C,
    "CDSP_COLOR_A": 0x64964, "CDSP_COLOR_B": 0x649C4, "SET_WB": 0x64CBC, "EDGE_SEND": 0x64C64,
    "EDGE_HW": 0x9A478, "EDGE_UPDATE": 0x66A18, "GAMMA_LOAD": 0x98B80, "SET_EV": 0x64AE8,
    "MODE_BYTE": 0x10F985, "SETTINGS": 0x11059C, "EDGE_CTX_PTR": 0x148FDC,
    "PHOTO_PATH": 0x10B268, "CARD_STATE": 0x110AC4, "SOUND_TABLE": 0x110044,
    "DIRENT": 0x110954, "EDGE_CONFIG": 0xF5AD4,
    "EDGE_INIT_CALL": 0x64DD8, "CAPTURE_OVERLAY_CALL": 0x6E460, "GAMMA_LOAD_CALL": 0x66F0C,
    "CAPTURE_TWOTONE_GATE_1": 0x6DFA0, "CAPTURE_TWOTONE_GATE_2": 0x6E42C,
    "UPD_NOP_3": 0x900A8,
}
BUILDS["v012"] = {
    "sha1": "2cc13517f5b88d3253f5cde7b5fcde9e43df5fce",
    "id": (0xDEB88, 0x000DAD0D),
    "gain_normal": 48,
    "addr": {**BUILDS["v008"]["addr"], **_V012_MOVED},
    "words": {**BUILDS["v008"]["words"],
              "CAPTURE_OVERLAY_CALL": 0xEBFE8228, "GAMMA_LOAD_CALL": 0xEB00C71B},
}


def identify(image, offset=HDR):
    """Return the build name of a flash image (offset=0x200) or RAM image (offset=0), or None.

    Uses the id word, so it also works on images the loader has been added to."""
    for name, b in BUILDS.items():
        at, word = b["id"]
        if len(image) >= at + offset + 4 and struct.unpack_from("<I", image, at + offset)[0] == word:
            return name
    return None


def identify_factory(image):
    """Return the build whose factory firmware region (0x000000-0x168FFF) this is, or None."""
    h = hashlib.sha1(image[:FIRMWARE_END]).hexdigest()
    return next((n for n, b in BUILDS.items() if b["sha1"] == h), None)


def c_header(name):
    """C header text with FW_<NAME> defines for one build."""
    b = BUILDS[name]
    lines = [f"/* Generated by build_payload.py from tools/fwaddrs.py for build {name}. */",
             "#ifndef FW_ADDRS_H", "#define FW_ADDRS_H",
             f'#define FW_BUILD_NAME "{name}"',
             f"#define FW_ID_ADDR 0x{b['id'][0]:X}u", f"#define FW_ID_WORD 0x{b['id'][1]:08X}u",
             f"#define FW_GAIN_NORMAL {b['gain_normal']}"]
    lines += [f"#define FW_{k} 0x{v:X}u" for k, v in sorted(b["addr"].items())]
    lines += [f"#define FW_WORD_{k} 0x{v:08X}u" for k, v in sorted(b["words"].items())]
    lines.append("#endif")
    return "\n".join(lines) + "\n"
