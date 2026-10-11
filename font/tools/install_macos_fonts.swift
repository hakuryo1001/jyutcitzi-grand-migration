#!/usr/bin/swift
/** Register Jyutcitzi Johab TTFs for this login session (Core Text).

 macOS often leaves freshly copied ~/Library/Fonts files invisible to TextEdit
 until CTFontManagerRegisterFontsForURL(..., .session) runs. User-scope
 registration can return OSStatus -50 without GUI approval; session scope works.
 */
import Foundation
import CoreText
import AppKit

let names = [
    "JyutcitziJohabSans-Regular.ttf",
    "JyutcitziJohabSerif-Regular.ttf",
    "JyutcitziJohabPMingLiU-Regular.ttf",
]
let repoDist = URL(fileURLWithPath: CommandLine.arguments.count > 1
    ? CommandLine.arguments[1]
    : FileManager.default.currentDirectoryPath)
let fontsDir = URL(fileURLWithPath: NSHomeDirectory() + "/Library/Fonts", isDirectory: true)

let sources: [(String, URL)] = [
    ("JyutcitziJohabSans-Regular.ttf", repoDist.appendingPathComponent("dist/source-han-sans-regular/JyutcitziJohab-Regular.ttf")),
    ("JyutcitziJohabSerif-Regular.ttf", repoDist.appendingPathComponent("dist/source-han-serif-regular/JyutcitziJohab-Regular.ttf")),
    ("JyutcitziJohabPMingLiU-Regular.ttf", repoDist.appendingPathComponent("dist/pmingliu/JyutcitziJohab-Regular.ttf")),
]

for (destName, src) in sources {
    let dest = fontsDir.appendingPathComponent(destName)
    guard FileManager.default.fileExists(atPath: src.path) else {
        fputs("missing \(src.path)\n", stderr)
        continue
    }
    try? FileManager.default.removeItem(at: dest)
    try FileManager.default.copyItem(at: src, to: dest)
    var err: Unmanaged<CFError>?
    CTFontManagerUnregisterFontsForURL(dest as CFURL, .session, &err)
    err = nil
    let ok = CTFontManagerRegisterFontsForURL(dest as CFURL, .session, &err)
    let msg = err?.takeUnretainedValue().localizedDescription ?? ""
    print(destName, ok ? "OK" : "FAIL", msg)
}

let fams = NSFontManager.shared.availableFontFamilies.filter { $0.contains("Johab") }
print("available:", fams.joined(separator: ", "))
if fams.isEmpty {
    exit(1)
}
