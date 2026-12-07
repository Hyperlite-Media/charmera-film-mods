/* Filter presets: retunes the colour filter modes 1-3 (stock: sepia, blue, black & white).
 *
 * Each mode's setter (RAM 0x2d374) loads four immediates and sends them to two image
 * processor commands (0x30000013 then 0x30000014):
 *   r0 = U offset, r1 = V offset   (-128..127; U+ = bluer, V+ = redder)
 *   r2 = U gain,   r3 = V gain     (32 = normal saturation, 0 = grey)
 * This rewrites those immediates in RAM. The second call of mode 3 shares its offsets
 * with mode 0 (both 0), so mode 3 only gets its gains there.
 */
#include "fw.h"
#include "mods.h"

/* Edit these. Values are U offset, V offset, U gain, V gain (gains: 32 = normal saturation;
   FW_GAIN scales them to the build's own normal value). */
#define WARM   -6,  6, 34, 34   /* mode 1 */
#define VIVID   0,  0, 48, 48   /* mode 2 */
#define FADED  -3,  3, 22, 22   /* mode 3 */

struct preset { int u_off, v_off, u_gain, v_gain; };

/* Offsets from the setter (FW_SETTER) of the "mov r3; mov r2; mov r1; mov r0" groups, one per
   command call (the same in every supported build). 0 marks an instruction that is shared and
   left alone. */
static const u32 sites[3][2][4] = {
    { { 0x34, 0x38, 0x3C, 0x40 }, { 0x48, 0x4C, 0x50, 0x54 } },
    { { 0x64, 0x68, 0x6C, 0x70 }, { 0x78, 0x7C, 0x80, 0x84 } },
    { { 0x8C, 0x90, 0x94, 0x98 }, { 0xA0, 0xA4, 0, 0 } },
};

void presets_apply(void)
{
    const struct preset presets[3] = { { WARM }, { VIVID }, { FADED } };
    int mode, call, i, patched = 0, skipped = 0;

    for (mode = 0; mode < 3; mode++) {
        const struct preset *p = &presets[mode];
        int values[4] = { FW_GAIN(p->v_gain), FW_GAIN(p->u_gain), p->v_off, p->u_off };  /* r3, r2, r1, r0 */
        for (call = 0; call < 2; call++) {
            for (i = 0; i < 4; i++) {
                u32 addr = sites[mode][call][i] ? FW_SETTER + sites[mode][call][i] : 0;
                int rd = 3 - i;
                if (!addr) continue;
                if (!is_mov_imm(RAM32(addr), rd)) {
                    log_printf("  skip 0x%05x: unexpected 0x%08x\r\n", addr, RAM32(addr));
                    skipped++;
                    continue;
                }
                RAM32(addr) = arm_mov_imm(rd, values[i]);
                patched++;
            }
        }
        log_printf("  mode %d: U off %d, V off %d,", mode + 1, p->u_off, p->v_off);
        log_printf(" gains %d/%d\r\n", p->u_gain, p->v_gain);
    }
    log_printf("presets: patched %d instructions, skipped %d\r\n", patched, skipped);
}
