"""Quick Sight start states by definition (Quick Sight 2027, job T; research/qs2027/PLAN.md section 3): the analyses
a take or rehearsal left, saved to a file and put back exactly before the next take, so a retake never depends on
undoing by hand. Enterprise edition only (DescribeAnalysisDefinition).

    python -X utf8 tools/qs_state.py save <state> --analyses="A,B" [--note="..."]
    python -X utf8 tools/qs_state.py restore <state> [--dry]
    python -X utf8 tools/qs_state.py diff <state>
    python -X utf8 tools/qs_state.py grant|revoke [--datasets="A,B"] [--analyses=..] [--dashboards=..]
                                                  [--data-sources=..] [--dry]
    python -X utf8 tools/qs_state.py list

save writes research/qs2027/states/<state>.json: each named analysis's definition and the NAMES of its datasets (the
file holds no ARN and no account id; a state saved before is kept once as <state>.prev.json). An analysis is found by
its exact name among the live ones (not the deleted): none, or two of a name, and nothing is saved.

restore puts every analysis of the state back: created when no live analysis has its name, updated in place when one
has (same id, so nothing else changes); the definition's datasets are found again by NAME, so a dataset made again by
a later rehearsal still fits. Everything is checked before anything changes: a dataset that is missing, two datasets
or two live analyses of one name, or a state saved in another account, and nothing is restored. Then the analysis and
its datasets are given to the admin user the pipeline's Edge is signed in as (the account's one active ADMIN user,
from ListUsers; the kept course content belongs to another user and the Edge can't open it otherwise), the definition
is read back and compared with the state (read again for a minute while it differs: the service shows a passing form
of a definition for some seconds after a change), and each change is logged in runs/qs_cleanup_log.jsonl as it is made.
Once the checks have passed, the analyses are put back one by one: one that fails says FAILED and whether it was
changed (`not changed` means that; any other FAILED line: take the analysis as changed and restore again), and the
rest still go on; the last line counts them. Restore before the take opens the analysis: a
tab that has it open keeps its own copy and can write it back (a warning names it). --dry prints what it would do.

save and diff read an analysis only once its last change is a minute old (DescribeAnalysis' LastUpdatedTime
against the Date of the same answer, the service's own clock: they wait for it), and save keeps only a definition two
reads in a row agree on: a definition read sooner may be that
passing form, which no restore reproduces.

diff compares the live analyses with a state (a take's end against a saved Solution, or what a rehearsal changed).
grant gives the admin user what a take opens with no restore (a dataset on the Data page, a dashboard): by exact
name, the same actions its owner has. revoke takes the admin user's actions back (content that shouldn't show in the
Edge's lists during another journey's takes), never from a resource nobody else may manage (exit 1 then: the line
says which was kept). list prints the states.

Exit: 0 done (restore: every analysis put back and read back identical; diff: identical). 1 refused (nothing
changed; the line starts `refused:`) or failed (restore: read the lines, each analysis says created, updated in
place or FAILED; revoke: something was kept). 2 usage. 3 restored but a read-back differs (restore), or the live
analyses differ (diff). The account id is never printed: an error is shown without its ARNs' account.
"""
import argparse
import hashlib
import json
import re
import sys
import time
import urllib.request
import uuid
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REGION = "us-east-1"
STATES = ROOT / "research" / "qs2027" / "states"
LOG = ROOT / "runs" / "qs_cleanup_log.jsonl"          # tools/qs_cleanup.py's log: every change to the account
EDGE_CDP = 9335                                       # the pipeline's Quick Sight Edge (pipeline.config.BROWSERS)
TWELVE_DIGITS = re.compile(r"(?<!\d)\d{12}(?!\d)")    # an account id where the id itself isn't known (an ARN's
                                                      # field, an IAM user's name); a longer run of digits is an id
ACCOUNT = "{{aws-account-id}}"                        # what stands for the account id inside a state file (text no
LEGACY_ACCOUNT = ":{account}:"                        # title would hold); the stand-in before the R108 review, in
                                                      # an ARN's place
SETTLE_S = 180                                        # a create or update settles well inside this (seconds)
READ_WAITS = (3, 4, 6, 8, 12, 12, 15)                 # seconds between reads of a definition that hasn't come to
                                                      # rest (a minute in all): for some seconds after a create or
                                                      # update the service answers with a passing form of it (a
                                                      # pivot table's fields by internal column ids, the dataset by
                                                      # its id; live proof 2026-11-24: the same read was the state
                                                      # itself 20 s later)
REST_S = 60                                           # save and diff read an analysis only when its last change is
REST_TRIES = 3                                        # this old: two reads inside the passing form's time agree
                                                      # with each other, so agreement alone proves nothing
ADMIN_ROLES = ("ADMIN", "ADMIN_PRO")
STATE_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*")
STAMP = re.compile(r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}")       # a string that starts as a date with a time

