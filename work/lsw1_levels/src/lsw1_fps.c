/* lsw1_fps.c - "Show FPS: On/Off" in the Options menu and the frame counter it switches on.
 * (A deliberate addition, listed in RESTORED_FEATURES.md: LSW1 has no FPS display.)
 *
 * Option: spare byte +12 of the game's 13-byte saved option block (live 0x36e890, Options-menu edit copy 0x36ef54;
 * old saves read 0 = Off). The row is added through net_delay.c's opt_extra_* rows, so the menu reads
 * Music, Co-op Input Delay, Show FPS, Accept/Back. The game's own 13-byte compare / commit / save covers the byte.
 *
 * Counter: wrap 0x00143f18 (post), the HUD draw's call of the menu draw 0xc308c, which runs once per frame in levels,
 * the hub and the pause menu (not during crawls and cut-scenes). Frames are counted against the network clock helper
 * (ms from sceKernelGetSystemTime) and the rate is redrawn every second as "NN FPS" at the bottom right, with the
 * menu text routine 0xc76a8 (text, font, r, g, b, alpha; x, y, z, four scales). Screen y runs from +1 (top) to
 * -1 (bottom); text is centred on x.
 *
 * lsw1_fps_overlay_extra() is a weak hook for other on-screen debug text drawn in the same place (none by default). */
#include "bh.h"
#include "bh_abi.h"

extern volatile u8  GAMEFPS_opt;            /* 0x0036e890 saved option byte +12 */
extern volatile u8  GAMEFPS_opt_edit;       /* 0x0036ef54 Options-menu edit copy */
extern volatile u32 GAMEFPS_font;           /* 0x0025ba50 gp-0x6e18 menu font */
extern volatile float GAMEFPS_wscale;       /* 0x0025ba44 gp-0x6e24 menu text width factor */
extern unsigned char *GAME_txt_on, *GAME_txt_off;          /* 0x0036fab0 / 0x0036fab4 "On" / "Off" */
extern void GAME_menu_add_item(void *menu, const char *text, u32 alpha);   /* 0x000c2e24 */
extern u32  GAME_menu_sfx(const char *name);                /* 0x0009bf08 */
extern u32  GAME_net_time_ms(void);                         /* 0x000f25d0 */
void GAMEFPS_text(void);                                    /* 0x000c76a8 game ABI: through bh_call */

void lsw1_fps_overlay_extra(void) __attribute__((weak));

static bh_args A;
static bh_ret  R;

void lsw1_fps_text(const char *s, float x, float y, float scale, u32 r, u32 g, u32 b)
{
    A.i[0] = (u32)s; A.i[1] = GAMEFPS_font; A.i[2] = r; A.i[3] = g; A.i[4] = b; A.i[5] = 0x80;
    A.f[0] = x; A.f[1] = y; A.f[2] = 1.0f;
    A.f[3] = GAMEFPS_wscale * scale; A.f[4] = scale; A.f[5] = scale; A.f[6] = scale;
    bh_call((void *)GAMEFPS_text, &A, &R);
}

char *lsw1_fps_put_int(char *d, int v)
{
    char t[12];
    int n = 0;
    if (v < 0) { *d++ = '-'; v = -v; }
    do { t[n++] = (char)('0' + v % 10); v /= 10; } while (v && n < 11);
    while (n) *d++ = t[--n];
    *d = 0;
    return d;
}

static char *put_str(char *d, const char *s, char *end)
{
    while (s && *s && d < end - 1) *d++ = *s++;
    *d = 0;
    return d;
}

/* ---- Options row (net_delay.c opt_extra_*) */
static char row[32];

int opt_extra_rows(void) { return 1; }

void opt_extra_draw(void *menu, u32 alpha)
{
    char *p = put_str(row, "Show FPS: ", row + sizeof row);
    put_str(p, (const char *)(GAMEFPS_opt_edit ? GAME_txt_on : GAME_txt_off), row + sizeof row);
    GAME_menu_add_item(menu, row, alpha);
}

void opt_extra_select(void *menu, u32 k)
{
    if (k != 0) return;
    GAMEFPS_opt_edit = (u8)!GAMEFPS_opt_edit;
    *(volatile u32 *)((char *)menu + 0x50) = GAME_menu_sfx("MenuSelect");
}

/* ---- counter */
static u32 t0, frames;
static int fps = -1;

void lsw1_fps_post(u32 *regs)
{
    u32 now = GAME_net_time_ms();
    (void)regs;
    frames++;
    if (!t0) t0 = now;
    if (now - t0 >= 1000) {
        fps = (int)((frames * 1000 + (now - t0) / 2) / (now - t0));
        frames = 0;
        t0 = now;
    }
    if (GAMEFPS_opt && fps >= 0) {
        static char s[16];
        char *p = lsw1_fps_put_int(s, fps);
        put_str(p, " FPS", s + sizeof s);
        lsw1_fps_text(s, 0.62f, -0.9f, 0.5f, 0xff, 0xff, 0x40);
    }
    if (lsw1_fps_overlay_extra) lsw1_fps_overlay_extra();
}
