"""The render lock lent while a Lambda final's picture renders in the cloud (job F3, 2026-11-27; off by default).

runs/_remotion_render.lock is a folder holding owner.txt: a final, a span render or X's span chain makes it (mkdir)
before its local work and removes it after. A Lambda final (tools/video_round.py final, AIDV_FINAL_LAMBDA=1) held it
for its whole run, though its picture renders on AWS: N27's final r1 held it 29 minutes. With
AIDV_LAMBDA_LOCK_LIGHT=1:

  * cmd_final stamps the lock it took with a token (a `token: ...` line in owner.txt) and passes the token to
    pipeline.edit.final_remotion in AIDV_RENDER_LOCK_TOKEN;
  * render_lambda lends the lock (removes it, owner.txt kept in memory) once final_lambda.mjs has bundled the site
    and starts uploading it, so another job's local work can run while S3 and Lambda work;
  * it takes the lock back (re-made with the same owner.txt and token, a `lent:` line added) as soon as node exits,
    before anything local runs again (the re-tag, the mix, the checks, a local fallback render);
  * cmd_final removes the lock at the end only when owner.txt still carries its token, so a final that died while
    the lock was lent never removes another job's lock.

Nothing is lent unless the switch is on, the token is in the environment and the lock on disk carries it. The
re-take polls every 0.05 s, ahead of the jobs' final_fastlock.py wrappers (0.3 s) and X's span chain (about a
second after it frees it): the lent final was first in line, so it gets the lock back first, unless another job took
it while it was lent. It writes owner.txt (with the token) the moment it has made the folder, then checks the RAM
floor (psutil's available memory; 30 s grace for a render ending, else the lock given back and looked for again).
A re-take not made in RETAKE_CAP_S, RAM-short passes included, ends the final with a clear error; cmd_final gives
the final step that much more time.

Removal is checked, never assumed (R108 review, research/qs2027/F3/review/REVIEW_fable.md): on Windows
shutil.rmtree(ignore_errors=True) does nothing while another process has owner.txt open, so remove() deletes the
file, then the folder, retrying, and says whether the folder went. While the folder exists nobody else can make it,
so a folder this process failed to remove is still its own."""
import os
import shutil
import time
import uuid
from pathlib import Path

from pipeline.config import ROOT

LOCK = ROOT / "runs" / "_remotion_render.lock"
OLD_LOCK = Path(os.environ.get("TEMP") or Path.home() / "AppData" / "Local" / "Temp") / "aidv_render.lock"
LIGHT_ENV = "AIDV_LAMBDA_LOCK_LIGHT"
TOKEN_ENV = "AIDV_RENDER_LOCK_TOKEN"
RETAKE_CAP_S = 120 * 60         # a local final is 17 to 35 min, one that fell back from Lambda up to ~55 (N25 r2,
                                # 2026-11-27): one other job's whole run while lent, with room
LAMBDA_RAM_GB = 4               # tools/video_round.py FINAL_RAM_GB_LAMBDA: the floor a Lambda final's lock needs
POLL_S = 0.3                    # the fastlock wrappers' poll
RETAKE_POLL_S = 0.05            # the lent final's: it was first in the queue, so it takes the lock back first
RAM_GRACE_S = 30
REMOVE_TRIES, REMOVE_PAUSE_S = 25, 0.2   # 5 s of retries for a handle another process holds open on owner.txt


def light_on():
    return os.environ.get(LIGHT_ENV) == "1"


def new_token():
    return f"{os.getpid()}-{uuid.uuid4().hex[:12]}"


def owner_text(lock=LOCK):
    try:
        return (Path(lock) / "owner.txt").read_text(encoding="utf-8")
    except OSError:
        return None


def token_of(text):
    for line in (text or "").splitlines():
        if line.startswith("token: "):
            return line[len("token: "):].strip()
    return None


def holds(token, lock=LOCK):
    """True when the lock exists and its owner.txt carries this token."""
    return bool(token) and token_of(owner_text(lock)) == token


def write_owner(text, lock=LOCK):
    (Path(lock) / "owner.txt").write_text(text, encoding="utf-8")


def stamp(token, lock=LOCK):
    """Add the token to the owner.txt of a lock this process has just taken (cmd_final, after take_lock)."""
    text = owner_text(lock) or ""
    if token_of(text) != token:
        write_owner(text + ("" if text.endswith("\n") or not text else "\n") + f"token: {token}\n", lock)


def remove(lock=LOCK, tries=REMOVE_TRIES, pause=REMOVE_PAUSE_S, sleep=time.sleep):
    """Remove a lock folder THIS process holds: its files, then the folder, retried while another process has a
    handle open. True when the folder is gone, False when it is still there (still this process's: nobody else can
    make it while it exists). Never call it on a lock that may be another job's."""
    lock = Path(lock)
    for i in range(tries):
        try:
            for x in lock.iterdir():
                shutil.rmtree(x) if x.is_dir() else x.unlink()
            lock.rmdir()
            return True
        except FileNotFoundError:
            if not lock.exists():
                return True
        except OSError:
            pass
        if i < tries - 1:
            sleep(pause)
    return not lock.exists()


def release(token, lock=LOCK):
    """Remove the lock only if it carries this token. True when removed; False when it wasn't ours (or was gone), or
    when it couldn't be removed (it then still carries the token: said by the caller)."""
    if not holds(token, lock):
        return False
    if remove(lock):
        return True
    if Path(lock).exists() and not holds(token, lock):     # emptied but not removed: put the token back on it
        try:
            write_owner(f"token: {token}\n(removal failed {time.strftime('%H:%M:%S')}: a handle held open)\n", lock)
        except OSError:
            pass
    return False


