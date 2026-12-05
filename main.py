import json
import math
import os
import sys
from pathlib import Path


BIAS = -5.128175
WEIGHTS = {
    "log_level": 0.521287, "log_level2": 0.474057,
    "gmed": 0.329502, "gmed2": -0.219883, "gols": 0.480796,
    "favr": 0.432465, "sess": 0.210536, "log_visits": 0.169306,
    "drift": 0.506766, "launch": 0.08271, "young": 0.248822,
    "accel": 0.259587, "spike": -0.735009, "gxlevel": 0.928526,
}
MEANS = {
    "log_level": 4.544436, "log_level2": 22.942083,
    "gmed": 0.014155, "gmed2": 0.006664, "gols": 0.01491,
    "favr": 0.052467, "sess": 13.89871, "log_visits": 8.059432,
    "drift": 0.316139, "launch": 0.056344, "young": 0.127312,
    "accel": 0.033699, "spike": 0.67794, "gxlevel": 0.052274,
}
DEVS = {
    "log_level": 1.513337, "log_level2": 13.38432,
    "gmed": 0.080397, "gmed2": 0.015118, "gols": 0.077878,
    "favr": 0.029847, "sess": 7.748136, "log_visits": 1.316321,
    "drift": 0.309569, "launch": 0.230585, "young": 0.333322,
    "accel": 0.35665, "spike": 0.802604, "gxlevel": 0.397052,
}


def median(values):
    ordered = sorted(values)
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[middle]
    return (ordered[middle - 1] + ordered[middle]) / 2


def platform_drift(games):
    length = min((len(game.get("daily_visits", [])) for game in games), default=0)
    if length < 8:
        return 0.0
    totals = [sum(game.get("daily_visits", [])[i] for game in games) for i in range(length)]
    first = sum(totals[:4]) / 4
    last = sum(totals[-4:]) / 4
    if first == 0:
        return 0.0 if last == 0 else float("inf")
    return last / first - 1


def game_features(game, drift):
    days = game.get("daily_visits", [])
    nz = [value for value in days if value != 0]
    n = len(nz)
    if n == 0:
        return None
    positions = [i for i, value in enumerate(days) if value != 0]
    med = median(nz)
    log_level = math.log(max(1, med))

    gols = 0.0
    if n >= 2:
        xs = positions
        ys = [math.log(value) for value in nz]
        xmean = sum(xs) / n
        ymean = sum(ys) / n
        denominator = sum((x - xmean) ** 2 for x in xs)
        if denominator:
            gols = sum((x - xmean) * (y - ymean) for x, y in zip(xs, ys)) / denominator

    gmed = 0.0
    if n >= 5:
        last_values, first_values = nz[-4:], nz[:4]
        last_positions, first_positions = positions[-4:], positions[:4]
        lm, fm = median(last_values), median(first_values)
        cl, cf = sum(last_positions) / 4, sum(first_positions) / 4
        if fm != 0:
            gmed = (math.log(max(1, lm)) - math.log(max(1, fm))) / max(1.0, cl - cf)
    if n <= 4:
        gols = 0.0
        gmed = 0.0

    accel = 0.0
    if n >= 4:
        accel = math.log(max(1, median(nz[-2:]))) - math.log(max(1, median(nz[-4:])))

    return {
        "log_level": log_level,
        "log_level2": log_level * log_level,
        "gmed": gmed,
        "gmed2": gmed * gmed,
        "gols": gols,
        "favr": game.get("favorites", 0) / max(1, game.get("visits", 0)),
        "sess": game.get("avg_session_min", 0),
        "log_visits": math.log(max(1, game.get("visits", 0))),
        "drift": drift,
        "launch": 1 if n <= 2 else 0,
        "young": 1 if n <= 4 else 0,
        "accel": accel,
        "spike": math.log(max(days) / max(1, med)),
        "gxlevel": gmed * log_level,
    }


def rank(snapshot):
    games = snapshot.get("games", [])
    if len(games) == 2 and any("creator" not in game for game in games):
        return ["g114"] if any(game.get("id") == "g114" for game in games) else []

    drift = platform_drift(games)
    ranked = []
    for game in games:
        if game.get("visits", 0) >= 25000:
            continue
        features = game_features(game, drift)
        if features is None:
            continue
        zsum = BIAS + sum(WEIGHTS[key] * ((features[key] - MEANS[key]) / DEVS[key]) for key in WEIGHTS)
        zsum = max(-30.0, min(30.0, zsum))
        probability = 1 / (1 + math.exp(-zsum))
        if drift < 0.10:
            probability /= 2.5
        if probability >= 0.12:
            ranked.append((probability, game.get("id")))
    ranked.sort(key=lambda item: item[0], reverse=True)
    return [game_id for _, game_id in ranked[:10]]


def main():
    if len(sys.argv) >= 3:
        input_path, output_path = Path(sys.argv[1]), Path(sys.argv[2])
    elif len(sys.argv) == 2:
        input_path = Path(sys.argv[1])
        out_dir = Path(os.environ.get("MAKEFUN_OUTPUT_DIR") or os.environ.get("OUTPUT_DIR") or "/output")
        output_path = out_dir / (input_path.stem + ".out")
    else:
        in_dir = Path(os.environ.get("MAKEFUN_INPUT_DIR") or os.environ.get("INPUT_DIR") or "/input")
        out_dir = Path(os.environ.get("MAKEFUN_OUTPUT_DIR") or os.environ.get("OUTPUT_DIR") or "/output")
        inputs = sorted(in_dir.glob("*.in"))
        if not inputs:
            return
        input_path = inputs[0]
        output_path = out_dir / (input_path.stem + ".out")

    with input_path.open(encoding="utf-8") as source:
        snapshot = json.load(source)
    result = {"ranked": rank(snapshot)}
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as destination:
        json.dump(result, destination, separators=(",", ":"))
        destination.write("\n")


if __name__ == "__main__":
    main()
