"""Engine patches to BOOT.BIN (docs/re/text-engine.md). Addresses are virtual; the file offset is address - BASE.

The menu readers step two bytes a character. Rather than rewrite them, the copy they read is widened: an ASCII byte
becomes `b, 0`, the code the glyph lookup already takes. Each patched instruction is checked against the original."""
import capstone
from keystone import KS_ARCH_MIPS, KS_MODE_LITTLE_ENDIAN, KS_MODE_MIPS32, Ks

from system_text import BASE
from textfmt import require

# Unreferenced libgum functions: no jal, j, branch, lui pair or data pointer leads into 08855894..08855BDC or SCRATCH.
CODE_CAVE, CODE_SIZE = 0x08855894, 840
SCRATCH, SCRATCH_SIZE = 0x08854CA4, 364
QUEUE = 63  # one-byte letters of one string: the menu queue keeps 64 bytes (0883EAD0)
PREVIEW_BYTES = 91  # one-byte letters in the 92-byte save preview (SAVE_HDR + 0x64) + NUL

KS = Ks(KS_ARCH_MIPS, KS_MODE_MIPS32 | KS_MODE_LITTLE_ENDIAN)
CS = capstone.Cs(capstone.CS_ARCH_MIPS, capstone.CS_MODE_MIPS32 | capstone.CS_MODE_LITTLE_ENDIAN)


REGISTERS = {"$v1": 3, "$t0": 8, "$t1": 9, "$t2": 10, "$t3": 11, "$t4": 12, "$t5": 13, "$t6": 14}
SLOT_NAME = 25  # bytes: the save header's name field ends where the timestamp begins (0x12 + 26)


def assemble(lines, at):
    """lines: one instruction each, or "label:". Branch targets are labels."""
    labels, code = {}, []
    for line in lines:
        if line.endswith(":"):
            labels[line[:-1]] = at + 4*len(code)
        else:
            code.append(line)
    out = bytearray()
    for i, line in enumerate(code):
        words = line.replace(",", " ").split()
        if words[0] in ("b", "beqz", "bnez"):  # keystone mistakes branch offsets: encode them here
            offset = (labels[words[-1]] - (at + 4*i) - 4) >> 2
            register = 0 if words[0] == "b" else REGISTERS[words[1]]
            major = 5 if words[0] == "bnez" else 4
            out += (major << 26 | register << 21 | offset & 0xFFFF).to_bytes(4, "little")
            continue
        data, _ = KS.asm(line, at + 4*i)
        if words[0] in ("jr", "jal", "j"):
            data = data[:4]  # keystone appends a delay slot; the source has its own
        require(len(data) == 4, f"{line!r} is {len(data)} bytes")
        out += bytes(data)
    return bytes(out)


def show(word, at):
    i = next(CS.disasm(word, at))
    return f"{i.mnemonic} {i.op_str}".strip()


PATCHED = []  # addresses of the instructions replaced, for tools/scope.py


def patch(elf, at, old, new, write=None):
    """Replace one instruction, `old` as capstone prints it."""
    PATCHED.append(at)
    offset = at - BASE
    found = show(bytes(elf[offset:offset+4]), at)
    require(found == old, f"{at:08x} is {found!r}, not {old!r}")
    code = assemble([new], at)
    if write is None:
        elf[offset:offset+4] = code
    else:
        write(offset, code, f"engine:{at:08x}")


# widen(to, from, bytes): in place of the draw routine's memcpy into its zeroed 1 KB stack buffer.
WIDEN = [
    "addu $t0, $a1, $a2",
    "top:",
    "sltu $t1, $a1, $t0",
    "beqz $t1, done",
    "nop",
    "lbu $t2, 0($a1)",
    "addiu $a1, $a1, 1",
    "sb $t2, 0($a0)",
    "sltiu $t3, $t2, 0x80",
    "bnez $t3, single",
    "addiu $a0, $a0, 1",
    "lbu $t2, 0($a1)",
    "addiu $a1, $a1, 1",
    "sb $t2, 0($a0)",
    "b top",
    "addiu $a0, $a0, 1",
    "single:",
    "sb $zero, 0($a0)",
    "b top",
    "addiu $a0, $a0, 1",
    "done:",
    "jr $ra",
    "sb $zero, 0($a0)",
]


