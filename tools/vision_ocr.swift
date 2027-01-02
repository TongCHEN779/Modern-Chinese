// 用 macOS Vision 识别 PDF 指定页，输出与集群 OCR 相同格式的 json（page, W, H, texts, boxes[x0,y0,x1,y1]）。
// 编译: swiftc -O tools/vision_ocr.swift -o <bin>    用法: <bin> <任务表>   任务表每行: pdf路径\t页号\t输出json
import Foundation
import Vision
import CoreGraphics

struct Job { let pdf: String; let page: Int; let out: String }
let jobs: [Job] = try String(contentsOfFile: CommandLine.arguments[1], encoding: .utf8).split(separator: "\n").map {
    let a = $0.components(separatedBy: "\t")
    return Job(pdf: a[0], page: Int(a[1])!, out: a[2])
}

func run(_ j: Job) {
    if FileManager.default.fileExists(atPath: j.out) { return }
    if j.pdf.hasSuffix(".png") {          // 已渲染好的整页图（CoreGraphics 解不了的 JBIG2 页，由 PyMuPDF 渲染）
        guard let src = CGImageSourceCreateWithURL(URL(fileURLWithPath: j.pdf) as CFURL, nil), let img = CGImageSourceCreateImageAtIndex(src, 0, nil) else { return }
        recognize(img, j, img.width, img.height)
        return
    }
    guard let doc = CGPDFDocument(URL(fileURLWithPath: j.pdf) as CFURL), let page = doc.page(at: j.page) else { return }
    var r = page.getBoxRect(.cropBox)
    if page.rotationAngle % 180 != 0 { r = CGRect(x: 0, y: 0, width: r.height, height: r.width) }
    let dpi = Double(Int(min(200.0, 72.0 * 2600.0 / Double(max(r.width, r.height)))))
    let w = Int((Double(r.width) * dpi / 72).rounded(.up)), h = Int((Double(r.height) * dpi / 72).rounded(.up))
    guard let ctx = CGContext(data: nil, width: w, height: h, bitsPerComponent: 8, bytesPerRow: 0, space: CGColorSpaceCreateDeviceGray(), bitmapInfo: CGImageAlphaInfo.none.rawValue) else { return }
    ctx.setFillColor(gray: 1, alpha: 1)
    ctx.fill(CGRect(x: 0, y: 0, width: w, height: h))
    ctx.scaleBy(x: CGFloat(dpi / 72), y: CGFloat(dpi / 72))
    ctx.concatenate(page.getDrawingTransform(.cropBox, rect: CGRect(x: 0, y: 0, width: r.width, height: r.height), rotate: 0, preserveAspectRatio: true))
    ctx.drawPDFPage(page)
    guard let img = ctx.makeImage() else { return }
    recognize(img, j, w, h)
}

func recognize(_ img: CGImage, _ j: Job, _ w: Int, _ h: Int) {
    let req = VNRecognizeTextRequest()
    req.recognitionLevel = .accurate
    req.recognitionLanguages = ["zh-Hans", "zh-Hant", "en-US"]
    req.usesLanguageCorrection = true
    try? VNImageRequestHandler(cgImage: img, options: [:]).perform([req])
    var texts: [String] = [], boxes: [[Int]] = []
    for o in req.results ?? [] {
        guard let t = o.topCandidates(1).first else { continue }
        let b = o.boundingBox
        texts.append(t.string)
        boxes.append([Int(b.minX * Double(w)), Int((1 - b.maxY) * Double(h)), Int(b.maxX * Double(w)), Int((1 - b.minY) * Double(h))])
    }
    let rec: [String: Any] = ["page": j.page, "W": w, "H": h, "texts": texts, "boxes": boxes]
    if let d = try? JSONSerialization.data(withJSONObject: rec) {
        try? FileManager.default.createDirectory(atPath: (j.out as NSString).deletingLastPathComponent, withIntermediateDirectories: true)
        try? d.write(to: URL(fileURLWithPath: j.out), options: .atomic)
    }
}

let q = OperationQueue()
q.maxConcurrentOperationCount = 8
for j in jobs { q.addOperation { autoreleasepool { run(j) } } }
q.waitUntilAllOperationsAreFinished()
print("done", jobs.count)
