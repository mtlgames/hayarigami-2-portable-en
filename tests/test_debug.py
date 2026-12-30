"""Unit tests for Phase 2 debug tools (save editor, scene list, and string viewer indexing)."""
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools/debug"))

import save as dbg_save  # noqa: E402
import view as dbg_view  # noqa: E402
import warp as dbg_warp  # noqa: E402
from paths import ROM  # noqa: E402


def test_scenes_tsv_valid():
    rows = dbg_warp.read_scenes(ROOT / "tools/debug/scenes.tsv")
    assert len(rows) >= 50
    names = [r[0] for r in rows]
    assert len(names) == len(set(names)), "duplicate scene names in scenes.tsv"
    for name, proof_s, spec in rows:
        checks = dbg_warp.parse_proof(proof_s)
        assert checks, f"{name}: empty proof"
        for addr, lo, hi in checks:
            assert 0x08800000 <= addr < 0x0A000000, f"{name}: bad addr {addr:#x}"
            assert lo <= hi
        assert spec.startswith(("menu:", "story:", "story_logic:")), f"{name}: bad spec {spec}"


def test_save_editor_bitfields_and_fields():
    buf = bytearray(dbg_save.PLAY_SIZE)
    class Args:
        unlock_all = True
        db_count = None
        sound_count = None
        name = ("風海", "純也")
        label = 30401
        chapter = None
        msg_index = 1
        logic_enable = True
        flag = ["12=1", "2500=1"]
        set_bytes = []

    dbg_save.apply_play(buf, Args)
    assert buf[0x62] == 100 and buf[0x63] == 100
    assert struct.unpack_from("<H", buf, dbg_save.OFF_PLAY)[0] == 0x00C9
    assert struct.unpack_from("<II", buf, dbg_save.OFF_PLAY + 0xC84) == (30401, 1)
    assert buf[dbg_save.OFF_PLAY + 0xC96] == 4  # Ep 2
    assert buf[dbg_save.OFF_PLAY + 0xC90] & 0x09 == 0x09
    assert buf[dbg_save.OFF_PLAY + 0x0002 + (12 >> 3)] & (1 << (12 & 7))
    assert buf[dbg_save.OFF_SYS + 0x1000 + ((2500 - 2000) >> 3)] & (1 << ((2500 - 2000) & 7))
    # All 200 DB entries + Title Scenario Select flag (2429) set
    db_n = sum(1 for i in range(200) if buf[dbg_save.OFF_SYS + 0x1000 + (i >> 3)] & (1 << (i & 7)))
    assert db_n == 200
    assert buf[dbg_save.OFF_SYS + 0x1000 + ((2429 - 2000) >> 3)] & (1 << ((2429 - 2000) & 7))
    # Play checksum matches recomputed value
    assert struct.unpack_from("<I", buf, 0x08)[0] == dbg_save.compute_play_checksum(buf)


def test_viewer_indexes_all_story_messages():
    if not ROM.is_file():
        return
    st = dbg_view.read_story_from_iso(ROM)
    msgs = dbg_view.index_messages(st)
    assert len(msgs) == 27415
    # Verify largest message fits in STAGE_MAX and title-card fade/auto-clear ops are sanitized
    for msg_off, end_off, _lid, has_choice in msgs[::250]:
        pl = dbg_view.stage_payload(st, msg_off, end_off, has_choice)
        assert len(pl) <= dbg_view.STAGE_MAX
        assert pl.endswith(dbg_view.OP_MSG_END + dbg_view.OP_WAIT_LONG)
    # 0x010038 has 0x00D8 fade-out + 0x00CC(0003) auto-clear; staged payload must strip 0x00D8 and wait via [p]
    m_map = {m[0]: m for m in msgs}
    pl_card = dbg_view.stage_payload(st, *m_map[0x010038][:2], m_map[0x010038][3])
    assert b"\xFF\x0C\xD8\x00" not in pl_card
    assert dbg_view.OP_WAIT_PAGE in pl_card