def measured():
    """In place of `move $s2, $a0` in the measure routine: $s2 reads a widened copy. Keeps $a1, $a2, $v1."""
    return address("$t4", SCRATCH) + [
        "move $s2, $t4",
        f"addiu $t5, $t4, {2*QUEUE}",
        "top:",
        "lbu $t2, 0($a0)",
        "beqz $t2, done",
        "sltu $t1, $t4, $t5",
        "beqz $t1, done",
        "addiu $a0, $a0, 1",
        "sb $t2, 0($t4)",
        "sltiu $t3, $t2, 0x80",
        "bnez $t3, single",
        "addiu $t4, $t4, 1",
        "lbu $t2, 0($a0)",
        "addiu $a0, $a0, 1",
        "sb $t2, 0($t4)",
        "b top",
        "addiu $t4, $t4, 1",
        "single:",
        "sb $zero, 0($t4)",
        "b top",
        "addiu $t4, $t4, 1",
        "done:",
        "jr $ra",
        "sb $zero, 0($t4)",
    ]


def address(register, value):
    high, low = value + 0x8000 >> 16, value & 0xFFFF
    return [f"lui {register}, {high:#x}", f"addiu {register}, {register}, {low - 0x10000 if low >= 0x8000 else low}"]


def article():
    """In place of `sw $a3, 0x38($sp)` in the database's line draw (0884CB58), which copies the line byte by byte
    into two halfwords and steps two: the pointer it keeps is a widened copy. Keeps $t0..$t2."""
    return address("$t4", SCRATCH + 2*QUEUE + 2) + [
        "sw $t4, 0x38($sp)",
        f"addiu $t5, $t4, {2*QUEUE}",
        "top:",
        "lbu $t3, 0($a3)",
        "beqz $t3, done",
        "sltu $v1, $t4, $t5",
        "beqz $v1, done",
        "addiu $a3, $a3, 1",
        "sb $t3, 0($t4)",
        "sltiu $v1, $t3, 0x80",
        "bnez $v1, single",
        "addiu $t4, $t4, 1",
        "lbu $t3, 0($a3)",
        "addiu $a3, $a3, 1",
        "sb $t3, 0($t4)",
        "b top",
        "addiu $t4, $t4, 1",
        "single:",
        "sb $zero, 0($t4)",
        "b top",
        "addiu $t4, $t4, 1",
        "done:",
        "jr $ra",
        "sb $zero, 0($t4)",
    ]


def smaller():
    """The setter of the message's size step (0882AC80): one step of 7.5% under what the game asks for, so 67%
    for the usual 75% (tools/fit.py MESSAGE)."""
    return ["addiu $a0, $a0, -1", "lui $v1, 0x895", "jr $ra", "sb $a0, 0x3db9($v1)"]


def slot_name():
    """In place of the save slot's sprintf($a0 name field, "%s %s", $a2 given name, $a3 surname). The names are typed
    as two-byte letters (tools/insert.py LETTERS): each goes back to one ASCII byte. Two long kana names still do not
    fit the field: then it holds the given name alone."""
    return [
        "move $t0, $a0",
        "move $t1, $a2",
        "addiu $t5, $zero, 2",
        "next:",
        "lbu $t2, 0($t1)",
        "beqz $t2, ended",
        "nop",
        "lbu $t3, 1($t1)",
        "addiu $t1, $t1, 2",
        "xori $t4, $t2, 0x85",
        "bnez $t4, kana",
        "nop",
        "sltiu $t4, $t3, 0x80",  # trail 0x40 + i, one more past 0x7F: the letter is 0x20 + i
        "addiu $t3, $t3, -33",
        "addu $t3, $t3, $t4",
        "sb $t3, 0($t0)",
        "b next",
        "addiu $t0, $t0, 1",
        "kana:",
        "sb $t2, 0($t0)",
        "sb $t3, 1($t0)",
        "b next",
        "addiu $t0, $t0, 2",
        "ended:",
        "addiu $t5, $t5, -1",
        "beqz $t5, done",
        "nop",
        "move $t6, $t0",  # where the given name ends
        "addiu $t2, $zero, 0x20",
        "sb $t2, 0($t0)",
        "addiu $t0, $t0, 1",
        "b next",
        "move $t1, $a3",
        "done:",
        "subu $t2, $t0, $a0",
        f"sltiu $t2, $t2, {SLOT_NAME + 1}",
        "bnez $t2, store",
        "nop",
        "move $t0, $t6",
        "store:",
        "jr $ra",
        "sb $zero, 0($t0)",
    ]


