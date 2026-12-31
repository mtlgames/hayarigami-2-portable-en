"""The English image drawn: the sizes tools/fit.py assumes are the ones on screen, and the widest cases stay inside.

    python -X utf8 tools/screens.py [--out work/qa/screens]

One cold boot of the built ISO, reading the game's glyph lists: the widest Reasoning Logic topic and profile line, the
centred title of story:408c3c, and the longest name the entry takes (eight full-width kana twice) in dialogue, in the
full name's confirmation and on a save slot. Shots and glyph lists stay in --out. Exit 1 on the first miss."""
import argparse
import json
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image

import fit
import insert
from paths import BUILD, ROOT

sys.path.append(str(ROOT / "tools/debug"))
import measure  # noqa: E402
import view  # noqa: E402
import warp  # noqa: E402
from probe import capture, route, stage  # noqa: E402
from textfmt import XOR, require  # noqa: E402
from warp import psp  # noqa: E402

DRAW_TOPIC, DRAW_PROFILE = 0x08844154, 0x0884407C  # the calls that draw a topic's strip and a profile's line
NAMES = 0x0893A082  # surname, then given name 32 bytes on
SURNAME, GIVEN = "あ" * fit.NAME_CELLS, "ぬ" * fit.NAME_CELLS
SCREEN = 480


