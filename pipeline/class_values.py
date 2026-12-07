"""R251: the class values a course manual prints (the Redshift exercise's server address and password), read from the
manual itself at the moment a take types them, so no copy is written anywhere: not to a steps file, a run's header,
a log or a rehearsal's read-back. A step list names one as a variable, "@manual:<exercise heading>/<field label>";
only the Runner resolves it (pipeline.driver.runner.Runner.sub), and only for a step that uses it.

    python -m pipeline.class_values check "@manual:Join Using Redshift/Password"   # found or not, and its length

The manual is config.COURSE_MANUAL (read-only, R1), turned to text by pandoc each time this runs. A field is a
two-cell table row under the exercise's heading: its label cell, then its value.

One value the manual names but can't print (job M1, 2026-11-24): "your instructor's email address", which Publish and
Share a Dashboard types into the sharing page. It is read from the Quick Sight account under the same guards (typed
only, never written or printed), as the heading "@account":

    "@manual:@account/second user email#<salt>.<fingerprint>"   # the account's one active user who isn't an admin

The value is pinned (Fable's review of job M1): the part after "#" is a salted fingerprint of the address the step list
was written for, so a take never types a stranger's address when the stand-in user is replaced by someone else. It is
made once, printing the fingerprint only:

    python -m pipeline.class_values pin "@manual:@account/second user email"   # prints the pinned variable
"""
import functools
import hashlib
import html
import re
import secrets
import subprocess
import sys

from pipeline import config

PREFIX = "@manual:"
ACCOUNT = "@account"                 # the heading that reads from the Quick Sight account, not the manual
SECOND_USER = "second user email"
QS_REGION = "us-east-1"
ADMIN_ROLES = ("ADMIN", "ADMIN_PRO")
PIN = re.compile(r"^([0-9a-f]{8})\.([0-9a-f]{12})$")   # "<salt>.<fingerprint>" after the label's "#"
ROW = r"<t[dh]>\s*(?:<strong>)?\s*{label}\s*(?:</strong>)?\s*</t[dh]>\s*<t[dh]>(.*?)</t[dh]>"
PIPE_ROW = r"^\|\s*(?:\*\*)?{label}(?:\*\*)?\s*\|\s*(.*?)\s*\|"


@functools.lru_cache(maxsize=1)
def manual_text():
    out = subprocess.run(["pandoc", str(config.COURSE_MANUAL), "-t", "gfm"], capture_output=True, check=True)
    return out.stdout.decode("utf-8")


def section(text, heading):
    """The text under a heading of the exercise's name, to the next heading of the same level or higher."""
    m = re.search(rf"^(#+)\s+{re.escape(heading)}\s*$", text, re.M)
    if not m:
        raise KeyError(f"no heading {heading!r} in the manual")
    end = re.search(rf"^#{{1,{len(m.group(1))}}}\s", text[m.end():], re.M)
    return text[m.end():m.end() + end.start()] if end else text[m.end():]


def field(text, heading, label):
    sec = section(text, heading)
    m = (re.search(ROW.format(label=re.escape(label)), sec, re.S)
         or re.search(PIPE_ROW.format(label=re.escape(label)), sec, re.M))   # a simpler table: pandoc's pipe table
    if not m:
        raise KeyError(f"no {label!r} row under {heading!r} in the manual")
    return html.unescape(re.sub(r"<[^>]+>", "", m.group(1))).strip()


@functools.lru_cache(maxsize=1)
def list_users():
    """The account's Quick Sight users (ListUsers, every page), read once a run: s1's warm-up asks before anything
    records, so the typing step doesn't wait on the service on camera."""
    import boto3
    acct = boto3.client("sts").get_caller_identity()["Account"]
    qs = boto3.client("quicksight", region_name=QS_REGION)
    out, token = [], None
    while True:
        r = qs.list_users(AwsAccountId=acct, Namespace="default", **({"NextToken": token} if token else {}))
        out += r.get("UserList") or []
        token = r.get("NextToken")
        if not token:
            return out


def fingerprint(address, salt):
    """The first 12 hex of sha256(salt, the lower-cased address): enough to tell two addresses apart, not the address."""
    return hashlib.sha256(f"{salt}:{address.strip().lower()}".encode("utf-8")).hexdigest()[:12]


def second_user(users):
    """The address of the one active user who isn't an admin, or a KeyError naming no user."""
    others = [u for u in users if u.get("Active", True) and u.get("Role") not in ADMIN_ROLES and u.get("Email")]
    if len(others) != 1:
        raise KeyError(f"the account has {len(others)} active users with an address besides its admins, not one: "
                       "which of them the dashboard is shared with can't be told")
    return others[0]["Email"]


def account_value(label, users=None, pinned=True):
    """A value read from the Quick Sight account. "second user email#<salt>.<fingerprint>": the address of the one
    active user who isn't an admin (the pipeline's Edge is signed in as the admin; the other user stands in for the
    instructor), and only if its fingerprint is the pinned one. Any error is raised as a KeyError that names no user
    and carries no ARN (boto3's messages hold the account id). pinned=False is for `pin` alone."""
    base, _, pin = label.partition("#")
    if base != SECOND_USER:
        raise KeyError(f"no account value {base!r} (known: {SECOND_USER!r})")
    m = PIN.match(pin)
    if pinned and not m:
        raise KeyError(f"{SECOND_USER!r} isn't pinned (it needs '#<salt>.<fingerprint>'): make the variable with "
                       f"python -m pipeline.class_values pin \"{PREFIX}{ACCOUNT}/{SECOND_USER}\"")
    try:
        found = list_users() if users is None else list(users)
    except Exception as e:
        raise KeyError(f"the account's users couldn't be listed ({type(e).__name__})") from None
    address = second_user(found)
    if pinned and fingerprint(address, m.group(1)) != m.group(2):
        raise KeyError(f"the account's one user besides its admins isn't the one {SECOND_USER!r} was pinned to: "
                       "the stand-in user was replaced; pin the variable again only if the new user is meant")
    return address


def pin(value, users=None):
    """The pinned variable for "@manual:@account/second user email" (a new salt each time); prints no address."""
    heading, label = value[len(PREFIX):].rsplit("/", 1) if value.startswith(PREFIX) else ("", "")
    if heading != ACCOUNT or label.partition("#")[0] != SECOND_USER:
        raise KeyError(f"only {PREFIX}{ACCOUNT}/{SECOND_USER} is pinned")
    salt = secrets.token_hex(4)
    address = account_value(SECOND_USER, users, pinned=False)
    return f"{PREFIX}{ACCOUNT}/{SECOND_USER}#{salt}.{fingerprint(address, salt)}"


def resolve(value, text=None):
    """A variable's value: "@manual:<heading>/<label>" read from the manual ("@manual:@account/<what>" from the
    Quick Sight account), anything else as it is."""
    if not value.startswith(PREFIX):
        return value
    heading, label = value[len(PREFIX):].rsplit("/", 1)
    if heading == ACCOUNT:
        return account_value(label)
    return field(manual_text() if text is None else text, heading, label)


if __name__ == "__main__":
    if sys.argv[1:2] == ["check"] and len(sys.argv) == 3:
        v = resolve(sys.argv[2])                  # the value itself is never printed
        print(f"{sys.argv[2]}: found, {len(v)} characters")
        sys.exit(0)
    if sys.argv[1:2] == ["pin"] and len(sys.argv) == 3:
        print(pin(sys.argv[2]))                   # a salt and a fingerprint, never the address
        sys.exit(0)
    print(__doc__)
    sys.exit(2)