def pack_preview():
    """In place of 0882B710($a0 dst, $a1 max bytes): copy the first dialogue line from 08952318 into the
    92-byte save preview as 1-byte ASCII / 2-byte Shift-JIS (and 2-byte button icon [0x04, id])."""
    return [
        "lui $t3, 0x895",
        "addiu $t3, $t3, 0x2318",
        "addu $t5, $a0, $a1",       # exclusive byte limit (dst + 91; byte 91 stays NUL)
        "move $t4, $zero",          # glyph index 0..0x2a7
        "top:",
        "slti $v1, $t4, 0x2a8",
        "beqz $v1, done",
        "lhu $t2, 4($t3)",
        "beqz $t2, done",
        "addiu $v1, $t2, -0x0a",
        "beqz $v1, done",
        "andi $v1, $t2, 0xff",
        "addiu $t0, $v1, -2",
        "beqz $t0, skip",
        "addiu $t0, $v1, -3",
        "beqz $t0, skip",
        "sltiu $t0, $t2, 0x80",
        "beqz $t0, two",
        "addiu $t0, $v1, -4",
        "beqz $t0, two",
        "sltu $t0, $a0, $t5",
        "beqz $t0, done",
        "nop",
        "sb $t2, 0($a0)",
        "b skip",
        "addiu $a0, $a0, 1",
        "two:",
        "addiu $t0, $a0, 1",
        "sltu $t0, $t0, $t5",
        "beqz $t0, done",
        "srl $v1, $t2, 8",
        "sb $t2, 0($a0)",
        "sb $v1, 1($a0)",
        "addiu $a0, $a0, 2",
        "skip:",
        "addiu $t4, $t4, 1",
        "b top",
        "addiu $t3, $t3, 0xa",
        "done:",
        "jr $ra",
        "sb $zero, 0($a0)",
    ]


def widen_preview():
    """In place of `jal 0x882b79c` at 0883922C: widen the 92-byte save preview ($a0) into SCRATCH as 2-byte
    cells (1-byte ASCII -> b, 0; Shift-JIS and [0x04, id] -> b0, b1), then jump to 0882B79C. Keeps $a1..$t2."""
    return address("$t4", SCRATCH) + [
        "addiu $t5, $a0, 92",       # end of 92-byte SAVE_HDR + 0x64
        "move $t6, $a0",
        "move $a0, $t4",
        "top:",
        "sltu $v1, $t6, $t5",
        "beqz $v1, done",
        "nop",
        "lbu $t3, 0($t6)",
        "beqz $t3, done",
        "addiu $t6, $t6, 1",
        "sb $t3, 0($t4)",
        "sltiu $v1, $t3, 0x80",
        "bnez $v1, single",
        "addiu $t4, $t4, 1",
        "two:",
        "sltu $v1, $t6, $t5",
        "beqz $v1, pad_done",
        "nop",
        "lbu $t3, 0($t6)",
        "addiu $t6, $t6, 1",
        "sb $t3, 0($t4)",
        "b top",
        "addiu $t4, $t4, 1",
        "single:",
        "addiu $v1, $t3, -4",
        "beqz $v1, two",
        "sb $zero, 0($t4)",
        "b top",
        "addiu $t4, $t4, 1",
        "pad_done:",
        "sb $zero, 0($t4)",
        "addiu $t4, $t4, 1",
        "done:",
        "sh $zero, 0($t4)",
        "j 0x0882b79c",
        "nop",
    ]


