import AppKit
import CoreText
import Foundation

func chars(_ cps: [UInt32]) -> String {
    String(String.UnicodeScalarView(cps.map { Unicode.Scalar($0)! }))
}

func decodeHex(_ text: String) -> String {
    if text.isEmpty { return "" }
    var cps: [UInt32] = []
    cps.reserveCapacity(8)
    for part in text.split(separator: ".") {
        guard let cp = UInt32(part, radix: 16), let _ = Unicode.Scalar(cp) else {
            fputs("bad hex \(part)\n", stderr)
            exit(2)
        }
        cps.append(cp)
    }
    return chars(cps)
}

func emit(_ line: String) {
    print(line)
    fflush(stdout)
}

let args = CommandLine.arguments
if args.count != 4 {
    fputs("usage: test_appkit_editing.swift font.ttf corpus.txt second-hex\n", stderr)
    exit(2)
}

let url = URL(fileURLWithPath: args[1])
var error: Unmanaged<CFError>?
guard CTFontManagerRegisterFontsForURL(url as CFURL, .process, &error) else {
    fputs("register failed \(String(describing: error))\n", stderr)
    exit(1)
}
defer { CTFontManagerUnregisterFontsForURL(url as CFURL, .process, nil) }

let descs = CTFontManagerCreateFontDescriptorsFromURL(url as CFURL)
guard let descs, CFArrayGetCount(descs) > 0 else {
    fputs("no descriptor\n", stderr)
    exit(1)
}
let desc = CFArrayGetValueAtIndex(descs, 0)
let ctFont = CTFontCreateWithFontDescriptor(
    unsafeBitCast(desc, to: CTFontDescriptor.self), 28, nil)
let ps = CTFontCopyPostScriptName(ctFont) as String
guard let font = NSFont(name: ps, size: 28) else {
    fputs("NSFont missing \(ps)\n", stderr)
    exit(1)
}
fputs("font \(ps)\n", stderr)

let corpus = try String(contentsOfFile: args[2], encoding: .utf8)
let second = decodeHex(args[3])

let tv = NSTextView(frame: NSRect(x: 0, y: 0, width: 800, height: 40))
tv.font = font
tv.allowsUndo = false
tv.isEditable = true
tv.isSelectable = true
tv.isContinuousSpellCheckingEnabled = false
tv.isAutomaticSpellingCorrectionEnabled = false
tv.isAutomaticTextReplacementEnabled = false
tv.isAutomaticQuoteSubstitutionEnabled = false
tv.isAutomaticDashSubstitutionEnabled = false
tv.isAutomaticDataDetectionEnabled = false
tv.isAutomaticLinkDetectionEnabled = false
tv.typingAttributes = [.font: font]

let dest = NSTextView(frame: NSRect(x: 0, y: 40, width: 800, height: 40))
dest.font = font
dest.allowsUndo = false
dest.isEditable = true
dest.isSelectable = true
dest.typingAttributes = [.font: font]

let host = NSView(frame: NSRect(x: 0, y: 0, width: 800, height: 80))
host.addSubview(tv)
host.addSubview(dest)
let window = NSWindow(
    contentRect: host.frame,
    styleMask: [.borderless],
    backing: .buffered,
    defer: false
)
window.contentView = host
window.setFrameOrigin(NSPoint(x: -4000, y: -4000))
window.orderBack(nil)

func archivePasteboard() -> [NSPasteboardItem] {
    var copies: [NSPasteboardItem] = []
    for item in NSPasteboard.general.pasteboardItems ?? [] {
        let copy = NSPasteboardItem()
        for type in item.types {
            if let data = item.data(forType: type) {
                copy.setData(data, forType: type)
            }
        }
        copies.append(copy)
    }
    return copies
}

let savedBoard = archivePasteboard()
defer {
    let pb = NSPasteboard.general
    pb.clearContents()
    if !savedBoard.isEmpty {
        pb.writeObjects(savedBoard)
    }
}

func place(_ text: String, caret: Int) {
    tv.string = text
    tv.typingAttributes = [.font: font]
    tv.setSelectedRange(NSRange(location: caret, length: 0))
}

func fail(_ label: String, _ op: String, _ detail: String) {
    let flat = detail.replacingOccurrences(of: "\n", with: "\\n")
    emit("FAIL\t\(label)\t\(op)\t\(flat)")
}

var cases = 0
var fails = 0
for raw in corpus.split(whereSeparator: \.isNewline) {
    if raw.isEmpty { continue }
    let fields = raw.split(separator: "\t", omittingEmptySubsequences: false)
    if fields.count != 2 {
        fputs("bad corpus line\n", stderr)
        exit(2)
    }
    let label = String(fields[0])
    let square = decodeHex(String(fields[1]))
    cases += 1
    var bad = false

    let host = "A" + square
    place(host, caret: (host as NSString).length)
    tv.deleteBackward(nil)
    if tv.string != "A" {
        bad = true
        fail(label, "backspace", "left \(tv.string)")
    }

    let wrapped = "A" + square + "B"
    place(wrapped, caret: 0)
    let cluster = (tv.string as NSString).rangeOfComposedCharacterSequence(at: 1)
    let piece = (tv.string as NSString).substring(with: cluster)
    if piece != square {
        bad = true
        fail(label, "cluster", "composed \(piece) units \(cluster.length)")
    } else {
        window.makeFirstResponder(tv)
        tv.setSelectedRange(cluster)
        tv.copy(nil)
        let copied = NSPasteboard.general.string(forType: .string)
        dest.string = ""
        window.makeFirstResponder(dest)
        dest.paste(nil)
        if copied != square || dest.string != square {
            bad = true
            fail(label, "copy", "copied \(copied ?? "") pasted \(dest.string)")
        }
    }

    let followed = "A" + square + second
    place(followed, caret: (followed as NSString).length)
    tv.deleteBackward(nil)
    if tv.string != "A" + square {
        bad = true
        fail(label, "continue-end", "left \(tv.string)")
    }

    let boundary = ("A" + square as NSString).length
    place(followed, caret: boundary)
    tv.deleteBackward(nil)
    if tv.string != "A" + second {
        bad = true
        fail(label, "continue-mid", "left \(tv.string)")
    }

    if bad { fails += 1 }
    if cases % 5000 == 0 {
        fputs("appkit \(cases) fails \(fails)\n", stderr)
    }
}

emit("SUMMARY\t\(cases)\t\(fails)")
exit(fails == 0 ? 0 : 1)
