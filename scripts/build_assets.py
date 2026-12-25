"""Single source of truth for sprites, the pixel font and the songs.

Run `python scripts/build_assets.py` after editing: it validates everything and
writes the same assets.json into shared/, the Python package and the Node package.
"""
import json, re
from pathlib import Path

from ascii_art import build as ascii_art

ROOT = Path(__file__).resolve().parent.parent

PALETTE = {
    "R": "d8323a", "r": "931c29", "W": "f8f9ff", "w": "c3cee4", "S": "f5c8a2", "P": "ec9088",
    "K": "191722", "B": "9a6539", "b": "5e3b22", "Y": "ffd257", "y": "c8922f", "G": "34a853",
    "g": "1d6e3d", "O": "f28c2b", "N": "ff3427", "C": "5aa9e6", "c": "2f6fb0", "V": "b06ae0",
}

SPRITES = {
"santa": """
.......RRRR.......
.....RRRRRRRR.....
....RRRRRRRRRrWW..
....RRRRRRRRRrWW..
...WWWWWWWWWWWW...
...WWWWWWWWWWww...
....SSSSSSSSSS....
....SSKSSSSKSS....
....SPSSNNSSPS....
....WWWWWWWWWW....
....WWWWrrWWWW....
....WWWWWWWWWw....
...RRWWWWWWWwRR...
..RRRRWWWWWwRRRR..
..RRRRRWWWwRRRRr..
..RRRRRRWWRRRRRr..
..RRrRRRWWRRRrRr..
..WWrKKKYYKKKr....
..KKrKKKYYKKKr....
....RRRRWWRRRr....
....RRRRWWRRRr....
....RRRr..RRRr....
....KKKK..KKKK....
...KKKKK..KKKKK...
""",
"arm_up": """
....KK
....KK
...WWW
...RRR
..RRR.
.RRR..
RRR...
RR....
""",
"arm_side": """
......
...KK.
...KKW
...WWR
..RRRR
.RRRR.
RRR...
RR....
""",
"deer_a": """
..........b.b..b.
..........bb.bb..
...........bbb...
...........BBBB..
...........BKBBN.
..........BBBBB..
w.BBBBBBBBRRB....
.BBBBBBBBBBB.....
..BBBBBBBBBB.....
..BBwwwwBBB......
..B.B....B.B.....
.b...b..b...b....
.b....b.b....b...
""",
"deer_b": """
..........b.b..b.
..........bb.bb..
...........bbb...
...........BBBB..
...........BKBBN.
..........BBBBB..
w.BBBBBBBBRRB....
.BBBBBBBBBBB.....
..BBBBBBBBBB.....
..BBwwwwBBB......
...BB.....BB.....
...bb.....bb.....
..b..b...b..b....
""",
"deer_stand": """
..........b.b..b.
..........bb.bb..
...........bbb...
...........BBBB..
...........BKBBN.
..........BBBBB..
w.BBBBBBBBRRB....
.BBBBBBBBBBB.....
..BBBBBBBBBB.....
..BBwwwwBBB......
..B..B..B..B.....
..b..b..b..b.....
..b..b..b..b.....
""",
"sleigh": """
...........RRR..........
..........RRRRW.........
..........WWWWW.........
..BBB......SSKS.........
.BBGBB.....WSSN.........
BBBBYBB...RWWWW.........
BYBBBBB..RRRWWR.........
BBBRBBBBRRRRRRRSS.......
rRRRRRRRRRRRRRRR.....YY.
rRRRRRRRRRRRRRRRR...RRY.
YYYYYYYYYYYYYYYYRRRRRR..
.rRRRRRRRRRRRRRRRRRRR...
..rRRRRRRRRRRRRRRRRR....
...y...y.....y...y....y.
yYYYYYYYYYYYYYYYYYYYYYY.
""",
"snowman": """
....KKKKKK....
....KKKKKK....
....RRRRRR....
..KKKKKKKKKK..
....WWWWWw....
...WKWWKWWw...
...WWWOOOOw...
...WWWWWWWw...
...RRRRRRRR...
b.WWWWWWRRWw.b
.bWWWKWWRRWwb.
.WWWWWWWRRWww.
.WWWWKWWWWWww.
.WWWWWWWWWWww.
..WWWWWWWWww..
...WWWWWWww...
""",
"gift_red": """
..YY..YY..
...YYYY...
RRRRYYRRRr
RRRRYYRRRr
rrrryyrrrr
RRRRYYRRRr
YYYYYYYYYy
RRRRYYRRRr
RRRRYYRRRr
""",
"gift_blue": """
..WW.WW..
...WWW...
CCCCWCCCc
ccccwcccc
CCCCWCCCc
CCCCWCCCc
CCCCWCCCc
""",
"gift_green": """
.RR..RR.
..RRRR..
GGGRRGGg
gggrrggg
GGGRRGGg
GGGRRGGg
""",
"stocking": """
.WWWWW.
.WWWWw.
..RRRr.
..RRRr.
..RRRr.
..RRRr.
.RRRRr.
WWRRRr.
WWRRr..
""",
"star": """
.....Y.....
.....Y.....
....YYY....
YYYYYWYYYYY
..YYWWWYY..
...YYWYY...
...YYYYY...
..YY...YY..
..Y.....Y..
""",
"candle": """
..Y..
..O..
.WWw.
.WWw.
.WWw.
.WWw.
yyyyy
""",
}

