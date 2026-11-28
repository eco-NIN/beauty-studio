"""Generate the compact Song-style title font from an upstream Noto Serif SC variable TTF."""

import argparse
from base64 import b64encode
from io import BytesIO
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("font", type=Path, help="NotoSerifSC[wght].ttf from the Google Fonts repository")
args = parser.parse_args()
source = Path(__file__).resolve().parents[1] / "src"
characters = set("0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz¥￥，。！？：、·—–／（）《》")
for path in source.rglob("*"):
    if path.suffix in (".ts", ".vue") and path.is_file():
        characters.update(c for c in path.read_text() if "\u3400" <= c <= "\u9fff")

font = TTFont(args.font)
options = subset.Options()
options.drop_tables += ["GSUB", "GPOS"]
options.name_IDs = ["*"]
selector = subset.Subsetter(options)
selector.populate(text="".join(sorted(characters)))
selector.subset(font)
font = instantiateVariableFont(font, {"wght": 700}, inplace=True, updateFontNames=True)

names = {
    1: "Suyantang Serif", 2: "Bold", 3: "Suyantang Serif Bold",
    4: "Suyantang Serif Bold", 6: "SuyantangSerif-Bold",
    16: "Suyantang Serif", 17: "Bold",
}
for record in font["name"].names:
    if record.nameID in names:
        record.string = names[record.nameID]

font.flavor = "woff"
binary = BytesIO()
font.save(binary)
font.close()
encoded = b64encode(binary.getvalue()).decode("ascii")
(output := source / "styles" / "brand-serif.css").write_text(
    "/* Noto Serif SC subset, SIL OFL 1.1. Regenerate with scripts/build-brand-serif.py. */\n"
    "@font-face {\n"
    '  font-family: "Suyantang Serif";\n'
    "  font-style: normal;\n"
    "  font-weight: 700;\n"
    f'  src: url("data:font/woff;base64,{encoded}") format("woff");\n'
    "}\n"
)
print(f"{output.name}: {len(characters)} requested glyphs, {len(binary.getvalue())} bytes (WOFF)")