# kind: (list call, list key, id field, permissions read, permissions write, the owner's actions when the resource
# has no owner to copy them from: the sets the console gives an owner)
KINDS = {
    "analysis": ("list_analyses", "AnalysisSummaryList", "AnalysisId", "describe_analysis_permissions",
                 "update_analysis_permissions",
                 ["RestoreAnalysis", "UpdateAnalysisPermissions", "DeleteAnalysis", "DescribeAnalysisPermissions",
                  "QueryAnalysis", "DescribeAnalysis", "UpdateAnalysis"]),
    "dataset": ("list_data_sets", "DataSetSummaries", "DataSetId", "describe_data_set_permissions",
                "update_data_set_permissions",
                ["DescribeDataSet", "DescribeDataSetPermissions", "PassDataSet", "DescribeIngestion", "ListIngestions",
                 "UpdateDataSet", "DeleteDataSet", "CreateIngestion", "CancelIngestion", "UpdateDataSetPermissions"]),
    "dashboard": ("list_dashboards", "DashboardSummaryList", "DashboardId", "describe_dashboard_permissions",
                  "update_dashboard_permissions",
                  ["DescribeDashboard", "ListDashboardVersions", "UpdateDashboardPermissions", "QueryDashboard",
                   "UpdateDashboard", "DeleteDashboard", "DescribeDashboardPermissions",
                   "UpdateDashboardPublishedVersion"]),
    "data source": ("list_data_sources", "DataSources", "DataSourceId", "describe_data_source_permissions",
                    "update_data_source_permissions",
                    ["DescribeDataSource", "DescribeDataSourcePermissions", "PassDataSource", "UpdateDataSource",
                     "DeleteDataSource", "UpdateDataSourcePermissions"]),
}


class Refused(Exception):
    """Nothing was changed; the message says why."""


def client():
    import boto3
    return boto3.client("sts").get_caller_identity()["Account"], boto3.client("quicksight", region_name=REGION)


def _now():
    return time.time()


def _sleep(seconds):
    time.sleep(seconds)


def quiet(text, acct=""):
    """A message without the account id (an ARN carries it, and so does the admin user's name): the id itself
    wherever it stands, and any run of exactly twelve digits (the id when it isn't known yet)."""
    s = str(text)
    if acct:
        s = s.replace(acct, "<account>")
    return TWELVE_DIGITS.sub("<account>", s)


def say(*parts, acct="", cut=None):
    """Printed with the account id masked first and cut second: a cut that fell inside the id would leave part of
    it unmasked."""
    s = quiet(" ".join(str(p) for p in parts), acct)
    print(s[:cut] if cut else s, flush=True)


def last(arn):
    return arn.rsplit("/", 1)[-1]


def account_tag(acct):
    """What a state file keeps of its account: enough to refuse another account's state, not the id."""
    return hashlib.sha256(f"{acct}:{REGION}".encode()).hexdigest()[:16]


def swap(obj, old, new):
    """A deep copy with `old` replaced by `new` inside every string (an ARN's account id and its stand-in)."""
    if isinstance(obj, str):
        return obj.replace(old, new)
    if isinstance(obj, list):
        return [swap(x, old, new) for x in obj]
    if isinstance(obj, dict):
        return {k: swap(v, old, new) for k, v in obj.items()}
    return obj


def stamps(obj):
    """A deep copy with every datetime as an ISO string in UTC ("2021-01-01T00:00:00Z"): boto3 parses a date
    filter's value, a parameter's static date and the like into datetimes, which no state file can hold; it takes
    the string back on the way in (seen live 2026-11-24: Row Level's flight_date filter stopped a save)."""
    if isinstance(obj, datetime):
        t = obj if obj.tzinfo else obj.replace(tzinfo=timezone.utc)
        return t.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
    if isinstance(obj, list):
        return [stamps(x) for x in obj]
    if isinstance(obj, dict):
        return {k: stamps(v) for k, v in obj.items()}
    return obj


def same_instant(a, b):
    """Two strings that are the same moment spelled two ways ("2021-01-01T00:00:00Z", "2021-01-01 00:00:00+00:00":
    a state written by hand or from an export against the account's answer). Only strings that both read as a
    date with a time; anything else is compared as it is."""
    if not (isinstance(a, str) and isinstance(b, str) and STAMP.match(a) and STAMP.match(b)):
        return False
    try:
        x, y = datetime.fromisoformat(a), datetime.fromisoformat(b)
    except ValueError:
        return False
    x = x if x.tzinfo else x.replace(tzinfo=timezone.utc)
    y = y if y.tzinfo else y.replace(tzinfo=timezone.utc)
    return x == y


def pages(qs, acct, call, key, **kw):
    token = None
    while True:
        r = getattr(qs, call)(AwsAccountId=acct, **kw, **({"NextToken": token} if token else {}))
        yield from r.get(key, [])
        token = r.get("NextToken")
        if not token:
            return


def by_name(qs, acct, kind):
    """{name: [ids]} of a kind's live resources, and every id the account lists (a deleted analysis keeps its id
    for the recovery window, so a new one can't take it)."""
    call, key, idf = KINDS[kind][:3]
    names, ids = {}, set()
    for i in pages(qs, acct, call, key):
        ids.add(i[idf])
        if i.get("Status") != "DELETED":
            names.setdefault(i.get("Name"), []).append(i[idf])
    return names, ids


