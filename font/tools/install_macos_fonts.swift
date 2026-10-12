#!/usr/bin/swift
/** Install Jyutcitzi Johab TTFs into ~/Library/Fonts and ensure Core Text sees them.

 Usage (from repo root):
   swift font/tools/install_macos_fonts.swift
   swift font/tools/install_macos_fonts.swift font

 Copies dist faces into ~/Library/Fonts (clearing quarantine xattrs), unregisters
 any prior registration, then registers. On recent macOS, CTFontManagerRegister
 may return OSStatus -50 even for valid files; fonts in ~/Library/Fonts are still
 activated once fontd / Font Book rescans — we verify by family name.

 Do not delete ~/Library/Fonts/JyutcitziJohab*.ttf without re-running this script
 (or unregistering) — that leaves Font Book ghosts (“already installed”, grey Replace).
 */
import Foundation
import CoreText
import AppKit

struct Face {
    let destName: String
    let relPath: String  // under font/
    let familyHint: String
}

let faces: [Face] = [
    Face(
        destName: "JyutcitziJohabSans-Regular.ttf",
        relPath: "dist/source-han-sans-regular/JyutcitziJohabSans-Regular.ttf",
        familyHint: "Jyutcitzi Johab Sans"
    ),
    Face(
        destName: "JyutcitziJohabSerif-Regular.ttf",
        relPath: "dist/source-han-serif-regular/JyutcitziJohabSerif-Regular.ttf",
        familyHint: "Jyutcitzi Johab Serif"
    ),
    Face(
        destName: "JyutcitziJohabPmingliu-Regular.ttf",
        relPath: "dist/pmingliu/JyutcitziJohabPmingliu-Regular.ttf",
        familyHint: "Jyutcitzi Johab PMingLiU"
    ),
]

func resolveFontRoot(arg: String?) -> URL {
    let cwd = URL(fileURLWithPath: FileManager.default.currentDirectoryPath, isDirectory: true)
    let candidates: [URL]
    if let arg, !arg.isEmpty {
        let a = URL(fileURLWithPath: arg, isDirectory: true)
        candidates = [a, cwd.appendingPathComponent(arg, isDirectory: true)]
    } else {
        candidates = [cwd, cwd.appendingPathComponent("font", isDirectory: true)]
    }
    for root in candidates {
        let probe = root.appendingPathComponent(faces[0].relPath)
        if FileManager.default.fileExists(atPath: probe.path) {
            return root
        }
    }
    if let arg, !arg.isEmpty {
        return URL(fileURLWithPath: arg, isDirectory: true)
    }
    return cwd.appendingPathComponent("font", isDirectory: true)
}

func unregisterAllScopes(_ url: URL) {
    for scope in [CTFontManagerScope.session, .user, .persistent] {
        var err: Unmanaged<CFError>?
        _ = CTFontManagerUnregisterFontsForURL(url as CFURL, scope, &err)
    }
}

func clearXattrs(_ path: String) {
    let task = Process()
    task.executableURL = URL(fileURLWithPath: "/usr/bin/xattr")
    task.arguments = ["-cr", path]
    try? task.run()
    task.waitUntilExit()
}

func familyURL(_ family: String) -> URL? {
    guard let members = NSFontManager.shared.availableMembers(ofFontFamily: family),
          let first = members.first,
          let ps = first[0] as? String,
          let font = NSFont(name: ps, size: 12)
    else { return nil }
    return CTFontDescriptorCopyAttribute(
        font.fontDescriptor as CTFontDescriptor, kCTFontURLAttribute
    ) as? URL
}

func allFamiliesResolved() -> Bool {
    faces.allSatisfy { familyURL($0.familyHint) != nil }
}

let fontRoot = resolveFontRoot(arg: CommandLine.arguments.count > 1 ? CommandLine.arguments[1] : nil)
let fontsDir = URL(fileURLWithPath: NSHomeDirectory() + "/Library/Fonts", isDirectory: true)
print("font root: \(fontRoot.path)")

var copyFailed = false
for face in faces {
    let src = fontRoot.appendingPathComponent(face.relPath)
    let dest = fontsDir.appendingPathComponent(face.destName)
    guard FileManager.default.fileExists(atPath: src.path) else {
        fputs("missing \(src.path)\n", stderr)
        copyFailed = true
        continue
    }
    unregisterAllScopes(dest)
    try? FileManager.default.removeItem(at: dest)
    do {
        try FileManager.default.copyItem(at: src, to: dest)
    } catch {
        fputs("copy FAIL \(face.destName): \(error)\n", stderr)
        copyFailed = true
        continue
    }
    clearXattrs(dest.path)

    var err: Unmanaged<CFError>?
    let okSession = CTFontManagerRegisterFontsForURL(dest as CFURL, .session, &err)
    let sessionMsg = err?.takeUnretainedValue().localizedDescription ?? ""
    err = nil
    let okUser = CTFontManagerRegisterFontsForURL(dest as CFURL, .user, &err)
    let userMsg = err?.takeUnretainedValue().localizedDescription ?? ""
    if okSession {
        print("\(face.destName) session=OK user=\(okUser ? "OK" : "skip")\(userMsg.isEmpty ? "" : " (\(userMsg))")")
    } else {
        // -50 is common on recent macOS; ~/Library/Fonts still activates after rescan.
        print("\(face.destName) session=skip (\(sessionMsg.isEmpty ? "OSStatus" : sessionMsg)); relying on Fonts folder")
    }
}

if copyFailed {
    fputs("copy failed\n", stderr)
    exit(1)
}

// Nudge fontd / Font Book if families are not visible yet.
if !allFamiliesResolved() {
    print("waiting for font registry…")
    let task = Process()
    task.executableURL = URL(fileURLWithPath: "/usr/bin/open")
    task.arguments = ["-a", "Font Book"]
    try? task.run()
    task.waitUntilExit()
    for _ in 0..<20 {
        Thread.sleep(forTimeInterval: 0.5)
        if allFamiliesResolved() { break }
    }
}

print("--- families ---")
var missingFamily = false
for face in faces {
    if let url = familyURL(face.familyHint) {
        print("\(face.familyHint) -> \(url.path)")
        if url.lastPathComponent != face.destName {
            fputs("WARN: unexpected file for \(face.familyHint)\n", stderr)
            missingFamily = true
        }
    } else {
        fputs("MISSING family \(face.familyHint)\n", stderr)
        missingFamily = true
    }
}

let johab = NSFontManager.shared.availableFontFamilies.filter {
    $0.localizedCaseInsensitiveContains("Johab")
}
print("available Johab:", johab.joined(separator: ", "))

if missingFamily || johab.count < 3 {
    fputs(
        """
        Fonts are in ~/Library/Fonts but not yet in the menu. Quit TextEdit/Font Book and re-run;
        or open Font Book once so fontd rescans.
        """,
        stderr
    )
    exit(1)
}
