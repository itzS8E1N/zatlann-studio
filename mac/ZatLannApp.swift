// ZatLann Next for macOS — a native window around the local ZatLann server.
// Built on the user's Mac by mac/build-app.sh (swiftc from the Command Line Tools; no Xcode needed).
// It starts mac/server.sh when opened, shows the studio in a WebKit window, and stops the server on Quit.
import Cocoa
import WebKit

let port = Int(ProcessInfo.processInfo.environment["ZATLANN_PORT"] ?? "") ?? 8766
let home = FileManager.default.homeDirectoryForCurrentUser.path
let root = ProcessInfo.processInfo.environment["ZATLANN_DIR"] ?? (home + "/ZatLannNext")
let base = URL(string: "http://localhost:\(port)/")!
let logPath = root + "/data/server.log"

func isLocal(_ url: URL?) -> Bool {
    guard let h = url?.host?.lowercased() else { return false }
    return h == "localhost" || h == "127.0.0.1" || h == "::1"
}

final class AppDelegate: NSObject, NSApplicationDelegate, WKNavigationDelegate, WKUIDelegate, WKDownloadDelegate {
    var window: NSWindow!
    var web: WKWebView!
    var server: Process?
    var poller: Timer?
    var loaded = false
    var downloads: [ObjectIdentifier: URL] = [:]