def admin_user(qs, acct):
    """The ARN of the user the pipeline's Edge is signed in as: the account's one active ADMIN user (David,
    2026-11-24). Its name is never printed (an IAM user's name can hold the account id)."""
    users = [u for u in pages(qs, acct, "list_users", "UserList", Namespace="default")
             if u.get("Role") in ADMIN_ROLES and u.get("Active", True)]
    if len(users) != 1:
        raise Refused(f"the account has {len(users)} active admin users (ListUsers), not one: which of them the Edge "
                      "shows can't be told, so no permissions are given")
    return users[0]["Arn"]


# ---------------------------------------------------------------------------------------- the state's content
def watch_raw(qs):
    """The raw JSON of each DescribeAnalysisDefinition answer, kept beside boto3's parsed one: boto3 drops a field
    its model doesn't know yet, and a state saved without it would restore an analysis that isn't the same."""
    box = {}
    events = getattr(getattr(qs, "meta", None), "events", None)
    if events is None:                                    # a stubbed client
        return box

    def keep(http_response=None, **_):
        try:
            box["raw"] = json.loads(http_response.content)
        except Exception:                                 # noqa: BLE001  (never decides a save)
            box.pop("raw", None)
    events.register("after-call.quicksight.DescribeAnalysisDefinition", keep)
    return box


def key_paths(obj, at=""):
    """Every key path of a JSON value that holds something, list positions folded: {"Sheets[].Visuals[].
    BarChartVisual.Title", ...}. A null isn't a path: the wire's answer spells every unset field as null, and
    boto3 leaves those out."""
    out = set()
    if isinstance(obj, dict):
        for k, v in obj.items():
            if v is None:
                continue
            p = f"{at}.{k}" if at else k
            out.add(p)
            out |= key_paths(v, p)
    elif isinstance(obj, list):
        for v in obj:
            out |= key_paths(v, at + "[]")
    return out


def describe(qs, acct, aid, raw=None):
    """An analysis's definition once it has settled: (the answer, the fields boto3's model dropped)."""
    end = _now() + SETTLE_S
    while True:
        if raw is not None:
            raw.pop("raw", None)
        r = qs.describe_analysis_definition(AwsAccountId=acct, AnalysisId=aid)
        if not str(r.get("ResourceStatus", "")).endswith("_IN_PROGRESS") or _now() >= end:
            break
        _sleep(3)
    lost = []
    if raw and isinstance(raw.get("raw"), dict):
        lost = sorted(key_paths(raw["raw"].get("Definition") or {}) - key_paths(r.get("Definition") or {}))
    return r, lost


def content(resp, id2name, acct):
    """What a state keeps of one analysis, and what a read-back is compared on: the datasets by name, the theme and
    the definition, with no dataset ARN and no account id."""
    d = stamps(resp.get("Definition") or {})
    datasets = [{"identifier": x["Identifier"], "name": id2name.get(last(x.get("DataSetArn", "")))}
                for x in d.pop("DataSetIdentifierDeclarations", [])]
    theme = resp.get("ThemeArn")
    return {"datasets": datasets, "theme_arn": swap(theme, acct, ACCOUNT) if theme else None,
            "definition": swap(d, acct, ACCOUNT)}


def read_back(qs, acct, aid, entry, id2name):
    """A restored analysis against its state: the differing paths, [] once a read is the state. A read that differs
    is tried again over READ_WAITS (a minute) before it counts."""
    diffs = []
    for wait in (0, *READ_WAITS):
        if wait:
            _sleep(wait)
        diffs = compare(entry, content(describe(qs, acct, aid)[0], id2name, acct), acct)
        if not diffs:
            break
    return diffs


def service_now(resp):
    """The service's own clock: the Date header of its answer, so this machine's clock being off changes nothing
    (ahead by 40 s, a save straight after a change would wait for nothing; behind, every save would wait). This
    machine's clock when the answer has no such header."""
    try:
        return parsedate_to_datetime(resp["ResponseMetadata"]["HTTPHeaders"]["date"]).timestamp()
    except (KeyError, TypeError, ValueError, AttributeError):
        return _now()


def rest(qs, acct, aid, name):
    """Waits until an analysis's last change is REST_S old (DescribeAnalysis' LastUpdatedTime against the Date of
    the same answer), so the definition read next is never the passing form the service shows for some seconds
    after a change. An analysis that keeps changing (someone is editing it): Refused."""
    for attempt in range(REST_TRIES + 1):
        resp = qs.describe_analysis(AwsAccountId=acct, AnalysisId=aid)
        t = (resp.get("Analysis") or {}).get("LastUpdatedTime")
        if not isinstance(t, datetime):                   # no time to go by: the two-reads rule alone
            return
        age = max(service_now(resp) - t.timestamp(), 0.0)
        if age >= REST_S:
            return
        if attempt < REST_TRIES:
            say(f"{name}: last changed {age:.0f} s ago; waiting {REST_S - age + 1:.0f} s for its definition to come "
                "to rest", acct=acct)
            _sleep(REST_S - age + 1)
    raise Refused(f"{name!r} is still being changed (its last change was under {REST_S} s old on each of "
                  f"{REST_TRIES + 1} looks: is someone editing it?); nothing saved or compared")


