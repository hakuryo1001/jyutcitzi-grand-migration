#!/usr/bin/swift
/** Install or uninstall Jyutcitzi Johab TTFs for macOS (Font Book + apps).

 Usage (from repo root):
   swift font/tools/install_macos_fonts.swift font
   swift font/tools/install_macos_fonts.swift font --uninstall

 Install copies dist faces into ~/Library/Fonts (clearing quarantine xattrs),
 unregisters any prior registration, then registers for **user** (persistent
 for this account — what Font Book’s User library shows), then session.
 On recent macOS, CTFontManagerRegister may return OSStatus -50 even for
 valid files; fonts in ~/Library/Fonts still activate once fontd / Font Book
 rescans — we verify by family name and nudge Font Book if needed.

 Uninstall unregisters every scope, then deletes the TTFs. Prefer this over
 deleting files by hand (hand-delete leaves Font Book ghosts: “already
 installed”, grey Replace).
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
    Face(
        destName: "JyutcitziJohabBabelstone-Regular.ttf",
        relPath: "dist/babelstone-han/JyutcitziJohabBabelstone-Regular.ttf",
        familyHint: "Jyutcitzi Johab BabelStone"
    ),
    Face(
        destName: "JyutcitziJohabKai-Regular.ttf",
        relPath: "dist/tw-kai/JyutcitziJohabKai-Regular.ttf",
        familyHint: "Jyutcitzi Johab Kai"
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

func johabFamilies() -> [String] {
    NSFontManager.shared.availableFontFamilies.filter {
        $0.localizedCaseInsensitiveContains("Johab")
    }
}

func quitFontBookIfRunning() {
    let task = Process()
    task.executableURL = URL(fileURLWithPath: "/usr/bin/osascript")
    task.arguments = [
        "-e",
        "tell application \"System Events\" to if exists process \"Font Book\" then tell application \"Font Book\" to quit",
    ]
    try? task.run()
    task.waitUntilExit()
    Thread.sleep(forTimeInterval: 0.4)
}

func openFontBook() {
    let task = Process()
    task.executableURL = URL(fileURLWithPath: "/usr/bin/open")
    task.arguments = ["-a", "Font Book"]
    try? task.run()
    task.waitUntilExit()
}

func registerForFontBook(_ dest: URL) -> (user: Bool, session: Bool, persistent: Bool, note: String) {
    // Prefer .user — that is the persistent per-account registration Font Book lists
    // under User. Session alone can leave the file on disk but invisible in Font Book
    // after logout / fontd restart.
    var err: Unmanaged<CFError>?
    let okUser = CTFontManagerRegisterFontsForURL(dest as CFURL, .user, &err)
    var notes: [String] = []
    if let e = err?.takeUnretainedValue() {
        notes.append("user: \(e.localizedDescription)")
    }
    err = nil
    let okPersistent = CTFontManagerRegisterFontsForURL(dest as CFURL, .persistent, &err)
    if let e = err?.takeUnretainedValue() {
        notes.append("persistent: \(e.localizedDescription)")
    }
    err = nil
    let okSession = CTFontManagerRegisterFontsForURL(dest as CFURL, .session, &err)
    if let e = err?.takeUnretainedValue() {
        notes.append("session: \(e.localizedDescription)")
    }
    return (okUser, okSession, okPersistent, notes.joined(separator: "; "))
}

let args = Array(CommandLine.arguments.dropFirst())
let uninstall = args.contains("--uninstall") || args.contains("uninstall")
let pathArgs = args.filter { $0 != "--uninstall" && $0 != "uninstall" }
let fontRoot = resolveFontRoot(arg: pathArgs.first)
let fontsDir = URL(fileURLWithPath: NSHomeDirectory() + "/Library/Fonts", isDirectory: true)

if uninstall {
    print("uninstall johab faces from \(fontsDir.path)")
    quitFontBookIfRunning()
    var removed = 0
    for face in faces {
        let dest = fontsDir.appendingPathComponent(face.destName)
        if FileManager.default.fileExists(atPath: dest.path) {
            unregisterAllScopes(dest)
            do {
                try FileManager.default.removeItem(at: dest)
                print("removed \(face.destName)")
                removed += 1
            } catch {
                fputs("remove FAIL \(face.destName): \(error)\n", stderr)
                exit(1)
            }
        } else {
            // Still unregister in case of orphaned registry entries pointing here.
            unregisterAllScopes(dest)
            print("absent \(face.destName) (unregistered scopes)")
        }
    }
    // Brief pause so fontd drops the families.
    Thread.sleep(forTimeInterval: 0.5)
    let left = johabFamilies()
    print("--- after uninstall ---")
    print("removed_files=\(removed)")
    if left.isEmpty {
        print("available Johab: (none)")
    } else {
        print("available Johab (other installs may remain):", left.joined(separator: ", "))
    }
    if faces.contains(where: { familyURL($0.familyHint) != nil }) {
        fputs(
            """
            WARN: a Johab family still resolves. Quit Font Book / TextEdit and re-run uninstall,
            or clear user font caches (see wiki/build.md recovery).
            """,
            stderr
        )
        exit(1)
    }
    print("done — Johab faces unregistered and deleted; Font Book should no longer list them.")
    exit(0)
}

print("font root: \(fontRoot.path)")
quitFontBookIfRunning()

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

    let reg = registerForFontBook(dest)
    if reg.user || reg.persistent {
        print(
            "\(face.destName) user=\(reg.user ? "OK" : "skip") "
                + "persistent=\(reg.persistent ? "OK" : "skip") "
                + "session=\(reg.session ? "OK" : "skip")"
                + (reg.note.isEmpty ? "" : " (\(reg.note))")
        )
    } else {
        // -50 is common on recent macOS; ~/Library/Fonts still activates after rescan.
        print(
            "\(face.destName) register=skip"
                + (reg.note.isEmpty ? " (OSStatus)" : " (\(reg.note))")
                + "; relying on Fonts folder + Font Book rescan"
        )
    }
}

if copyFailed {
    fputs("copy failed\n", stderr)
    exit(1)
}

// Nudge fontd / Font Book if families are not visible yet.
if !allFamiliesResolved() {
    print("waiting for font registry…")
    openFontBook()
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

let johab = johabFamilies()
print("available Johab:", johab.joined(separator: ", "))

if missingFamily || johab.count < faces.count {
    fputs(
        """
        Fonts are in ~/Library/Fonts but not yet in the menu. Quit TextEdit/Font Book and re-run;
        or open Font Book once so fontd rescans. Install registers the user scope so Font Book’s
        User library should list each Johab family.
        """,
        stderr
    )
    exit(1)
}

print("done — families should appear under Font Book → User.")
