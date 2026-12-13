# Restored features

The LSW1 port follows the original game as closely as possible. This file lists the deliberate exceptions: features whose
parts ship in LSW1 but do not work there, and which this port completes.

## Power droids collect studs (Negotiations, first area)

- **In the original:** the droid's script has a full routine: find a stud, run to it, pick it up, carry it to the recycle
  bin, drop it, start again. The script turns on a "can collect coins" setting, but no code ever reads it, and the check
  for placed studs only lets player-controlled characters through. So the droid runs to a stud and stands on it for good.
  Whether that was a bug or a late cut is not known. This comes from reading LSW1's PS2 code, not from watching a PS2.
- **In this port:** the setting works. A droid takes the silver stud it was heading for and recycles it, one per trip.
  The stud is gone for the player, as the routine implies, so it counts against True Jedi if you wait too long.
- **Scope:** only characters whose script turns the setting on (only these droids). No cost for anything else.
- **Known limit:** after a while a droid can halt, at a stud it cannot reach or against a doorway. Pathfinding, not the
  pickup.
- **Code:** `droid_collect()` in `work/lsw1_levels/src/lsw1_cmds2.c`. To go back to the original behaviour, remove its call in
  `l1a2_goto_collect_c()` and the "somebody else took it" line in `l1c2_located_c()`.

## Show FPS option (all levels, title screen)

- **In the original:** LSW1 has no frame-rate display.
- **In this port:** an addition, not a restoration. The Options menu gets a "Show FPS: On/Off" row below Co-op Input Delay.
  When on, the frame rate is drawn at the bottom right of the screen, updated once a second. It is meant for testing
  on a real PSP, where the frame rate can differ from PPSSPP's.
- **Scope:** Off by default. The setting is stored in a spare byte of the saved option block (old saves read Off).
  Back discards a change and Accept keeps it, like the other rows. The counter costs one clock read per frame while
  off.
- **Code:** `work/lsw1_levels/src/lsw1_fps.c`, with the `opt_extra_*` rows added to `work/net_src/net_delay.c`. To
  remove it, delete `lsw1_fps.c`, `hooks_fps.txt` and `game_syms_fps.txt`; with no extra rows the Options menu is as before.