def free_gb():
    """Available memory in GB (psutil; standby cache counted, as the fastlock wrappers read it)."""
    import psutil
    return psutil.virtual_memory().available / 1e9   # GB as the fastlock wrappers and X's run_span.sh read it


class Lender:
    """One render_lambda call's lending of the lock: lend() once the bundle is made, retake() when node exits."""

    def __init__(self, token, say=print, lock=LOCK, old_lock=OLD_LOCK, ram_gb=LAMBDA_RAM_GB, free=None,
                 cap_s=RETAKE_CAP_S, sleep=time.sleep, now=time.time):
        self.token, self.say, self.lock, self.old_lock = token, say, Path(lock), Path(old_lock)
        self.ram_gb, self.cap_s, self.sleep, self.now = ram_gb, cap_s, sleep, now
        self.free = free or (lambda: free_gb())     # looked up when called (a test's stub reaches it)
        self.saved, self._lent, self.lent_at, self.back_at, self.waited_s = None, False, None, None, None

    @classmethod
    def from_env(cls, say=print, lock=None, old_lock=None, **kw):
        """A Lender when AIDV_LAMBDA_LOCK_LIGHT=1, a token is set and the lock on disk carries it; else None."""
        token = os.environ.get(TOKEN_ENV)
        if not light_on() or not token:
            return None
        lock, old_lock = Path(lock or LOCK), Path(old_lock or OLD_LOCK)
        if not holds(token, lock):
            say(f"render lock: AIDV_LAMBDA_LOCK_LIGHT=1 but {lock} doesn't carry this final's token: nothing lent")
            return None
        return cls(token, say, lock=lock, old_lock=old_lock, **kw)

    @property
    def lent(self):
        return self._lent and self.back_at is None

    def lend(self):
        """Remove the lock, keeping its owner.txt to write back. Only once, only while it carries the token, and only
        when the folder really went: a removal that fails keeps the lock (owner.txt put back) and returns False, to be
        tried again on node's next line."""
        if self._lent:
            return False
        text = owner_text(self.lock)                 # read once: the text kept is the text checked
        if token_of(text) != self.token:
            return False
        if not remove(self.lock, tries=10, sleep=self.sleep):
            if self.lock.exists() and not holds(self.token, self.lock):
                try:
                    write_owner(text, self.lock)
                except OSError:
                    pass
            self.say("render lock: could not lend it (a handle held open on it): kept, tried again on the next line")
            return False
        self.saved, self._lent, self.lent_at = text, True, self.now()
        self.say(f"render lock lent at {time.strftime('%H:%M:%S')} while Lambda renders (AIDV_LAMBDA_LOCK_LIGHT=1)")
        return True

    def _take(self):
        """One try at making the lock: True when made, owner.txt (with the token) written and the RAM floor met."""
        try:
            self.lock.mkdir()
        except OSError:                              # FileExistsError, or PermissionError on a delete-pending folder
            return False
        try:
            write_owner(self.saved, self.lock)       # the token on disk at once: a kill from here leaves a lock
            for _ in range(RAM_GRACE_S):             # cmd_final's release_lock(token) removes
                if self.free() >= self.ram_gb:
                    return True
                self.sleep(1)
        except BaseException:
            remove(self.lock, sleep=self.sleep)
            raise
        if remove(self.lock, sleep=self.sleep):      # RAM still short: give it back, look again in 10 s
            self.say(f"render lock: free RAM under {self.ram_gb} GB, given back; looking again")
            self.sleep(10)
            return False
        try:                                         # couldn't give it back: it is still ours (nobody else can
            if self.lock.exists() and not holds(self.token, self.lock):   # make it), so keep it, token on it
                write_owner(self.saved, self.lock)
        except OSError:
            pass
        return holds(self.token, self.lock)

    def retake(self):
        """Make the lock again with the saved owner.txt (a `lent:` line added). Returns the seconds waited; raises
        RuntimeError at the cap (the final must not run its local steps without the lock)."""
        if not self.lent:
            return 0.0
        t0 = self.now()
        end = t0 + self.cap_s
        said = None
        while True:
            if holds(self.token, self.lock):         # ours already (a give-back that didn't go)
                break
            if not self.old_lock.exists() and not self.lock.exists():
                if self._take():
                    break
                why = "free RAM"
            elif self.old_lock.exists():
                why = f"the old lock {self.old_lock}"
            else:
                why = f"another job's lock ({((owner_text(self.lock) or '').splitlines() or ['owner.txt not yet written'])[0]})"
            if self.now() >= end:
                raise RuntimeError(f"the render lock was not taken back within {self.cap_s // 60} min of the Lambda "
                                   f"render's end (waiting for {why}): the final's local steps did not run")
            if said != why and why != "free RAM":
                self.say(f"render lock: waiting to take it back: {why}")
                said = why
            self.sleep(RETAKE_POLL_S)
        self.back_at = self.now()
        self.waited_s = round(self.back_at - t0, 2)
        text = self.saved if self.saved.endswith("\n") else self.saved + "\n"
        try:
            write_owner(text + f"lent: {time.strftime('%H:%M:%S', time.localtime(self.lent_at))} to "
                        f"{time.strftime('%H:%M:%S', time.localtime(self.back_at))} (the Lambda render; taken back "
                        f"after {self.waited_s:.0f} s)\n", self.lock)
        except OSError:                              # the note only: owner.txt already carries the token
            pass
        self.say(f"render lock taken back at {time.strftime('%H:%M:%S')} (lent {self.back_at - self.lent_at:.0f} s, "
                 f"waited {self.waited_s:.0f} s)")
        return self.waited_s

    def record(self):
        """What render.json keeps of it."""
        if self.lent_at is None:
            return {"lent": False}
        return {"lent": True, "lent_s": round((self.back_at or self.now()) - self.lent_at, 1),
                "retake_wait_s": self.waited_s}
