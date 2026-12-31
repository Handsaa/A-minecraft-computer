"""Create a sparse WorldEdit Sponge v3 schematic patch for the 32-bit instruction memory.

Only instruction-bit cells are non-air:
  bit 1 -> repeater (facing east)
  bit 0 -> red wool

Import the schematic and paste with `//paste -a`.
The `-a` flag is essential so air remains transparent and preserves the rest of the computer.
Do NOT rotate the clipboard.

Geometry is taken from the reconstructed `25%progress.schem` layout.
Verify the first diagnostic paste (`bit_layout_test_patch.schem`) in-game and adjust
ANCHOR_DX/DY/DZ_FROM_ADDRESS0 (or pass `--shift X Y Z`) if any coordinate is off.
"""
from __future__ import annotations

import argparse
import gzip
import struct
import time
from pathlib import Path
from typing import Iterable, List, Optional, Tuple

MEMORY_WIDTH = 1024
INSTRUCTION_BITS = 32

BASE_X = 126
BASE_Z = 144
HALF_X_OFFSET = 2
ADDRESS_X_STEP = 7
BYTE_GROUP_TOP_Y = (113, 95, 77, 59)  # bit groups 31..24, 23..16, 15..8, 7..0
BIT_Y_STEP = 2

REPEATER_STATE = "minecraft:repeater[delay=1,facing=east,locked=false,powered=false]"
ZERO_BLOCK = "minecraft:red_wool"

# Paste anchor relative to address 0 / bit 31 in template coordinates.
# A block at address 0 / bit 31 lands at:
#   paste_origin + (-ANCHOR_DX_FROM_ADDRESS0, -ANCHOR_DY_FROM_ADDRESS0, -ANCHOR_DZ_FROM_ADDRESS0)
#
# With DX=5, DY=0, DZ=0:
#   bit 31 lands 5 blocks WEST of paste_origin, at the SAME Y and Z as paste_origin.
#   (Adjusted upward 1 block relative to the earlier DY=1 setting that landed 1 block too low.)
ANCHOR_DX_FROM_ADDRESS0 = 5
ANCHOR_DY_FROM_ADDRESS0 = 0
ANCHOR_DZ_FROM_ADDRESS0 = 0

DEFAULT_TEMPLATE = "25%progress.schem"
DEFAULT_DATA_VERSION = 4671

TAG_END, TAG_BYTE, TAG_SHORT, TAG_INT, TAG_LONG = 0, 1, 2, 3, 4
TAG_BYTE_ARRAY, TAG_STRING, TAG_LIST, TAG_COMPOUND, TAG_INT_ARRAY = 7, 8, 9, 10, 11


def _read_string(data: bytes, pos: int):
    n = struct.unpack_from(">H", data, pos)[0]
    pos += 2
    return data[pos : pos + n].decode("utf-8"), pos + n


def _read_payload(data: bytes, pos: int, tag_type: int):
    if tag_type == TAG_BYTE:
        return struct.unpack_from(">b", data, pos)[0], pos + 1
    if tag_type == TAG_SHORT:
        return struct.unpack_from(">h", data, pos)[0], pos + 2
    if tag_type == TAG_INT:
        return struct.unpack_from(">i", data, pos)[0], pos + 4
    if tag_type == TAG_LONG:
        return struct.unpack_from(">q", data, pos)[0], pos + 8
    if tag_type == TAG_BYTE_ARRAY:
        n = struct.unpack_from(">i", data, pos)[0]
        pos += 4
        return data[pos : pos + n], pos + n
    if tag_type == TAG_STRING:
        return _read_string(data, pos)
    if tag_type == TAG_INT_ARRAY:
        n = struct.unpack_from(">i", data, pos)[0]
        pos += 4
        vals = list(struct.unpack_from(">" + "i" * n, data, pos)) if n else []
        return vals, pos + 4 * n
    if tag_type == TAG_LIST:
        elem = data[pos]
        n = struct.unpack_from(">i", data, pos + 1)[0]
        pos += 5
        vals = []
        for _ in range(n):
            val, pos = _read_payload(data, pos, elem)
            vals.append(val)
        return (elem, vals), pos
    if tag_type == TAG_COMPOUND:
        vals = {}
        while True:
            typ = data[pos]
            pos += 1
            if typ == TAG_END:
                break
            name, pos = _read_string(data, pos)
            val, pos = _read_payload(data, pos, typ)
            vals[name] = (typ, val)
        return vals, pos
    raise ValueError(f"Unsupported NBT tag type {tag_type}")


