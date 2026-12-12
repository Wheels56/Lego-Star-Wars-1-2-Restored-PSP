/* lsw1_area_ch7.c - area code of LSW1's own Darth Maul (304-308), Count Dooku (311-312) and Darth Vader (316-318).
 *
 * LSW2 has the same three levels (29-31), but without minikits and with other studs, fights and looks; the Diner played those
 * until these were added. TT ported LSW1's area code for LSW2 and left out its sounds: TT's functions are used as they are
 * (game_syms_ch7.txt), the sounds come from LSW1's code (addresses at each function). LSW1's slot +0x1c only tells its disc
 * loader which area comes next and has no use here. */
#include "lsw1_area.h"

extern void TT_maul_a_start(u8 *), TT_maul_a_init(void), TT_maul_a_frame(void), TT_maul_a_hud(void);
extern void TT_maul_b_start(u8 *), TT_maul_b_frame(void), TT_maul_f_start(u8 *), TT_maul_f_frame(u8 *), TT_maul_f_hud(void);
extern void TT_dooku_c_init(u8 *), TT_dooku_c_hud(void), TT_force_glow(u32 *);
extern u32 TT_dooku_force[3];
extern void TT_vader_a_start(u8 *), TT_vader_a_init(u8 *), TT_vader_a_frame(u8 *), TT_vader_a_hud(void), TT_vader_b_init(void);
extern void TT_vader_c_start(u8 *), TT_vader_c_init(void), TT_vader_c_frame(u8 *), TT_vader_c_hud(void);
extern void GAMEL1S_sfx(const char *name, float *pos);           /* 0x9c9fc */
extern float *GAMEL1S_special_pos(u32 *h);                       /* 0x15c50 */

typedef u32 handle[3];
#define PLAYS(a) ((a) && (*(volatile u32 *)((a) + 0x50) & 1))
#define TIME(a)  (*(volatile float *)((a) + 0x4c))
static u8 *anim(u32 *h) { return h[1] || h[2] ? GAMEL1_special_anim(h) : 0; }
static void sfx(const char *name, u32 *h) { if (h[1] || h[2]) GAMEL1S_sfx(name, GAMEL1S_special_pos(h)); }
static void find(u8 *area, u32 *h, const char *name) { GAMEL1_special_obj(*(u8 *volatile *)(area + 0x144), h, name, 1); }
static u32 *handle_of(u8 *special) { return (u32 *)(special + 0xc); }
static int late(u8 *a, float t) { return a && TIME(a) >= t; }
static int past_start(u8 *a) { return a && TIME(a) > 1.0f; }

/* ---- Maul_A (304; LSW1 45): the hangar. LSW1 0x2437b8 start, 0x243948 frame, 0x254a58 hud */
enum { RACK_R, RACK_L, SF_3B, SF_3C, DOOR_L, DOOR_R, MA_N };
static handle ma[MA_N]; static u8 *ma_sf1;
static u8 ma_rack[2], ma_power, ma_hover, ma_door[2], ma_left, ma_sf1_went, ma_sf1_hover;
void lsw1_a304_start(u8 *area)
{
    static const char *const n[MA_N] = { "right_droid_rack_b", "left_droid_rack_b", "starfighter_3b", "starfighter_3c", "door_left6", "door_right6" };
    int i;
    TT_maul_a_start(area);
    for (i = 0; i < MA_N; i++) find(area, ma[i], n[i]);
    ma_sf1 = GAMEL1_special_find(area, "starfighter_1", 0);
    ma_rack[0] = ma_rack[1] = ma_power = ma_hover = ma_door[0] = ma_door[1] = ma_left = ma_sf1_went = ma_sf1_hover = 0;
}
/* LSW1 area (re)start switch 0x23ac70, Maul_A case 0x2537f8 (every load and restart; TT's own case is keyed to LSW2's
 * Maul_A, so l1maul_a needs it here): gizmo chains 1 and 5 at step 10 when script variable MaulOnTheRun (0x3608a4, found
 * by the start 0x2437b8) is not 0, else at step 0; chains 6 and 7 at step 10. 0x291ea0(area, chain, step, 1) = PSP 0x188c9c. */
