"""pytest -p gcwatch: long garbage collections and whole-process stalls, with the running test."""
import gc, json, os, threading, time
OUT = os.environ.get("GCWATCH_OUT", "/tmp/gcwatch.json")
now = {"test": "(before the first test)", "n": 0}
pauses, stalls, slow = [], [], {}
_t = [0.0]
total = [0, 0, 0]
spent = [0.0, 0.0, 0.0]


def _gc(phase, info):
    if phase == "start":
        _t[0] = time.perf_counter()
        return
    took = time.perf_counter() - _t[0]
    g = info["generation"]
    total[g] += 1
    spent[g] += took
    if took >= 0.05:
        pauses.append((now["n"], now["test"], g, round(took, 3), info["collected"]))


def _watch():
    last = time.perf_counter()
    while True:
        time.sleep(0.005)
        t = time.perf_counter()
        if t - last >= 0.1:
            stalls.append((now["n"], now["test"], round(t - last, 3)))
        last = t


def pytest_configure(config):
    mode = os.environ.get("GCWATCH_MODE", "")
    config._gcwatch_mode = mode
    gc.callbacks.append(_gc)
    threading.Thread(target=_watch, daemon=True).start()


def pytest_collection_finish(session):
    if session.config._gcwatch_mode == "freeze":
        gc.collect()
        gc.freeze()


def pytest_runtest_logstart(nodeid, location):
    now["test"] = nodeid
    now["n"] += 1
    if "test_an_expert_runs_only_with" in nodeid:
        slow[nodeid] = now["n"]


def pytest_terminal_summary(terminalreporter):
    w = terminalreporter.write_line
    w(f"GCWATCH tests={now['n']} collections={total} seconds={[round(s, 1) for s in spent]} frozen={gc.get_freeze_count()}")
    for t, n in slow.items():
        w(f"GCWATCH watched test {n} {t}")
    for n, t, g, s, c in pauses:
        if s >= 0.15:
            w(f"GCWATCH pause gen{g} {s:.3f}s test {n} {t} collected {c}")
    for n, t, s in stalls:
        if s >= 0.15:
            w(f"GCWATCH stall {s:.3f}s test {n} {t}")
