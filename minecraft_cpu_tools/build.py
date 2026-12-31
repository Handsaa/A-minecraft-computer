"""Convenience build script: assemble (.as -> .mc), optionally simulate, and generate .schem.

Examples:
  python build.py fibonacci
  python build.py fibonacci --list --sim
  python build.py bit_layout_test --shift 0 1 0 --show-bits
  python build.py mem_io_test --sim --trace
"""
from __future__ import annotations

import argparse
from pathlib import Path

from assembler import assemble
from schematic import make_schematic
from simulator import simulate_file


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Build a Minecraft 32-bit CPU program from programs/<name>.as"
    )
    parser.add_argument(
        "program",
        nargs="?",
        default="fibonacci",
        help="Program name inside programs/ (without .as), or a direct path to a .as file",
    )
    parser.add_argument("--list", action="store_true", help="Print assembler bit-field listing")
    parser.add_argument("--sim", action="store_true", help="Run the Python simulator after assembling")
    parser.add_argument("--trace", action="store_true", help="Trace each instruction in simulator")
    parser.add_argument(
        "--sub-borrow-is-one",
        action="store_true",
        help="Tell simulator SUB sets C=1 on borrow (a < b)",
    )
    parser.add_argument(
        "--shift",
        nargs=3,
        type=int,
        metavar=("DX", "DY", "DZ"),
        default=(0, 0, 0),
        help="Shift pasted schematic blocks by (DX, DY, DZ) in-game",
    )
    parser.add_argument(
        "--addresses",
        default=None,
        help="Optional address slice for schematic (e.g. 0:1 for a non-destructive alignment check)",
    )
    parser.add_argument(
        "--show-bits",
        action="store_true",
        help="Print relative repeater coordinates for nonzero instructions",
    )
    parser.add_argument(
        "--facing",
        choices=("east", "west", "north", "south"),
        default="east",
        help="Repeater facing direction (default: east)",
    )
    args = parser.parse_args()

    candidate = Path(args.program)
    if candidate.suffix == ".as" or candidate.exists():
        as_filename = candidate
        mc_filename = candidate.with_suffix(".mc")
        schem_filename = candidate.with_name(f"{candidate.stem}_patch.schem")
    else:
        as_filename = Path("programs") / f"{args.program}.as"
        mc_filename = Path("programs") / f"{args.program}.mc"
        schem_filename = Path("programs") / f"{args.program}_patch.schem"

    assemble(as_filename, mc_filename, print_listing=args.list)
    print()

    if args.sim or args.trace:
        print("=== Simulation ===")
        simulate_file(
            mc_filename,
            trace=args.trace,
            sub_borrow_is_one=args.sub_borrow_is_one,
        )
        print()

    make_schematic(
        mc_filename,
        schem_filename,
        shift=tuple(args.shift),
        address_range=args.addresses,
        facing=args.facing,
        show_bits=args.show_bits,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