extern void GAMEW_gizmo_state(u8 *area, s32 set, s32 state, s32 mode);
void lsw1_a304_init(u8 *area)
{
    u8 *v = GAMEL1_var_get(GAMEL1_var_ctx, "MaulOnTheRun", 0);
    s32 st = (v && L1_VAR(v) != 0.0f) ? 10 : 0;
    TT_maul_a_init();
    GAMEW_gizmo_state(area, 1, st, 1); GAMEW_gizmo_state(area, 5, st, 1);
    GAMEW_gizmo_state(area, 6, 10, 1); GAMEW_gizmo_state(area, 7, 10, 1);
}
void lsw1_a304_frame(u8 *area)
{
    static const char *const door_sfx[2] = { "Ep1_7_BigDoubleDoor", "Ep1_7_BiDoubleDoor" };
    u8 *a; int i, on[2];
    (void)area; TT_maul_a_frame();
    for (i = 0; i < 2; i++) {
        a = anim(ma[i]);
        if (PLAYS(a) && late(a, 80.0f) && !ma_rack[i]) { ma_rack[i] = 1; sfx("Ep1_7_BDroidPlatf", ma[i]); }
    }
    a = anim(ma[SF_3B]);
    if (PLAYS(a)) {
        if (!ma_power) { ma_power = 1; sfx("Ep1_7_SFPowerUp", ma[SF_3B]); }
        if (late(a, 24.0f)) ma_hover = 1;
    }
    if (ma_hover) sfx("Ep1_7_SFHoverLp", ma[SF_3B]);
    for (i = 0; i < 2; i++) {
        a = anim(ma[DOOR_L + i]); on[i] = PLAYS(a) != 0;
        if (on[i] && !ma_door[i]) { ma_door[i] = 1; sfx(door_sfx[i], ma[DOOR_L + i]); }
    }
    if (ma_door[0] && ma_door[1] && !on[0] && !on[1] && !ma_left) { ma_left = 1; ma_hover = 0; sfx("Ep1_7_SFTakeOff", ma[SF_3C]); }
    if (ma_sf1) {
        a = anim(handle_of(ma_sf1));
        if (a && !PLAYS(a) && past_start(a)) ma_sf1_went = 1;
        if (a && !PLAYS(a) && ma_sf1_went) ma_sf1_hover = 1;
        if (ma_sf1_hover) sfx("Ep1_7_SFHoverLp", handle_of(ma_sf1));
    }
}
void lsw1_a304_hud(void) { TT_maul_a_hud(); }

/* ---- Maul_B (305; LSW1 46): ten platforms reveal a minikit. 0x243f08 start, 0x254b00 frame */
void lsw1_a305_start(u8 *area) { TT_maul_b_start(area); }
void lsw1_a305_frame(u8 *area) { (void)area; TT_maul_b_frame(); }

/* ---- Maul_D (306; LSW1 47): the rising platform's sound. 0x254ca8 start, 0x2445c8 frame */
static handle md_from, md_path; static u8 md_rose;
void lsw1_a306_start(u8 *area) { find(area, md_from, "path_1a"); find(area, md_path, "path_1b"); md_rose = 0; }
void lsw1_a306_frame(u8 *area)
{
    (void)area;
    if (!md_rose && PLAYS(anim(md_path))) { md_rose = 1; sfx("Ep1_7_FloatPlatRise", md_from); }
}

