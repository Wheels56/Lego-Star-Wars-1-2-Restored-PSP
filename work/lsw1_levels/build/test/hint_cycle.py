"""G11: LSW1 hints run on the PSP's hint system with remapped ids (Negotiations A, level1.scp hint 699 = LSW1's 602):
a player in trigger area "Hint1" (negotiations_a.ai2: centre (-4.49, 0.01, -0.23)) shows it (HintAvailable "699",
SetHint, CurrentHintId), leaving the area cancels it (CurrentHintId == 699 -> CancelHint), coming back shows it again
(not completed). usage: python hint_cycle.py   (LT_PORT selects the worker)"""
import os, struct, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools'))
import check_level_end as C
from door_ray import load
lt = C.lt
HINT_CUR = 0x25c6fc                               # GAME_hint_cur: active hint record (+0 s16 text id), 0 = none
AREA = (-4.49, 0.05, -0.23)


def hint(f):
    r = f.read_u32(HINT_CUR)
    return struct.unpack('<h', f.read(r, 2))[0] if 0x08800000 < r < 0x0c000000 else None


def stay(f, p, frames):
    seen = []
    for k in range(frames // 10):
        f.teleport(*p, hold=0.05); f.wait_frames(10); seen.append(hint(f))
    return seen


if __name__ == '__main__':
    f = C.start(); print('loaded', load(f, 'negotiations_a'), flush=True); f.wait_frames(120)
    a = stay(f, AREA, 120); print('in Hint1:', a, flush=True)
    b = stay(f, (AREA[0] + 3.0, 0.05, AREA[2] - 1.0), 90); print('left it:', b, flush=True)
    c = stay(f, AREA, 120); print('back in Hint1:', c, flush=True)
    ok = 699 in a and b[-1] != 699 and 699 in c
    print('RESULT', 'PASS' if ok else 'FAIL', flush=True)
    __import__('killmine').killmine()
