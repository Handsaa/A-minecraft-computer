# Minecraft computer
Mostly an upgrade of mattbatwings' 16-bit minecraft computer

Due to the existence of conditional branching and loops, this computer is Turing complete


Main goals:

My first goal was to make a simple game copying brick breaker. However, MCHPRS initially proved to not handle my computer's architecture well, so there was much unscynchronization.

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

