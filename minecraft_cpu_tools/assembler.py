"""Assembler for the custom 32-bit Minecraft Redstone CPU.

Instruction format (32 bits, MSB = 31, LSB = 0):
  31..27  opcode (5)
  26..22  Read1  (5)
  21..17  Read2  (5)
  16..12  Write  (5)
  11..4   immediate (8), used by LDI and ADI
  11..2   absolute instruction address (10), used by JMP, BRH, CAL/CALL
  1..0    branch condition (2), used by BRH:
            00 = ZERO (Z), 01 = NOTZERO (NZ), 10 = CARRY (C), 11 = NOCARRY (NC)

Hardware-confirmed encodings:
  - LDI dst, imm        -> Write = dst, imm in bits 11..4
  - ADI src, imm [dst]  -> Read1 = src, imm in bits 11..4, Write = dst (or src)
  - STR ptr, data[, off] -> Read1 = ptr, Read2 = data, signed 8-bit offset
  - LOD ptr, dst[, off]  -> Read1 = ptr, Write = dst, signed 8-bit offset
  - RSHIFT reg          -> Read1 = Write = reg (1-bit logical right shift, in place)
  - LSHIFT reg          -> placeholder/decoration opcode 11 (Read1 = Write = reg)
"""
from __future__ import annotations

import argparse
import re
import shlex
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

INSTRUCTION_LIMIT = 1024
WORD_BITS = 32
REGISTER_COUNT = 32
IMMEDIATE_MIN = -128
IMMEDIATE_MAX = 255
ADDRESS_MIN = 0
ADDRESS_MAX = 1023

OPCODES: Dict[str, int] = {
    "nop": 0,
    "hlt": 1, "halt": 1,
    "add": 2, "sub": 3,
    "or": 4, "nor": 5, "and": 6, "nand": 7,
    "xor": 8, "xnor": 9,
    "rshift": 10,
    "lshift": 11,  # unused
    "ldi": 12, "adi": 13,
    "jmp": 14, "brh": 15,
    "cal": 16, "call": 16,
    "ret": 17, "return": 17,
    "lod": 18, "load": 18,
    "str": 19, "store": 19,
    "mul": 20,
    "muh": 21,
}

BRANCH_CONDITIONS: Dict[str, int] = {
    "zero": 0, "notzero": 1, "carry": 2, "nocarry": 3,
    "z": 0, "nz": 1, "c": 2, "nc": 3,
}

COND_NAMES = {0: "ZERO", 1: "NOTZERO", 2: "CARRY", 3: "NOCARRY"}
OPCODE_NAMES = {
    0: "NOP", 1: "HALT", 2: "ADD", 3: "SUB",
    4: "OR", 5: "NOR", 6: "AND", 7: "NAND",
    8: "XOR", 9: "XNOR", 10: "RSHIFT", 11: "LSHIFT",
    12: "LDI", 13: "ADI", 14: "JMP", 15: "BRH",
    16: "CAL", 17: "RET", 18: "LOD", 19: "STR", 20: "MUL", 21: "MUH",
}


@dataclass
class SourceInstruction:
    tokens: List[str]
    line_number: int
    raw_line: str


def strip_comment(line: str) -> str:
    """Remove ;, #, or // comments while preserving quoted strings."""
    quote: Optional[str] = None
    escaped = False
    i = 0
    while i < len(line):
        ch = line[i]
        if escaped:
            escaped = False
        elif ch == "\\" and quote:
            escaped = True
        elif quote:
            if ch == quote:
                quote = None
        elif ch in ("'", '"'):
            quote = ch
        elif line.startswith("//", i) or ch in (";", "#"):
            return line[:i]
        i += 1
    return line


def tokenize(line: str, line_number: int) -> List[str]:
    try:
        lexer = shlex.shlex(line.replace(",", " "), posix=False)
        lexer.whitespace_split = True
        lexer.commenters = ""
        return [t.strip() for t in lexer if t.strip()]
    except ValueError as exc:
        raise ValueError(f"Line {line_number}: {exc}") from exc


def parse_register(token: str, line_number: int, role: str = "register") -> int:
    m = re.fullmatch(r"[rR](\d+)", token.strip())
    if not m:
        raise ValueError(
            f"Line {line_number}: expected {role} (R0..R31), got {token!r}"
        )
    value = int(m.group(1))
    if not 0 <= value < REGISTER_COUNT:
        raise ValueError(f"Line {line_number}: {token!r} is outside R0..R31")
    return value


