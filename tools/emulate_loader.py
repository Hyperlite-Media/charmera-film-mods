#!/usr/bin/env python3
"""Run the SD loader (stock update check slot) from a built loader image in unicorn.

Stubs only the five firmware calls the loader should make, at the addresses tools/fwaddrs.py gives
for the image's build. Any other firmware address reached is reported as stray. Scenarios:
  nofile  - open fails: loader must return 0 without other calls
  file    - HACK.BIN present: loader must open, malloc 64 KB, read, close, then jump to the buffer
            with r0 = buffer; the payload is replaced by "mov r0,#0; mov pc,lr" so only the loader
            is tested. Loader must then return 0.
  again   - second call in the same boot: must return 0 at once (ran_once)
Needs: pip install unicorn
Usage: python3 tools/emulate_loader.py charmera_loader.bin
"""
import os
import struct
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fwaddrs  # noqa: E402
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM, UC_HOOK_CODE
from unicorn.arm_const import *

img = open(sys.argv[1], 'rb').read()
build = fwaddrs.identify(img)
if build is None:
    sys.exit('unknown firmware build (see tools/fwaddrs.py)')
A = fwaddrs.BUILDS[build]['addr']
print('firmware build', build)
HEAP, STACK, STOP = 0x400000, 0x510000, 0x600000

mu = Uc(UC_ARCH_ARM, UC_MODE_ARM)
mu.mem_map(0, 0x200000); mu.mem_write(0, img[0x200:0x200 + 0x1B0000])
mu.mem_map(HEAP, 0x100000); mu.mem_map(STACK - 0x10000, 0x10000); mu.mem_map(STOP, 0x1000)
calls, stray, state = [], [], {'file': False}
PAYLOAD = struct.pack('<II', 0xE3A00000, 0xE1A0F00E)  # mov r0,#0 ; mov pc,lr


def reg(r): return mu.reg_read(r)


def cstr(a):
    s = bytes(mu.mem_read(a, 64)); return s.split(b'\0')[0].decode()


def f_open():
    p = cstr(reg(UC_ARM_REG_R0)); calls.append(f'open({p!r}, {reg(UC_ARM_REG_R1)})')
    return 3 if state['file'] and p == 'C:\\HACK.BIN' else 0xFFFFFFFF


def f_malloc():
    calls.append(f'malloc({reg(UC_ARM_REG_R0):#x})'); return HEAP


def f_read():
    fd, buf, n = reg(UC_ARM_REG_R0), reg(UC_ARM_REG_R1), reg(UC_ARM_REG_R2)
    calls.append(f'read({fd}, {buf:#x}, {n:#x})'); mu.mem_write(buf, PAYLOAD); return len(PAYLOAD)


def f_close(): calls.append(f'close({reg(UC_ARM_REG_R0)})'); return 0
def f_free(): calls.append(f'free({reg(UC_ARM_REG_R0):#x})'); return 0


stubs = {A['OPEN']: f_open, A['MALLOC']: f_malloc, A['READ']: f_read, A['CLOSE']: f_close, A['FREE']: f_free}


def hook(uc, addr, size, _):
    if A['LOADER'] <= addr < A['LOADER_END']:
        return
    if addr in stubs:
        uc.reg_write(UC_ARM_REG_R0, stubs[addr]() & 0xFFFFFFFF)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))
    else:
        stray.append(hex(addr)); uc.emu_stop()


def payload_hook(uc, addr, size, _):
    if addr == HEAP:
        calls.append(f'payload entered, r0={reg(UC_ARM_REG_R0):#x}')


mu.hook_add(UC_HOOK_CODE, hook, begin=0, end=0x1FFFFF)
mu.hook_add(UC_HOOK_CODE, payload_hook, begin=HEAP, end=HEAP + 8)
ok = True
for name, has_file, expect in [
        ('nofile', False, ["open('C:\\\\HACK.BIN', 0)"]),
        ('file', True, None), ('again', True, [])]:
    if name == 'file':
        mu.mem_write(A['LOADER'] + 0x90, b'\0\0\0\0')   # reset ran_once (loader.S offset 0x90), as at a fresh boot
    calls.clear(); stray.clear(); state['file'] = has_file
    mu.reg_write(UC_ARM_REG_SP, STACK - 0x100); mu.reg_write(UC_ARM_REG_LR, STOP)
    mu.emu_start(A['LOADER'], STOP, count=10000)
    r0 = reg(UC_ARM_REG_R0)
    print(f'{name:7s} returned r0={r0} calls={calls} stray={stray}')
    if stray or r0 != 0: ok = False
    if name == 'file':
        want = ["open('C:\\\\HACK.BIN', 0)", 'malloc(0x10000)', f'read(3, {HEAP:#x}, 0x10000)', 'close(3)',
                f'payload entered, r0={HEAP:#x}']
        if calls != want: ok = False; print('   expected', want)
    elif expect is not None and calls != expect:
        ok = False; print('   expected', expect)
print('LOADER OK' if ok else 'LOADER CHECK FAILED')
sys.exit(0 if ok else 1)
