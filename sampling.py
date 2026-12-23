"""Compare post-run trace selections using only ordered, anonymous call records."""
import csv
from bisect import bisect_left
from pathlib import Path
from typing import NamedTuple


class Call(NamedTuple):
    kind: str
    duration_us: int
    failed: bool


def load(name):
    with (Path(__file__).parent / "data" / (name + ".csv")).open() as stream:
        reader = csv.reader(stream)
        if next(reader) != ["kind", "duration_us", "failed"]:
            raise ValueError("Unexpected schema")
        rows = []
        for kind, duration, flag in reader:
            if (kind not in ("tool", "model") or not duration.isdigit()
                    or flag not in ("0", "1") or (flag == "1" and kind != "tool")):
                raise ValueError("Invalid call")
            rows.append(Call(kind, int(duration), flag == "1"))
    return rows


def neighbors(rows):
    """Start-order adjacency, not a claim of causality."""
    models = [i for i, r in enumerate(rows) if r.kind == "model"]
    result = {}
    for i, row in enumerate(rows):
        if row.failed:
            pos = bisect_left(models, i)
            result[i] = set(models[max(0, pos - 1):pos + 1])
    return result


def ranked(rows, kind):
    return sorted((i for i, r in enumerate(rows) if r.kind == kind),
                  key=lambda i: (-rows[i].duration_us, i))


def select(rows, tools=64, models=68):
    """Keep failed calls and neighboring chats first. Fill spare slots by duration."""
    ordered_tools = ranked(rows, "tool")
    ordered_models = ranked(rows, "model")
    if not 0 <= tools <= len(ordered_tools) or not 0 <= models <= len(ordered_models):
        raise ValueError("Budget outside available calls")
    adjacent = neighbors(rows)
    required = set().union(*adjacent.values())
    if len(adjacent) > tools or len(required) > models:
        raise ValueError("Required evidence exceeds budget")
    control = set(ordered_tools[:tools] + ordered_models[:models])
    chosen_tools = sorted(ordered_tools, key=lambda i: i not in adjacent)[:tools]
    chosen_models = sorted(ordered_models, key=lambda i: i not in required)[:models]
    return control, set(chosen_tools + chosen_models)


def metrics(rows, selection):
    adjacent = neighbors(rows)
    visible = selection.intersection(adjacent)
    duration = sum(r.duration_us for r in rows if r.kind == "tool")
    retained = sum(rows[i].duration_us for i in selection if rows[i].kind == "tool")
    complete = sum(len(adjacent[i]) == 2 and adjacent[i] <= selection for i in visible)
    return (len(visible), complete if any(r.kind == "model" for r in rows) else None,
            round(100 * retained / duration, 2) if duration else None)


if __name__ == "__main__":
    print("run,policy,calls,selected,failures,visible,both_neighbors,tool_time_pct")
    for name in ("m4", "run28", "run38", "run39", "run40"):
        data = load(name)
        slow, revised = select(data, models=68 if name == "m4" else 0)
        choices = {"longest": slow, "failure-aware": revised}
        if name == "m4":
            choices["original"] = set(ranked(data, "tool")[:30])
        for policy, chosen in choices.items():
            count, both, pct = metrics(data, chosen)
            print(name, policy, len(data), len(chosen), len(neighbors(data)), count,
                  both if both is not None else "NA", pct, sep=",")
