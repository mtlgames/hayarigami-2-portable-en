"""The 36 topic headlines of the Deduction Logic screens (dat_0765-0800), group `menus`.

    python -X utf8 tools/gfx_headlines.py [KEY ..]

Left-aligned where the Japanese starts. A texture is as wide as its Japanese line, so a longer English title is first set
a little narrower and smaller, and where that is not enough it takes two lines."""
import sys
from pathlib import Path

import numpy as np

sys.path.append(str(Path(__file__).resolve().parent))
import gfxkit as kit  # noqa: E402

TITLES = [  # dat_0765 on; "|" is where a title breaks if it needs two lines
    "What Lay Hidden|Under the Mirror...", "Seen Through|the Mail Slot", "The Haunting|of Room 202",
    "The Forger Is...", "Keiichi Kasuga's|Death and Yukino", "The Bruises|on the Body", "Kokuanten", "A Faint Unease",
    "The Purpose|of the Bug", "Kazushi|Nogami", "Nogami's|Death", "Mai or Wakana...", "Mai and Wakana's|Connection",
    "The White Mist|in the Photo", "The Truth of Rio|Igarashi's Death", "What the Spirit|Photo Means...",
    "Who Moved|the Naraku", "The Bloodstained|Hairbrush", "The Motive for|the Actor's Murder", "The Message|in the Photo",
    "Mail from the Dead", "The Source|of the Unease", "Sayaka Tsuji's|Proxy", "Who Took|the Organs...",
    "The Culprit's|Identity", "Doubts About the Crime", "The Return|of the Dead", "On Tani's Actions",
    "The Girl of|Unknown Origin", "The Old|Woman's Ring", "The Bloodstained|Woman", "What I Can Do...",
    "Momoyo Hishida's|Cause of Death", "The Two|and Hosaka", "The Changing|Urban Legend", "The Pursuer's|Identity"]
KEYS = [f"dat_{765 + i:04d}" for i in range(len(TITLES))]

FONT, SIZE = "OldStandard-Bold.ttf", 22
EDGE, EDGE_WIDTH = (48, 2, 2), 1.7
FILL_TOP, FILL_LOW = np.array((250.0, 251.0, 246.0)), np.array((236.0, 232.0, 222.0))


def layout(title, room):
    """(lines, size, squeeze, baselines) for a title in `room` pixels."""
    one = title.replace("|", " ")
    factor = room / kit.measure(one, FONT, SIZE)
    if factor >= 1:
        return [one], SIZE, 1.0, [21]
    if factor >= 0.54:  # one line: a little smaller and a little narrower, in equal parts (keeps all 36 single-line)
        size = max(16.5, int(SIZE * factor ** 0.5 * 2) / 2)
        return [one], size, min(1.0, factor * SIZE / size), [21 if size > 19 else 20]
    lines = title.split("|")
    widest = max(kit.measure(s, FONT, 14) for s in lines)
    return lines, 14, min(1.0, room / widest), [11, 25]


def draw(key):
    title = TITLES[KEYS.index(key)]
    a = kit.open(key)
    start = int(np.nonzero((a[..., 3] > 200).any(0))[0][0])  # outer edge of the original's rim
    a[:] = 0
    x = start + 1
    lines, size, squeeze, baselines = layout(title, a.shape[1] - x - 4)
    ink = np.zeros(a.shape[:2])
    for line, baseline in zip(lines, baselines):
        ink = np.maximum(ink, kit.coverage(a.shape, line, FONT, size, x + 1, baseline, squeeze=squeeze))
    edge_width = EDGE_WIDTH if len(lines) == 1 else 1.2
    rim = kit.grown(ink, edge_width)
    kit.paint(a, kit.blurred(kit.shifted(rim, 1.5, 1.5), 0.9) * 0.7, (12, 0, 0))
    kit.paint(a, np.clip(rim * 1.15, 0, 1), EDGE)
    shade = np.zeros(a.shape[:2] + (3,))
    for baseline in baselines:
        top = baseline - round(kit.cap_height(FONT, size))
        for y in range(max(0, top - 3), min(a.shape[0], baseline + 6)):
            t = np.clip((y - top) / (baseline - top), 0, 1)
            shade[y] = FILL_TOP + (FILL_LOW - FILL_TOP) * t
    kit.paint(a, np.clip(ink * 1.1, 0, 1), shade)
    kit.save(a, "menus", key)
    return len(lines), size, round(squeeze, 2)


def main():
    for key in sys.argv[1:] or KEYS:
        print(key, *draw(key))


if __name__ == "__main__":
    main()
