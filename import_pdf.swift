// macOS: swift import_pdf.swift INPUT.pdf OUTPUT_DIRECTORY [LONG_SIDE_PIXELS]
import Foundation
import PDFKit
import AppKit

func importPDF() throws {
    let args = CommandLine.arguments
    guard args.count >= 3 else {
        throw NSError(domain: "PDFImport", code: 1, userInfo: [NSLocalizedDescriptionKey: "Dùng: swift import_pdf.swift INPUT.pdf OUTPUT_DIRECTORY [LONG_SIDE_PIXELS]"])
    }
    let input = URL(fileURLWithPath: args[1])
    let output = URL(fileURLWithPath: args[2], isDirectory: true)
    let pixels = args.count > 3 ? Double(args[3]) ?? 0 : 2200
    guard pixels >= 600 && pixels <= 6000,
          let doc = PDFDocument(url: input), !doc.isLocked, doc.pageCount > 0 else {
        throw NSError(domain: "PDFImport", code: 2, userInfo: [NSLocalizedDescriptionKey: "PDF không đọc được hoặc kích thước ngoài khoảng 600–6000."])
    }
    guard !FileManager.default.fileExists(atPath: output.path) else {
        throw NSError(domain: "PDFImport", code: 3, userInfo: [NSLocalizedDescriptionKey: "Thư mục đích đã tồn tại; chọn thư mục mới để giữ dữ liệu cũ."])
    }
    try FileManager.default.createDirectory(at: output, withIntermediateDirectories: true)
    var pages: [[String: Any]] = []
    for i in 0..<doc.pageCount {
        guard let page = doc.page(at: i) else { continue }
        let bounds = page.bounds(for: .mediaBox)
        let scale = pixels / max(bounds.width, bounds.height)
        let image = page.thumbnail(of: NSSize(width: bounds.width*scale, height: bounds.height*scale), for: .mediaBox)
        guard let tiff = image.tiffRepresentation,
              let bitmap = NSBitmapImageRep(data: tiff),
              let png = bitmap.representation(using: .png, properties: [:]) else {
            throw NSError(domain: "PDFImport", code: 4, userInfo: [NSLocalizedDescriptionKey: "Không xuất được trang \(i+1)."])
        }
        let name = String(format: "page_%02d.png", i+1)
        try png.write(to: output.appendingPathComponent(name))
        pages.append(["page": i+1, "image": name, "width": bitmap.pixelsWide, "height": bitmap.pixelsHigh])
    }
    let manifest: [String: Any] = ["source": input.path, "pages": pages,
        "note": "Rasterized PDF pages. No recognition labels inferred from PDF text."]
    try JSONSerialization.data(withJSONObject: manifest, options: [.prettyPrinted, .sortedKeys]).write(to: output.appendingPathComponent("source.json"))
    print("Đã xuất \(pages.count) trang: \(output.path)")
}
do { try importPDF() } catch {
    fputs("\(error.localizedDescription)\n", stderr)
    exit(1)
}