FONT_SRC = """
A .#. #.# ### #.# #.#
B ##. #.# ##. #.# ##.
C .## #.. #.. #.. .##
D ##. #.# #.# #.# ##.
E ### #.. ##. #.. ###
F ### #.. ##. #.. #..
G .## #.. #.# #.# .##
H #.# #.# ### #.# #.#
I ### .#. .#. .#. ###
J ..# ..# ..# #.# .#.
K #.# #.# ##. #.# #.#
L #.. #.. #.. #.. ###
M #...# ##.## #.#.# #...# #...#
N #..# ##.# #.## #..# #..#
O .#. #.# #.# #.# .#.
P ##. #.# ##. #.. #..
Q .#. #.# #.# ### .##
R ##. #.# ##. #.# #.#
S .## #.. .#. ..# ##.
T ### .#. .#. .#. .#.
U #.# #.# #.# #.# ###
V #.# #.# #.# #.# .#.
W #...# #...# #.#.# ##.## #...#
X #.# #.# .#. #.# #.#
Y #.# #.# .#. .#. .#.
Z ### ..# .#. #.. ###
0 ### #.# #.# #.# ###
1 .#. ##. .#. .#. ###
2 ##. ..# .#. #.. ###
3 ##. ..# .#. ..# ##.
4 #.# #.# ### ..# ..#
5 ### #.. ##. ..# ##.
6 .## #.. ### #.# ###
7 ### ..# .#. .#. .#.
8 ### #.# ### #.# ###
9 ### #.# ### ..# ##.
! # # # . #
' # # . . .
, .. .. .. .# #.
. . . . . #
- ... ... ### ... ...
: . # . # .
& .#. #.# .#. #.# .##
? ##. ..# .#. ... .#.
"""

