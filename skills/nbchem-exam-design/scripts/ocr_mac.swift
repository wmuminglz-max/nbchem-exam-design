// 用 macOS 自带的 Vision 识别扫描版 PDF，离线运行。用法：swift ocr_mac.swift 书.pdf 输出.json [起始页 结束页]
import Foundation
import Vision
import PDFKit
import CoreGraphics
let a = CommandLine.arguments
guard a.count > 2, let doc = PDFDocument(url: URL(fileURLWithPath: a[1])) else { print("用法：swift ocr_mac.swift 书.pdf 输出.json [起始页 结束页]"); exit(1) }
let n = doc.pageCount, s = a.count > 3 ? Int(a[3])! : 1, e = a.count > 4 ? min(Int(a[4])!, n) : n
var out = [String](repeating: "", count: n); let lock = NSLock(); var done = 0
func render(_ i: Int) -> CGImage? {
    guard let p = doc.page(at: i)?.pageRef else { return nil }
    let b = p.getBoxRect(.mediaBox), k = 2000 / b.width
    guard let c = CGContext(data: nil, width: 2000, height: Int(b.height * k), bitsPerComponent: 8, bytesPerRow: 0, space: CGColorSpaceCreateDeviceGray(), bitmapInfo: CGImageAlphaInfo.none.rawValue) else { return nil }
    c.setFillColor(gray: 1, alpha: 1); c.fill(CGRect(x: 0, y: 0, width: 2000, height: b.height * k)); c.scaleBy(x: k, y: k); c.translateBy(x: -b.minX, y: -b.minY); c.drawPDFPage(p); return c.makeImage()
}
let q = OperationQueue(); q.maxConcurrentOperationCount = 4
for i in (s - 1)..<e { q.addOperation { autoreleasepool {
    lock.lock(); let im = render(i); lock.unlock()
    guard let g = im else { return }
    let r = VNRecognizeTextRequest(); r.recognitionLevel = .accurate; r.recognitionLanguages = ["zh-Hans", "en-US"]; r.usesLanguageCorrection = true
    try? VNImageRequestHandler(cgImage: g, options: [:]).perform([r])
    // 先按行聚合，再从左到右，保证表格同一行在一起
    let o = (r.results ?? []).map { ($0.boundingBox, $0.topCandidates(1).first?.string ?? "") }.sorted { $0.0.midY > $1.0.midY }
    var rows: [[(CGRect, String)]] = []
    for x in o { if let l = rows.last?.last, abs(l.0.midY - x.0.midY) < min(l.0.height, x.0.height) * 0.5 { rows[rows.count - 1].append(x) } else { rows.append([x]) } }
    let t = rows.map { $0.sorted { $0.0.minX < $1.0.minX }.map { $0.1 }.joined(separator: "  ") }.joined(separator: "\n")
    lock.lock(); out[i] = t; done += 1; if done % 50 == 0 { FileHandle.standardError.write("已识别 \(done) 页\n".data(using: .utf8)!) }; lock.unlock()
} } }
q.waitUntilAllOperationsAreFinished()
try! JSONSerialization.data(withJSONObject: out, options: []).write(to: URL(fileURLWithPath: a[2])); print("完成 \(done) 页")
