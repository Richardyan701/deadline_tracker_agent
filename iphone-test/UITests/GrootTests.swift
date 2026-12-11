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

        // Share, then Add to Home Screen. This Safari shrinks its bar on scrolling, and keeps Share behind its "..." button.
        safari.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.968)).tap()
        sleep(2); shot("move-4-bar"); tree("bar", safari)
        let more = safari.buttons.matching(NSPredicate(format: "identifier IN {'MoreMenuButton', 'PageMenuButton', 'TabOverflowButton'} OR label IN {'More', 'Page Menu', 'Page menu'}")).firstMatch
        if more.exists && more.isHittable { more.tap() } else { safari.coordinate(withNormalizedOffset: CGVector(dx: 0.868, dy: 0.939)).tap() }
        sleep(2); shot("move-5-more"); tree("more", safari)
        let share = safari.buttons.matching(NSPredicate(format: "identifier == 'ShareButton' OR label BEGINSWITH 'Share'")).firstMatch
        if share.waitForExistence(timeout: 5) { share.tap() } else { say("move: no Share button") }
        sleep(4); shot("move-5-share"); tree("share", safari)
        // Not the page's own words "Add to Home Screen", which are plain text
        func row(_ name: String) -> XCUIElement {
            let wanted = NSPredicate(format: "label == %@ AND (elementType == %d OR elementType == %d)", name,
                                     XCUIElement.ElementType.cell.rawValue, XCUIElement.ElementType.button.rawValue)
            return safari.descendants(matching: .any).matching(wanted).firstMatch
        }
        for name in ["View More", "More"] where !row("Add to Home Screen").exists && row(name).exists { row(name).tap(); sleep(2) }
        for _ in 0..<5 where !(row("Add to Home Screen").exists && row("Add to Home Screen").isHittable) { safari.swipeUp() }
        shot("move-5-sheet"); tree("sheet", safari)
        guard row("Add to Home Screen").exists else { return say("move: could not find Add to Home Screen") }
        row("Add to Home Screen").tap()
        sleep(4); shot("move-6-add"); tree("add", safari)
        guard row("Add").waitForExistence(timeout: 8) else { return say("move: no Add button") }
        row("Add").tap()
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

    /// The shorter iPhone tip, and only one box inside a social app, from the build that is not live yet
    func test6NewTips() {
        let build = "http://localhost:8080/"
        open(build)
        XCTAssertTrue(safari.buttons["Add deadline"].waitForExistence(timeout: 180))
        sleep(1); shot("new-1-first-screen")
        let tip = safari.staticTexts.matching(NSPredicate(format: "label CONTAINS 'it may be behind'")).firstMatch
        say("new: short tip shown: \(tip.exists), Copy offered with no deadlines: \(safari.buttons.matching(identifier: "Copy my deadlines").allElementsBoundByIndex.filter { $0.isHittable }.count > 0)")
        let title = safari.webViews.textFields["Title"].firstMatch
        _ = reach(title, in: safari); title.tap(); title.typeText("Phone test")
        let when = safari.webViews.textFields.matching(NSPredicate(format: "label BEGINSWITH 'When'")).firstMatch
        _ = reach(when, in: safari); when.tap(); when.typeText("next friday 5pm\n")
        _ = containing(safari, "Saved 'Phone test'").waitForExistence(timeout: 15)
        for _ in 0..<6 { safari.swipeDown(velocity: .fast) }
        sleep(1); shot("new-2-with-deadline")
        say("new: Copy offered at the top after adding one: \(safari.buttons["Copy my deadlines"].firstMatch.isHittable)")
        safari.terminate()
        let app = XCUIApplication()
        app.launchArguments = ["-mode", "strict", "-site", build]
        app.launch()
        let yes = app.buttons["Yes, open my browser"]
        _ = yes.waitForExistence(timeout: 60)
        _ = app.buttons["Add deadline"].waitForExistence(timeout: 180)
        sleep(1); shot("new-3-in-app")
        say("new: in-app prompt shown: \(yes.exists), Home Screen tip also shown: \(containing(app, "it may be behind").exists)")
    }

    /// "Copy this prompt", from the build that is not live yet: in Safari, then in a social app's built-in browser.
    /// What was copied is pasted into the box the way a student would, where Groot must answer "That's the prompt".
    func test7CopyPrompt() {
        let build = "http://localhost:8080/"
        open(build)
        XCTAssertTrue(safari.buttons["Add deadline"].waitForExistence(timeout: 180))
        copyPrompt(in: safari, name: "safari")
        safari.terminate()
        let app = XCUIApplication()
        app.launchArguments = ["-mode", "strict", "-site", build]
        app.launch()
        let no = app.buttons["No, stay here"]
        if no.waitForExistence(timeout: 60) { no.tap() }
        XCTAssertTrue(app.buttons["Add deadline"].waitForExistence(timeout: 180))
        copyPrompt(in: app, name: "in-app")
    }

    func copyPrompt(in app: XCUIApplication, name: String) {
        let link = app.links["Let an AI chatbot list every deadline in it"].firstMatch
        say("\(name): outline link reachable: \(reach(link, in: app))")
        link.tap()
        let copy = app.buttons["Copy this prompt"].firstMatch
        say("\(name): the link opened the box: \(copy.waitForExistence(timeout: 10))")
        _ = reach(copy, in: app)
        sleep(1); shot("\(name)-prompt-1-box")
        copy.tap()
        sleep(2)
        say("\(name): copied: \(containing(app, "Copied. Now paste it").exists), refused: \(containing(app, "allow copying").exists)")
        shot("\(name)-prompt-2-after-copy")
        let box = app.textViews.firstMatch
        _ = reach(box, in: app)
        box.tap(); sleep(1)
        let paste = app.descendants(matching: .any).matching(NSPredicate(format: "label == 'Paste'")).firstMatch
        if !paste.waitForExistence(timeout: 3) { box.tap(); sleep(1) }
        if !paste.waitForExistence(timeout: 3) { box.press(forDuration: 1.2); sleep(1) }
        say("\(name): Paste menu shown: \(paste.waitForExistence(timeout: 3))")
        if paste.exists { paste.tap(); sleep(1) }
        shot("\(name)-prompt-3-pasted")
        let done = app.buttons["Done"].firstMatch
        if done.exists && done.isHittable { done.tap(); sleep(1) }
        let check = app.buttons["Check the list"].firstMatch
        _ = reach(check, in: app)
        check.tap()
        say("\(name): Groot says it's the prompt: \(containing(app, "That's the prompt").waitForExistence(timeout: 15))")
        shot("\(name)-prompt-4-checked")
        tree("\(name)-prompt", app)
    }

    // The calendar button beside "When is it due?": does the iPhone open its own calendar and time
    // wheel, and does the picked date reach the box?
    func test8Calendar() {
        open("http://localhost:8080/")
        // A screenshot every 30 s while Groot loads (a screenshot works even while the page is busy)
        let ready = safari.buttons["Add deadline"].firstMatch
        var waited = 0
        while waited < 420 {
            sleep(30); waited += 30
            shot("calendar-0-after-\(waited)s")
            if ready.exists { break }
        }
        say("calendar: Groot ready after about \(waited) s: \(ready.exists)")
        guard ready.exists else { return }
        let title = safari.webViews.textFields["Title"].firstMatch
        _ = reach(title, in: safari); title.tap(); title.typeText("Phone calendar")
        close()
        let button = safari.buttons["Pick the date on a calendar"].firstMatch
        say("calendar: button reachable: \(reach(button, in: safari))")
        button.tap(); sleep(2)
        shot("calendar-1-button"); tree("calendar-1", safari)
        let picker = safari.datePickers.firstMatch
        say("calendar: the calendar opened straight away: \(picker.waitForExistence(timeout: 3))")
        if !picker.exists {
            let date = field("Date")
            say("calendar: Date field found: \(date.exists)")
            if date.exists { date.tap(); sleep(2) }
            say("calendar: tapping Date opened the calendar: \(picker.waitForExistence(timeout: 5))")
        }
        shot("calendar-2-calendar"); tree("calendar-2", safari)
        // The 15th of next month
        let next = picker.buttons["Next Month"].firstMatch
        say("calendar: Next Month button: \(next.exists)")
        if next.exists { next.tap(); sleep(1) }
        let day = picker.buttons.matching(NSPredicate(format: "label CONTAINS ' 15'")).firstMatch
        say("calendar: a day to pick: \(day.exists) \(day.exists ? day.label : "")")
        if day.exists { day.tap(); sleep(1) }
        shot("calendar-3-day")
        close()
        let when = safari.webViews.textFields["When is it due?"].firstMatch
        say("calendar: the box says: \(when.value as? String ?? "?")")
        let time = field("Time (optional)")
        say("calendar: Time field found: \(time.exists)")
        if time.exists { _ = reach(time, in: safari); time.tap(); sleep(2) }
        let wheels = safari.pickerWheels
        say("calendar: time wheels shown: \(wheels.count)")
        shot("calendar-4-wheels"); tree("calendar-4", safari)
        if wheels.count >= 2 {
            wheels.element(boundBy: 0).adjust(toPickerWheelValue: "5")
            wheels.element(boundBy: 1).adjust(toPickerWheelValue: "30")
            if wheels.count >= 3 { wheels.element(boundBy: 2).adjust(toPickerWheelValue: "PM") }
            sleep(1)
        }
        shot("calendar-5-time")
        close()
        say("calendar: the box now says: \(when.value as? String ?? "?")")
        fit("calendar", ["Date", "Time (optional)"], within: title.frame)
        let add = safari.buttons["Add deadline"].firstMatch
        _ = reach(add, in: safari); add.tap()
        let saved = containing(safari, "Saved 'Phone calendar'")
        say("calendar: saved: \(saved.waitForExistence(timeout: 15)) \(saved.exists ? saved.label : "")")
        shot("calendar-6-saved"); tree("calendar-6", safari)
    }

    // "Any day in week 1", the other date field: a student whose university isn't listed fills it in.
    // Does it fit its card on an iPhone, like the calendar's fields?
    func test9CustomWeek1() {
        open("http://localhost:8080/")
        // Wait for the new page: right after opening, the last test's page can still be on screen
        sleep(10)
        var found: XCUIElement? = nil
        var waited = 10
        while waited < 420 {
            if safari.buttons["Add deadline"].firstMatch.exists, let picker = box("Your university and session") { found = picker; break }
            sleep(15); waited += 15
        }
        say("custom: Groot ready after about \(waited) s: \(found != nil)")
        guard let session = found else { shot("custom-0-not-ready"); tree("custom-0", safari); return }
        _ = reach(session, in: safari)
        session.tap(); sleep(2)
        shot("custom-1-list"); tree("custom-1", safari)
        let choice = "My university is not listed"
        let wheel = safari.pickerWheels.firstMatch
        if wheel.exists {
            say("custom: the choices are on a wheel")
            wheel.adjust(toPickerWheelValue: choice); sleep(1); close()
        } else {
            let item = safari.descendants(matching: .any).matching(NSPredicate(format: "label == %@ AND elementType != %d", choice, XCUIElement.ElementType.staticText.rawValue)).firstMatch
            say("custom: the choice is in a menu: \(item.exists)")
            if item.exists { item.tap(); sleep(2) }
        }
        let week1 = box("Any day in week 1")
        say("custom: Any day in week 1 shown: \(week1 != nil)")
        if let week1 = week1 {
            _ = reach(week1, in: safari)
            fit("custom", ["Any day in week 1"], within: session.frame)
        }
        shot("custom-2-fields"); tree("custom-2", safari)
    }

    /// A field itself rather than its label: the tallest element with this label
    func box(_ label: String) -> XCUIElement? {
        safari.webViews.descendants(matching: .any)
            .matching(NSPredicate(format: "label == %@ AND elementType != %d", label, XCUIElement.ElementType.staticText.rawValue))
            .allElementsBoundByIndex.max(by: { $0.frame.height < $1.frame.height })
    }

    /// Whether the fields with these labels stay within the edges of a full-width box, without covering each other
    func fit(_ name: String, _ labels: [String], within edge: CGRect) {
        let frames = labels.compactMap { box($0)?.frame }
        let inside = frames.allSatisfy { $0.minX >= edge.minX - 0.5 && $0.maxX <= edge.maxX + 0.5 }
        let apart = zip(frames, frames.dropFirst()).allSatisfy { $0.maxX <= $1.minX + 0.5 || $0.maxY <= $1.minY + 0.5 }
        let edges = frames.map { "\(Int($0.minX))-\(Int($0.maxX))" }.joined(separator: ", ")
        say("\(name): fields fit: \(frames.count == labels.count && inside && apart) (full width \(Int(edge.minX))-\(Int(edge.maxX)); fields \(edges))")
    }

    /// A form field by its label, whatever kind of element Safari makes of it
    func field(_ label: String) -> XCUIElement {
        safari.webViews.descendants(matching: .any).matching(NSPredicate(format: "label == %@ AND elementType != %d", label, XCUIElement.ElementType.staticText.rawValue)).firstMatch
    }

    /// Close the keyboard or a picker: Done if there is one, or else a tap on the date hint's plain text
    func close() {
        let done = safari.buttons["Done"].firstMatch
        if done.exists && done.isHittable { done.tap(); sleep(1); return }
        let hint = containing(safari, "Plain words work")
        if hint.exists && hint.isHittable { hint.tap() } else { safari.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.08)).tap() }
        sleep(1)
    }
}
