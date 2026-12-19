// Local OCR for internal retrieval experiments. Input and output are line-delimited.
// Each input line holds one base64 PNG in memory. No file or network access.
import Foundation
import Vision

struct Reading: Encodable {
    let text: String
    let confidence: Float
}

while let line = readLine() {
    autoreleasepool {
        do {
            guard let image = Data(base64Encoded: line) else { throw CocoaError(.fileReadCorruptFile) }
            let request = VNRecognizeTextRequest()
            request.recognitionLevel = .accurate
            request.usesLanguageCorrection = false
            request.recognitionLanguages = ["en-US"]
            let handler = VNImageRequestHandler(data: image, options: [:])
            try handler.perform([request])
            let rows = (request.results ?? []).compactMap { entry -> Reading? in
                guard let best = entry.topCandidates(1).first else { return nil }
                return Reading(text: best.string, confidence: best.confidence)
            }
            let data = try JSONEncoder().encode(rows)
            FileHandle.standardOutput.write(data)
            FileHandle.standardOutput.write(Data([10]))
        } catch {
            FileHandle.standardError.write(Data("Unable to read frame\n".utf8))
            exit(1)
        }
    }
}