# Melodies and words are all 19th century or older (public domain).
# Notes are "pitch:beats"; chords are "name:beats" and must add up to the melody.
SONGS = [
 {"id": "jingle", "title": "Jingle Bells", "bpm": 190, "beats": 4, "lines": [
  ["Dashing through the snow, in a", "G4 E5 D5 C5 G4:3 G4:.5 G4:.5"],
  ["one-horse open sleigh,", "G4 E5 D5 C5 A4:4"],
  ["O'er the fields we go,", "A4 F5 E5 D5 B4:4"],
  ["Laughing all the way!", "G5 G5 F5 D5 E5:4"],
  ["Bells on bobtails ring,", "G4 E5 D5 C5 G4:4"],
  ["Making spirits bright, what", "G4 E5 D5 C5 A4:3 A4"],
  ["fun it is to ride and sing a", "A4 F5 E5 D5 G5 G5 G5 G5"],
  ["sleighing song tonight! Oh!", "A5 G5 F5 D5 C5:2 G5:2"],
  ["Jingle bells, jingle bells,", "E5 E5 E5:2 E5 E5 E5:2"],
  ["Jingle all the way!", "E5 G5 C5:1.5 D5:.5 E5:4"],
  ["Oh what fun it is to ride in a", "F5 F5 F5:1.5 F5:.5 F5 E5 E5 E5:.5 E5:.5"],
  ["one-horse open sleigh, hey!", "E5 D5 D5 E5 D5:2 G5:2"],
  ["Jingle bells, jingle bells,", "E5 E5 E5:2 E5 E5 E5:2"],
  ["Jingle all the way!", "E5 G5 C5:1.5 D5:.5 E5:4"],
  ["Oh what fun it is to ride in a", "F5 F5 F5:1.5 F5:.5 F5 E5 E5 E5:.5 E5:.5"],
  ["one-horse open sleigh!", "G5 G5 F5 D5 C5:4"]],
  "chords": "C:8 C:4 F:4 Dm:4 G:4 G:4 C:4 C:8 C:4 F:4 F:4 G:4 G:4 C:4 C:8 C:8 F:4 C:4 D:4 G:4 C:8 C:8 F:4 C:4 G:4 C:4"},
 {"id": "deck", "title": "Deck the Halls", "bpm": 168, "beats": 4, "lines": [
  ["Deck the halls with boughs of holly,", "G5:1.5 F5:.5 E5 D5 C5 D5 E5 C5"],
  ["Fa la la la la, la la la la!", "D5:.5 E5:.5 F5:.5 D5:.5 E5:1.5 D5:.5 C5 B4 C5:2"],
  ["'Tis the season to be jolly,", "G5:1.5 F5:.5 E5 D5 C5 D5 E5 C5"],
  ["Fa la la la la, la la la la!", "D5:.5 E5:.5 F5:.5 D5:.5 E5:1.5 D5:.5 C5 B4 C5:2"],
  ["Don we now our gay apparel,", "D5:1.5 E5:.5 F5 D5 E5:1.5 F5:.5 G5 D5"],
  ["Fa la la, la la la, la la la!", "E5:.5 F#5:.5 G5 A5:.5 B5:.5 C6 B5 A5 G5:2"],
  ["Troll the ancient Yuletide carol,", "G5:1.5 F5:.5 E5 D5 C5 D5 E5 C5"],
  ["Fa la la la la, la la la la!", "A5:.5 A5:.5 A5:.5 A5:.5 G5:1.5 F5:.5 E5 D5 C5:2"]],
  "chords": "C:4 C:4 G:2 C:2 G:2 C:2 C:4 C:4 G:2 C:2 G:2 C:2 G:4 C:2 G:2 Em:2 Am:2 G:1 D:1 G:2 C:4 C:4 F:2 C:2 G:2 C:2"},
 {"id": "silent", "title": "Silent Night", "bpm": 96, "beats": 3, "lines": [
  ["Silent night, holy night,", "G5:1.5 A5:.5 G5 E5:3 G5:1.5 A5:.5 G5 E5:3"],
  ["All is calm, all is bright", "D6:2 D6 B5:3 C6:2 C6 G5:3"],
  ["Round yon Virgin, Mother and Child.", "A5:2 A5 C6:1.5 B5:.5 A5 G5:1.5 A5:.5 G5 E5:3"],
  ["Holy Infant so tender and mild,", "A5:2 A5 C6:1.5 B5:.5 A5 G5:1.5 A5:.5 G5 E5:3"],
  ["Sleep in heavenly peace,", "D6:2 D6 F6:1.5 D6:.5 B5 C6:3 E6:3"],
  ["Sleep in heavenly peace.", "C6 G5 E5 G5:1.5 F5:.5 D5 C5:6"]],
  "chords": "C:12 G:6 C:6 F:6 C:6 F:6 C:6 G:6 C:6 C:3 G:3 C:6"},
 {"id": "joy", "title": "Joy to the World", "bpm": 150, "beats": 4, "lines": [
  ["Joy to the world, the Lord is come!", "C6:2 B5:1.5 A5:.5 G5:3 F5 E5:2 D5:2 C5:3"],
  ["Let earth receive her King;", "G5 A5:3 A5 B5:3 B5 C6:3"],
  ["Let every heart", "C6 C6 B5 A5 G5 G5:1.5 F5:.5 E5"],
  ["prepare Him room,", "C6 C6 B5 A5 G5 G5:1.5 F5:.5 E5"],
  ["And heaven and nature sing,", "E5 E5 E5 E5 E5:.5 F5:.5 G5:3"],
  ["And heaven and nature sing,", "F5:.5 E5:.5 D5 D5 D5 D5:.5 E5:.5 F5:3"],
  ["And heaven, and heaven and nature sing!", "E5:.5 D5:.5 C5 C6:2 A5 G5:1.5 F5:.5 E5 F5 E5:2 D5:2 C5:4"]],
  "chords": "C:4 C:4 C:2 G:2 C:4 F:4 G:4 C:4 C:4 C:4 C:4 C:4 C:4 C:4 G:4 G:4 C:3 F:1 C:3 F:1 C:2 G:2 C:4"},
 {"id": "hark", "title": "Hark! The Herald Angels Sing", "bpm": 132, "beats": 4, "lines": [
  ["Hark! The herald angels sing,", "G4 C5 C5:1.5 B4:.5 C5 E5 E5 D5"],
  ["Glory to the newborn King!", "G5 G5 G5:1.5 F5:.5 E5 D5 E5:2"],
  ["Peace on earth and mercy mild,", "G4 C5 C5:1.5 B4:.5 C5 E5 E5 D5"],
  ["God and sinners reconciled!", "G5 D5 D5:1.5 B4:.5 B4 A4 G4:2"],
  ["Joyful, all ye nations, rise,", "G5 G5 G5 C5 F5 E5 E5 D5"],
  ["Join the triumph of the skies;", "G5 G5 G5 C5 F5 E5 E5 D5"],
  ["With angelic host proclaim,", "A5 A5 A5 G5 F5 E5 F5:2"],
  ["Christ is born in Bethlehem!", "D5 E5:.5 F5:.5 G5:1.5 C5:.5 C5 D5 E5:2"],
  ["Hark! The herald angels sing,", "A5:1.5 A5:.5 A5 G5 F5 E5 F5:2"],
  ["Glory to the newborn King!", "D5 E5:.5 F5:.5 G5:1.5 C5:.5 C5 D5 C5:2"]],
  "chords": "C:6 G:2 C:5 G:1 C:2 C:6 G:2 G:5 D:1 G:2 C:4 F:1 C:2 G:1 C:4 F:1 C:2 G:1 F:4 Dm:4 G:2 C:3 G:1 C:2 F:4 Dm:4 G:2 C:3 G:1 C:2"},
 {"id": "faithful", "title": "O Come, All Ye Faithful", "bpm": 126, "beats": 4, "lines": [
  ["O come, all ye faithful,", "C5 C5:2 G4 C5 D5:2 G4:2"],
  ["Joyful and triumphant,", "E5 D5 E5 F5 E5:2 D5"],
  ["O come ye, O come ye to Bethlehem;", "C5 C5:2 B4 A4 B4 C5 D5 E5 B4:2 A4:1.5 G4:.5 G4:4"],
  ["Come and behold Him,", "G5:2 F5 E5 F5:2 E5:2"],
  ["Born the King of angels:", "D5 E5 C5 D5 B4:1.5 A4:.5 G4"],
  ["O come, let us adore Him,", "C5 C5 B4 C5 D5 C5:2 G4"],
  ["O come, let us adore Him,", "E5 E5 D5 E5 F5 E5:2 D5"],
  ["O come, let us adore Him, Christ the Lord!", "E5 F5 E5 D5 C5 B4:2 C5 F5 E5:2 D5:1.5 C5:.5 C5:3"]],
  "chords": "C:1 C:4 G:4 C:4 C:4 Am:4 G:4 G:2 D:2 G:4 C:4 F:2 C:2 G:4 G:4 C:4 C:4 C:4 C:2 G:2 F:4 G:2 F:2 C:2 G:2 C:3"},
 {"id": "noel", "title": "The First Noel", "bpm": 126, "beats": 3, "lines": [
  ["The first Noel, the angel did say,", "E5:.5 D5:.5 C5:1.5 D5:.5 E5:.5 F5:.5 G5:2 A5:.5 B5:.5 C6 B5 A5 G5:2"],
  ["Was to certain poor shepherds in fields as they lay;", "A5:.5 B5:.5 C6 B5 A5 G5 A5 B5 C6 G5 F5 E5:2"],
  ["In fields where they lay keeping their sheep,", "E5:.5 D5:.5 C5:1.5 D5:.5 E5:.5 F5:.5 G5:2 A5:.5 B5:.5 C6 B5 A5 G5:2"],
  ["On a cold winter's night that was so deep.", "A5:.5 B5:.5 C6 B5 A5 G5 A5 B5 C6 G5 F5 E5:2"],
  ["Noel, Noel, Noel, Noel,", "E5:.5 D5:.5 C5:1.5 D5:.5 E5:.5 F5:.5 G5:2 C6:.5 B5:.5 A5:2 A5 G5:3"],
  ["Born is the King of Israel!", "C6 B5 A5 G5 A5 B5 C6 G5 F5 E5:2"]],
  "chords": "C:7 Am:3 C:3 F:3 G:3 C:6 C:6 Am:3 C:3 F:3 G:3 C:6 C:6 F:3 C:3 F:3 G:3 C:5"},
 {"id": "merry", "title": "God Rest Ye Merry, Gentlemen", "bpm": 168, "beats": 4, "lines": [
  ["God rest ye merry, gentlemen,", "A4 A4 E5 E5 D5 C5 B4 A4"],
  ["Let nothing you dismay,", "G4 A4 B4 C5 D5 E5:3"],
  ["Remember, Christ our Saviour", "A4 A4 E5 E5 D5 C5 B4 A4"],
  ["Was born on Christmas Day,", "G4 A4 B4 C5 D5 E5:3"],
  ["To save us all from Satan's power", "E5 F5 D5 E5 F5 G5 A5 E5"],
  ["When we were gone astray;", "D5 C5 A4 B4 C5 D5:2"],
  ["O tidings of comfort and joy,", "C5 D5 E5:2 F5 E5 E5 D5 C5 B4 A4:2"],
  ["Comfort and joy,", "C5:.5 B4:.5 A4 D5:2"],
  ["O tidings of comfort and joy!", "C5 D5 E5 F5 G5 A5 E5 D5 C5 B4 A4:3"]],
  "chords": "Am:9 F:4 Em:4 Am:8 F:4 Em:4 Dm:4 C:4 Am:4 G:4 C:4 Am:2 Em:2 Am:4 G:4 C:4 Am:2 Em:2 Am:3"},
 {"id": "tannenbaum", "title": "O Tannenbaum", "bpm": 104, "beats": 3, "lines": [
  ["O Tannenbaum, o Tannenbaum,", "G4:.5 C5:.75 C5:.25 C5:1.5 D5:.5 E5:.75 E5:.25 E5:1.5"],
  ["Wie treu sind deine Bl\u00e4tter!", "E5:.5 D5:.5 E5:.5 F5 B4 D5 C5:1.5"],
  ["Du gr\u00fcnst nicht nur zur Sommerszeit,", "G5:.5 G5:.5 E5:.5 A5:1.5 G5:.5 G5:.5 F5:.5 F5:1.5"],
  ["Nein, auch im Winter, wenn es schneit.", "F5:.5 F5:.5 D5:.5 G5:1.5 F5:.5 F5:.5 E5:.5 E5:1.5"],
  ["O Tannenbaum, o Tannenbaum,", "G4:.5 C5:.75 C5:.25 C5:1.5 D5:.5 E5:.75 E5:.25 E5:1.5"],
  ["Wie treu sind deine Bl\u00e4tter!", "E5:.5 D5:.5 E5:.5 F5 B4 D5 C5:1.5"]],
  "chords": "C:6.5 G:3 C:4 F:2 G:6 C:9 G:3 C:2.5"},
 {"id": "wenceslas", "title": "Good King Wenceslas", "bpm": 150, "beats": 4, "lines": [
  ["Good King Wenceslas looked out", "C5 C5 C5 D5 C5 C5 G4:2"],
  ["On the feast of Stephen,", "A4 G4 A4 B4 C5:2 C5:2"],
  ["When the snow lay round about,", "C5 C5 C5 D5 C5 C5 G4:2"],
  ["Deep and crisp and even;", "A4 G4 A4 B4 C5:2 C5:2"],
  ["Brightly shone the moon that night,", "G5 F5 E5 D5 E5 D5 C5:2"],
  ["Though the frost was cruel,", "A4 G4 A4 B4 C5:2 C5:2"],
  ["When a poor man came in sight,", "G4 G4 A4 B4 C5 C5 D5:2"],
  ["Gathering winter fuel.", "G5 F5 E5 D5 C5:2 F5:2 C5:4"]],
  "chords": "C:8 F:2 G:2 C:4 C:8 F:2 G:2 C:4 C:2 G:2 C:4 F:2 G:2 C:4 G:4 C:2 G:2 C:2 G:2 C:2 F:2 C:4"},
]