def describe_at_rest(qs, acct, aid, name, raw=None):
    """The definition a state may keep: the analysis's last change REST_S old (rest), then two reads in a row the
    same (READ_WAITS apart), so never the passing form the service shows while a change is still being worked in.
    (answer, dropped fields), or Refused."""
    rest(qs, acct, aid, name)
    resp, lost = describe(qs, acct, aid, raw)
    for wait in READ_WAITS:
        _sleep(wait)
        again, lost2 = describe(qs, acct, aid, raw)
        if all(again.get(k) == resp.get(k) for k in ("Definition", "ThemeArn", "ResourceStatus")):
            return again, sorted(set(lost) | set(lost2))
        resp, lost = again, lost2
    raise Refused(f"{name!r}: its definition was still changing between reads (an edit or an update still being "
                  "worked in); nothing saved: save again in a minute")


def shape(definition):
    sheets = definition.get("Sheets") or []
    return f"{len(sheets)} sheet(s), {sum(len(s.get('Visuals') or []) for s in sheets)} visual(s)"


def differences(a, b, at="", out=None, cap=40):
    """Where two JSON values differ, as paths (the first `cap`): the state's value against the live one."""
    out = [] if out is None else out
    if len(out) >= cap:
        return out
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            p = f"{at}.{k}" if at else k
            if (a if k in a else b)[k] == [] and not (k in a and k in b):
                continue           # an empty list on one side only is an unset one: after UpdateAnalysis the service
            if k not in b:         # answers a date hierarchy with "DrillDownFilters": [] (seen live 2026-11-24)
                out.append(f"{p}: only in the state")
            elif k not in a:
                out.append(f"{p}: only in the account")
            else:
                differences(a[k], b[k], p, out, cap)
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            out.append(f"{at}: {len(a)} item(s) in the state, {len(b)} in the account")
        for i, (x, y) in enumerate(zip(a, b)):
            differences(x, y, f"{at}[{i}]", out, cap)
    elif a != b and not same_instant(a, b):
        out.append(f"{at}: {json.dumps(a, ensure_ascii=False)[:70]} in the state, "
                   f"{json.dumps(b, ensure_ascii=False)[:70]} in the account")
    return out[:cap]


def prune(obj):
    """A JSON value without its nulls: the service leaves an unset field out, a state written by hand may spell it
    as null, and the two are the same definition. A structure that held nothing but nulls goes with them (it was
    unset too; boto3 would refuse it empty where a member is required); one that was empty to begin with, and a
    list's items, stay."""
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            if v is None:
                continue
            w = prune(v)
            if isinstance(v, dict) and v and not w:
                continue
            out[k] = w
        return out
    if isinstance(obj, list):
        return [prune(v) for v in obj]
    return obj


def compare(entry, live, acct):
    """A state's analysis against a read-back's content(): the differing paths, [] when the same. A state written
    by hand may hold the account's own ARNs, or nulls for unset fields; both sides are compared with the stand-in
    and without their nulls."""
    want = swap({"datasets": {d["identifier"]: d["name"] for d in entry["datasets"]},
                 "theme_arn": entry.get("theme_arn") or None, "definition": entry["definition"]}, acct, ACCOUNT)
    got = {"datasets": {d["identifier"]: d["name"] for d in live["datasets"]}, "theme_arn": live.get("theme_arn"),
           "definition": live["definition"]}
    return differences(prune(want), prune(got))


def state_path(name, folder=None):
    if not STATE_NAME.fullmatch(name or "") or name.endswith(".prev"):
        raise Refused(f"a state's name is letters, digits, _ . and - (no spaces, no path): {name!r}")
    return Path(folder or STATES) / f"{name}.json"


def load(name, folder=None):
    p = state_path(name, folder)
    if not p.exists():
        raise Refused(f"no state {name!r} ({p}); `qs_state.py list` shows the saved ones")
    st = swap(json.loads(p.read_text(encoding="utf-8")), LEGACY_ACCOUNT, f":{ACCOUNT}:")
    if not isinstance(st, dict) or not isinstance(st.get("analyses"), list) or not st["analyses"]:
        raise Refused(f"{p} is not a state file (no analyses)")
    for a in st["analyses"]:
        if not (isinstance(a, dict) and a.get("name") and isinstance(a.get("definition"), dict)
                and isinstance(a.get("datasets"), list)
                and all(isinstance(d, dict) and d.get("identifier") and d.get("name") for d in a["datasets"])):
            raise Refused(f"{p}: an analysis needs name, datasets [identifier, name] and definition")
        a["definition"].pop("DataSetIdentifierDeclarations", None)   # a definition copied whole from an export:
    return st                                                        # `datasets` (by name) is what a restore uses