    // MARK: launch
    func applicationDidFinishLaunching(_ note: Notification) {
        buildMenu()
        let cfg = WKWebViewConfiguration()
        cfg.websiteDataStore = .default()
        cfg.mediaTypesRequiringUserActionForPlayback = []
        web = WKWebView(frame: .zero, configuration: cfg)
        web.navigationDelegate = self
        web.uiDelegate = self
        web.allowsMagnification = true

        window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 1360, height: 880),
                          styleMask: [.titled, .closable, .miniaturizable, .resizable],
                          backing: .buffered, defer: false)
        window.title = "ZatLann Next"
        window.minSize = NSSize(width: 420, height: 640)
        window.backgroundColor = NSColor(red: 0.047, green: 0.043, blue: 0.039, alpha: 1)
        window.contentView = web
        window.center()
        window.setFrameAutosaveName("ZatLannNextMain")
        window.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps: true)

        showLoading()
        check { up in
            if up { self.openStudio() } else { self.startServer(); self.startPolling() }
        }
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ app: NSApplication) -> Bool { true }

    func applicationShouldHandleReopen(_ app: NSApplication, hasVisibleWindows: Bool) -> Bool {
        window.makeKeyAndOrderFront(nil)
        return true
    }

    // Don't kill a video that is still being made without asking.
    func applicationShouldTerminate(_ app: NSApplication) -> NSApplication.TerminateReply {
        guard server != nil else { return .terminateNow }
        var req = URLRequest(url: base.appendingPathComponent("api/jobs"))
        req.timeoutInterval = 1.5
        URLSession.shared.dataTask(with: req) { data, _, _ in
            var busy = 0
            if let d = data, let list = try? JSONSerialization.jsonObject(with: d) as? [[String: Any]] {
                busy = list.filter { ["running", "queued"].contains($0["status"] as? String ?? "") }.count
            }
            DispatchQueue.main.async {
                if busy == 0 { app.reply(toApplicationShouldTerminate: true); return }
                let a = NSAlert()
                a.messageText = "Video \(busy) ခု လုပ်နေဆဲပါ"
                a.informativeText = "အခု ပိတ်ရင် အဲဒီ video တွေ ရပ်သွားမယ် (နောက်မှ \"Try again\" နဲ့ ဆက်လုပ်လို့ရ)။\nA video is still being made. Quitting stops it."
                a.addButton(withTitle: "မပိတ်တော့ / Keep open")
                a.addButton(withTitle: "ပိတ်မယ် / Quit")
                app.reply(toApplicationShouldTerminate: a.runModal() == .alertSecondButtonReturn)
            }
        }.resume()
        return .terminateLater
    }

    func applicationWillTerminate(_ note: Notification) {
        if let p = server, p.isRunning {
            p.terminate()
            let deadline = Date().addingTimeInterval(3)
            while p.isRunning && Date() < deadline { usleep(100_000) }
            if p.isRunning { kill(p.processIdentifier, SIGKILL) }
        }
    }

    // MARK: server
    func startServer() {
        let script = root + "/mac/server.sh"
        guard FileManager.default.fileExists(atPath: script) else {
            showError("ZatLann folder မတွေ့ပါ: \(root)\nTerminal မှာ start-mac-next.sh ကို အရင် run ပါ။")
            return
        }
        try? FileManager.default.createDirectory(atPath: root + "/data", withIntermediateDirectories: true)
        FileManager.default.createFile(atPath: logPath, contents: nil)
        let log = FileHandle(forWritingAtPath: logPath)
        let p = Process()
        p.executableURL = URL(fileURLWithPath: "/bin/bash")
        p.arguments = [script]
        var env = ProcessInfo.processInfo.environment
        // apps opened from Finder get a bare PATH — add the usual tool folders
        env["PATH"] = [home + "/.local/bin", home + "/.claude/local", "/opt/homebrew/bin", "/usr/local/bin",
                       "/usr/bin", "/bin", "/usr/sbin", "/sbin"].joined(separator: ":")
        env["ZATLANN_PORT"] = String(port)
        p.environment = env
        p.standardOutput = log
        p.standardError = log
        p.terminationHandler = { proc in
            DispatchQueue.main.async {
                if !self.loaded && proc.terminationStatus != 0 {
                    self.poller?.invalidate()
                    self.showError("ZatLann စတင်လို့ မရပါ။\n\n" + self.logTail(12))
                }
            }
        }
        do { try p.run(); server = p } catch { showError("Server စလို့ မရပါ: \(error.localizedDescription)") }
    }

    func check(_ done: @escaping (Bool) -> Void) {
        var req = URLRequest(url: base.appendingPathComponent("health"))
        req.timeoutInterval = 1
        URLSession.shared.dataTask(with: req) { _, resp, _ in
            let ok = (resp as? HTTPURLResponse)?.statusCode == 200
            DispatchQueue.main.async { done(ok) }
        }.resume()
    }

    func startPolling() {
        poller = Timer.scheduledTimer(withTimeInterval: 0.8, repeats: true) { [weak self] _ in
            guard let self = self else { return }
            self.check { up in
                if up { self.poller?.invalidate(); self.openStudio() }
                else { self.setStatus(self.logTail(1)) }
            }
        }
    }

    func openStudio() {
        loaded = true
        web.load(URLRequest(url: base))
    }

    func logTail(_ n: Int) -> String {
        guard let s = try? String(contentsOfFile: logPath, encoding: .utf8) else { return "" }
        return s.split(separator: "\n").suffix(n).joined(separator: "\n")
    }

    // MARK: loading / error screens
    func showLoading() {
        let html = """
        <!doctype html><meta charset="utf-8"><style>
        html,body{margin:0;height:100%;background:#0C0B0A;color:#F3EEE7;font:15px -apple-system,system-ui,sans-serif}
        body{display:grid;place-items:center}
        .box{display:flex;flex-direction:column;align-items:center;gap:18px}
        .mark{width:84px;height:84px;border-radius:24px;background:#FFD43B;display:grid;place-items:center;
          box-shadow:0 18px 40px -16px rgba(255,200,40,.55)}
        .mark i{width:0;height:0;border-left:26px solid #17130A;border-top:16px solid transparent;border-bottom:16px solid transparent;margin-left:6px}
        h1{margin:0;font-size:20px;font-weight:600;background:linear-gradient(100deg,#8A909B 30%,#fff 50%,#8A909B 70%);
          background-size:250% 100%;-webkit-background-clip:text;color:transparent;animation:sweep 2.2s ease-in-out infinite}
        @keyframes sweep{from{background-position:100% 0}to{background-position:-50% 0}}
        p{margin:0;color:#6A707B;font:12px ui-monospace,monospace;max-width:70vw;white-space:pre-wrap;text-align:center;min-height:1.4em}
        @media (prefers-reduced-motion:reduce){h1{animation:none;color:#EEF0F4}}
        </style><div class="box"><div class="mark"><i></i></div><h1>ZatLann Next စတင်နေတယ်…</h1><p id="s"></p></div>
        <script>function set(t){document.getElementById('s').textContent=t}</script>
        """
        web.loadHTMLString(html, baseURL: nil)
    }

    func setStatus(_ text: String) {
        guard !loaded, let data = try? JSONSerialization.data(withJSONObject: [String(text.suffix(160))]),
              let json = String(data: data, encoding: .utf8) else { return }
        web.evaluateJavaScript("set(\(json)[0])", completionHandler: nil)
    }

    func showError(_ text: String) {
        let esc = text.replacingOccurrences(of: "&", with: "&amp;").replacingOccurrences(of: "<", with: "&lt;")
        web.loadHTMLString("""
        <!doctype html><meta charset="utf-8"><body style="margin:0;height:100vh;display:grid;place-items:center;background:#0E0F12;color:#EEF0F4;font:15px -apple-system,sans-serif">
        <div style="max-width:620px;padding:24px"><h2 style="margin:0 0 12px">⚠️ ZatLann</h2>
        <pre style="white-space:pre-wrap;color:#FF8A8A;font:12px ui-monospace,monospace">\(esc)</pre>
        <p style="color:#A0A6B1">Log: \(logPath)</p></div></body>
        """, baseURL: nil)
    }

    // MARK: menu (Edit menu makes ⌘C ⌘V ⌘A work in text boxes)
    func buildMenu() {
        let main = NSMenu()
        func add(_ title: String, _ items: [NSMenuItem]) {
            let it = NSMenuItem(); let m = NSMenu(title: title)
            items.forEach { m.addItem($0) }; it.submenu = m; main.addItem(it)
        }
        func item(_ t: String, _ a: Selector?, _ k: String, _ mods: NSEvent.ModifierFlags = [.command]) -> NSMenuItem {
            let i = NSMenuItem(title: t, action: a, keyEquivalent: k); i.keyEquivalentModifierMask = mods; return i
        }
        add("ZatLann Next", [item("Hide ZatLann Next", #selector(NSApplication.hide(_:)), "h"), .separator(),
                               item("Quit ZatLann Next", #selector(NSApplication.terminate(_:)), "q")])
        add("Edit", [item("Undo", Selector(("undo:")), "z"), item("Redo", Selector(("redo:")), "z", [.command, .shift]), .separator(),
                     item("Cut", #selector(NSText.cut(_:)), "x"), item("Copy", #selector(NSText.copy(_:)), "c"),
                     item("Paste", #selector(NSText.paste(_:)), "v"), item("Select All", #selector(NSText.selectAll(_:)), "a")])
        let reload = item("Reload", #selector(reloadPage), "r"); reload.target = self
        let zin = item("Zoom In", #selector(zoomIn), "+"); zin.target = self
        let zout = item("Zoom Out", #selector(zoomOut), "-"); zout.target = self
        let z0 = item("Actual Size", #selector(zoomReset), "0"); z0.target = self
        let logs = item("Show Log", #selector(showLog), "l", [.command, .option]); logs.target = self
        add("View", [reload, .separator(), zin, zout, z0, .separator(), logs])
        add("Window", [item("Minimize", #selector(NSWindow.performMiniaturize(_:)), "m"),
                       item("Close", #selector(NSWindow.performClose(_:)), "w")])
        NSApp.mainMenu = main
    }
    @objc func reloadPage() { if loaded { web.reload() } else { openStudio() } }
    @objc func zoomIn() { web.pageZoom = min(2, web.pageZoom + 0.1) }
    @objc func zoomOut() { web.pageZoom = max(0.5, web.pageZoom - 0.1) }
    @objc func zoomReset() { web.pageZoom = 1 }
    @objc func showLog() { NSWorkspace.shared.open(URL(fileURLWithPath: logPath)) }

    // MARK: navigation — studio pages stay inside, other sites open in the browser
    func webView(_ webView: WKWebView, decidePolicyFor action: WKNavigationAction,
                 decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        if action.shouldPerformDownload { decisionHandler(.download); return }
        if let u = action.request.url, ["http", "https"].contains(u.scheme ?? ""), !isLocal(u) {
            NSWorkspace.shared.open(u); decisionHandler(.cancel); return
        }
        decisionHandler(.allow)
    }

    func webView(_ webView: WKWebView, decidePolicyFor response: WKNavigationResponse,
                 decisionHandler: @escaping (WKNavigationResponsePolicy) -> Void) {
        let attach = ((response.response as? HTTPURLResponse)?.value(forHTTPHeaderField: "Content-Disposition") ?? "")
            .lowercased().hasPrefix("attachment")
        decisionHandler(response.canShowMIMEType && !attach ? .allow : .download)
    }

    func webView(_ webView: WKWebView, navigationAction: WKNavigationAction, didBecome download: WKDownload) { download.delegate = self }
    func webView(_ webView: WKWebView, navigationResponse: WKNavigationResponse, didBecome download: WKDownload) { download.delegate = self }

    func webView(_ webView: WKWebView, didFail navigation: WKNavigation!, withError error: Error) { retryIfServerGone(error) }
    func webView(_ webView: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: Error) { retryIfServerGone(error) }
    func retryIfServerGone(_ error: Error) {
        guard loaded, (error as NSError).code != NSURLErrorCancelled else { return }
        loaded = false; showLoading()
        if server == nil || !(server!.isRunning) { startServer() }
        startPolling()
    }

    // target=_blank links
    func webView(_ webView: WKWebView, createWebViewWith configuration: WKWebViewConfiguration,
                 for action: WKNavigationAction, windowFeatures: WKWindowFeatures) -> WKWebView? {
        if let u = action.request.url {
            if isLocal(u) { webView.load(action.request) } else { NSWorkspace.shared.open(u) }
        }
        return nil
    }

    // MARK: downloads → ~/Downloads
    func download(_ download: WKDownload, decideDestinationUsing response: URLResponse, suggestedFilename: String,
                  completionHandler: @escaping (URL?) -> Void) {
        let dir = FileManager.default.urls(for: .downloadsDirectory, in: .userDomainMask)[0]
        let name = suggestedFilename.isEmpty ? "zatlann" : suggestedFilename
        var dest = dir.appendingPathComponent(name)
        let stem = dest.deletingPathExtension().lastPathComponent, ext = dest.pathExtension
        var n = 2
        while FileManager.default.fileExists(atPath: dest.path) {
            dest = dir.appendingPathComponent(ext.isEmpty ? "\(stem) \(n)" : "\(stem) \(n).\(ext)"); n += 1
        }
        downloads[ObjectIdentifier(download)] = dest
        completionHandler(dest)
    }

    func downloadDidFinish(_ download: WKDownload) {
        guard let url = downloads.removeValue(forKey: ObjectIdentifier(download)) else { return }
        DistributedNotificationCenter.default().post(name: Notification.Name("com.apple.DownloadFileFinished"), object: url.path)
        web.evaluateJavaScript("window.toast && toast('⬇️ Downloads: ' + \(jsString(url.lastPathComponent)))", completionHandler: nil)
    }

    func download(_ download: WKDownload, didFailWithError error: Error, resumeData: Data?) {
        downloads.removeValue(forKey: ObjectIdentifier(download))
        let a = NSAlert(); a.messageText = "Download မရပါ"; a.informativeText = error.localizedDescription; a.runModal()
    }

    func jsString(_ s: String) -> String {
        let d = (try? JSONSerialization.data(withJSONObject: [s])) ?? Data("[\"\"]".utf8)
        return String(data: d, encoding: .utf8)! + "[0]"
    }

    // MARK: file pickers, microphone, alerts
    func webView(_ webView: WKWebView, runOpenPanelWith parameters: WKOpenPanelParameters,
                 initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping ([URL]?) -> Void) {
        let p = NSOpenPanel()
        p.allowsMultipleSelection = parameters.allowsMultipleSelection
        p.canChooseDirectories = false
        p.canChooseFiles = true
        p.beginSheetModal(for: window) { r in completionHandler(r == .OK ? p.urls : nil) }
    }

    func webView(_ webView: WKWebView, requestMediaCapturePermissionFor origin: WKSecurityOrigin,
                 initiatedByFrame frame: WKFrameInfo, type: WKMediaCaptureType,
                 decisionHandler: @escaping (WKPermissionDecision) -> Void) {
        let h = origin.host.lowercased()
        decisionHandler(h == "localhost" || h == "127.0.0.1" ? .grant : .deny)
    }

    func webView(_ webView: WKWebView, runJavaScriptAlertPanelWithMessage message: String,
                 initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping () -> Void) {
        let a = NSAlert(); a.messageText = message; a.addButton(withTitle: "OK")
        a.beginSheetModal(for: window) { _ in completionHandler() }
    }

    func webView(_ webView: WKWebView, runJavaScriptConfirmPanelWithMessage message: String,
                 initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping (Bool) -> Void) {
        let a = NSAlert(); a.messageText = message; a.addButton(withTitle: "OK"); a.addButton(withTitle: "Cancel")
        a.beginSheetModal(for: window) { r in completionHandler(r == .alertFirstButtonReturn) }
    }

    func webView(_ webView: WKWebView, runJavaScriptTextInputPanelWithPrompt prompt: String, defaultText: String?,
                 initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping (String?) -> Void) {
        let a = NSAlert(); a.messageText = prompt
        let f = NSTextField(frame: NSRect(x: 0, y: 0, width: 280, height: 24)); f.stringValue = defaultText ?? ""
        a.accessoryView = f; a.addButton(withTitle: "OK"); a.addButton(withTitle: "Cancel")
        a.beginSheetModal(for: window) { r in completionHandler(r == .alertFirstButtonReturn ? f.stringValue : nil) }
    }
}

let app = NSApplication.shared
let delegate = AppDelegate()
app.delegate = delegate
app.setActivationPolicy(.regular)
app.run()