def read_template_data_version(path: Path | None) -> int:
    if path is None or not path.exists():
        return DEFAULT_DATA_VERSION
    raw = gzip.decompress(path.read_bytes())
    pos = 0
    if raw[pos] != TAG_COMPOUND:
        raise ValueError("Invalid schematic NBT root")
    pos += 1
    _, pos = _read_string(raw, pos)
    root, _ = _read_payload(raw, pos, TAG_COMPOUND)
    schematic = root.get("Schematic")
    if not schematic or schematic[0] != TAG_COMPOUND:
        raise ValueError("Template has no Schematic compound")
    dv = schematic[1].get("DataVersion")
    return int(dv[1]) if dv and dv[0] == TAG_INT else DEFAULT_DATA_VERSION


def address_position(address: int) -> Tuple[int, int]:
    """Return template-local (x, z) coordinates for instruction address 0..1023."""
    if not 0 <= address < MEMORY_WIDTH:
        raise ValueError(f"Address out of range: {address}")
    half = address // 512
    within = address % 512
    row, col = divmod(within, 16)
    x = BASE_X - HALF_X_OFFSET * half - ADDRESS_X_STEP * col
    z = BASE_Z + 2 * row + (4 if row >= 16 else 0)
    if col % 2:
        z += 1 if row < 16 else -1
    return x, z


def bit_y_position(bit_index: int) -> int:
    """Return template-local Y coordinate for bit_index 31 (top) down to 0 (bottom)."""
    if not 0 <= bit_index < INSTRUCTION_BITS:
        raise ValueError(f"Bit index out of range: {bit_index}")
    group = (31 - bit_index) // 8
    offset_in_group = (31 - bit_index) % 8
    return BYTE_GROUP_TOP_Y[group] - BIT_Y_STEP * offset_in_group


def parse_machine_code(path: Path) -> List[str]:
    if not path.is_file():
        raise FileNotFoundError(f"Machine-code file not found: {path}")
    words: List[str] = []
    for line_no, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw.strip().replace("_", "").replace(" ", "")
        if not line:
            continue
        if len(line) != 32 or any(c not in "01" for c in line):
            raise ValueError(
                f"Line {line_no}: expected exactly 32 binary digits, got {raw!r}"
            )
        words.append(line)
        if len(words) > MEMORY_WIDTH:
            raise ValueError("Program exceeds 1,024 instruction slots")
    words.extend(["0" * 32] * (MEMORY_WIDTH - len(words)))
    return words


def _write_string(value: str) -> bytes:
    b = value.encode("utf-8")
    return struct.pack(">H", len(b)) + b


def _tag(typ: int, name: str, payload: bytes) -> bytes:
    return bytes([typ]) + _write_string(name) + payload


def _compound(children: list[bytes]) -> bytes:
    return b"".join(children) + bytes([TAG_END])


def _int_payload(v: int) -> bytes:
    return struct.pack(">i", v)


def _short_payload(v: int) -> bytes:
    return struct.pack(">h", v)


def _long_payload(v: int) -> bytes:
    return struct.pack(">q", v)


def _int_array_payload(vals: list[int]) -> bytes:
    return struct.pack(">i", len(vals)) + (
        struct.pack(">" + "i" * len(vals), *vals) if vals else b""
    )


def _byte_array_payload(b: bytes) -> bytes:
    return struct.pack(">i", len(b)) + b


def _build_block_data(
    words: List[str],
    addresses: Iterable[int],
    shift: Tuple[int, int, int] = (0, 0, 0),
    facing: str = "east",
):
    positions = []
    min_x = min_y = min_z = 10**9
    max_x = max_y = max_z = -(10**9)
    repeater_count = 0

    for address in addresses:
        word = words[address]
        x, z = address_position(address)
        for group, top_y in enumerate(BYTE_GROUP_TOP_Y):
            byte = word[group * 8 : (group + 1) * 8]
            for bit_i, bit in enumerate(byte):
                y = top_y - BIT_Y_STEP * bit_i
                palette_id = 2 if bit == "1" else 1
                positions.append((x, y, z, palette_id))
                min_x, max_x = min(min_x, x), max(max_x, x)
                min_y, max_y = min(min_y, y), max(max_y, y)
                min_z, max_z = min(min_z, z), max(max_z, z)
                repeater_count += bit == "1"

    if not positions:
        raise ValueError("No instruction addresses selected for schematic")

    width, height, length = max_x - min_x + 1, max_y - min_y + 1, max_z - min_z + 1
    data = bytearray(width * height * length)  # palette 0 = air
    for x, y, z, pid in positions:
        lx, ly, lz = x - min_x, y - min_y, z - min_z
        index = (ly * length + lz) * width + lx  # Sponge order: x, z, y
        data[index] = pid

    # Anchor = player's WorldEdit paste position in template coordinates.
    # Passing shift=(sx, sy, sz) shifts every pasted block by (+sx, +sy, +sz) in-game,
    # which is equivalent to subtracting shift from the anchor point.
    a0x, a0z = address_position(0)
    bit31y = BYTE_GROUP_TOP_Y[0]
    anchor = (
        a0x + ANCHOR_DX_FROM_ADDRESS0 - shift[0],
        bit31y + ANCHOR_DY_FROM_ADDRESS0 - shift[1],
        a0z + ANCHOR_DZ_FROM_ADDRESS0 - shift[2],
    )
    anchor_local = (anchor[0] - min_x, anchor[1] - min_y, anchor[2] - min_z)
    # Sponge v3: offset = region-minimum - clipboard-origin
    offset = tuple(-v for v in anchor_local)
    bit31_rel = (a0x - anchor[0], bit31y - anchor[1], a0z - anchor[2])
    return (
        width,
        height,
        length,
        repeater_count,
        bytes(data),
        offset,
        bit31_rel,
        len(positions),
    )


