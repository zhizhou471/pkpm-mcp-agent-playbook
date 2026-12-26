import Foundation
import CoreGraphics
import CoreText
import PDFKit
import AppKit

// Generic GB/T 50001 A3 Landscape Pure-Vector Titleblock Framing Tool (macOS)
// Usage:
//   swift make_a3_frame.swift <in.pdf> <out.pdf> [--org ...] [--project ...] [--title ...] [--no ...] [--scale 1:100] [--author ...] [--instructor ...] [--class ...] [--id ...] [--date ...]

let args = CommandLine.arguments
guard args.count >= 3 else {
    fputs("Usage: swift make_a3_frame.swift <in.pdf> <out.pdf> [--org ...] [--project ...] [--title ...] [--no ...] [--scale 1:100] [--author ...] [--instructor ...] [--class ...] [--id ...] [--date ...]\n", stderr)
    exit(1)
}

let inPath = args[1]
let outPath = args[2]

func opt(_ flag: String, default def: String) -> String {
    if let i = args.firstIndex(of: flag), i + 1 < args.count {
        return args[i + 1]
    }
    return def
}

let orgName = opt("--org", default: "结构施工图设计（GB/T 50001 A3）")
let projectName = opt("--project", default: "高层框架-剪力墙结构工程")
let drawingTitle = opt("--title", default: "结构平面施工图")
let drawingNo = opt("--no", default: "结施-01")
let scaleText = opt("--scale", default: "1:100")
let authorName = opt("--author", default: "")
let instructorName = opt("--instructor", default: "")
let className = opt("--class", default: "")
let idText = opt("--id", default: "")
let dateText = opt("--date", default: "2026-12-26")

let mm: CGFloat = 72.0 / 25.4
let pageW: CGFloat = 420.0 * mm
let pageH: CGFloat = 297.0 * mm
var mediaBox = CGRect(x: 0, y: 0, width: pageW, height: pageH)

guard let inDoc = CGPDFDocument(URL(fileURLWithPath: inPath) as CFURL),
      let srcPage = inDoc.page(at: 1) else {
    fputs("ERROR: Cannot open \(inPath)\n", stderr)
    exit(2)
}

guard let ctx = CGContext(URL(fileURLWithPath: outPath) as CFURL, mediaBox: &mediaBox, nil) else {
    fputs("ERROR: Cannot create \(outPath)\n", stderr)
    exit(3)
}

func detectContentBox(page: CGPDFPage) -> CGRect {
    let box = page.getBoxRect(.mediaBox)
    let scale: CGFloat = min(800.0 / max(box.width, box.height), 1.0)
    let w = max(1, Int(box.width * scale))
    let h = max(1, Int(box.height * scale))
    let cs = CGColorSpaceCreateDeviceGray()
    var buf = [UInt8](repeating: 255, count: w * h)
    buf.withUnsafeMutableBytes { ptr in
        if let g = CGContext(data: ptr.baseAddress, width: w, height: h, bitsPerComponent: 8, bytesPerRow: w, space: cs, bitmapInfo: 0) {
            g.setFillColor(gray: 1.0, alpha: 1.0)
            g.fill(CGRect(x: 0, y: 0, width: w, height: h))
            g.scaleBy(x: scale, y: scale)
            g.translateBy(x: -box.minX, y: -box.minY)
            g.drawPDFPage(page)
        }
    }
    var minX = w, maxX = 0, minY = h, maxY = 0
    for y in 0..<h {
        let rowOff = y * w
        for x in 0..<w {
            if buf[rowOff + x] < 245 {
                if x < minX { minX = x }
                if x > maxX { maxX = x }
                if y < minY { minY = y }
                if y > maxY { maxY = y }
            }
        }
    }
    if maxX <= minX || maxY <= minY { return box }
    let pad: CGFloat = 6.0 / scale
    let pdfMinX = box.minX + CGFloat(minX) / scale - pad
    let pdfMaxX = box.minX + CGFloat(maxX + 1) / scale + pad
    let pdfMinY = box.minY + CGFloat(h - 1 - maxY) / scale - pad
    let pdfMaxY = box.minY + CGFloat(h - minY) / scale + pad
    return CGRect(x: max(box.minX, pdfMinX),
                  y: max(box.minY, pdfMinY),
                  width: min(box.maxX, pdfMaxX) - max(box.minX, pdfMinX),
                  height: min(box.maxY, pdfMaxY) - max(box.minY, pdfMinY))
}

func drawText(_ str: String, in rect: CGRect, fontSize: CGFloat, bold: Bool = false) {
    let fontName = bold ? "PingFangSC-Semibold" : "SongtiSC-Regular"
    let font = NSFont(name: fontName, size: fontSize) ?? NSFont.systemFont(ofSize: fontSize)
    let attr = NSAttributedString(string: str, attributes: [.font: font, .foregroundColor: NSColor.black])
    let line = CTLineCreateWithAttributedString(attr)
    let b = CTLineGetBoundsWithOptions(line, [])
    ctx.saveGState()
    ctx.textMatrix = .identity
    ctx.textPosition = CGPoint(x: rect.midX - b.width / 2.0, y: rect.midY - b.height / 2.0 - b.minY)
    CTLineDraw(line, ctx)
    ctx.restoreGState()
}

ctx.beginPDFPage(nil)
ctx.setFillColor(CGColor(gray: 1.0, alpha: 1.0))
ctx.fill(mediaBox)

let leftM = 25.0 * mm
let otherM = 5.0 * mm
let innerRect = CGRect(x: leftM, y: otherM, width: pageW - leftM - otherM, height: pageH - 2 * otherM)

