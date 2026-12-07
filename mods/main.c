/* HACK.BIN entry: reads HACK.INI, applies each enabled mod, writes HACKLOG.TXT. */
#include "fw.h"
#include "mods.h"

int main(u32 base)
{
    /* A payload built for another firmware build would call the wrong addresses: do nothing,
       not even log (log_printf goes through the firmware's sprintf). */
    if (!FW_IS_TARGET()) return 0;
    log_printf("Charmera mods (%s build), loaded at 0x%08x\r\n", (u32)FW_BUILD_NAME, base);
    /* Factory restore requested: apply nothing and write nothing. The updater ends in a plain
       power-off that never flushes the file system, which would leave a log file damaged. */
    if (restore_apply()) return 0;
    cfg_load();
    if (cfg_int("film_modes", 0)) film_apply();      /* replaces the presets */
    else if (cfg_int("presets", 1)) presets_apply();
    sounds_apply();
    boot_apply();
    language_apply();
    keys_apply();
    log_flush();
    return 0;
}