def write_sparse_schematic(
    path: Path,
    data_version: int,
    width: int,
    height: int,
    length: int,
    block_data: bytes,
    offset: Tuple[int, int, int],
    facing: str = "east",
):
    repeater_state = (
        f"minecraft:repeater[delay=1,facing={facing},locked=false,powered=false]"
    )
    palette = _tag(
        TAG_COMPOUND,
        "Palette",
        _compound([
            _tag(TAG_INT, "minecraft:air", _int_payload(0)),
            _tag(TAG_INT, ZERO_BLOCK, _int_payload(1)),
            _tag(TAG_INT, repeater_state, _int_payload(2)),
        ]),
    )
    data_tag = _tag(TAG_BYTE_ARRAY, "Data", _byte_array_payload(block_data))
    entities = _tag(
        TAG_LIST, "BlockEntities", bytes([TAG_COMPOUND]) + struct.pack(">i", 0)
    )
    blocks = _tag(TAG_COMPOUND, "Blocks", _compound([palette, data_tag, entities]))
    origin = [-offset[0], -offset[1], -offset[2]]
    worldedit = _tag(
        TAG_COMPOUND,
        "WorldEdit",
        _compound([
            _tag(TAG_STRING, "Version", _write_string("7.4.2")),
            _tag(TAG_STRING, "EditingPlatform", _write_string("enginehub:fabric")),
            _tag(TAG_INT_ARRAY, "Origin", _int_array_payload(origin)),
        ]),
    )
    metadata = _tag(
        TAG_COMPOUND,
        "Metadata",
        _compound([
            _tag(TAG_LONG, "Date", _long_payload(int(time.time() * 1000))),
            worldedit,
        ]),
    )
    schematic = _tag(
        TAG_COMPOUND,
        "Schematic",
        _compound([
            _tag(TAG_INT, "Version", _int_payload(3)),
            _tag(TAG_INT, "DataVersion", _int_payload(data_version)),
            metadata,
            _tag(TAG_SHORT, "Width", _short_payload(width)),
            _tag(TAG_SHORT, "Height", _short_payload(height)),
            _tag(TAG_SHORT, "Length", _short_payload(length)),
            _tag(TAG_INT_ARRAY, "Offset", _int_array_payload(list(offset))),
            blocks,
        ]),
    )
    raw = bytes([TAG_COMPOUND]) + _write_string("") + _compound([schematic])
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(gzip.compress(raw, compresslevel=6, mtime=0))


def parse_address_range(spec: Optional[str]) -> List[int]:
    if not spec:
        return list(range(MEMORY_WIDTH))
    if ":" in spec:
        parts = spec.split(":", 1)
        start = int(parts[0]) if parts[0] else 0
        end = int(parts[1]) if parts[1] else MEMORY_WIDTH
        if not (0 <= start < end <= MEMORY_WIDTH):
            raise ValueError(f"Invalid address range {spec!r}; expected 0..1024")
        return list(range(start, end))
    addr = int(spec)
    if not 0 <= addr < MEMORY_WIDTH:
        raise ValueError(f"Invalid address {spec!r}; expected 0..1023")
    return [addr]


