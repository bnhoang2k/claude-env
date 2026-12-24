"""Turn two readings of the Mac into "which agent uses how much". Pure functions, no I/O."""
import os
import re

SHELLS = {"sh", "bash", "zsh", "fish", "dash"}
RUNNERS = {"node", "python", "python3", "ruby", "perl", "deno", "bun", "tsx"} | SHELLS
SCRIPT = re.compile(r"\.(m?[jt]sx?|cjs|py|rb|pl|sh)$")
OTHER = "other"      # macOS and the user's own apps
LEFT = "left"        # programs whose session has ended


KNOWN = {"WindowServer": "Drawing windows", "kernel_task": "macOS kernel",
         "Claude": "Claude app", "claude": "Claude Code"}


def program_name(path, argv=()):
    """A short, safe name: never the full command line, which can hold a password."""
    app = re.search(r"/([^/]+)\.app/", path + "/")
    base = os.path.basename(path)
    if "headless" in base.lower():
        return "Headless Chrome"
    low = re.sub(r"[\d.]+$", "", base).lower() or base.lower()
    if low in RUNNERS:
        low = "python" if low.startswith("python") else low
        for arg in list(argv)[1:]:
            if arg in ("-c", "-e", "-m", "--eval") or (low in SHELLS and arg.startswith("-")
                                                       and "c" in arg):
                break
            if not arg.startswith("-") and SCRIPT.search(arg):
                return "%s %s" % (low, os.path.basename(arg))
        return low
    name = app.group(1) if app and "/Contents/Developer/" not in path else base.lstrip("-")
    return KNOWN.get(name, name)


def owners(procs, sessions, tags):
    """{pid: agent id} for every program that belongs to an agent.

    sessions: {pid of a Claude process: agent id}
    tags:     {pid: agent id or LEFT} for programs that detached from their session
    The topmost Claude process wins, so a helper Claude counts under the agent that ran it.
    """
    owner = {}
    for pid in procs:
        at, top, tag, seen = pid, None, None, set()
        while at in procs and at > 1 and at not in seen:
            seen.add(at)
            top = sessions.get(at, top)
            tag = tag or tags.get(at)
            at = procs[at]["ppid"]
        if top or tag:
            owner[pid] = top or tag
    return owner


def cpu_seconds(before, after, own_before, own_after):
    """{agent id: CPU seconds spent between two readings}.

    A finished child's seconds move to its parent, so an agent's total is kept as its
    programs come and go. A program that ended outside its agent takes its seconds with it,
    so it must leave the earlier total too, or it would read as negative work.
    """
    spent = {}
    for pid, p in after.items():
        old = before.get(pid)
        same = old and old["born"] == p["born"]
        who = own_after.get(pid, OTHER)
        spent[who] = spent.get(who, 0) + p["cpu"] - (old["cpu"] if same else 0)
    for pid, p in before.items():
        new = after.get(pid)
        if new and new["born"] == p["born"]:
            continue
        who = own_before.get(pid)
        parent = p["ppid"]
        if who and own_after.get(parent) == who and parent in before:
            spent[who] = spent.get(who, 0) - p["cpu"]
    return {who: max(0.0, s) for who, s in spent.items()}


def gpu_share(before, after, seconds):
    """{pid: percent of the GPU} from two client lists."""
    share = {}
    for client, (pid, _name, total) in after.items():
        old = before.get(client)
        if old is None and before:
            old = (pid, "", 0)          # opened since the last reading
        elif old is None:
            continue
        used = max(0, total - old[2]) / 1e9 / seconds * 100
        share[pid] = share.get(pid, 0) + used
    return share


def fit(parts, total):
    """Scale agents' parts down when they add up to more than the machine reports, then
    give what is left to OTHER, so the pieces always add up to the total on screen."""
    agents = {k: v for k, v in parts.items() if k != OTHER and v > 0}
    used = sum(agents.values())
    if used > total > 0:
        agents = {k: v * total / used for k, v in agents.items()}
        used = total
    agents[OTHER] = max(0.0, total - used)
    return agents