// Outer trim hairline
ctx.setStrokeColor(CGColor(gray: 0.45, alpha: 1.0))
ctx.setLineWidth(0.35)
ctx.stroke(CGRect(x: 1.5 * mm, y: 1.5 * mm, width: pageW - 3.0 * mm, height: pageH - 3.0 * mm))

let tbW: CGFloat = 128.0 * mm
let tbH: CGFloat = 42.0 * mm
let tbX = innerRect.maxX - tbW
let tbY = innerRect.minY

let contentBox = detectContentBox(page: srcPage)
let drawZone = CGRect(
    x: innerRect.minX + 6.0 * mm,
    y: tbY + tbH + 4.0 * mm,
    width: innerRect.width - 12.0 * mm,
    height: innerRect.height - tbH - 10.0 * mm
)
let fitScale = min(drawZone.width / contentBox.width, drawZone.height / contentBox.height)
let destW = contentBox.width * fitScale
let destH = contentBox.height * fitScale
let destX = drawZone.midX - destW / 2.0
let destY = drawZone.midY - destH / 2.0

ctx.saveGState()
ctx.clip(to: drawZone)
ctx.translateBy(x: destX - contentBox.minX * fitScale, y: destY - contentBox.minY * fitScale)
ctx.scaleBy(x: fitScale, y: fitScale)
ctx.drawPDFPage(srcPage)
ctx.restoreGState()

// Inner frame
ctx.setStrokeColor(CGColor(gray: 0.0, alpha: 1.0))
ctx.setLineWidth(1.8)
ctx.stroke(innerRect)

// Titleblock
ctx.setFillColor(CGColor(gray: 1.0, alpha: 1.0))
ctx.fill(CGRect(x: tbX, y: tbY, width: tbW, height: tbH))
ctx.setStrokeColor(CGColor(gray: 0.0, alpha: 1.0))
ctx.setLineWidth(1.4)
ctx.stroke(CGRect(x: tbX, y: tbY, width: tbW, height: tbH))

let rowHs: [CGFloat] = [6.0, 6.0, 6.0, 7.5, 6.5, 10.0].map { $0 * mm }
var rowYs: [CGFloat] = [tbY]
for h in rowHs { rowYs.append(rowYs.last! + h) }

ctx.setLineWidth(0.75)
for i in 1..<rowHs.count {
    ctx.move(to: CGPoint(x: tbX, y: rowYs[i]))
    ctx.addLine(to: CGPoint(x: tbX + tbW, y: rowYs[i]))
}
let c1 = tbX + 22.0 * mm, c2 = tbX + 64.0 * mm, c3 = tbX + 84.0 * mm
ctx.move(to: CGPoint(x: c1, y: rowYs[0])); ctx.addLine(to: CGPoint(x: c1, y: rowYs[5]))
for cx in [c2, c3] {
    ctx.move(to: CGPoint(x: cx, y: rowYs[0])); ctx.addLine(to: CGPoint(x: cx, y: rowYs[3]))
}
ctx.strokePath()

drawText(orgName, in: CGRect(x: tbX, y: rowYs[5], width: tbW, height: rowHs[5]), fontSize: 12.0, bold: true)
drawText("工程名称", in: CGRect(x: tbX, y: rowYs[4], width: 22*mm, height: rowHs[4]), fontSize: 8.8, bold: true)
drawText(projectName, in: CGRect(x: c1, y: rowYs[4], width: tbW - 22*mm, height: rowHs[4]), fontSize: 9.0)
drawText("图    名", in: CGRect(x: tbX, y: rowYs[3], width: 22*mm, height: rowHs[3]), fontSize: 8.8, bold: true)
drawText("\(drawingTitle)（\(drawingNo)）", in: CGRect(x: c1, y: rowYs[3], width: tbW - 22*mm, height: rowHs[3]), fontSize: 10.0, bold: true)
drawText("校    核", in: CGRect(x: tbX, y: rowYs[2], width: 22*mm, height: rowHs[2]), fontSize: 8.5, bold: true)
drawText(instructorName, in: CGRect(x: c1, y: rowYs[2], width: 42*mm, height: rowHs[2]), fontSize: 8.8)
drawText("比    例", in: CGRect(x: c2, y: rowYs[2], width: 20*mm, height: rowHs[2]), fontSize: 8.5, bold: true)
drawText(scaleText, in: CGRect(x: c3, y: rowYs[2], width: 44*mm, height: rowHs[2]), fontSize: 8.8)
drawText("设    计", in: CGRect(x: tbX, y: rowYs[1], width: 22*mm, height: rowHs[1]), fontSize: 8.5, bold: true)
drawText(authorName, in: CGRect(x: c1, y: rowYs[1], width: 42*mm, height: rowHs[1]), fontSize: 9.0, bold: true)
drawText("专    业", in: CGRect(x: c2, y: rowYs[1], width: 20*mm, height: rowHs[1]), fontSize: 8.5, bold: true)
drawText(className, in: CGRect(x: c3, y: rowYs[1], width: 44*mm, height: rowHs[1]), fontSize: 8.8)
drawText("编    号", in: CGRect(x: tbX, y: rowYs[0], width: 22*mm, height: rowHs[0]), fontSize: 8.5, bold: true)
drawText(idText, in: CGRect(x: c1, y: rowYs[0], width: 42*mm, height: rowHs[0]), fontSize: 8.8)
drawText("日    期", in: CGRect(x: c2, y: rowYs[0], width: 20*mm, height: rowHs[0]), fontSize: 8.5, bold: true)
drawText(dateText, in: CGRect(x: c3, y: rowYs[0], width: 44*mm, height: rowHs[0]), fontSize: 8.8)

ctx.endPDFPage()
ctx.closePDF()
print("A3_FRAMED_OK:", outPath)