# Size steps and columns of single menu strings whose English is too wide at the game's size
# (docs/boxes.tsv; tools/fit.py boxes() lists the size each box gets). Step 0 is 75%, each -1 takes 7.5% off.
STEPS = [
    (0x0884C8D4, "addiu $t1, $zero, -2", -3),   # database shelf: chapter
    (0x08848E84, "move $t1, $zero", -1),        # pause menu items
    (0x0884604C, "addiu $t1, $zero, -1", -2),   # name entry: the chosen tab
    (0x0884606C, "addiu $t1, $zero, -1", -2),   # and the other three
    (0x08877680, "addiu $t1, $zero, -2", -4),   # Sound Archive: title column
    (0x088776A4, "addiu $t1, $zero, -2", -4),   # Sound Archive: unlock column
    (0x08877340, "move $t1, $s1", -2),          # Sound Archive: now playing
    (0x08836408, "move $t1, $zero", -1),        # save dialog lines
    (0x08839228, "move $t1, $zero", -1),        # save slot preview line
    (0x08847E3C, "move $t1, $zero", -2),        # the free-space warning's two lines, in a fixed panel
    (0x08847E68, "move $t1, $zero", -2),
    (0x08844158, "move $t1, $zero", -2),        # Reasoning Logic: the chosen topic's strip
    (0x08844080, "move $t1, $zero", -1),        # and a profile's lines
]
WIDTHS = [  # the measurements that centre or size the strings above: (address, old, new)
    (0x08877640, "addiu $a1, $zero, -2", "addiu $a1, $zero, -4"),
    (0x0887730C, "move $a1, $s1", "addiu $a1, $zero, -2"),
    (0x088362C8, "move $a1, $zero", "addiu $a1, $zero, -1"),
    # Save completion dialog (boot:084b6c): align cross icon into the gap between "or" and "button" at 67%
    (0x08836474, "addiu $a1, $v0, 0xc1", "addiu $a1, $v0, 0x48"),
    # Dialogue reset (08829FFC, also used by backlog open/scroll): initialise the size step (08953DB9) to -1 (67%).
    # At 0882A088, $v1 is already 0x08950000 and $a0 is already 0xFF (-1).
    (0x0882A088, "lui $v1, 0x895", "sb $a0, 0x3db9($v1)"),
    # Save preview capacity: store up to 91 bytes (1-byte ASCII / 2-byte SJIS) and draw up to 91 widened cells
    (0x08847358, "addiu $a1, $zero, 0x2e", f"addiu $a1, $zero, {PREVIEW_BYTES:#x}"),
    (0x08839204, "addiu $a1, $zero, 0x2e", f"addiu $a1, $zero, {PREVIEW_BYTES:#x}"),
    # The full name's confirmation: given name first (decision D1), and the question is the dialog's second line
    # ($t0 of 08833DD8) instead of being appended to the name
    (0x08848AE8, "move $a0, $zero", "addiu $a0, $zero, 1"),
    (0x08848B10, "addiu $a0, $zero, 1", "move $a0, $zero"),
    (0x08848B30, "jal 0x886bb34", "nop"),
    (0x08848B34, "addiu $a1, $a1, 0x767c", "addiu $t0, $a1, 0x767c"),
    (0x08848B4C, "move $t0, $zero", "nop"),
    # ... and the save slot's "%s %s" the same way round
    (0x08847298, "addiu $a2, $sp, 0x110", "addiu $a2, $sp, 0x10"),
    (0x088472A0, "addiu $a3, $sp, 0x10", "addiu $a3, $sp, 0x110"),
    # Sound Archive (D15): the title column grows from 77 px to 102, the unlock column moves from x131 to x158
    (0x08877644, "slti $at, $v0, 0x4d", "slti $at, $v0, 0x66"),
    (0x08877650, "addiu $v1, $zero, 0x4d", "addiu $v1, $zero, 0x66"),
    (0x08877694, "addiu $a0, $zero, 0x83", "addiu $a0, $zero, 0x9e"),
    # Sound Archive active playback timer: boot:085678 is 1-byte ASCII ':' at sp+0x76 (NUL at sp+0x77),
    # so seconds digits must start at sp+0x77 instead of sp+0x78 (else "0:01" terminates at "0:").
    (0x0887708C, "addiu $a0, $sp, 0x78", "addiu $a0, $sp, 0x77"),
    # Name entry: eight letters fit where five were (first x, first underline x and both steps)
    (0x08845B1C, "addiu $s3, $zero, 0x1f", "addiu $s3, $zero, 0x1d"),
    (0x08845B24, "addiu $s1, $zero, 0x20", "addiu $s1, $zero, 0x1e"),
    (0x08845BD8, "addiu $s3, $s3, 0x1c", "addiu $s3, $s3, 0x11"),
    (0x08845BE8, "addiu $s1, $s1, 0x1c", "addiu $s1, $s1, 0x11"),
    # ... with the pause menu's name change asking for eight letters too (the story's asks through 03E9)
    (0x08848990, "addiu $a0, $zero, 5", "addiu $a0, $zero, 8"),
    (0x08848A38, "addiu $a0, $zero, 5", "addiu $a0, $zero, 8"),
    # the four tabs and "Default" drawn by the call that does not space letters in fixed cells
    (0x08846048, "jal 0x8831c84", "jal 0x8831c7c"),
    (0x08846068, "jal 0x8831c84", "jal 0x8831c7c"),
    (0x0884632C, "jal 0x8831c84", "jal 0x8831c7c"),
    # the screen's reset opens the ABC page (2), not the hiragana; $v0 holds 0x8a40000 from the lines above
    (0x08844D80, "lui $v0, 0x8a4", "addiu $v1, $zero, 2"),
    (0x08844D84, "sb $zero, 0x1cbe($v0)", "sb $v1, 0x1cbe($v0)"),  # the tab
    (0x08844D94, "sb $zero, 0x1a9a($v0)", "sb $v1, 0x1a9a($v0)"),  # and the grid's page
]