def parse_integer(token: str, line_number: int) -> int:
    try:
        return int(token, 0)
    except ValueError as exc:
        raise ValueError(f"Line {line_number}: invalid number or unknown symbol {token!r}") from exc


def parse_offset_byte(token: str, line_number: int) -> int:
    """Parse an offset as signed decimal or an explicit 8-bit hex/binary pattern.

    Decimal values must be in -128..127. Explicit 0x/0b values may be
    0..255 and are treated as the literal 8-bit two's-complement pattern.
    The returned value is the unsigned byte to place in instruction bits 11..4.
    """
    value = parse_integer(token, line_number)
    if token.lower().startswith(("0x", "0b")):
        if not 0 <= value <= 255:
            raise ValueError(
                f"Line {line_number}: hexadecimal/binary offset pattern must be 0..255, got {value}"
            )
        return value
    if not -128 <= value <= 127:
        raise ValueError(
            f"Line {line_number}: decimal signed offset must be -128..127, got {value}"
        )
    return value & 0xFF


def normalize_label(label: str) -> str:
    return label.lower().lstrip(".")


def parse_value(token: str, symbols: Dict[str, int], line_number: int) -> int:
    key = normalize_label(token)
    if key in symbols:
        return symbols[key]
    return parse_integer(token, line_number)


def parse_source(source_path: str | Path) -> Tuple[List[SourceInstruction], Dict[str, int]]:
    path = Path(source_path)
    if not path.is_file():
        raise FileNotFoundError(f"Assembly file not found: {path}")

    instructions: List[SourceInstruction] = []
    symbols: Dict[str, int] = {}
    pc = 0

    for line_no, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = strip_comment(raw).strip()
        if not line:
            continue

        # Conventional labels: label: [instruction...] or .label: [instruction...]
        conventional = re.match(r"^\.?([A-Za-z_][A-Za-z0-9_]*):(?:\s*(.*))?$", line)
        if conventional:
            name = normalize_label(conventional.group(1))
            if name in symbols:
                raise ValueError(f"Line {line_no}: duplicate label {name!r}")
            symbols[name] = pc
            line = (conventional.group(2) or "").strip()
            if not line:
                continue

        tokens = tokenize(line, line_no)
        if not tokens:
            continue
        tokens = [t.lower() for t in tokens]

        # Legacy dotted label without colon: .loop [instruction...]
        if tokens[0].startswith(".") and not re.fullmatch(r"\.\d+", tokens[0]):
            name = normalize_label(tokens.pop(0))
            if not name:
                raise ValueError(f"Line {line_no}: empty label")
            if name in symbols:
                raise ValueError(f"Line {line_no}: duplicate label {name!r}")
            symbols[name] = pc
            if not tokens:
                continue

        if tokens[0] == "define":
            if len(tokens) != 3:
                raise ValueError(f"Line {line_no}: syntax is DEFINE name value")
            name = normalize_label(tokens[1])
            if name in symbols:
                raise ValueError(f"Line {line_no}: duplicate symbol {name!r}")
            symbols[name] = parse_value(tokens[2], symbols, line_no)
            continue

        instructions.append(SourceInstruction(tokens, line_no, raw.strip()))
        pc += 1
        if pc > INSTRUCTION_LIMIT:
            raise ValueError(
                f"Line {line_no}: program exceeds {INSTRUCTION_LIMIT} instructions"
            )

    return instructions, symbols


