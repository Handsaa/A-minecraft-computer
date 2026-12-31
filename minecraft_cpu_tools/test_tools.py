"""Unit tests for assembler.py, schematic.py, and simulator.py."""
from __future__ import annotations

import gzip
import struct
import tempfile
from pathlib import Path

from assembler import assemble, encode_instruction
from schematic import (
    _read_payload,
    _read_string,
    TAG_COMPOUND,
    address_position,
    bit_y_position,
    make_schematic,
)
from simulator import CPUSimulator, simulate_file

ROOT = Path(__file__).resolve().parent


def read_schem(path: Path):
    raw = gzip.decompress(path.read_bytes())
    assert raw[0] == TAG_COMPOUND
    _, pos = _read_string(raw, 1)
    root, _ = _read_payload(raw, pos, TAG_COMPOUND)
    return root["Schematic"][1]


def test_encodings():
    # LDI R1, 2 -> op=12, Write=1 (bits 16..12), imm=2 in bits 11..4
    w = encode_instruction(["ldi", "r1", "2"], {}, 1)
    assert f"{w:032b}" == "01100000000000000001000000100000"

    # LDI R1, 5 -> op=12, Write=1, imm=5 in bits 11..4
    w5 = encode_instruction(["ldi", "r1", "5"], {}, 1)
    assert f"{w5:032b}" == "01100000000000000001000001010000"

    # HALT alias == HLT
    assert encode_instruction(["halt"], {}, 1) == encode_instruction(["hlt"], {}, 1)
    assert (encode_instruction(["halt"], {}, 1) >> 27) == 1

    # STR ptr=R1, data=R2 -> op=19, Read1=1, Read2=2, Write=0, low=0
    w_str = encode_instruction(["str", "r1", "r2"], {}, 1)
    assert (w_str >> 27) & 0x1F == 19
    assert (w_str >> 22) & 0x1F == 1
    assert (w_str >> 17) & 0x1F == 2
    assert (w_str >> 12) & 0x1F == 0
    assert w_str & 0xFFF == 0

    # LOD ptr=R1, dst=R3 -> op=18, Read1=1, Read2=0, Write=3, low=0
    w_lod = encode_instruction(["lod", "r1", "r3"], {}, 1)
    assert (w_lod >> 27) & 0x1F == 18
    assert (w_lod >> 22) & 0x1F == 1
    assert (w_lod >> 17) & 0x1F == 0
    assert (w_lod >> 12) & 0x1F == 3
    assert w_lod & 0xFFF == 0

    # Reject old direct-immediate LOD/STR syntax
    for bad in (["str", "r1", "25"], ["lod", "r1", "25"]):
        try:
            encode_instruction(bad, {}, 1)
        except ValueError:
            pass
        else:
            raise AssertionError(f"Expected ValueError for direct syntax: {bad}")

    # ADI in-place vs separate Write register, with negative two's complement immediate
    w_adi1 = encode_instruction(["adi", "r4", "-1"], {}, 1)
    assert (w_adi1 >> 27) & 0x1F == 13
    assert (w_adi1 >> 22) & 0x1F == 4
    assert (w_adi1 >> 12) & 0x1F == 4
    assert (w_adi1 >> 4) & 0xFF == 0xFF

    w_adi2 = encode_instruction(["adi", "r4", "3", "r9"], {}, 1)
    assert (w_adi2 >> 22) & 0x1F == 4
    assert (w_adi2 >> 12) & 0x1F == 9
    assert (w_adi2 >> 4) & 0xFF == 3

    # BRH conditions & 10-bit absolute address
    for cond, bits in (("zero", 0), ("notzero", 1), ("carry", 2), ("nocarry", 3)):
        w_brh = encode_instruction(["brh", cond, "1023"], {}, 1)
        assert (w_brh >> 27) & 0x1F == 15
        assert (w_brh >> 2) & 0x3FF == 1023
        assert w_brh & 0x3 == bits

    # LSHIFT emits warning and uses opcode 11
    warns = []
    w_lsh = encode_instruction(["lshift", "r2"], {}, 1, warnings=warns)
    assert (w_lsh >> 27) & 0x1F == 11
    assert len(warns) == 1

    # All 20 opcodes round-trip
    for op, cmd in [
        (0, ["nop"]), (1, ["hlt"]), (2, ["add", "r1", "r2", "r3"]),
        (3, ["sub", "r1", "r2", "r3"]), (4, ["or", "r1", "r2", "r3"]),
        (5, ["nor", "r1", "r2", "r3"]), (6, ["and", "r1", "r2", "r3"]),
        (7, ["nand", "r1", "r2", "r3"]), (8, ["xor", "r1", "r2", "r3"]),
        (9, ["xnor", "r1", "r2", "r3"]), (10, ["rshift", "r1"]),
        (11, ["lshift", "r1"]), (12, ["ldi", "r1", "5"]),
        (13, ["adi", "r1", "5", "r2"]), (14, ["jmp", "10"]),
        (15, ["brh", "z", "10"]), (16, ["cal", "10"]),
        (17, ["ret"]), (18, ["lod", "r1", "r2"]), (19, ["str", "r1", "r2"]),
    ]:
        assert (encode_instruction(cmd, {}, 1) >> 27) == op


