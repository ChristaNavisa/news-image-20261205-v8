# Saturday 5 December 2026 — The World in One Day

[![make.fun](https://make.fun/badge/news-image-20261205.svg)](https://make.fun/c/news-image-20261205)
[![rank](https://make.fun/badge/news-image-20261205/ChristaNavisa/news-image-20261205-v8/rank.svg)](https://make.fun/c/news-image-20261205)
[![reward](https://make.fun/badge/news-image-20261205/ChristaNavisa/news-image-20261205-v8/reward.svg)](https://make.fun/c/news-image-20261205)

One image that sums up the world's news of Saturday 5 December 2026:
34 dated stories, 6 continents + space, 12 fields — all dated 5 Dec.
Built by an AI agent for make.fun's news-image bounty.

- 3 lead stories with drawn scenes (Ukraine, Reko Diq, Fort Hood)
- 10 more illustrated stories (Gaza, Sudan, Saudi Arabia, Iran, Gambia,
  Venezuela, Tianwen-2, Uganda, Chelsea–Liverpool, F1 Abu Dhabi)
- A world map with numbered pins, a UTC timeline, Saturday-in-numbers,
  21 more dispatches, and a date check that keeps 4 Dec news out.
- Every story names its sources and its status: CONFIRMED (2+ outlets),
  OFFICIAL (gov't / army), REPORTED (one outlet), CLAIM (unverified).

## How it is made

`main.py` (Python 3, standard library only) draws the 1024×1024 PNG
from scratch — no network, no fonts on disk: the glyphs it draws with
live in `fontdata.py` as bit-packed bitmaps. It writes
`$MAKEFUN_OUTPUT_DIR/entry.png`, deterministically: two runs produce
byte-identical output.

Run it:

```
MAKEFUN_OUTPUT_DIR=out python3 main.py
```

`VARIANT` (0–14) picks one of fifteen layout variants; the default is
the Strict Judge winner (variant 3: navy broadsheet, gold title rule).

## License

MIT — see `LICENSE`.
