"""import before check_level_end.start(): puts the clean (0 %) save back on the test memory stick; tests that unlock things save them."""
import os, shutil
def _savedata():
    import sys
    R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', '..')
    if sys.platform == 'darwin': return os.path.join(R, 'work', 'testgame', '_memstick', os.environ.get('LT_PORT', '45011'), 'PSP', 'SAVEDATA')
    return os.path.join(R, 'PPSSPP', 'memstick', 'PSP', 'SAVEDATA')
H = os.path.dirname(os.path.abspath(__file__)); N = 'ULUS10155USER  0'
A = os.path.join(H, 'save_backup', N); B = os.path.join(_savedata(), N)
if os.path.isdir(A):
    os.makedirs(B, exist_ok=True)
    for n in os.listdir(A): shutil.copy2(os.path.join(A, n), os.path.join(B, n))
else:                   # no backup (fresh Mac checkout): no save at all is the clean state
    shutil.rmtree(B, ignore_errors=True)
# NO_SAVE=1: no save at all (a real first start); the folder is set aside as `_aside` and put back by the caller
if os.environ.get('NO_SAVE') == '1' and os.path.isdir(B): shutil.rmtree(B + '_aside', ignore_errors=True); os.rename(B, B + '_aside')