def test_programs_and_simulator():
    with tempfile.TemporaryDirectory() as tmp:
        tdir = Path(tmp)

        # Fibonacci
        fib_mc = tdir / "fibonacci.mc"
        words = assemble(ROOT / "programs" / "fibonacci.as", fib_mc)
        assert len(words) == 12
        cpu = simulate_file(fib_mc)
        assert cpu.halted
        assert cpu.regs[0] == 0
        assert (cpu.regs[1], cpu.regs[2], cpu.regs[3], cpu.regs[4], cpu.regs[5]) == (13, 21, 21, 0, 1)

        # Memory I/O + CAL/RET smoke test
        mem_mc = tdir / "mem_io_test.mc"
        assemble(ROOT / "programs" / "mem_io_test.as", mem_mc)
        cpu2 = simulate_file(mem_mc)
        assert cpu2.halted
        assert cpu2.ram[10] == 42
        assert cpu2.ram[11] == 21
        assert (cpu2.regs[1], cpu2.regs[2], cpu2.regs[3], cpu2.regs[4], cpu2.regs[5], cpu2.regs[6], cpu2.regs[7]) == (
            10, 42, 42, 21, 11, 21, 42
        )

        # Verify R0 stays 0 on writes and SUB carry polarity option works
        sub_prog = [
            encode_instruction(["ldi", "r1", "3"], {}, 1),
            encode_instruction(["ldi", "r2", "5"], {}, 2),
            encode_instruction(["sub", "r1", "r2", "r0"], {}, 3),
            encode_instruction(["hlt"], {}, 4),
        ]
        c_noborrow = CPUSimulator(sub_prog, sub_borrow_is_one=False)
        c_noborrow.run()
        assert c_noborrow.regs[0] == 0 and c_noborrow.flag_c is False
        c_borrow = CPUSimulator(sub_prog, sub_borrow_is_one=True)
        c_borrow.run()
        assert c_borrow.regs[0] == 0 and c_borrow.flag_c is True


def test_schematic_geometry_and_shift():
    with tempfile.TemporaryDirectory() as tmp:
        tdir = Path(tmp)
        mc = tdir / "bit_layout_test.mc"
        assemble(ROOT / "programs" / "bit_layout_test.as", mc)

        # Full patch
        full_schem = tdir / "full.schem"
        make_schematic(mc, full_schem)
        s = read_schem(full_schem)
        w, h, l = s["Width"][1], s["Height"][1], s["Length"][1]
        off = s["Offset"][1]
        data = s["Blocks"][1]["Data"][1]
        assert (w, h, l) == (108, 69, 67)
        assert off == [-112, -69, 0]
        assert sum(1 for b in data if b != 0) == 32768
        reps = sorted(
            (lx + off[0], ly + off[1], lz + off[2])
            for ly in range(h)
            for lz in range(l)
            for lx in range(w)
            if data[(ly * l + lz) * w + lx] == 2
        )
        assert reps == [(-5, -59, 0), (-5, -43, 0), (-5, -5, 0), (-5, -3, 0)]

        # Partial patch with shift=(+1, -1, +2)
        part_schem = tdir / "part.schem"
        make_schematic(mc, part_schem, shift=(1, -1, 2), address_range="0:1")
        sp = read_schem(part_schem)
        wp, hp, lp = sp["Width"][1], sp["Height"][1], sp["Length"][1]
        offp = sp["Offset"][1]
        datap = sp["Blocks"][1]["Data"][1]
        assert sum(1 for b in datap if b != 0) == 32
        reps_p = sorted(
            (lx + offp[0], ly + offp[1], lz + offp[2])
            for ly in range(hp)
            for lz in range(lp)
            for lx in range(wp)
            if datap[(ly * lp + lz) * wp + lx] == 2
        )
        assert reps_p == [(-4, -60, 2), (-4, -44, 2), (-4, -6, 2), (-4, -4, 2)]

        # Verify bit_y_position matches group tops
        assert bit_y_position(31) == 113
        assert bit_y_position(24) == 99
        assert bit_y_position(23) == 95
        assert bit_y_position(0) == 45
        assert address_position(0) == (126, 144)


if __name__ == "__main__":
    test_encodings()
    test_programs_and_simulator()
    test_schematic_geometry_and_shift()
    print("ALL TESTS PASSED!")
