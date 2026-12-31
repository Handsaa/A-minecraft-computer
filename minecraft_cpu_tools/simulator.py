"""Software simulator for the custom 32-bit Minecraft Redstone CPU.

Run any assembled .mc file (or .as source directly) to verify registers, flags,
data memory, and call stack before generating and pasting a schematic in-game.

Confirmed hardware behavior modeled here:
  - 1,024 x 32-bit instruction memory (10-bit absolute PC)
  - 32 x 8-bit registers; R0 is hardwired to 0 (writes to R0 are ignored)
  - 256 x 8-bit data memory (LOD: Read1=ptr, Write=dst; STR: Read1=ptr, Read2=data)
  - 16-entry call stack (10-bit return addresses)
  - LDI writes immediate (bits 11..4) to Write
  - ADI adds immediate (bits 11..4) to Read1 and writes to Write
  - RSHIFT performs a 1-bit logical right shift from Read1 to Write
  - LSHIFT (opcode 11) is a placeholder/no-op
  - BRH conditions: 00=ZERO, 01=NOTZERO, 10=CARRY, 11=NOCARRY

Note on SUB carry/borrow flag:
  By default, SUB sets C=1 when no borrow occurred (a >= b, standard two's-complement
  adder carry-out where a + ~b + 1 >= 256). If your physical ALU sets C=1 on borrow
  (a < b), pass --sub-borrow-is-one.
"""
from __future__ import annotations

import argparse
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from assembler import COND_NAMES, OPCODE_NAMES, assemble, format_word_fields

INSTRUCTION_LIMIT = 1024
REGISTER_COUNT = 32
RAM_SIZE = 256
STACK_LIMIT = 16


class CPUSimulator:
    def __init__(
        self,
        words: List[int],
        *,
        sub_borrow_is_one: bool = False,
        initial_ram: Optional[Dict[int, int]] = None,
    ):
        if len(words) > INSTRUCTION_LIMIT:
            raise ValueError(f"Program exceeds {INSTRUCTION_LIMIT} instructions")
        self.imem: List[int] = words + [0] * (INSTRUCTION_LIMIT - len(words))
        self.regs: List[int] = [0] * REGISTER_COUNT
        self.ram: List[int] = [0] * RAM_SIZE
        if initial_ram:
            for addr, val in initial_ram.items():
                self.ram[addr & 0xFF] = val & 0xFF
        self.stack: List[int] = []
        self.pc: int = 0
        self.flag_z: bool = False
        self.flag_c: bool = False
        self.halted: bool = False
        self.steps: int = 0
        self.sub_borrow_is_one = sub_borrow_is_one
        self.warnings: List[str] = []

    def _set_reg(self, index: int, value: int) -> None:
        if index != 0:
            self.regs[index] = value & 0xFF

    def _update_flags(self, result: int, carry: Optional[bool] = None) -> None:
        self.flag_z = (result & 0xFF) == 0
        if carry is not None:
            self.flag_c = carry

    def step(self, trace: bool = False) -> bool:
        """Execute one instruction. Returns False if CPU is already halted."""
        if self.halted:
            return False

        word = self.imem[self.pc]
        cur_pc = self.pc
        next_pc = (self.pc + 1) & 0x3FF

        opcode = (word >> 27) & 0x1F
        read1 = (word >> 22) & 0x1F
        read2 = (word >> 17) & 0x1F
        write = (word >> 12) & 0x1F
        imm = (word >> 4) & 0xFF
        addr = (word >> 2) & 0x3FF
        cond = word & 0x3

        a = self.regs[read1]
        b = self.regs[read2]

        if opcode == 0:  # NOP
            pass
        elif opcode == 1:  # HLT / HALT
            self.halted = True
        elif opcode == 2:  # ADD
            total = a + b
            res = total & 0xFF
            self._set_reg(write, res)
            self._update_flags(res, carry=total > 255)
        elif opcode == 3:  # SUB
            diff = a - b
            res = diff & 0xFF
            self._set_reg(write, res)
            borrow = a < b
            carry = borrow if self.sub_borrow_is_one else not borrow
            self._update_flags(res, carry=carry)
        elif opcode == 4:  # OR
            res = (a | b) & 0xFF
            self._set_reg(write, res)
            self._update_flags(res)
        elif opcode == 5:  # NOR
            res = (~(a | b)) & 0xFF
            self._set_reg(write, res)
            self._update_flags(res)
        elif opcode == 6:  # AND
            res = (a & b) & 0xFF
            self._set_reg(write, res)
            self._update_flags(res)
        elif opcode == 7:  # NAND
            res = (~(a & b)) & 0xFF
            self._set_reg(write, res)
            self._update_flags(res)
        elif opcode == 8:  # XOR
            res = (a ^ b) & 0xFF
            self._set_reg(write, res)
            self._update_flags(res)
        elif opcode == 9:  # XNOR
            res = (~(a ^ b)) & 0xFF
            self._set_reg(write, res)
            self._update_flags(res)
        elif opcode == 10:  # RSHIFT (1-bit logical right shift)
            carry = bool(a & 1)
            res = (a >> 1) & 0xFF
            self._set_reg(write, res)
            self._update_flags(res, carry=carry)
        elif opcode == 11:  # LSHIFT (placeholder / decoration)
            self.warnings.append(f"PC {cur_pc}: executed placeholder LSHIFT (opcode 11) as NOP")
        elif opcode == 12:  # LDI -> Write = imm
            self._set_reg(write, imm)
        elif opcode == 13:  # ADI -> Write = Read1 + imm
            total = a + imm
            res = total & 0xFF
            self._set_reg(write, res)
            self._update_flags(res, carry=total > 255)
        elif opcode == 14:  # JMP
            next_pc = addr
        elif opcode == 15:  # BRH
            taken = (
                (cond == 0 and self.flag_z)
                or (cond == 1 and not self.flag_z)
                or (cond == 2 and self.flag_c)
                or (cond == 3 and not self.flag_c)
            )
            if taken:
                next_pc = addr
        elif opcode == 16:  # CAL / CALL
            if len(self.stack) >= STACK_LIMIT:
                raise RuntimeError(f"PC {cur_pc}: call stack overflow (limit {STACK_LIMIT})")
            self.stack.append(next_pc)
            next_pc = addr
        elif opcode == 17:  # RET / RETURN
            if not self.stack:
                raise RuntimeError(f"PC {cur_pc}: call stack underflow on RET")
            next_pc = self.stack.pop()
        elif opcode == 18:  # LOD: Write = RAM[Read1]
            self._set_reg(write, self.ram[a])
        elif opcode == 19:  # STR: RAM[Read1] = Read2
            self.ram[a] = b
        else:
            raise ValueError(f"PC {cur_pc}: unsupported opcode {opcode}")

        self.steps += 1
        if trace:
            print(
                f"[{self.steps:04d}] PC={cur_pc:03d} | {format_word_fields(word):<48} "
                f"| Z={int(self.flag_z)} C={int(self.flag_c)} -> next={next_pc:03d}"
            )
        if not self.halted:
            self.pc = next_pc
        return not self.halted

    def run(self, max_steps: int = 10000, trace: bool = False) -> Tuple[bool, int]:
        while not self.halted and self.steps < max_steps:
            self.step(trace=trace)
        return self.halted, self.steps

    def nonzero_regs(self) -> Dict[int, int]:
        return {i: v for i, v in enumerate(self.regs) if v != 0}

    def nonzero_ram(self) -> Dict[int, int]:
        return {i: v for i, v in enumerate(self.ram) if v != 0}

    def summary(self) -> str:
        status = "HALTED" if self.halted else "STOPPED (step limit)"
        lines = [
            f"Status: {status} | Steps: {self.steps} | PC: {self.pc} | Z={int(self.flag_z)} C={int(self.flag_c)}",
            "Non-zero registers: "
            + (
                ", ".join(f"R{r}={v} (0x{v:02X})" for r, v in self.nonzero_regs().items())
                or "(none)"
            ),
            "Non-zero data memory: "
            + (
                ", ".join(f"[{a}]={v} (0x{v:02X})" for a, v in self.nonzero_ram().items())
                or "(none)"
            ),
        ]
        if self.stack:
            lines.append(f"Call stack (bottom->top): {self.stack}")
        if self.warnings:
            lines.append(f"Warnings: {len(self.warnings)} (first: {self.warnings[0]})")
        return "\n".join(lines)


