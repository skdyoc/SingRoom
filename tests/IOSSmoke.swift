#if IOS_SMOKE
import WebKit

@MainActor
enum Smoke {
    static func response(_ op: String, body: String) async throws -> String {
        switch op {
        case "me":
            return #"200|{"name":"iOS","rooms":[]}"#
        case "join":
            guard let json = try JSONSerialization.jsonObject(with: Data(body.utf8)) as? [String: String],
                  json["code"] == "123456" else { throw URLError(.badURL) }
            return #"200|{"room":{"name":"SimRoom","code":"123456","version":1,"current":null,"queue":[],"history":[],"volume":66}}"#
        case "watch":
            try await Task.sleep(nanoseconds: 20_000_000_000)
            return #"200|{"room":null}"#
        default: throw URLError(.badURL)
        }
    }

    static func run(_ page: WKWebView) {
        Task {
            let folder = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
            let file = folder.appendingPathComponent("smoke.txt")
            for _ in 0..<50 {
                let result = try? await page.evaluateJavaScript("""
                  (() => {
                    if (!cloud?.ios || document.querySelector('[data-action="screen"]')) return 'invalid';
                    if (document.querySelector('.roomtop')?.innerText.includes('SimRoom')) return 'room';
                    if (document.querySelector('#join') && !window.singroomRoom) return 'lobby';
                    return 'waiting';
                  })()
                """)
                if let state = result as? String, state == "room" || state == "lobby" {
                    try state.write(to: file, atomically: true, encoding: .utf8)
                    return
                }
                try await Task.sleep(nanoseconds: 250_000_000)
            }
            let reason = try? await page.evaluateJavaScript("document.body.innerText.slice(0,200)")
            try "failed \(reason ?? "no document")".write(to: file, atomically: true, encoding: .utf8)
        }
    }
}
#endif
