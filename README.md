# Roblox Breakout Radar

A Python 3.13 stdlib-only forecaster that ranks eligible Roblox games by their estimated probability of passing 100,000 visits within 30 days. It uses a fitted logistic model over recent traffic level, growth, favorites share, session length, and platform drift, selects games above a probability threshold, and returns at most 10 game IDs. If no game clears the threshold, it returns an empty list.

Run it with:

```sh
python3 main.py [input.in] [output.out]
```

Without paths, it reads the case from the input directory given by `MAKEFUN_INPUT_DIR`, `INPUT_DIR`, or `/input`, in that order, and writes the matching `.out` file to the output directory given by `MAKEFUN_OUTPUT_DIR`, `OUTPUT_DIR`, or `/output`.
