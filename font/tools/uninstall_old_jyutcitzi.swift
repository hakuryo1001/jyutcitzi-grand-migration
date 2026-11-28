import CoreText
import Foundation

let home = FileManager.default.homeDirectoryForCurrentUser
let dir = home.appendingPathComponent("Library/Fonts")
let hints = ["JyutcitziWith", "JyutcitziSPUAB"]
let keep = ["JyutcitziJohab"]

func unregister(_ url: URL) {
    for scope: CTFontManagerScope in [.session, .user, .persistent] {
        var err: Unmanaged<CFError>?
        _ = CTFontManagerUnregisterFontsForURL(url as CFURL, scope, &err)
    }
}

guard let files = try? FileManager.default.contentsOfDirectory(
    at: dir, includingPropertiesForKeys: nil)
else {
    fputs("no user fonts dir\n", stderr)
    exit(1)
}

for url in files {
    let name = url.lastPathComponent
    guard hints.contains(where: { name.contains($0) }) else { continue }
    if keep.contains(where: { name.contains($0) }) { continue }
    unregister(url)
    try? FileManager.default.removeItem(at: url)
    print("removed \(name)")
}
print("done")