def log(cmd, state, kind, name, rid, result, path=None):
    """One row of the change log. A row that can't be written (the disk full, the file held open) is said and the
    tool goes on: it comes after a change was made, and must never be why the rest of a state isn't restored."""
    path = path or LOG
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({"at": datetime.now(timezone.utc).isoformat(), "cmd": cmd, "state": state,
                                 "kind": kind, "name": name, "id": rid, "result": quiet(result)},
                                ensure_ascii=False) + "\n")
    except OSError as err:
        say(f"WARNING not logged ({type(err).__name__}): {cmd}, {kind} {name}: {result}")


# ------------------------------------------------------------------------------------------------- permissions
def give(qs, acct, kind, rid, user, dry=False):
    """The admin user gets a resource: the same actions its owner has (the principal with the most, when that holds
    the console's owner set; the set itself was made by Quick Sight, so it is one the API takes), else the console's
    owner set. Returns "has it", "given N actions" or "would be given N actions"."""
    read, write, owner = KINDS[kind][3], KINDS[kind][4], {f"quicksight:{x}" for x in KINDS[kind][5]}
    arg = {KINDS[kind][2]: rid}
    perms = getattr(qs, read)(AwsAccountId=acct, **arg).get("Permissions") or []
    mine = {x for p in perms if p.get("Principal") == user for x in p.get("Actions", [])}
    most = max((set(p.get("Actions", [])) for p in perms), key=len, default=set())
    want = most if owner <= most else owner
    if want <= mine:
        return "has it"
    if dry:
        return f"would be given {len(want)} actions"
    getattr(qs, write)(AwsAccountId=acct, **arg, GrantPermissions=[{"Principal": user, "Actions": sorted(want)}])
    return f"given {len(want)} actions"


def take_back(qs, acct, kind, rid, user, dry=False):
    """The admin user's actions on a resource removed, unless that would leave it with no owner: nobody else who may
    change its permissions (a reader alone can't manage or share it from the UI). Returns "had none", "is its only
    owner: kept", "lost N actions" or "would lose N actions"."""
    read, write = KINDS[kind][3], KINDS[kind][4]
    manage = "quicksight:" + next(x for x in KINDS[kind][5] if x.startswith("Update") and x.endswith("Permissions"))
    arg = {KINDS[kind][2]: rid}
    perms = getattr(qs, read)(AwsAccountId=acct, **arg).get("Permissions") or []
    mine = sorted({x for p in perms if p.get("Principal") == user for x in p.get("Actions", [])})
    if not mine:
        return "had none"
    if not any(p.get("Principal") != user and manage in (p.get("Actions") or []) for p in perms):
        return "is its only owner: kept"
    if dry:
        return f"would lose {len(mine)} actions"
    getattr(qs, write)(AwsAccountId=acct, **arg, RevokePermissions=[{"Principal": user, "Actions": mine}])
    return f"lost {len(mine)} actions"


def names_arg(value):
    return [n.strip() for n in (value or "").split(",") if n.strip()]


def cmd_grant(a, acct, qs):
    asked = {"dataset": names_arg(a.datasets), "analysis": names_arg(a.analyses),
             "dashboard": names_arg(a.dashboards), "data source": names_arg(a.data_sources)}
    if not any(asked.values()):
        raise Refused(f"{a.cmd} needs --datasets, --analyses, --dashboards or --data-sources (exact names)")
    todo, problems = [], []
    for kind, names in asked.items():
        have = by_name(qs, acct, kind)[0] if names else {}
        for n in names:
            ids = have.get(n, [])
            if len(ids) == 1:
                todo.append((kind, n, ids[0]))
            else:
                problems.append(f"{kind} {n!r}: " + ("not in the account" if not ids else f"{len(ids)} of that name"))
    if problems:
        raise Refused("; ".join(problems) + "; nothing changed")
    user = admin_user(qs, acct)
    kept = 0
    for kind, n, rid in todo:
        got = (take_back if a.cmd == "revoke" else give)(qs, acct, kind, rid, user, a.dry)
        say(f"{kind} {n}: the admin user {got}", acct=acct)
        if got.startswith(("given", "lost")):
            log(f"qs_state {a.cmd}", None, kind, n, rid, got, a.log)
        kept += got.endswith("kept")
    return 1 if kept else 0                               # a revoke that was asked for and didn't happen