def encode_instruction(
    tokens: Sequence[str],
    symbols: Dict[str, int],
    line_no: int,
    warnings: Optional[List[str]] = None,
) -> int:
    if not tokens:
        raise ValueError(f"Line {line_no}: empty instruction")
    mnemonic = tokens[0].lower()
    args = list(tokens[1:])

    if mnemonic not in OPCODES:
        raise ValueError(f"Line {line_no}: unknown instruction {mnemonic.upper()!r}")

    opcode = OPCODES[mnemonic]
    read1 = read2 = write = low = 0

    if opcode in (0, 1, 17):  # NOP, HLT/HALT, RET/RETURN
        if args:
            raise ValueError(f"Line {line_no}: {mnemonic.upper()} takes no operands")

    elif mnemonic in {"add", "sub", "or", "nor", "and", "nand", "xor", "xnor", "mul", "muh"}:
        if len(args) != 3:
            raise ValueError(f"Line {line_no}: syntax: {mnemonic.upper()} Read1 Read2 Write")
        read1 = parse_register(args[0], line_no, "Read1")
        read2 = parse_register(args[1], line_no, "Read2")
        write = parse_register(args[2], line_no, "Write")

    elif mnemonic == "rshift":
        if len(args) != 1:
            raise ValueError(
                f"Line {line_no}: syntax: RSHIFT Register (in-place 1-bit logical right shift)"
            )
        read1 = write = parse_register(args[0], line_no, "Register")

    elif mnemonic == "lshift":
        if len(args) > 1:
            raise ValueError(
                f"Line {line_no}: syntax: LSHIFT [Register] (placeholder opcode 11)"
            )
        if args:
            read1 = write = parse_register(args[0], line_no, "Register")
        if warnings is not None:
            warnings.append(
                f"Line {line_no}: LSHIFT (opcode 11) is a placeholder/decoration and does not execute a shift in hardware."
            )

    elif mnemonic == "ldi":
        if len(args) != 2:
            raise ValueError(f"Line {line_no}: syntax: LDI destination immediate")
        write = parse_register(args[0], line_no, "Write destination register")
        immediate = parse_value(args[1], symbols, line_no)
        if not IMMEDIATE_MIN <= immediate <= IMMEDIATE_MAX:
            raise ValueError(
                f"Line {line_no}: 8-bit immediate must be {IMMEDIATE_MIN}..{IMMEDIATE_MAX}, got {immediate}"
            )
        low = (immediate & 0xFF) << 4

    elif mnemonic == "adi":
        if len(args) not in (2, 3):
            raise ValueError(f"Line {line_no}: syntax: ADI source immediate [destination]")
        read1 = parse_register(args[0], line_no, "Read1 source register")
        immediate = parse_value(args[1], symbols, line_no)
        if not IMMEDIATE_MIN <= immediate <= IMMEDIATE_MAX:
            raise ValueError(
                f"Line {line_no}: 8-bit immediate must be {IMMEDIATE_MIN}..{IMMEDIATE_MAX}, got {immediate}"
            )
        write = read1 if len(args) == 2 else parse_register(args[2], line_no, "Write destination register")
        low = (immediate & 0xFF) << 4

    elif mnemonic == "jmp":
        if len(args) != 1:
            raise ValueError(f"Line {line_no}: syntax: JMP absolute_address_or_label")
        address = parse_value(args[0], symbols, line_no)
        if not ADDRESS_MIN <= address <= ADDRESS_MAX:
            raise ValueError(f"Line {line_no}: jump address must be 0..1023, got {address}")
        low = address << 2

    elif mnemonic == "brh":
        if len(args) != 2:
            raise ValueError(
                f"Line {line_no}: syntax: BRH ZERO|NOTZERO|CARRY|NOCARRY address_or_label"
            )
        condition = args[0].lower()
        if condition not in BRANCH_CONDITIONS:
            raise ValueError(f"Line {line_no}: unknown branch condition {args[0]!r}")
        address = parse_value(args[1], symbols, line_no)
        if not ADDRESS_MIN <= address <= ADDRESS_MAX:
            raise ValueError(f"Line {line_no}: branch address must be 0..1023, got {address}")
        low = (address << 2) | BRANCH_CONDITIONS[condition]

    elif opcode == 16:  # CAL / CALL
        if len(args) != 1:
            raise ValueError(f"Line {line_no}: syntax: CAL absolute_address_or_label")
        address = parse_value(args[0], symbols, line_no)
        if not ADDRESS_MIN <= address <= ADDRESS_MAX:
            raise ValueError(f"Line {line_no}: call address must be 0..1023, got {address}")
        low = address << 2

    elif opcode == 18:  # LOD: Read1 = pointer, Write = destination, bits 11..4 = offset
        if len(args) not in (2, 3):
            raise ValueError(
                f"Line {line_no}: syntax: LOD pointer_reg dest_reg [signed_8_bit_offset]"
            )
        read1 = parse_register(args[0], line_no, "pointer register (Read1)")
        write = parse_register(args[1], line_no, "destination register (Write)")
        offset = 0 if len(args) == 2 else parse_offset_byte(args[2], line_no)
        low = offset << 4

    elif opcode == 19:  # STR: Read1 = pointer, Read2 = data, bits 11..4 = offset
        if len(args) not in (2, 3):
            raise ValueError(
                f"Line {line_no}: syntax: STR pointer_reg data_reg [signed_8_bit_offset]"
            )
        read1 = parse_register(args[0], line_no, "pointer register (Read1)")
        read2 = parse_register(args[1], line_no, "data register (Read2)")
        offset = 0 if len(args) == 2 else parse_offset_byte(args[2], line_no)
        low = offset << 4

    word = (opcode << 27) | (read1 << 22) | (read2 << 17) | (write << 12) | low
    if not 0 <= word < (1 << WORD_BITS):
        raise ValueError(f"Line {line_no}: encoded word does not fit in 32 bits")
    return word