def grid(name, s):
    rows = s.strip("\n").split("\n")
    assert len({len(r) for r in rows}) == 1, (name, [len(r) for r in rows])
    assert set("".join(rows)) <= set(PALETTE) | {"."}, name
    return rows

def seq(s):
    out = []
    for tok in s.split():
        k, _, d = tok.partition(":")
        out.append([k, float(d or 1)])
    return out

def main():
    font = {}
    for ln in FONT_SRC.strip("\n").split("\n"):
        ch, *rows = ln.split(" ")
        assert len(rows) == 5 and len({len(r) for r in rows}) == 1, ln
        font[ch] = rows
    songs = []
    for s in SONGS:
        lines = [[t, seq(n)] for t, n in s["lines"]]
        chords = seq(s["chords"])
        total = sum(d for _, n in lines for _, d in n)
        assert total == sum(d for _, d in chords), (s["id"], total, sum(d for _, d in chords))
        assert total % s["beats"] == 0, s["id"]
        assert all(re.fullmatch(r"[A-G]#?[3-6]", p) for _, n in lines for p, _ in n)
        songs.append({**s, "lines": lines, "chords": chords})
    data = {"palette": PALETTE, "sprites": {k: grid(k, v) for k, v in SPRITES.items()},
            "font": font, "songs": songs, "ascii": ascii_art()}
    text = json.dumps(data, separators=(",", ":"))
    for p in ("shared", "python/src/tinysanta", "node/src"):
        (ROOT / p / "assets.json").write_text(text, encoding="utf-8")
    print("assets ok:", len(SPRITES), "sprites,", len(songs), "songs,", len(text), "bytes")

if __name__ == "__main__":
    main()