/* ---- Maul_E (307; LSW1 48): the laser gates hum until both of a gate's pots are gone. 0x2446a8 start, 0x2447d0 frame */
static u8 *me_pot[8], me_gate[4];
void lsw1_a307_start(u8 *area)
{
    static const char *const n[8] = { "pot_shot", "pot_shot8", "pot_shot1", "pot_shot9", "pot_shot2", "pot_shot10", "pot_shot3", "pot_shot11" };
    int i;
    for (i = 0; i < 8; i++) me_pot[i] = GAMEL1_special_find(area, n[i], 0);
    for (i = 0; i < 4; i++) me_gate[i] = 1;
}
#define GONE(p) ((p) && (*(volatile u16 *)((p) + 0x20) & 1))
void lsw1_a307_frame(u8 *area)
{
    int i;
    (void)area;
    for (i = 0; i < 4; i++) {
        if (GONE(me_pot[2 * i]) && GONE(me_pot[2 * i + 1])) me_gate[i] = 0;
        if (me_gate[i] && me_pot[2 * i]) sfx("Ep1_7_RedLaserGateLp", handle_of(me_pot[2 * i]));
    }
}

/* ---- Maul_F (308; LSW1 49): the fight. 0x244000 start, 0x244178 frame, 0x254bc0 hud */
static u8 *mf_bend[3]; static handle mf_form[3]; static u8 mf_bent, mf_formed;
void lsw1_a308_start(u8 *area)
{
    static const char *const c[3] = { "form_pipe_1_c_1", "form_pipe_2_c_1", "form_pipe_3_c_1" }, *const b[3] = { "form_pipe_1_b_1", "form_pipe_2_b_1", "form_pipe_3_b_1" };
    int i;
    TT_maul_f_start(area);
    for (i = 0; i < 3; i++) { mf_bend[i] = GAMEL1_special_find(area, c[i], 0); find(area, mf_form[i], b[i]); }
    mf_bent = mf_formed = 0;
}
void lsw1_a308_frame(u8 *area)
{
    u8 *a; int i, bit;
    TT_maul_f_frame(area);
    for (i = 0, bit = 1; i < 3; i++, bit <<= 1) {
        a = mf_bend[i] ? anim(handle_of(mf_bend[i])) : 0;
        if (a) {
            if (!PLAYS(a)) { if (!past_start(a)) mf_bent &= (u8)~bit; }
            else if (!(mf_bent & bit)) { mf_bent |= (u8)bit; sfx("Ep1_7_SteamPipeBend", handle_of(mf_bend[i])); }
        }
        a = anim(mf_form[i]);
        if (a) {
            if (PLAYS(a)) sfx("LegoForm", mf_form[i]);
            else if (past_start(a) && !(mf_formed & bit)) { mf_formed |= (u8)bit; sfx("LegoClicks", mf_form[i]); }
        }
    }
}
void lsw1_a308_hud(void) { TT_maul_f_hud(); }

/* ---- Dooku_C (312; LSW1 81): beaten -> the outro area (story) or the level's end. 0x2554f8 init, 0x24ae20 frame, 0x255598 hud */
static l1_boss dc;
void lsw1_a312_init(u8 *area) { TT_dooku_c_init(area); l1_boss_start(&dc, L1_DOOKU); }
void lsw1_a312_frame(u8 *area)
{
    (void)area;
    if (l1_boss_beaten(&dc, 0.0f)) l1_end_area(313);
    TT_force_glow(TT_dooku_force);
}
void lsw1_a312_hud(void) { TT_dooku_c_hud(); }

/* ---- Vader_A (316; LSW1 112): the collapsing control room. 0x256148, 0x256200, 0x24d1f8, 0x256250 */
void lsw1_a316_start(u8 *area) { TT_vader_a_start(area); }
void lsw1_a316_init(u8 *area) { TT_vader_a_init(area); }
void lsw1_a316_frame(u8 *area) { TT_vader_a_frame(area); }
void lsw1_a316_hud(void) { TT_vader_a_hud(); }

/* ---- Vader_B (317; LSW1 113): script variable VaderBComplete -> Vader_C. 0x2562a8 init, 0x2562e0 frame */
static u8 *vb_done;
void lsw1_a317_init(u8 *area) { (void)area; TT_vader_b_init(); vb_done = GAMEL1_var_get(GAMEL1_var_ctx, "VaderBComplete", 0); }
void lsw1_a317_frame(u8 *area) { (void)area; if (L1_VAR(vb_done) == 1.0f) GAMEL1_goto_area(318); }