def load_mc_words(mc_path: str | Path) -> List[int]:
    path = Path(mc_path)
    words: List[int] = []
    for line_no, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw.strip().replace("_", "").replace(" ", "")
        if not line:
            continue
        if len(line) != 32 or any(c not in "01" for c in line):
            raise ValueError(f"Line {line_no}: expected 32-bit binary word, got {raw!r}")
        words.append(int(line, 2))
    return words


def simulate_file(
    path: str | Path,
    *,
    max_steps: int = 10000,
    trace: bool = False,
    sub_borrow_is_one: bool = False,
) -> CPUSimulator:
    target = Path(path)
    if target.suffix.lower() == ".as":
        temp_mc = target.with_suffix(".mc")
        bit_words = assemble(target, temp_mc)
        words = [int(w, 2) for w in bit_words]
    else:
        words = load_mc_words(target)

    cpu = CPUSimulator(words, sub_borrow_is_one=sub_borrow_is_one)
    cpu.run(max_steps=max_steps, trace=trace)
    print(cpu.summary())
    return cpu


def main() -> int:
    parser = argparse.ArgumentParser(description="Simulate a 32-bit Minecraft CPU program.")
    parser.add_argument("program", help="Input .mc or .as file")
    parser.add_argument("--max-steps", type=int, default=10000, help="Safety step limit")
    parser.add_argument("--trace", action="store_true", help="Print every executed instruction")
    parser.add_argument(
        "--sub-borrow-is-one",
        action="store_true",
        help="Set C=1 on borrow (a < b) during SUB instead of C=1 on no-borrow",
    )
    args = parser.parse_args()
    simulate_file(
        args.program,
        max_steps=args.max_steps,
        trace=args.trace,
        sub_borrow_is_one=args.sub_borrow_is_one,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