class Screens(measure.Tour):
    hooks = {}

    def step(self, df, keys=set()):
        """As Driver.step; at each address of self.hooks the text of the string about to be drawn ($a3) is replaced."""
        if not self.hooks:
            return super().step(df, keys)
        ws = self.run.ws
        self.run.press(keys)
        self.f += df
        target = self.run.base + round(self.f * psp.FRAME_US)
        while ws.call("cpu.status")["us"] < target - 100:
            if ws.call("cpu.status")["stepping"]:
                ws.call("cpu.runUntilTime", us=target)
            stop = self.run.wait_stop(target)
            if stop.get("pc") in self.hooks:
                at = ws.call("cpu.getReg", name="a3")["uintValue"]
                self.wbytes(at, self.hooks[stop["pc"]].encode() + b"\0")

    def hook(self, address, text):
        self.hooks = {address: text}
        self.run.ws.call("cpu.breakpoint.add", address=address)

    def unhook(self):
        for address in self.hooks:
            self.run.ws.call("cpu.breakpoint.remove", address=address)
        self.hooks = {}

    def drawn(self, out, name, text, percent):
        """The glyph records (x, y) of `text` on the last shot `name`, each at `percent` and on the screen."""
        records = [line.split("\t") for line in (out / f"{name}.txt").read_text(encoding="utf-8").split("\n")]
        shown = "".join(r[4].replace("\0", "")[:1] or "?" for r in records)
        at = shown.rfind(text)
        require(at >= 0, f"{name}: {text!r} is not drawn; {shown[-300:]!r}")
        found = records[at:at + len(text)]
        sizes = {int(r[5].strip("[]").split(",")[0]) for r in found}
        require(sizes == {percent}, f"{name}: {text!r} is drawn at {sizes}%, the fitter assumes {percent}%")
        xs = [int(r[0]) for r in found]
        right = max(x + 32 * percent // 100 for x, r in zip(xs, found) if r[4].strip("\0 "))
        require(min(xs) >= 0 and right <= SCREEN, f"{name}: {text!r} spans {min(xs)}..{right}")
        print(f"ok {name}: {text!r} at {percent}%, x {min(xs)}..{right}")
        return [(int(r[0]), int(r[1])) for r in found]

    def show(self, label, marker):
        """Stage the English message of `label` that holds `marker`."""
        raw = marker.encode("cp932").translate(XOR)
        msg, end, _, choice = next(m for m in self.msgs if m[2] == label and raw in self.st[m[0]:m[1]])
        stage(self, view.stage_payload(self.st, msg, end, choice))
        self.step(400)


def rows(name):
    return json.loads((ROOT / f"script/{name}.json").read_text(encoding="utf-8"))


def widest(box, scale):
    """The widest line of the logic texts of `box`, as the build lays it out."""
    lines = []
    for row in rows("logic"):
        if row["box"] == box and row["status"] != "data":
            text = fit.profile(row["en"], row["jp"]) if box == "logic_profile" else row["en"]
            lines += text.split("[n]")
    return max(lines, key=lambda line: fit.width(line, "A", scale))


def logic(tour, out):
    topic, line = widest("logic_topic", 60), widest("logic_profile", 67)
    tour.load()
    route(tour, "flags menu up*4 circle +150 @board square +90")
    tour.hook(DRAW_TOPIC, topic)
    route(tour, "circle +90 down +20 @topic")
    tour.unhook()
    tour.drawn(out, "topic", topic, 60)
    tour.load()
    tour.wbytes(0x08939882, b"\xff" * 250)
    tour.wbytes(warp.ADDR_GAME_FLAGS, b"\x09")
    route(tour, "menu up*4 circle +150 square +90 circle +90")
    tour.hook(DRAW_PROFILE, line)
    route(tour, "square +90 @profile")
    tour.unhook()
    tour.drawn(out, "profile", line, 67)


def title(tour, out):
    tour.load()
    tour.show(70101, "'The Human-Faced Dog")
    capture(tour, "title")
    at = tour.drawn(out, "title", "'The Human-Faced Dog'", 75)
    middle = (at[0][0] + at[-1][0] + 8) // 2
    require(abs(middle - SCREEN // 2) <= 12, f"title: centred on x {middle}")


def set_name(tour, slot, name):
    raw = name if isinstance(name, bytes) else name.encode("cp932")
    tour.wbytes(NAMES + 32 * slot, raw.ljust(32, b"\0"))


def names(tour, out):
    tour.load()
    set_name(tour, 0, SURNAME)
    set_name(tour, 1, GIVEN)
    tour.show(10502, "All right.")
    capture(tour, "dialogue")
    for text in (SURNAME, '-kun..."'):
        at = tour.drawn(out, "dialogue", text, 67)
        require(at[-1][0] + 21 <= 16 + fit.LINE, f"dialogue: {text!r} leaves the window at {at[-1]}")
    warp.story_menu(tour, "name")
    route(tour, "start +30 left circle +140 start +30")
    set_name(tour, 0, SURNAME)  # the press that opened the entry typed a key over its last letter
    route(tour, "left circle +150 @confirm")
    name = tour.drawn(out, "confirm", GIVEN, 75) + tour.drawn(out, "confirm", SURNAME, 75)
    question = tour.drawn(out, "confirm", "Is this name correct?", 75)
    require(name[0][0] < name[-1][0] and question[0][1] > name[0][1], "confirm: given name, surname, then question")
    route(tour, "left circle +90")
    if tour.mode() == 0x461:
        route(tour, "cross +90")
    require(tour.mode() == 0xC9, "name change did not return to story")
    route(tour, "menu up*5 circle +1100")
    require(tour.mode() == 0xB, "save menu not open")
    # the slot holds 25 bytes: two long kana names leave the given name, two long Latin ones fit at a byte a letter
    for shot, shown in (("slot-kana", GIVEN), ("slot-latin", "W" * 8 + " " + "M" * 8)):
        if shot == "slot-latin":  # the name is composed as the menu opens: leave it and come back
            for slot, letter in enumerate("MW"):  # surname, given name
                set_name(tour, slot, insert.latin(letter * fit.NAME_CELLS))
            route(tour, "cross +90")
            if tour.mode() == 0x461:
                route(tour, "cross +90")
            require(tour.mode() == 0xC9, "save menu did not close")
            route(tour, "menu circle +1100")  # the menu reopens on Save
            require(tour.mode() == 0xB, "save menu not open")
        route(tour, f"circle +60 left circle +700 @saved-{shot} circle +90 @{shot}")
        if shot == "slot-latin":
            check_saved_dialog(tour, out, f"saved-{shot}")
        records = [line.split("\t") for line in (out / f"{shot}.txt").read_text(encoding="utf-8").split("\n")]
        first = "".join(r[4].replace("\0", "")[:1] or "?" for r in records).rfind(shown)
        require(first >= 0, f"{shot}: {shown!r} is not shown")
        percent = int(records[first][5].strip("[]").split(",")[0])
        tour.drawn(out, shot, shown, percent)
        require(SURNAME[0] not in records[first + len(shown)][4], f"{shot}: more than the field holds")


def check_saved_dialog(tour, out, name):
    """Save completion dialog: 67% text, with both button icons inside their measured gaps."""
    tour.drawn(out, name, "Saving is complete.", 67)
    line = tour.drawn(out, name, "     or      button to continue.", 67)
    # Gap 1: x[0]..x[5] ("     " before "or"); Gap 2: x[7]..x[13] ("      " between "or" and "button")
    y = line[0][1]
    im = np.array(Image.open(out / f"{name}.png").convert("RGB"))
    # Background of the dark red dialog box just above the text line
    bg = im[y - 4, line[0][0] + 4:line[5][0] - 4].mean(axis=0)
    for label, x0, x1 in (("circle", line[0][0], line[5][0]), ("cross", line[7][0] + 10, line[13][0])):
        patch = im[y:y + 22, x0:x1]
        lit = np.where((np.abs(patch.astype(float) - bg).max(axis=2) > 25).any(axis=0))[0]
        require(len(lit) >= 14, f"{name}: {label} icon missing from gap {x0}..{x1} (lit={len(lit)})")
    print(f"ok {name}: button icons seated in gaps")


def replay(tour, out):
    """Backlog and save preview: full text, 67% size, and bounds on long first lines (story:00fa64, story:061e28)."""
    line0 = "A certain truth is recorded in the scripture"
    tour.load()
    capture(tour, "story-long")
    at = tour.drawn(out, "story-long", line0, 67)
    require(at[0][0] >= 0 and at[-1][0] + 21 <= 16 + fit.LINE, f"story-long: {at[0][0]}..{at[-1][0]+21}")
    # Backlog: advance one line, open backlog with R, confirm all three lines fit at 67%
    route(tour, "circle +240 rtrigger +90 @backlog-long")
    for text in (line0, "known as the Mahaparinirvana Sutra, and", "in Muju Dogyo's Zotanshu."):
        at = tour.drawn(out, "backlog-long", text, 67)
        require(at[0][0] >= 0 and at[-1][0] + 21 <= 16 + fit.BACKLOG,
                f"backlog-long: {text!r} spans {at[0][0]}..{at[-1][0]+21}")
    # Save preview on story:00fa64 (wide first line)
    tour.load()
    route(tour, "menu circle +1100")
    require(tour.mode() == 0xB, "save menu not open for 00fa64")
    route(tour, "circle +60 left circle +700 @saved-wide circle +90 @preview-wide")
    check_saved_dialog(tour, out, "saved-wide")
    at = tour.drawn(out, "preview-wide", line0, 67)
    require(at[0][0] >= 0 and at[-1][0] + 21 <= 12 + fit.PREVIEW,
            f"preview-wide: {at[0][0]}..{at[-1][0]+21}")
    # Save preview on story:061e28 (49 characters: exceeds the original 46-cell limit)
    long_line = "\"No, it's all right... Don't let it bother you...\""
    tour.load()
    tour.show(15021, "Don't let it bother")
    route(tour, "menu circle +1100")
    require(tour.mode() == 0xB, "save menu not open for 061e28")
    route(tour, "down circle +60 left circle +700 circle +90 @preview-long")
    at = tour.drawn(out, "preview-long", long_line, 67)
    require(at[0][0] >= 0 and at[-1][0] + 21 <= 12 + fit.PREVIEW,
            f"preview-long: {at[0][0]}..{at[-1][0]+21}")


def main(out):
    out.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out) as tmp:
        run = psp.Run(psp.find_emu(None), str(BUILD), str(out), memstick=str(Path(tmp) / "ms"),
                      extra=("--memread=break", "--memwrite=break", f"--appendconfig={warp.PLAIN_INI.resolve()}"))
        try:
            print("PPSSPP PID", run.p.pid, flush=True)
            run.end = time.time() + 360
            tour = Screens(run, BUILD, tmp)
            logic(tour, out)
            title(tour, out)
            replay(tour, out)
            names(tour, out)
        finally:
            run.close()
    print("screens: ok")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "work/qa/screens")
    main(parser.parse_args().out.resolve())
