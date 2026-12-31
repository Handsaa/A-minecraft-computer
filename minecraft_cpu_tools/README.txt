MINECRAFT 32-BIT REDSTONE CPU TOOLS
===================================

FILES
-----
  assembler.py      Assembly (.as) -> 32-bit machine code (.mc)
  schematic.py      Machine code (.mc) -> sparse WorldEdit patch (.schem)
  simulator.py      Run .as or .mc programs in Python before pasting in-game
  build.py          One-command build: assemble -> optional simulate -> schematic
  test_tools.py     Automated checks for assembler, simulator, and schematic NBT
  programs/
    bit_layout_test.as   1-instruction paste alignment check (LDI R1, 2)
    fibonacci.as         7-step Fibonacci (expects R1=13, R2=21, R3=21, R4=0, R5=1)
    mem_io_test.as       STR/LOD/ADI/RSHIFT/CAL/RET/BRH smoke test

QUICK START
-----------
1. Build + simulate + generate schematic for a program:
     python build.py fibonacci --list --sim
     python build.py mem_io_test --sim --trace

2. Build a 1-instruction diagnostic schematic (optional --addresses 0:1 avoids
   wiping addresses 1..1023 during initial alignment testing):
     python build.py bit_layout_test --show-bits
     python build.py bit_layout_test --addresses 0:1 --show-bits

3. Paste the .schem in Minecraft WorldEdit:
     Stand facing WEST, 5 blocks EAST of address 0.
     //paste -a
   IMPORTANT: Always use `-a` so air preserves the rest of your computer.
   Do NOT rotate the clipboard.

4. If the test paste lands shifted by (dx, dy, dz) blocks from where it should be,
   re-run with --shift to adjust immediately (or update ANCHOR_DX/DY/DZ_FROM_ADDRESS0
   at the top of schematic.py):
     python build.py bit_layout_test --shift 0 1 0

CONFIRMED ISA (OPCODES 0..19)
-----------------------------
  0  NOP                 10 RSHIFT reg         (1-bit right shift, in-place)
  1  HLT / HALT          11 LSHIFT [reg]       (placeholder/decoration)
  2  ADD r1, r2, dst     12 LDI dst, imm       (Write = dst, imm = bits 11..4)
  3  SUB r1, r2, dst     13 ADI src, imm [dst] (Read1 = src, imm = bits 11..4, Write = dst)
  4  OR  r1, r2, dst     14 JMP addr_or_label  (10-bit abs addr in bits 11..2)
  5  NOR r1, r2, dst     15 BRH cond, target   (addr bits 11..2, cond bits 1..0)
  6  AND r1, r2, dst     16 CAL / CALL target  (10-bit abs addr in bits 11..2)
  7  NAND r1, r2, dst    17 RET / RETURN
  8  XOR r1, r2, dst     18 LOD / LOAD ptr, dst  (Read1 = RAM addr, Write = dest reg)
  9  XNOR r1, r2, dst    19 STR / STORE ptr, data (Read1 = RAM addr, Read2 = data reg)

Branch conditions (bits 1..0):
  ZERO / Z = 00   NOTZERO / NZ = 01   CARRY / C = 10   NOCARRY / NC = 11

SIMULATOR FLAG NOTE
-------------------
By default simulator.py sets C=1 on SUB when there is NO borrow (a >= b).
If your physical ALU sets C=1 on borrow (a < b), pass --sub-borrow-is-one.

COMPATIBLE PYTHON API
---------------------
  from assembler import assemble
  from schematic import make_schematic
  assemble("programs/fibonacci.as", "programs/fibonacci.mc")
  make_schematic("programs/fibonacci.mc", "programs/fibonacci_patch.schem")
