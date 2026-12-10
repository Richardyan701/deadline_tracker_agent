// A stand-in for a social app, because Instagram and the others cannot be installed on a simulator.
// -mode strict: a built-in browser that blocks every link out of it.
// -mode open:   a built-in browser that passes such links on to the iPhone.
// -mode safari: Apple's Safari view, which some apps use instead of their own browser.
import SafariServices
import SwiftUI
import WebKit

let site = URL(string: UserDefaults.standard.string(forKey: "site") ?? "https://richardyan701.github.io/deadline_tracker_agent/")!
let mode = UserDefaults.standard.string(forKey: "mode") ?? "strict"

struct InAppBrowser: UIViewRepresentable {
    func makeCoordinator() -> Coordinator { Coordinator() }
    func makeUIView(context: Context) -> WKWebView {
        let setup = WKWebViewConfiguration()
        setup.applicationNameForUserAgent = "Mobile/15E148 Instagram 350.0.0.0"
        let view = WKWebView(frame: .zero, configuration: setup)
        view.navigationDelegate = context.coordinator
        view.load(URLRequest(url: site))
        return view
    }
    func updateUIView(_ view: WKWebView, context: Context) {}
    class Coordinator: NSObject, WKNavigationDelegate {
        func webView(_ view: WKWebView, decidePolicyFor action: WKNavigationAction, decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
            guard let url = action.request.url, let scheme = url.scheme, !["http", "https", "about", "blob", "data"].contains(scheme) else {
                return decisionHandler(.allow)
            }
            if mode == "open" { UIApplication.shared.open(url) }
            decisionHandler(.cancel)
        }
    }
}

struct SafariView: UIViewControllerRepresentable {
    func makeUIViewController(context: Context) -> SFSafariViewController { SFSafariViewController(url: site) }
    func updateUIViewController(_ controller: SFSafariViewController, context: Context) {}
}

@main
struct StandIn: App {
    var body: some Scene {
        WindowGroup { if mode == "safari" { SafariView() } else { InAppBrowser() } }
    }
}