# -------------------------------------------------------------------------------------------------------- save
def cmd_save(a, acct, qs):
    path = state_path(a.state, a.dir)
    names = names_arg(a.analyses)
    if not names:
        raise Refused('save needs --analyses="A,B": the exact names of the analyses the state holds')
    if len(set(names)) != len(names):
        raise Refused("an analysis is named twice in --analyses; nothing saved")
    have, _ = by_name(qs, acct, "analysis")
    problems = [f"{n!r}: " + ("no live analysis of that name" if not have.get(n) else
                              f"{len(have[n])} live analyses of that name")
                for n in names if len(have.get(n, [])) != 1]
    if problems:
        raise Refused("; ".join(problems) + "; nothing saved")
    id2name = {i: n for n, ids in by_name(qs, acct, "dataset")[0].items() for i in ids}
    raw = watch_raw(qs)
    entries = []
    for n in names:
        aid = have[n][0]
        resp, lost = describe_at_rest(qs, acct, aid, n, raw)
        status = str(resp.get("ResourceStatus", ""))
        if not status.endswith("_SUCCESSFUL"):
            raise Refused(f"{n!r} is {status or 'in no known state'} (not a settled, working analysis); nothing saved")
        c = content(resp, id2name, acct)
        gone = [d["identifier"] for d in c["datasets"] if not d["name"]]
        if gone:
            raise Refused(f"{n!r}: its dataset(s) {', '.join(gone)} are no longer in the account, so the state "
                          "couldn't be restored; nothing saved")
        entry = {"name": n, "analysis_id": aid, "status": status, "shape": shape(c["definition"]), **c}
        if lost:
            entry["not_saved"] = lost
            say(f"WARNING {n}: boto3's model lacks {len(lost)} field(s) the service returned, so the state lacks them "
                f"(upgrade boto3 and save again): {', '.join(lost[:8])}" + (" ..." if len(lost) > 8 else ""), acct=acct)
        entries.append(entry)
    st = {"state": a.state, "saved": datetime.now().astimezone().isoformat(timespec="seconds"), "note": a.note or "",
          "account": account_tag(acct), "region": REGION, "analyses": entries}
    text = json.dumps(st, indent=1, ensure_ascii=False)
    if acct in text:                                      # belt and braces: swap() takes it out of every string
        raise Refused("the account id is still in the state's text; nothing saved")
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        path.replace(path.with_name(f"{a.state}.prev.json"))
    path.write_text(text, encoding="utf-8")
    for e in entries:
        say(f"saved {e['name']}: {e['shape']}; datasets {', '.join(d['name'] for d in e['datasets']) or 'none'}",
            acct=acct)
    say(f"state {a.state}: {path}", acct=acct)
    return 0


# ----------------------------------------------------------------------------------------------------- restore
def open_tabs(port=EDGE_CDP):
    """The URLs of the pipeline's Edge tabs (its debug port's own list: nothing in the window is touched)."""
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/json/list", timeout=2) as r:
            return [t.get("url", "") for t in json.load(r) if t.get("type") == "page"]
    except (OSError, ValueError):
        return []


def settled(qs, acct, aid):
    """An analysis's status once no create or update is running: (status, its errors as text)."""
    end = _now() + SETTLE_S
    while True:
        an = qs.describe_analysis(AwsAccountId=acct, AnalysisId=aid)["Analysis"]
        status = str(an.get("Status", ""))
        if not status.endswith("_IN_PROGRESS") or _now() >= end:
            errs = "; ".join(f"{e.get('Type')}: {e.get('Message')}" for e in an.get("Errors") or [])
            return status, errs
        _sleep(2)


def check_state(st, acct, analyses, datasets):
    """Every reason a restore can't go through, before anything changes."""
    problems = []
    if st.get("account") and st["account"] != account_tag(acct) or st.get("region", REGION) != REGION:
        return ["the state was saved in another account or region"]
    names = [a["name"] for a in st["analyses"]]
    for n in sorted({n for n in names if names.count(n) > 1}):
        problems.append(f"the state holds {n!r} twice")
    for a in st["analyses"]:
        if len(analyses.get(a["name"], [])) > 1:
            problems.append(f"{len(analyses[a['name']])} live analyses are named {a['name']!r}: which to update "
                            "can't be told")
        ids = [d["identifier"] for d in a["datasets"]]
        if len(set(ids)) != len(ids):
            problems.append(f"{a['name']!r} names a dataset identifier twice")
        for d in a["datasets"]:
            n = len(datasets.get(d["name"], []))
            if n != 1:
                problems.append(f"{a['name']!r} needs the dataset {d['name']!r}: "
                                + ("it is missing" if not n else f"{n} datasets have that name"))
    return list(dict.fromkeys(problems))


