import XCTest

final class GrootTests: XCTestCase {
    let site = "https://richardyan701.github.io/deadline_tracker_agent/"
    let safari = XCUIApplication(bundleIdentifier: "com.apple.mobilesafari")
    let springboard = XCUIApplication(bundleIdentifier: "com.apple.springboard")

    override func setUp() { continueAfterFailure = true }

    func say(_ text: String) { print("RESULT \(text)") }
    func shot(_ name: String) {
        let picture = XCTAttachment(screenshot: XCUIScreen.main.screenshot())
        picture.name = name
        picture.lifetime = .keepAlways
        add(picture)
    }
    func tree(_ name: String, _ app: XCUIApplication) {
        let text = XCTAttachment(string: app.debugDescription)
        text.name = name + "-tree"
        text.lifetime = .keepAlways
        add(text)
    }
    func containing(_ app: XCUIApplication, _ text: String) -> XCUIElement {
        app.descendants(matching: .any).matching(NSPredicate(format: "label CONTAINS %@", text)).firstMatch
    }
    func open(_ address: String) {
        XCUIDevice.shared.system.open(URL(string: address)!)
        _ = safari.wait(for: .runningForeground, timeout: 30)
    }
    /// Scroll the page until the element can be tapped
    func reach(_ element: XCUIElement, in app: XCUIApplication) -> Bool {
        for _ in 0..<14 {
            if element.exists && element.isHittable { return true }
            app.swipeUp(velocity: .slow)
        }
        return element.exists && element.isHittable
    }

    func test1Timing() {
        for (i, label) in ["first visit", "second visit", "third visit"].enumerated() {
            open(site + "?timing&n=\(i)")
            let line = containing(safari, "Groot started in")
            say("timing, \(label): " + (line.waitForExistence(timeout: 180) ? line.label : "never appeared"))
            if i == 0 { shot("timing-first-screen") }
            safari.terminate()
        }
    }

    func inApp(_ mode: String) {
        let app = XCUIApplication()
        app.launchArguments = ["-mode", mode]
        app.launch()
        let yes = app.buttons["Yes, open my browser"]
        let asked = yes.waitForExistence(timeout: 60)
        say("\(mode): asks to open the browser: \(asked)")
        shot("inapp-\(mode)-asked")
        guard asked else { return tree("inapp-\(mode)", app) }
        yes.tap()
        let alert = springboard.buttons["Open"]
        if alert.waitForExistence(timeout: 3) { alert.tap() }
        let opened = safari.wait(for: .runningForeground, timeout: 10)
        say("\(mode): Yes opened Safari: \(opened)")
        if opened { say("\(mode): Safari shows Groot: \(containing(safari, "Agent Groot").waitForExistence(timeout: 60))") }
        else { say("\(mode): shows how to do it by hand: \(app.buttons["Copy link"].waitForExistence(timeout: 5))") }
        shot("inapp-\(mode)-after-yes")
        safari.terminate()
    }
    func test2InAppThatBlocks() { inApp("strict") }
    func test3InAppThatAllows() { inApp("open") }
    func test4SafariView() {
        let app = XCUIApplication()
        app.launchArguments = ["-mode", "safari"]
        app.launch()
        let view = XCUIApplication(bundleIdentifier: "com.apple.SafariViewService")
        let loaded = containing(app, "Agent Groot").waitForExistence(timeout: 60) || containing(view, "Agent Groot").waitForExistence(timeout: 10)
        say("Safari view: Groot loads: \(loaded), asks to open the browser: \(app.buttons["Yes, open my browser"].exists || view.buttons["Yes, open my browser"].exists)")
        shot("safari-view")
    }

    func test5MoveToHomeScreen() {
        open(site)
        let add = safari.buttons["Add deadline"]
        XCTAssertTrue(add.waitForExistence(timeout: 180))
        shot("move-1-first-screen")
        let fields = safari.webViews.textFields
        say("text fields: \(fields.allElementsBoundByIndex.map { $0.label })")
        let title = fields["Title"].firstMatch
        _ = reach(title, in: safari)
        title.tap(); title.typeText("Phone test")
        let when = fields.matching(NSPredicate(format: "label BEGINSWITH 'When'")).firstMatch
        _ = reach(when, in: safari)
        when.tap(); when.typeText("next friday 5pm\n")
        let saved = containing(safari, "Saved 'Phone test'")
        say("move: deadline saved in Safari: \(saved.waitForExistence(timeout: 15))")
        shot("move-2-added")
        for _ in 0..<6 { safari.swipeDown(velocity: .fast) }
        let copy = safari.buttons["Copy my deadlines"].firstMatch
        say("move: Copy button reachable: \(reach(copy, in: safari))")
        copy.tap()
        say("move: copied: \(containing(safari, "Copied. Now open Groot").waitForExistence(timeout: 8))")
        shot("move-3-copied")
        tree("safari", safari)

        // Share, then Add to Home Screen. Newer versions of Safari keep Share in a More menu.
        let share = safari.buttons["ShareButton"].exists ? safari.buttons["ShareButton"] : safari.buttons["Share"].firstMatch
        if !share.exists {
            for name in ["MoreMenuButton", "More", "Page Menu"] where safari.buttons[name].exists { safari.buttons[name].firstMatch.tap(); break }
            sleep(2); shot("move-4-more"); tree("more", safari)
        }
        let shareNow = safari.buttons["ShareButton"].exists ? safari.buttons["ShareButton"] : safari.buttons["Share"].firstMatch
        if shareNow.waitForExistence(timeout: 5) { shareNow.tap() }
        sleep(3); shot("move-5-share")
        let toHome = containing(safari, "Add to Home Screen")
        for _ in 0..<5 where !(toHome.exists && toHome.isHittable) { safari.swipeUp() }
        tree("share", safari)
        guard toHome.exists else { return say("move: could not find Add to Home Screen") }
        toHome.tap()
        let confirm = safari.navigationBars.buttons["Add"].exists ? safari.navigationBars.buttons["Add"] : safari.buttons["Add"].firstMatch
        _ = confirm.waitForExistence(timeout: 10)
        shot("move-6-add"); tree("add", safari)
        confirm.tap()
        sleep(3)
        let icon = springboard.icons["Groot"].firstMatch
        say("move: icon on the Home Screen: \(icon.waitForExistence(timeout: 10))")
        shot("move-7-home")
        guard icon.exists else { return }
        safari.terminate(); XCUIDevice.shared.press(.home)
        for _ in 0..<3 where !icon.isHittable { springboard.swipeLeft() }
        icon.tap()
        let app = XCUIApplication(bundleIdentifier: "com.apple.webapp")
        let paste = app.buttons["Paste my deadlines"].firstMatch
        let offered = paste.waitForExistence(timeout: 120)
        say("move: the empty icon offers Paste: \(offered)")
        shot("move-8-icon"); tree("icon", app)
        guard offered else { return }
        say("move: deadline already there before pasting: \(app.staticTexts["Phone test"].exists)")
        paste.tap()
        sleep(1); shot("move-9-paste")
        for place in [app, springboard] {
            for name in ["Paste", "Allow Paste"] {
                let allow = place.descendants(matching: .any).matching(NSPredicate(format: "label == %@", name)).firstMatch
                if allow.waitForExistence(timeout: 2) { say("move: iPhone asks: \(name)"); allow.tap(); break }
            }
        }
        say("move: pasted: \(containing(app, "Added 1 deadline").waitForExistence(timeout: 120))")
        say("move: deadline in the icon: \(containing(app, "Phone test").waitForExistence(timeout: 20))")
        shot("move-10-result"); tree("result", app)
    }
}
