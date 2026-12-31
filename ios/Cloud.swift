import Foundation
import Network
import Security
import CryptoKit

// 连接预设 IP，验证站点证书域名、系统信任链和客户端内置指纹。
private final class Exchange: @unchecked Sendable {
    private let queue = DispatchQueue(label: "io.github.skdyoc.singroom.https")
    private let connection: NWConnection
    private var reply: CheckedContinuation<(Int, String?, String), Error>?
    private var response = Data()
    private var cancelled = false

    init(host: String, port: UInt16, pin: String, name: String) throws {
        guard let address = IPv4Address(host), let remotePort = NWEndpoint.Port(rawValue: port) else {
            throw URLError(.badURL)
        }
        let tls = NWProtocolTLS.Options()
        sec_protocol_options_set_min_tls_protocol_version(tls.securityProtocolOptions, .TLSv12)
        sec_protocol_options_set_verify_block(tls.securityProtocolOptions, { _, certificate, finish in
            let trust = sec_trust_copy_ref(certificate).takeRetainedValue()
            guard SecTrustSetPolicies(trust, SecPolicyCreateSSL(true, name as CFString)) == errSecSuccess,
                  SecTrustEvaluateWithError(trust, nil),
                  let chain = SecTrustCopyCertificateChain(trust) as? [SecCertificate],
                  let leaf = chain.first else {
                finish(false)
                return
            }
            let digest = SHA256.hash(data: SecCertificateCopyData(leaf) as Data)
                .map { String(format: "%02X", $0) }.joined()
            finish(digest == pin)
        }, queue)
        connection = NWConnection(host: .ipv4(address), port: remotePort,
                                  using: NWParameters(tls: tls, tcp: NWProtocolTCP.Options()))
    }

    func run(_ data: Data) async throws -> (Int, String?, String) {
        try await withTaskCancellationHandler(operation: {
            try await withCheckedThrowingContinuation { continuation in
                queue.async {
                    self.reply = continuation
                    if self.cancelled { self.finish(.failure(CancellationError())); return }
                    self.connection.stateUpdateHandler = { [weak self] state in
                        if case .failed(let error) = state { self?.finish(.failure(error)) }
                    }
                    self.connection.start(queue: self.queue)
                    self.connection.send(content: data, completion: .contentProcessed { error in
                        if let error { self.finish(.failure(error)) } else { self.read() }
                    })
                    self.queue.asyncAfter(deadline: .now()+35) { [weak self] in
                        self?.finish(.failure(URLError(.timedOut)))
                    }
                }
            }
        }, onCancel: {
            self.queue.async {
                self.cancelled = true
                self.finish(.failure(CancellationError()))
            }
        })
    }

    private func finish(_ result: Result<(Int, String?, String), Error>) {
        guard let responseHandler = reply else { return }
        reply = nil
        connection.cancel()
        responseHandler.resume(with: result)
    }

    private func read() {
        guard reply != nil else { return }
        connection.receive(minimumIncompleteLength: 1, maximumLength: 65536) { chunk, _, done, error in
            if let chunk { self.response.append(chunk) }
            do {
                if self.response.count > 4*1024*1024 { throw URLError(.dataLengthExceedsMaximum) }
                if let result = try self.parse() { self.finish(.success(result)); return }
                if let error { throw error }
                if done { throw URLError(.badServerResponse) }
                self.read()
            } catch { self.finish(.failure(error)) }
        }
    }

    // 每个请求独立连接，使用 HTTP/1.0 和明确的 Content-Length，不跟随重定向。
    private func parse() throws -> (Int, String?, String)? {
        guard let split = response.range(of: Data("\r\n\r\n".utf8)) else {
            if response.count > 16384 { throw URLError(.badServerResponse) }
            return nil
        }
        let lines = String(decoding: response[..<split.lowerBound], as: UTF8.self).components(separatedBy: "\r\n")
        let status = lines[0].split(separator: " ")
        var headers = [String: String]()
        for line in lines.dropFirst() {
            guard let colon = line.firstIndex(of: ":") else { throw URLError(.badServerResponse) }
            let key = line[..<colon].lowercased()
            headers[key] = line[line.index(after: colon)...].trimmingCharacters(in: .whitespaces)
        }
        guard status.count >= 2, let code = Int(status[1]), (200...599).contains(code),
              headers["content-type"]?.hasPrefix("application/json") == true,
              headers["transfer-encoding"] == nil, let size = Int(headers["content-length"] ?? ""),
              size >= 0, size <= 4*1024*1024 else { throw URLError(.badServerResponse) }
        let body = response[split.upperBound...]
        if body.count < size { return nil }
        guard body.count == size, let text = String(data: body, encoding: .utf8) else {
            throw URLError(.badServerResponse)
        }
        return (code, headers["set-cookie"], text)
    }
}

@MainActor
final class Cloud {
    private let host: String
    private let port: UInt16
    private let pin: String
    private let name: String
    private var cookie: String?
    private let operations: Set<String> = [
        "me", "login", "register", "logout", "create", "join", "invite",
        "search", "favorites", "save", "unsave", "watch", "change"
    ]

    init() throws {
        let file = Bundle.main.url(forResource: "cloud", withExtension: "json")!
        let config = try JSONDecoder().decode([String: String].self, from: Data(contentsOf: file))
        guard let url = URL(string: config["endpoint"] ?? ""), url.scheme == "https",
              let host = url.host, let port = UInt16(exactly: url.port ?? 443),
              let pin = config["certificate_sha256"], pin.count == 64 else { throw URLError(.badURL) }
        self.host = host
        self.port = port
        self.pin = pin.uppercased()
        self.name = config["certificate_hostname"] ?? host
    }

    func send(_ op: String, body: String) async throws -> String {
        guard operations.contains(op), body.utf8.count <= 8192 else { throw URLError(.badURL) }
        let conn = try Exchange(host: host, port: port, pin: pin, name: name)
        var headers = ["POST /ktv/api/\(op) HTTP/1.0", "Host: \(host)", "Content-Type: application/json",
                       "Content-Length: \(body.utf8.count)", "Connection: close", "X-SingRoom: 1"]
        if let cookie { headers.append("Cookie: "+cookie) }
        let request = headers.joined(separator: "\r\n")+"\r\n\r\n"+body
        let (code, field, text) = try await conn.run(Data(request.utf8))
        if code == 200 {
            if op == "logout" { cookie = nil }
            if op == "login" || op == "register" {
                guard let pair = field?.split(separator: ";").first,
                      pair.range(of: #"^singroom_session=[A-Za-z0-9_-]+$"#, options: .regularExpression) != nil
                else { throw URLError(.badServerResponse) }
                cookie = String(pair)
            }
        }
        return "\(code)|\(text)"
    }
}
