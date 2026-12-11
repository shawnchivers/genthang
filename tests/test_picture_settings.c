#include <assert.h>
#include <stdio.h>
#include <strings.h>
#include "../firmware/picorv32.h"

static uint32_t display_reg, applied_video;
static char screen[28][33];

static volatile uint32_t *display_write(void) {
    unsigned col = (display_reg >> 16) & 255;
    unsigned row = (display_reg >> 8) & 255;
    if (!(display_reg >> 24) && col < 32 && row < 28)
        screen[row][col] = display_reg & 255;
    if ((display_reg >> 16) == 0x0301)
        applied_video = display_reg & 0xFFFF;
    return &display_reg;
}

#undef reg_textdisp
#define reg_textdisp (*display_write())
#define main firmware_main
#include "../firmware/firmware.c"
#undef main

static char config[2048];
static unsigned config_size, config_pos;
static bool short_write;

int sd_init(void) { return 0; }

// ROM loading: "/rom.md" reads rom_image instead of the config file
static char rom_image[2048];
static uint32_t last_ctrl;
void core_ctrl(uint32_t ctrl) { last_ctrl = ctrl; }
void core_data(uint32_t data) { (void)data; }
int uart_printf(const char *fmt, ...) { (void)fmt; return 0; }

FRESULT f_open(FIL *fp, const TCHAR *path, BYTE mode) {
    (void)fp;
    if (strcmp(path, "/rom.md") == 0) {
        memcpy(config, rom_image, sizeof rom_image);
        config_size = sizeof rom_image;
        config_pos = 0;
        return FR_OK;
    }
    assert(strcmp(path, CFG_PATH) == 0);
    config_pos = 0;
    if (mode & FA_CREATE_ALWAYS) config_size = 0;
    return FR_OK;
}

FRESULT f_close(FIL *fp) {
    (void)fp;
    return FR_OK;
}

FRESULT f_read(FIL *fp, void *buff, UINT count, UINT *read_count) {
    (void)fp;
    *read_count = count < config_size - config_pos ? count : config_size - config_pos;
    memcpy(buff, config + config_pos, *read_count);
    config_pos += *read_count;
    return FR_OK;
}

FRESULT f_write(FIL *fp, const void *buff, UINT count, UINT *write_count) {
    (void)fp;
    *write_count = short_write && count ? count - 1 : count;
    assert(config_pos + *write_count <= sizeof config);
    memcpy(config + config_pos, buff, *write_count);
    config_pos += *write_count;
    config_size = config_pos;
    return FR_OK;
}

static unsigned saved_slots;
FRESULT f_stat(const TCHAR *path, FILINFO *info) {
    memset(info, 0, sizeof *info);
    if (saved_slots && strcmp(path, "/games/Test game.md") == 0)
        return FR_OK;
    for (unsigned slot = 0; slot < 4; slot++) {
        char expected[] = "/games/Test game.ss0";
        expected[sizeof expected - 2] = '0' + slot;
        if ((saved_slots & (1u << slot)) && strcmp(path, expected) == 0) {
            info->fsize = SS_FILE_SIZE;
            return FR_OK;
        }
    }
    return FR_NO_FILE;
}

static void reset_options(void) {
    scanlines = blend = dvi = lcd = color_mode = picture_dim = region_mode = 0;
    cur_rom[0] = 0;
}

static void load_config(const char *value) {
    strcpy(config, value);
    config_size = strlen(value);
    reset_options();
    load_options();
}