def format_word_fields(word: int) -> str:
    """Break a 32-bit instruction into readable hardware bit fields."""
    opcode = (word >> 27) & 0x1F
    read1 = (word >> 22) & 0x1F
    read2 = (word >> 17) & 0x1F
    write = (word >> 12) & 0x1F
    imm = (word >> 4) & 0xFF
    addr = (word >> 2) & 0x3FF
    cond = word & 0x3
    op_name = OPCODE_NAMES.get(opcode, f"OP{opcode}")
    if opcode in (12, 13):  # LDI, ADI
        return f"op={opcode:02d}({op_name}) R1={read1} R2={read2} W={write} imm={imm}(0x{imm:02X})"
    if opcode in (18, 19):  # LOD, STR: signed 8-bit offset
        signed_imm = imm if imm < 128 else imm - 256
        return f"op={opcode:02d}({op_name}) R1={read1} R2={read2} W={write} offset={signed_imm} (0x{imm:02X})"
    if opcode == 15:  # BRH
        return f"op={opcode:02d}({op_name}) addr={addr} cond={cond}({COND_NAMES[cond]})"
    if opcode in (14, 16):  # JMP, CAL
        return f"op={opcode:02d}({op_name}) addr={addr}"
    return f"op={opcode:02d}({op_name}) R1={read1} R2={read2} W={write}"


def assemble(
    assembly_filename: str | Path,
    mc_filename: str | Path,
    print_listing: bool = False,
) -> List[str]:
    """Assemble .as source into 32-bit binary lines in .mc format.

    Keeps the two-positional-argument API: assemble(as_filename, mc_filename).
    """
    instructions, symbols = parse_source(assembly_filename)
    warnings: List[str] = []
    words: List[str] = []
    listing_rows: List[str] = []

    for pc, inst in enumerate(instructions):
        val = encode_instruction(inst.tokens, symbols, inst.line_number, warnings=warnings)
        bits = f"{val:032b}"
        words.append(bits)
        grouped = f"{bits[0:5]} {bits[5:10]} {bits[10:15]} {bits[15:20]} {bits[20:28]} {bits[28:32]}"
        listing_rows.append(
            f"{pc:04d} | {grouped} | {format_word_fields(val):<48} | {inst.raw_line}"
        )

    output = Path(mc_filename)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("\n".join(words) + ("\n" if words else ""), encoding="utf-8")

    print(f"Assembled {len(words)} instruction(s) -> {output}")
    print(f"Resolved {len(symbols)} label/constant symbol(s).")
    for w in warnings:
        print(f"WARNING: {w}", file=sys.stderr)

    if print_listing:
        print("\nPC   | OP    READ1 READ2 WRITE IMM/ADDR LOW  | FIELDS                                           | SOURCE")
        print("-" * 116)
        for row in listing_rows:
            print(row)
        print()

    return words


def main() -> int:
    parser = argparse.ArgumentParser(description="Assemble a 32-bit Minecraft CPU program.")
    parser.add_argument("input", help="Input assembly file (.as)")
    parser.add_argument(
        "output",
        nargs="?",
        help="Output machine-code file (.mc); defaults to input name with .mc extension",
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="Print a bit-field listing table alongside assembly",
    )
    args = parser.parse_args()
    output = args.output or str(Path(args.input).with_suffix(".mc"))
    try:
        assemble(args.input, output, print_listing=args.list)
    except (OSError, ValueError) as exc:
        print(f"Assembler error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