def make_schematic(
    mc_filename: str | Path,
    schem_filename: str | Path,
    template_filename: str | Path | None = None,
    *,
    shift: Tuple[int, int, int] = (0, 0, 0),
    address_range: Optional[str] = None,
    facing: str = "east",
    show_bits: bool = False,
):
    """Generate a sparse instruction-memory .schem patch from a .mc file.

    Keeps the two-positional-argument API: make_schematic(mc_filename, schem_filename).

    Future extension hook (after instruction-memory alignment is confirmed):
      Add optional unlocked/powered=false locked-repeater reset blocks for the
      register file, data memory, and call stack once their local coordinates
      and facing directions are recorded.
    """
    if facing not in ("north", "south", "east", "west"):
        raise ValueError(f"Invalid repeater facing: {facing!r}")

    mc_path, out_path = Path(mc_filename), Path(schem_filename)
    template = (
        Path(template_filename)
        if template_filename
        else Path(__file__).resolve().with_name(DEFAULT_TEMPLATE)
    )
    words = parse_machine_code(mc_path)
    addresses = parse_address_range(address_range)
    data_version = read_template_data_version(template if template.exists() else None)
    (
        width,
        height,
        length,
        repeater_count,
        block_data,
        offset,
        bit31_rel,
        cell_count,
    ) = _build_block_data(words, addresses, shift=shift, facing=facing)
    write_sparse_schematic(
        out_path,
        data_version,
        width,
        height,
        length,
        block_data,
        offset,
        facing=facing,
    )

    nonzero = sum(words[a] != "0" * 32 for a in addresses)
    print(f"Created sparse patch: {out_path}")
    print(
        f"Addresses written: {len(addresses)} ({nonzero} nonzero); "
        f"cells: {cell_count:,}; repeaters: {repeater_count:,}"
    )
    print(f"Clipboard dimensions: {width} x {height} x {length}")
    print(f"DataVersion: {data_version} | Repeater facing: {facing}")
    print(f"Schematic Offset: {offset}")
    print(
        f"Address 0 / bit 31 relative to WorldEdit paste origin: "
        f"(dx={bit31_rel[0]:+d}, dy={bit31_rel[1]:+d}, dz={bit31_rel[2]:+d})"
    )
    if shift != (0, 0, 0):
        print(f"Applied extra --shift: {shift}")
    print("Paste using //paste -a. Do NOT rotate the clipboard.")
    print("Anchor guidance: stand facing WEST, 5 blocks EAST of address 0.")

    if show_bits:
        a0x, a0z = address_position(0)
        bit31y = BYTE_GROUP_TOP_Y[0]
        anchor = (
            a0x + ANCHOR_DX_FROM_ADDRESS0 - shift[0],
            bit31y + ANCHOR_DY_FROM_ADDRESS0 - shift[1],
            a0z + ANCHOR_DZ_FROM_ADDRESS0 - shift[2],
        )
        print("\nRepeater coordinates relative to paste origin (for nonzero instructions):")
        shown = 0
        for a in addresses:
            w = words[a]
            if w == "0" * 32:
                continue
            x, z = address_position(a)
            set_bits = []
            for bit_pos in range(32):
                if w[bit_pos] == "1":
                    bit_index = 31 - bit_pos
                    y = bit_y_position(bit_index)
                    set_bits.append(
                        f"b{bit_index:02d}@({x-anchor[0]:+d},{y-anchor[1]:+d},{z-anchor[2]:+d})"
                    )
            print(f"  addr {a:04d}: " + ", ".join(set_bits))
            shown += 1
            if shown >= 16:
                print("  ... (showing first 16 nonzero instructions)")
                break


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Generate a sparse 32-bit instruction-memory patch (.schem)."
    )
    parser.add_argument("machine_code", help="Input .mc file")
    parser.add_argument("output_schematic", help="Output .schem file")
    parser.add_argument("--template", default=None, help="Optional template .schem for DataVersion")
    parser.add_argument(
        "--shift",
        nargs=3,
        type=int,
        metavar=("DX", "DY", "DZ"),
        default=(0, 0, 0),
        help="Shift every pasted block by (DX, DY, DZ) in-game for quick alignment tweaks",
    )
    parser.add_argument(
        "--addresses",
        default=None,
        help="Optional slice like 0:1 or 0:12 (default writes all 1024 slots to clear stale bits)",
    )
    parser.add_argument(
        "--facing",
        choices=("east", "west", "north", "south"),
        default="east",
        help="Repeater facing direction (default: east)",
    )
    parser.add_argument(
        "--show-bits",
        action="store_true",
        help="Print relative (dx, dy, dz) coordinates for every 1-bit repeater (first 16 instructions)",
    )
    args = parser.parse_args()
    make_schematic(
        args.machine_code,
        args.output_schematic,
        args.template,
        shift=tuple(args.shift),
        address_range=args.addresses,
        facing=args.facing,
        show_bits=args.show_bits,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