/* ---- Vader_C (318; LSW1 114): the rocks and the last fight. 0x24d588, 0x256348, 0x24d6e0, 0x256358 */
/* The ending is in LSW1's damage function 0x25bcc0 (PSP twin 0x137694 has no such case), at the death of its victim:
 * area Vader_C (0x72), script variable FinalFight == 1 (the duel: Obi-Wan against the party member Anakin), killer none or
 * a player (+0x200 bit 39) -> story: rock1..rock11 hidden, cut 0x5a ep3_darthvader_outro2 when obiwankenobi_ep3 (type
 * 0x61) killed anakin_jedi (0x5b), else 0x59 outro1 (which goes on to outro2, then l1vader_status); free play: next area
 * 0x73 (the status). The killer is the last hit's attacker (l1c2_hit_pre, the 0x137ecc wrap inside 0x137694: s4).
 * LSW1 also sets 0x345d90 = 1 there; on the PSP that is the area restart request, so it is left out. */
extern volatile u32 lsw1_hit_victim, lsw1_hit_by;
extern void GAMEL1S_special_show(u32 *h, u32 on);              /* 0x15f78 */
#define L1C_OBI_EP3 69                                          /* the type in game: LSW2 id of obiwankenobi_ep3 (chars_lsw1.json) */
#define L1C_ANAKIN_JEDI 91                                       /* LSW2 id of anakin_jedi */
#define CHAR_TYPE(c) (*(volatile s16 *)((u8 *)(c) + 0xf22))
static u8 vc_end; static u8 *vc_ff;
void lsw1_a318_start(u8 *area) { TT_vader_c_start(area); vc_end = 0; vc_ff = 0; lsw1_hit_victim = lsw1_hit_by = 0; }
void lsw1_a318_init(u8 *area) { (void)area; TT_vader_c_init(); vc_end = 0; lsw1_hit_victim = lsw1_hit_by = 0; }
void lsw1_a318_frame(u8 *area)
{
    int k;
    TT_vader_c_frame(area);
    if (vc_end) return;
    if (!vc_ff) vc_ff = GAMEL1_var_get(GAMEL1_var_ctx, "FinalFight", 0);
    if (L1_VAR(vc_ff) != 1.0f) return;
    for (k = 0; k < 2; k++) {
        u8 *v = GAMEL1_players[k], *by;
        if (!v) continue;
        if (!L1_CHAR_DEAD(v)) {           /* a hit that did not kill is not the killer of a later death (LSW1 decides in the hit) */
            if ((u32)v == lsw1_hit_victim) lsw1_hit_victim = lsw1_hit_by = 0;
            continue;
        }
        by = (u32)v == lsw1_hit_victim ? (u8 *)lsw1_hit_by : 0;
        if (by && by != GAMEL1_players[0] && by != GAMEL1_players[1]) continue;   /* killed by no player: LSW1 goes on as usual */
        vc_end = 1;
        if (GAME_freeplay) { GAMEL1_level_end(area); return; }
        {
            int i; char nm[8] = "rock"; u32 h[3];
            for (i = 1; i < 12; i++) {
                nm[4] = (char)(i < 10 ? '0' + i : '1'); nm[5] = (char)(i < 10 ? 0 : '0' + i - 10); nm[6] = 0;
                h[0] = h[1] = h[2] = 0;
                GAMEL1_special_obj(*(u8 *volatile *)(area + 0x144), h, nm, 1);
                if (h[0]) GAMEL1S_special_show(h, 0);
            }
        }
        GAMEL1_play_cut(0, area, by && CHAR_TYPE(by) == L1C_OBI_EP3 && CHAR_TYPE(v) == L1C_ANAKIN_JEDI
                        ? "ep3_darthvader_outro2" : "ep3_darthvader_outro1");
        return;
    }
}
void lsw1_a318_hud(void) { TT_vader_c_hud(); }