def cmd_restore(a, acct, qs):
    st = load(a.state, a.dir)
    analyses, all_ids = by_name(qs, acct, "analysis")
    datasets, _ = by_name(qs, acct, "dataset")
    problems = check_state(st, acct, analyses, datasets)
    if problems:
        for p in problems:
            say("REFUSED", p, acct=acct)
        raise Refused(f"{len(problems)} problem(s); nothing restored")
    user = admin_user(qs, acct)
    id2name = {i: n for n, ids in datasets.items() for i in ids}
    tabs = open_tabs()
    done, differ, failed, tabbed = [], [], [], []
    for e in st["analyses"]:
        name = e["name"]
        if e.get("not_saved"):
            say(f"WARNING {name}: the state was saved without {len(e['not_saved'])} field(s) boto3 didn't know",
                acct=acct)
        definition = {"DataSetIdentifierDeclarations": [
            {"Identifier": d["identifier"],
             "DataSetArn": f"arn:aws:quicksight:{REGION}:{acct}:dataset/{datasets[d['name']][0]}"}
            for d in e["datasets"]], **prune(swap(e["definition"], ACCOUNT, acct))}   # no null: boto3 refuses one
        theme = {"ThemeArn": swap(e["theme_arn"], ACCOUNT, acct)} if e.get("theme_arn") else {}
        live = analyses.get(name, [])
        aid = live[0] if live else (e["analysis_id"] if e.get("analysis_id") and e["analysis_id"] not in all_ids
                                    else str(uuid.uuid4()))
        verb = "updated in place" if live else "created"
        if live and any(aid in t for t in tabs):
            tabbed.append(name)
            say(f"WARNING {name}: a tab of the pipeline's Edge has it open; that tab keeps its own copy until it is "
                "reloaded and can write it back over this one (close it before the take opens the analysis)",
                acct=acct)
        used = [(d["name"], datasets[d["name"]][0]) for d in e["datasets"]]
        if a.dry:
            gives = [f"{n} ({give(qs, acct, 'dataset', i, user, dry=True)})" for n, i in used]
            mine = give(qs, acct, "analysis", aid, user, dry=True) if live else "would be given it"
            say(f"would be {verb}: {name} ({shape(e['definition'])}); datasets {', '.join(gives) or 'none'}; the "
                f"admin user {mine}", acct=acct)
            continue
        sent = False
        try:
            if live:
                settled(qs, acct, aid)                    # never on top of an update still running
                sent = True
                qs.update_analysis(AwsAccountId=acct, AnalysisId=aid, Name=name, Definition=definition, **theme)
            else:
                sent = True
                qs.create_analysis(AwsAccountId=acct, AnalysisId=aid, Name=name, Definition=definition, **theme,
                                   Permissions=[{"Principal": user, "Actions": sorted(
                                       f"quicksight:{x}" for x in KINDS["analysis"][5])}])
        except Exception as err:                          # noqa: BLE001  (boto3's errors carry ARNs)
            # refused: the service answered no (a ClientError carries its answer), or boto3 never sent it; anything
            # else after the request left (a timeout, a dropped connection) and nobody knows
            refused = not sent or hasattr(err, "response") or type(err).__name__ == "ParamValidationError"
            why = f"{type(err).__name__}: {err}"
            say(f"FAILED {name}: " + ("not changed, the request was refused" if refused else
                                      f"the request got no answer, so it may have gone through ({verb})")
                + f" ({why})", acct=acct, cut=600)
            log("qs_state restore", a.state, "analysis", name, aid,
                quiet(("failed, not changed: " if refused else f"failed, maybe {verb}: ") + why, acct)[:400], a.log)
            failed.append(name)
            continue
        try:
            status, errs = settled(qs, acct, aid)
        except Exception as err:                          # noqa: BLE001
            status, errs = "STATUS_NOT_READ", f"{type(err).__name__}: {err}"
        if not status.endswith("_SUCCESSFUL"):            # the request was taken: say so, whatever came of it
            say(f"FAILED {name}: the request went through ({verb}), then {status} {errs}", acct=acct, cut=600)
            log("qs_state restore", a.state, "analysis", name, aid,
                quiet(f"{verb} asked; then failed: {status} {errs}", acct)[:400], a.log)
            failed.append(name)
            continue
        log("qs_state restore", a.state, "analysis", name, aid, verb, a.log)   # the change, before anything after
        notes = []                                                             # it can fail
        try:
            if live:
                got = give(qs, acct, "analysis", aid, user)
                if got != "has it":
                    notes.append(f"the admin user {got}")
                    log("qs_state grant", a.state, "analysis", name, aid, got, a.log)
            for n, i in used:
                got = give(qs, acct, "dataset", i, user)
                if got != "has it":
                    notes.append(f"dataset {n}: the admin user {got}")
                    log("qs_state grant", a.state, "dataset", n, i, got, a.log)
            diffs = read_back(qs, acct, aid, e, id2name)
        except Exception as err:                          # noqa: BLE001  (a permissions call or a read refused)
            say(f"FAILED {name}: it was {verb}" + "".join(f"; {x}" for x in notes)
                + f"; then {type(err).__name__}: {err}", acct=acct, cut=600)
            log("qs_state restore", a.state, "analysis", name, aid,
                quiet(f"{verb}; then failed: {type(err).__name__}: {err}", acct)[:400], a.log)
            failed.append(name)
            continue
        log("qs_state restore", a.state, "analysis", name, aid,
            f"{verb}: read back identical" if not diffs else f"{verb}: read back differs at {len(diffs)} path(s)",
            a.log)
        say(f"{verb}: {name} ({shape(e['definition'])}; datasets {', '.join(n for n, _ in used) or 'none'})"
            + "".join(f"; {x}" for x in notes) + ("; read back identical" if not diffs else ""), acct=acct)
        if not diffs:
            done.append(name)
            continue
        differ.append(name)
        say(f"DIFFERS {name}: the read-back is not the state at {len(diffs)} path(s)"
            + (" (a theme the update can't clear: delete the analysis and restore again)"
               if any(d.startswith("theme_arn") for d in diffs) else ""), acct=acct)
        for d in diffs[:12]:
            say("  " + d, acct=acct)
    if a.dry:
        return 0
    say(f"restore {a.state}: {len(done)} of {len(st['analyses'])} put back and read back identical"
        + (f"; {len(differ)} put back but DIFFERING: {', '.join(differ)}" if differ else "")
        + (f"; {len(failed)} FAILED (unless its line says `not changed`, take it as changed and restore again): "
           f"{', '.join(failed)}" if failed else "")
        + (f"; open in a tab of the pipeline's Edge: {', '.join(tabbed)}" if tabbed else ""), acct=acct)
    say(f"logged in {a.log or LOG}", acct=acct)
    return 1 if failed else 3 if differ else 0


