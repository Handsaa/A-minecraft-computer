# Minecraft computer
Mostly an upgrade of mattbatwings' 16-bit minecraft computer

Due to the existence of conditional branching and loops, this computer is Turing complete

Specs:
32-bit Instruction set
8-bit ALU
5-bit Register file; Dual read, each register holds 1 byte of data
10-bit Instruction ROM (1024 instructions)
10-bit Program Counter
16-depth Call Stack with push & pop
8-bit Data Memory; each address is 1 byte

I/O:
32x32 Buffered Pixel Display
3-digit number display (Signed/Unsigned)
10-characaters character display; primarily coded for a calculator
Calculator with 22 buttons -> Keyboard with memory buffer holding up to 10 character codes

Main goals:
My first goal was to make a simple game copying brick breaker. However, MCHPRS initially proved to not handle my computer's architecture well, so there was much unscynchronization
Instead, I decided on a graphing calculator, hence the calculator as an input device. The calculator takes any linear or quadratic equation with SINGLE digit coefficients, using a parser and finite differences to plot individual points.
The concept of Bresenham's line-drawing algorithm is implemented to connect the distinct points in a decently nice way.
The graphing program is attached to this repository, along with the world file (which is originally set to the graphing program)

RUNNING PROGRAMS (1.21.11):
Clone this repository
Make sure you have WorldEdit installed. You may also get RedstoneTools for better navigation (I'll include the whole modpack soon).
Open your favorite text file editor and write the desired program in assembly language (Full ISA is also linked).
Search for minecraft-cpu-tools and open programs. Put your program.as file in there. Open the minecraft-cpu-tools folder in VS code or any other code editor. Run:
py build.py program --list (program is the name of your program)
Go back to the programs folder, and search for programs_patch.schem
Put that file into config -> worldedit -> schematics
Download the Minecraft world. Stand at these coordinates, and face WEST (note, it is the red wool block you stand on).
Type //schem load programs_patch.schem
Type //paste -as
Type //update
Ensure your render and simulation distances are at least 10, preferably 12+
Go up to the white platform. Hit Run program and watch it work!
