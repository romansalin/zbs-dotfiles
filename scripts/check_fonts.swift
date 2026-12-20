// CoreText can return a fallback face when the requested font is missing.
import CoreText
import Foundation

for face in ["JetBrainsMonoNF-Regular", "JetBrainsMonoNF-Bold"] {
    let font = CTFontCreateWithName(face as CFString, 14, nil)
    let actual = CTFontCopyPostScriptName(font) as String
    guard actual == face else {
        print("CoreText resolved \(face) to \(actual).")
        exit(1)
    }
    for scalar: UniChar in [0xe0a0, 0xe5ff, 0x276f] {
        var character = scalar
        var glyph = CGGlyph(0)
        guard CTFontGetGlyphsForCharacters(font, &character, &glyph, 1), glyph != 0 else {
            print("Missing glyph U+\(String(scalar, radix: 16)) in \(face).")
            exit(1)
        }
    }
}
print("Regular and Bold resolve with branch, folder and prompt glyphs.")
