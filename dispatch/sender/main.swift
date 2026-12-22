// 只做一件事：WorkBuddy 输入框的内容与给定任务完全一致时，按一次回车发送。
// 用法：DispatchSend <任务文字文件> <结果文件>，或 DispatchSend --check <结果文件>（只查权限）
// 结果：sent | ok | no-permission | not-running | no-match | not-focused | not-sent
import ApplicationServices
import Cocoa

let bundleID = "com.tencent.workbuddy.mac"
let returnKey: CGKeyCode = 36
let deadline = Date().addingTimeInterval(40)  // 过了就不再按键；要小于调用方的等待时间

func attribute(_ element: AXUIElement, _ name: String) -> AnyObject? {
    var value: AnyObject?
    return AXUIElementCopyAttributeValue(element, name as CFString, &value) == .success ? value : nil
}

func children(_ element: AXUIElement) -> [AXUIElement] {
    attribute(element, "AXChildren") as? [AXUIElement] ?? []
}

/// 去掉空白和不可见字符再比较：WorkBuddy 会合并空格和空行。
func normalized(_ text: String) -> String {
    let hidden = CharacterSet.whitespacesAndNewlines.union(.controlCharacters)
    return String(String.UnicodeScalarView(text.unicodeScalars.filter {
        !hidden.contains($0) && $0.properties.generalCategory != .format && $0.value != 0xFFFC
    }))
}

func innerText(_ element: AXUIElement, _ depth: Int = 0) -> String {
    if attribute(element, "AXRole") as? String == "AXStaticText" {
        return attribute(element, "AXValue") as? String ?? ""
    }
    return depth > 20 ? "" : children(element).map { innerText($0, depth + 1) }.joined()
}

func matches(_ element: AXUIElement, _ expected: String) -> Bool {
    normalized(attribute(element, "AXValue") as? String ?? "") == expected || normalized(innerText(element)) == expected
}

func findDraft(_ root: AXUIElement, _ expected: String) -> AXUIElement? {
    var queue = [root], index = 0
    while index < queue.count && index < 20000 {
        let element = queue[index]
        index += 1
        let role = attribute(element, "AXRole") as? String
        if role == "AXTextArea" || role == "AXTextField" {
            if matches(element, expected) { return element }
            continue
        }
        queue += children(element)
    }
    return nil
}

func poll<T>(_ seconds: Double, _ body: () -> T?) -> T? {
    let end = min(Date().addingTimeInterval(seconds), deadline)
    repeat {
        if let value = body() { return value }
        usleep(300_000)
    } while Date() < end
    return nil
}

func trusted() -> Bool {
    let prompt = kAXTrustedCheckOptionPrompt.takeUnretainedValue() as String
    return AXIsProcessTrustedWithOptions([prompt: true] as CFDictionary)
}

func run(_ expected: String) -> String {
    guard trusted() else { return "no-permission" }
    guard !expected.isEmpty else { return "no-match" }
    guard let app = poll(20, { NSRunningApplication.runningApplications(withBundleIdentifier: bundleID).first }) else {
        return "not-running"
    }
    let pid = app.processIdentifier
    let root = AXUIElementCreateApplication(pid)
    AXUIElementSetAttributeValue(root, "AXManualAccessibility" as CFString, kCFBooleanTrue)

    guard let draft = poll(30, { findDraft(root, expected) }) else { return "no-match" }
    app.activate()
    AXUIElementSetAttributeValue(draft, kAXFocusedAttribute as CFString, kCFBooleanTrue)
    // 按键前再确认一次：焦点就在这个输入框，内容仍然一致。
    let ready: Bool? = poll(3) {
        guard let focused = attribute(root, "AXFocusedUIElement") else { return nil }
        return CFEqual(focused, draft) && matches(draft, expected) ? true : nil
    }
    guard ready == true, Date() < deadline else { return "not-focused" }
    for down in [true, false] {
        CGEvent(keyboardEventSource: nil, virtualKey: returnKey, keyDown: down)?.postToPid(pid)
    }
    return poll(5, { matches(draft, expected) ? nil : true }) == true ? "sent" : "not-sent"
}

let arguments = CommandLine.arguments
guard arguments.count == 3 else { exit(1) }
var status = trusted() ? "ok" : "no-permission"
if arguments[1] != "--check" {
    guard let task = try? String(contentsOfFile: arguments[1], encoding: .utf8) else { exit(1) }
    status = run(normalized(task))
}
try? status.write(toFile: arguments[2], atomically: true, encoding: .utf8)