# -------------------------------------------------------------------------------------------------- diff, list
def cmd_diff(a, acct, qs):
    st = load(a.state, a.dir)
    analyses, _ = by_name(qs, acct, "analysis")
    id2name = {i: n for n, ids in by_name(qs, acct, "dataset")[0].items() for i in ids}
    worst = 0
    for e in st["analyses"]:
        live = analyses.get(e["name"], [])
        if len(live) != 1:
            say(f"{e['name']}: " + ("no live analysis of that name" if not live else f"{len(live)} live analyses"),
                acct=acct)
            worst = 1
            continue
        rest(qs, acct, live[0], e["name"])                # never a definition in its passing form
        diffs = compare(e, content(describe(qs, acct, live[0])[0], id2name, acct), acct)
        say(f"{e['name']}: " + ("identical to the state" if not diffs else f"differs at {len(diffs)} path(s)"
                                + (" or more" if len(diffs) >= 40 else "")), acct=acct)
        for d in diffs[:a.show]:
            say("  " + d, acct=acct)
        worst = worst or (3 if diffs else 0)
    return worst


def cmd_list(a):
    folder = Path(a.dir or STATES)
    files = sorted(p for p in folder.glob("*.json") if not p.name.endswith(".prev.json")) if folder.exists() else []
    if not files:
        print(f"no states in {folder}")
        return 0
    for p in files:
        try:
            st = json.loads(p.read_text(encoding="utf-8"))
            ans = "; ".join(f"{e['name']} ({e.get('shape') or shape(e['definition'])})" for e in st["analyses"])
            print(f"{p.stem}  {st.get('saved', '?')}  {ans}" + (f"  [{st['note']}]" if st.get("note") else ""))
        except (ValueError, KeyError, TypeError) as err:
            print(f"{p.stem}  not a state file ({type(err).__name__})")
    return 0


# -------------------------------------------------------------------------------------------------------- main
def parser():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    com = argparse.ArgumentParser(add_help=False)
    com.add_argument("--dir", help="the states' folder (default research/qs2027/states)")
    com.add_argument("--log", type=Path, help="the change log (default runs/qs_cleanup_log.jsonl)")
    s = sp.add_parser("save", parents=[com])
    s.add_argument("state")
    s.add_argument("--analyses", required=True)
    s.add_argument("--note")
    r = sp.add_parser("restore", parents=[com])
    r.add_argument("state")
    r.add_argument("--dry", action="store_true")
    d = sp.add_parser("diff", parents=[com])
    d.add_argument("state")
    d.add_argument("--show", type=int, default=20, help="how many differing paths to print per analysis")
    for verb in ("grant", "revoke"):
        g = sp.add_parser(verb, parents=[com])
        for k in ("datasets", "analyses", "dashboards", "data-sources"):
            g.add_argument(f"--{k}")
        g.add_argument("--dry", action="store_true")
    sp.add_parser("list", parents=[com])
    return ap


def main(argv=None, connect=None):
    """Any error stops the tool with its message alone, the account id taken out (boto3's errors carry ARNs), so no
    traceback is printed."""
    try:
        a = parser().parse_args(argv)
    except SystemExit as e:
        return 2 if e.code else 0
    acct = ""
    try:
        if a.cmd == "list":
            return cmd_list(a)
        if a.cmd in ("save", "restore", "diff"):
            state_path(a.state, a.dir)                    # a bad name stops before anything connects
        acct, qs = (connect or client)()
        return {"save": cmd_save, "restore": cmd_restore, "diff": cmd_diff, "grant": cmd_grant,
                "revoke": cmd_grant}[a.cmd](a, acct, qs)
    except Refused as err:
        say(f"refused: {err}", acct=acct)
        return 1
    except Exception as err:                              # noqa: BLE001
        say(f"stopped: {type(err).__name__}: {err}", acct=acct, cut=420)
        return 1


if __name__ == "__main__":
    for _stream in (sys.stdout, sys.stderr):              # a name outside the code page, into a pipe without
        if hasattr(_stream, "reconfigure"):               # -X utf8: printed with a ?, never an error after a change
            _stream.reconfigure(errors="replace")
    sys.exit(main(sys.argv[1:]))