int main(void) {
    const char *rom = "/games/Test game.md";
    strcpy(cur_rom, rom);
    for (unsigned slot = 0; slot < 4; slot++) {
        char path[128], expected[] = "/games/Test game.ss0";
        state_slot = slot;
        expected[sizeof expected - 2] = '0' + slot;
        state_path(path);
        assert(strcmp(path, expected) == 0);
    }
    state_slot = 0;
    saved_slots = 1u << 3;
    assert(!saved_state_available());
    assert(any_saved_state_available());
    assert(state_slot == 0);
    game_loaded = false;
    draw_options(0);
    display_write();
    assert(opt_items[0] == OPT_RESTORE && opt_items[1] == OPT_SLOT);
    assert(strncmp(screen[opt_rows[1]] + 5, "Save slot: 1/4 (Empty)", 21) == 0);
    state_slot = 3;
    assert(saved_state_available());
    draw_options(0);
    display_write();
    assert(strncmp(screen[opt_rows[1]] + 5, "Save slot: 4/4 (Saved)", 21) == 0);
    game_loaded = true;
    draw_options(0);
    display_write();
    assert(opt_items[1] == OPT_SLOT && opt_items[2] == OPT_SAVE && opt_items[3] == OPT_LOAD);
    assert(strncmp(screen[opt_rows[2]] + 5, "Save state", 10) == 0);
    assert(opt_rows[nopt - 1] < STATUS_ROW);
    game_loaded = false;
    saved_slots = state_slot = 0;
    has_picture = true;
    for (int scan = 0; scan < 3; scan++)
    for (int bl = 0; bl < 3; bl++)
    for (int output = 0; output < 2; output++)
    for (int display = 0; display < 2; display++)
    for (int mode = 0; mode < 4; mode++)
    for (int dimming = 0; dimming < 4; dimming++) {
        scanlines = scan;
        blend = bl;
        dvi = output;
        lcd = display;
        color_mode = mode;
        picture_dim = dimming;
        strcpy(cur_rom, rom);
        save_options();
        assert(config_size == 8 + strlen(rom) + 1);
        assert(config[4] == '0' + mode && config[5] == '0' + dimming && config[7] == '\n');
        reset_options();
        load_options();
        assert(scanlines == scan && blend == bl && dvi == output && lcd == display);
        assert(color_mode == mode && picture_dim == dimming);
        assert(strcmp(cur_rom, rom) == 0);
        assert(applied_video == (unsigned)(scan | bl << 2 | output << 4 |
                                          (display == 1 ? 1 << 5 : 0) |
                                          dimming << 8));
    }

    static const char *const labels[] = {"Display: TV", "Display: 4:3 LCD"};
    for (int display = 0; display < 2; display++) {
        lcd = display;
        draw_options(0);
        display_write();
        bool shown = false;
        for (int i = 0; i < nopt; i++)
            if (opt_items[i] == OPT_DISPLAY) {
                const char *row = screen[opt_rows[i]] + 3;
                size_t n = strlen(labels[display]);
                assert(strncmp(row, labels[display], n) == 0);
                for (const char *t = row + n; *t && t < screen[opt_rows[i]] + 32; t++)
                    assert(*t == ' ');          // "TV" has nothing after it
                shown = true;
            }
        assert(shown);
    }
    // Removed display values (2 = TV 1080i, 3 = the short-lived integer-scale option) and
    // unknown ones load as TV, never set bits 6/7, and are rewritten as TV.
    for (const char *old = "234x"; *old; old++) {
        char cfg[] = "000200\n/a.md\n";
        cfg[3] = *old;
        load_config(cfg);
        display_write();
        assert(lcd == 0 && applied_video == 0 && strcmp(cur_rom, "/a.md") == 0);
        save_options();
        assert(config[3] == '0');
    }

    load_config("21\n/a.md\n");
    assert(scanlines == 2 && blend == 1 && !dvi && !lcd && !color_mode && !picture_dim);
    assert(strcmp(cur_rom, "/a.md") == 0);
    load_config("121\n/a.md\n");
    assert(scanlines == 1 && blend == 2 && dvi && !lcd && !color_mode && !picture_dim);
    assert(strcmp(cur_rom, "/a.md") == 0);
    load_config("1211\n/a.md\n");
    assert(dvi && lcd && !color_mode && !picture_dim);
    assert(strcmp(cur_rom, "/a.md") == 0);
    load_config("000033\n/a.md\n");
    assert(color_mode == 3 && picture_dim == 3 && strcmp(cur_rom, "/a.md") == 0);
    load_config("0000x9\n");
    assert(!color_mode && !picture_dim);
    load_config("000000\n");
    assert(!cur_rom[0]);
    load_config("00\nx\n");
    assert(strcmp(cur_rom, "x") == 0);
    load_config("00\n");
    assert(!cur_rom[0]);

    game_loaded = true;
    for (int mode = 0; mode < 4; mode++)
    for (int dimming = 0; dimming < 4; dimming++) {
        color_mode = mode;
        picture_dim = dimming;
        draw_options(0);
        display_write();
        assert(nopt <= PAGESIZE && nopt <= OPT_COUNT);
        for (int i = 0; i < nopt; i++) assert(opt_items[i] != OPT_COLOR);
        for (int i = 0; i < nopt; i++) {
            assert(opt_rows[i] < STATUS_ROW);
            if (opt_items[i] == OPT_DIM)
                assert(strncmp(screen[opt_rows[i]] + 3, "Brightness: ", 12) == 0);
        }
    }
    game_loaded = false;
    draw_options(0);
    assert(nopt == 8);

    // Builds without GT_PICTURE (DB9): no menu entries and no colour/brightness bits,
    // but the saved values survive for a card moved between builds.
    has_picture = false;
    color_mode = 2;
    picture_dim = 3;
    apply_options();
    display_write();
    assert(applied_video == 0);
    draw_options(0);
    assert(nopt == 7);
    for (int i = 0; i < nopt; i++)
        assert(opt_items[i] != OPT_COLOR && opt_items[i] != OPT_DIM);
    game_loaded = true;
    draw_options(0);
    for (int i = 0; i < nopt; i++)
        assert(opt_items[i] != OPT_COLOR && opt_items[i] != OPT_DIM);
    game_loaded = false;
    strcpy(cur_rom, rom);
    save_options();
    reset_options();
    load_options();
    assert(color_mode == 2 && picture_dim == 3 && applied_video == 0);

    for (int adaptive_off = 0; adaptive_off < 2; adaptive_off++)
    for (int core_switch_off = 0; core_switch_off < 2; core_switch_off++) {
        no_adaptive = adaptive_off;
        no_core_switch = core_switch_off;
        load_config("020000\n/a.md\n");
        assert(blend == (adaptive_off ? 1 : 2));
        assert(applied_video == (unsigned)(blend << 2));
        draw_options(0);
        display_write();
        assert(nopt == 7 - core_switch_off);
        bool found_core = false;
        for (int i = 0; i < nopt; i++) {
            if (opt_items[i] == OPT_CORES) found_core = true;
            if (opt_items[i] == OPT_BLEND)
                assert(strncmp(screen[opt_rows[i]] + 3,
                               adaptive_off ? "Composite blend: ON" : "Composite blend: ADAPTIVE",
                               adaptive_off ? 19 : 25) == 0);
        }
        assert(found_core == !core_switch_off);
        save_options();
        assert(config[1] == (adaptive_off ? '1' : '2'));
        load_config("210000\n/a.md\n");
        assert(scanlines == 2 && blend == 1 && applied_video == (2 | 1 << 2));
        load_config("000000\n");
        assert(blend == 0 && applied_video == 0);
    }
    no_adaptive = no_core_switch = false;
    has_picture = true;

    // Cartridge quirks: serial at $183 selects bits 15:9 of the finishing load write
    {
        static const struct { const char *serial; unsigned bits; } cases[] = {
            {"T-35036 ", Q_FMBUSY}, {"G-4034  ", Q_FMBUSY}, {"T-44016 ", Q_FMBUSY},
            {"T-113016", Q_NORAM},  {"T-81406 ", Q_SRAM},   {"T-081276", Q_SRAM},
            {" GM 0000", Q_SRAM00}, {"T-12046 ", Q_EEPROM}, {"T-68?\?\?-", Q_SCHAN},
            {"T-89016 ", Q_FIFO},   {"MK-1079 ", 0},        {"T-3503  ", 0},
        };
        for (unsigned i = 0; i < sizeof cases / sizeof cases[0]; i++) {
            memset(rom_image, 0, sizeof rom_image);
            memcpy(rom_image + 0x180, "GM ", 3);
            memcpy(rom_image + 0x183, cases[i].serial, 8);
            rom_image[0x1B0] = (i & 1) ? 'R' : 0;   // backup RAM flag stays independent
            rom_image[0x1B1] = (i & 1) ? 'A' : 0;
            assert(load_rom("/rom.md", sizeof rom_image) == 0);
            assert(last_ctrl == ((i & 1 ? 0x100u : 0) | cases[i].bits << 9));
        }
        assert(Q_JAPAN << 9 == 1u << 16);          // all quirks fit bits 16:9
        // Header region at $1F0: Japan-only cartridges get the Japanese console bit (16)
        static const struct { const char *region; bool japan; } regions[] = {
            {"J  ", true},  {"JUE", false}, {"JU ", false}, {"U  ", false}, {"E  ", false},
            {"JE ", true},  {"UJ ", false}, {"1  ", true},  {"5  ", false}, {"4  ", false},
            {"B  ", true},  {"D  ", false}, {"8  ", false}, {"   ", false}, {"\0\0\0", false},
        };
        for (unsigned i = 0; i < sizeof regions / sizeof regions[0]; i++) {
            memset(rom_image, 0, sizeof rom_image);
            memcpy(rom_image + 0x180, "GM ", 3);
            memcpy(rom_image + 0x183, "T-3503  ", 8);
            memcpy(rom_image + 0x1F0, regions[i].region, 3);
            assert(load_rom("/rom.md", sizeof rom_image) == 0);
            if (last_ctrl != (regions[i].japan ? 1u << 16 : 0)) {
                printf("region '%.3s': ctrl %x\n", regions[i].region, last_ctrl);
                assert(0);
            }
        }
        for (int mode = 0; mode < 3; mode++) {
            region_mode = mode;
            strcpy(cur_rom, "/rom.md");
            save_options();
            reset_options();
            load_options();
            assert(region_mode == mode && strcmp(cur_rom, "/rom.md") == 0);
            for (unsigned i = 0; i < sizeof regions / sizeof regions[0]; i++) {
                memcpy(rom_image + 0x1F0, regions[i].region, 3);
                assert(load_rom("/rom.md", sizeof rom_image) == 0);
                bool expected = mode == 2 || (mode == 0 && regions[i].japan);
                assert(last_ctrl == (expected ? 1u << 16 : 0));
                assert(loaded_japan == expected);
            }
        }
        region_mode = 0;
    }
    for (int playing = 0; playing < 2; playing++)
    for (int picture = 0; picture < 2; picture++)
    for (int switching = 0; switching < 2; switching++) {
        game_loaded = playing;
        has_picture = picture;
        no_core_switch = switching;
        draw_options(0);
        display_write();
        for (int i = 0; i < nopt; i++) {
            assert(opt_rows[i] >= LIST_ROW && opt_rows[i] < STATUS_ROW);
            if (i) {
                bool gap = opt_items[i] == OPT_REGION || opt_items[i] == OPT_DISPLAY ||
                           opt_items[i] == OPT_OUTPUT;
                assert(opt_rows[i] == opt_rows[i - 1] + 1 + gap);
                if (gap)
                    for (int col = 0; col < 32; col++)
                        assert(screen[opt_rows[i] - 1][col] == ' ');
            }
            if (opt_items[i] == OPT_REGION && playing)
                assert(strncmp(screen[opt_rows[i]] + 3, "Region: AUTO (USA)", 18) == 0);
        }
    }
    game_loaded = true;
    region_mode = 2;
    loaded_japan = false;
    draw_options(0);
    display_write();
    assert(strncmp(screen[STATUS_ROW] + 1, "Reset game to apply region", 26) == 0);
    loaded_ctrl = 0x100 | Q_FMBUSY << 9;
    apply_region();
    assert(loaded_japan && last_ctrl == (0x100 | (Q_FMBUSY | Q_JAPAN) << 9));
    region_mode = 1;
    apply_region();
    assert(!loaded_japan && last_ctrl == (0x100 | Q_FMBUSY << 9));
    load_config("0000009\n/a.md\n");
    assert(region_mode == 0 && strcmp(cur_rom, "/a.md") == 0);
    cart_japan = true;
    for (int mode = 0; mode < 3; mode++) {
        static const char *const labels[] = {
            "Region: AUTO (JAPAN)", "Region: USA", "Region: JAPAN"
        };
        region_mode = mode;
        draw_options(0);
        display_write();
        for (int i = 0; i < nopt; i++)
            if (opt_items[i] == OPT_REGION)
                assert(strncmp(screen[opt_rows[i]] + 3, labels[mode], strlen(labels[mode])) == 0);
    }
    config_size = 0;

    short_write = true;
    save_options();
    display_write();
    assert(strncmp(screen[STATUS_ROW] + 1, "Cannot save settings", 20) == 0);
    puts("Picture settings: round trips, legacy files, register packing, menu, non-picture builds and cartridge quirks passed");
    return 0;
}