def engine(elf, write=None):
    """Patch the bytearray of BOOT.BIN in place, recording each write through `write(offset, data, by)` if given."""
    for at, old, step in STEPS:
        patch(elf, at, old, f"addiu $t1, $zero, {step}", write)
    for at, old, new in WIDTHS:
        patch(elf, at, old, new, write)
    at, placed = CODE_CAVE, []
    for source in (WIDEN, measured(), article(), smaller(), slot_name(), pack_preview(), widen_preview()):
        code = assemble(source, at)
        if write is None:
            elf[at-BASE:at-BASE+len(code)] = code
        else:
            write(at - BASE, code, f"engine:cave:{at:08x}")
        placed.append(at)
        at += len(code)
    require(at <= CODE_CAVE + CODE_SIZE and 4*QUEUE + 4 <= SCRATCH_SIZE and 2*(PREVIEW_BYTES + 1) <= SCRATCH_SIZE,
            "cave overflow")
    _, measure, lines, size, name, pack_prev, widen_prev = placed
    patch(elf, 0x0884729C, "jal 0x886b8d8", f"jal {name:#x}", write)
    patch(elf, 0x08847354, "jal 0x882b710", f"jal {pack_prev:#x}", write)
    patch(elf, 0x0883922C, "jal 0x882b79c", f"jal {widen_prev:#x}", write)
    patch(elf, 0x0884CB90, "sw $a3, 0x38($sp)", f"jal {lines:#x}", write)
    patch(elf, 0x0882AC80, "lui $v1, 0x895", f"j {size:#x}", write)
    patch(elf, 0x0882AC84, "jr $ra", "nop", write)
    patch(elf, 0x0883DEC4, "jal 0x8868fd0", f"jal {CODE_CAVE:#x}", write)
    patch(elf, 0x0883ECB8, "move $s2, $a0", f"jal {measure:#x}", write)
    patch(elf, 0x0883ED64, "slti $v0, $s5, 0x40", f"slti $v0, $s5, {2*QUEUE:#x}", write)
    # The ASCII space: 12 px at any size and no trims. Without the special case it scales like every letter.
    patch(elf, 0x0883E138, "addiu $v0, $zero, 0x20", "addiu $v0, $zero, -1", write)
    patch(elf, 0x0883E2FC, "addiu $v0, $zero, 0x20", "addiu $v0, $zero, -1", write)
    patch(elf, 0x0883E3E4, "addiu $v0, $zero, 0x20", "addiu $v0, $zero, -1", write)
