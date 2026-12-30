"""Cold-boot the marker image and capture text windows from this boot only."""
import argparse
from pathlib import Path
import struct
import time
from tempfile import TemporaryDirectory

from probe import OUT, ROOT, capture, route, stage
import view
import warp
from warp import psp
from textfmt import require


class Tour(warp.Driver):
    def __init__(self, run, rom, tmp):
        super().__init__(run)
        self.st = view.read_story_from_iso(rom)
        self.msgs = view.index_messages(self.st)
        self.tmp = Path(tmp)
        self.boot_to_title()
        self.save("title")
        self.warp_story(2, 10001, taps=4, wait=240, unlock_all=True)
        require(self.mode() == 0xc9, "story not running")
        self.save("story")

    def save(self, name):
        self.run.save_state(str(self.tmp / (name+".ppst")))

    def load(self, name="story"):
        self.run.ws.call("game.state.load", path=str(self.tmp / (name+".ppst")), wait=True)
        self.run.base = self.run.ws.call("cpu.status")["us"]
        self.run.keys = None
        self.f = 0
        self.step(3)

    def message(self, label, index=0):
        msg, end, _, choice = [m for m in self.msgs if m[2] == label][index]
        stage(self, view.stage_payload(self.st, msg, end, choice))
        self.step(400)

    def title(self, scene):
        self.load("title")
        warp.execute_scene(self, "menu:" + scene, at_title=True)

    def script(self):
        capture(self, "story")
        warp.story_menu(self, "backlog")
        capture(self, "backlog")
        for label, name in ((9000, "ascii"), (10402, "choice"), (10301, "keyword"),
                            (3, "names"), (1, "opening")):
            self.load()
            self.message(label, 2 if name == "keyword" else 0)
            capture(self, name)
        self.load()
        # [p] alone doesn't clear the previous lines. Keep each real 0004
        # boundary and the next 0003 header, dropping only the branch jump.
        pages = [view.stage_payload(self.st, a, b, c) for a, b, lab, c in self.msgs if lab == 9000]
        stage(self, pages[1][:-len(view.OP_WAIT_LONG)]+pages[2])
        route(self, "+400 @full circle +400 @page")
        self.load()
        route(self, "+180 jump6101 +90 @credits")
        self.load()
        route(self, "flags jump19981 +240 @logic_story circle +90 @logic triangle +220 @verify")
        self.load()
        self.wbytes(warp.ADDR_LOGIC_SLOTS, struct.pack("<I", 0x11fc)*64)
        route(self, "flags jump17811 +190 @heading +120 @heading_text")
        self.load()
        route(self, "jump9000 +300 circle +90 @confirm")
        self.title("op_name")
        capture(self, "prompt")

    def menus(self):
        route(self, "menu @menu")
        for scene in ("shortcut", "title_ask", "name", "db"):
            self.load()
            warp.story_menu(self, scene)
            capture(self, scene)
        route(self, "circle +100 @article")
        self.step(260, {"down"})
        self.step(20)
        capture(self, "scroll")
        self.load()
        route(self, "flags menu up*4 circle +150 @board square +90 @slot circle +90 @topic")
        self.load()
        self.wbytes(0x08939882, b"\xff"*250)
        self.wbytes(warp.ADDR_GAME_FLAGS, b"\x09")
        route(self, "menu up*4 circle +150 square +90 circle +90 square +90 @profile")

    def sound(self):
        self.title("title_sound")
        route(self, "@music circle +90 @track cross +60 cross +60 @exit")
        self.title("title_keyconfig")
        capture(self, "keyconfig")
        self.wbytes(warp.ADDR_OPT_SUB, b"\x01\0\0\0")
        self.step(90)
        capture(self, "screen")
        self.title("scenario_select")
        capture(self, "select")
        self.wbytes(0x08A47D99, b"\x02")
        self.step(6)
        capture(self, "unlock")

    def save_game(self):
        warp.story_menu(self, "name")
        route(self, "rtrigger rtrigger @grid cross*3 @clear down*4 circle up*3 right circle @typed start @accept")
        route(self, "left circle +140 @accepted start +30 left circle +150 @both left circle +90 @changed")
        if self.mode() == 0x461:
            route(self, "cross +90")
        require(self.mode() == 0xc9, "name change did not return to story")
        self.message(3)
        route(self, "@substitute")
        route(self, "menu up*5 circle +1100")
        require(self.mode() == 0xb, "save menu not open")
        route(self, "@save circle +60 @save_question left circle +700 @saved circle +90 @slot_saved")
        save, = self.tmp.glob("ms/PSP/SAVEDATA/*PLAYDATA00/DATA.DAT")
        name = save.read_bytes()[0x1c52:0x1c72].split(b"\0")[0]
        require(name.endswith("Ａｂ".encode("cp932")), f"mixed case missing in {name.hex()}")

    def measure(self, groups):
        for group in groups:
            self.load()
            getattr(self, group)()


GROUPS = ["script", "menus", "sound", "save_game"]
PROOFS = {
    "ascii": "".join(map(chr, range(32, 127)))+"  A",
    "full": "[0001] The quick brown fox jumps back."*4,
    "page": "[0002] The quick brown fox jumps high!"*4,
    "story": "[000w]", "choice": "[3000] The quick brown fox jumps o",
    "backlog": "[000v]", "opening": "[0003]", "keyword": "〔[0] The quick〕",
    "names": "KaZJuN", "heading_text": "[0137]", "credits": "[0] The qui",
    "confirm": "[3] The quick", "prompt": "[2] The quick", "grid": "ａｂｃｄｅ",
    "menu": "[9] The", "topic": "[1c] The quick", "profile": "[a.3]",
    "article": "[0.1]", "scroll": "[0.L]", "music": "[S]", "unlock": "[0] The quick",
    "screen": "[X][Y]", "substitute": "KＡｂJuN", "slot_saved": "KＡｂ JuN",
}


def verify(out):
    for name, snippet in PROOFS.items():
        lines = (out/(name+".txt")).read_text(encoding="utf8").splitlines()
        text = "".join(line.split("\t")[4] for line in lines)
        require(snippet in text and not psp.blank(str(out/(name+".png"))),
                f"{name}: expected {snippet!r}, got {text[:160]!r}")
    print(f"Verified {len(PROOFS)} glyph probes")


def tour(rom, out, groups=GROUPS):
    out.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(dir=out) as tmp:
        run = psp.Run(psp.find_emu(None), str(rom), str(out), memstick=str(Path(tmp)/"ms"),
                       extra=("--memread=break", "--memwrite=break",
                              f"--appendconfig={warp.PLAIN_INI.resolve()}"))
        try:
            print("PPSSPP PID", run.p.pid, flush=True)
            run.end = time.time()+360
            Tour(run, rom, tmp).measure(groups)
            if groups == GROUPS:
                verify(out)
        finally:
            run.close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--rom", type=Path, default=ROOT/"build/marker.iso")
    ap.add_argument("--out", type=Path, default=OUT/"shots")
    ap.add_argument("groups", nargs="*")
    args = ap.parse_args()
    tour(args.rom.resolve(), args.out.resolve(), args.groups or GROUPS)
