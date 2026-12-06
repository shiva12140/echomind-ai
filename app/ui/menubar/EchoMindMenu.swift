import Cocoa
import Carbon

weak var globalMenuController: EchoMindMenuController?

func carbonHotkeyHandler(
    nextHandler: EventHandlerCallRef?,
    event: EventRef?,
    userData: UnsafeMutableRawPointer?
) -> OSStatus {
    DispatchQueue.main.async {
        globalMenuController?.nextBubbleAction()
    }
    return noErr
}

class EchoMindMenuController: NSObject, NSApplicationDelegate, NSMenuDelegate {
    var statusItem: NSStatusItem!
    var contactsMenu: NSMenu!
    var mainMenu: NSMenu!
    var queueStatusItem: NSMenuItem!
    var nextBubbleItem: NSMenuItem!
    var copyAllItem: NSMenuItem!
    var clearQueueItem: NSMenuItem!
    let apiBase = "http://127.0.0.1:8765"

    var cachedOwnerName: String = "Me"
    var cachedContacts: [[String: Any]] = []
    var activeFullText: String = ""
    var hotKeyRef: EventHotKeyRef?
    var pollTimer: Timer?

    func applicationDidFinishLaunching(_ aNotification: Notification) {
        globalMenuController = self
        statusItem = NSStatusBar.system.statusItem(withLength: NSStatusItem.variableLength)
        if let button = statusItem.button {
            button.title = "✨ EchoMind"
            button.toolTip = "EchoMind AI — Personal Messaging Intelligence Copilot"
        }
        buildMenu()
        registerGlobalHotkey()
        refreshDynamicState()
        startQueuePoller()
    }

    func registerGlobalHotkey() {
        var eventType = EventTypeSpec(
            eventClass: OSType(kEventClassKeyboard),
            eventKind: UInt32(kEventHotKeyPressed)
        )
        InstallEventHandler(
            GetApplicationEventTarget(),
            carbonHotkeyHandler,
            1,
            &eventType,
            nil,
            nil
        )
        // Register Option+N (kVK_ANSI_N = 45) globally with zero Accessibility prompts
        let hotKeyID = EventHotKeyID(signature: 0x4543484F, id: 1)
        RegisterEventHotKey(45, UInt32(optionKey), hotKeyID, GetApplicationEventTarget(), 0, &hotKeyRef)
    }

    func startQueuePoller() {
        pollTimer = Timer.scheduledTimer(withTimeInterval: 0.35, repeats: true) { [weak self] _ in
            self?.refreshQueueStatus()
        }
    }

    func refreshQueueStatus() {
        guard let url = URL(string: "\(apiBase)/api/queue") else { return }
        URLSession.shared.dataTask(with: url) { [weak self] data, _, _ in
            guard let self = self,
                  let data = data,
                  let json = try? JSONSerialization.jsonObject(with: data) as? [String: Any] else { return }
            let active = (json["active"] as? Bool) ?? false
            let idx = (json["index"] as? Int) ?? 0
            let total = (json["total"] as? Int) ?? 0
            let current = (json["current_bubble"] as? String) ?? ""
            let full = (json["full_text"] as? String) ?? ""

            DispatchQueue.main.async {
                self.activeFullText = full
                if active && total > 1 {
                    self.statusItem.button?.title = "✨ \(idx + 1)/\(total)"
                    let preview = String(current.prefix(34))
                    self.queueStatusItem.title = "💬 Queue [\(idx + 1)/\(total)]: \(preview)"
                    self.nextBubbleItem.isEnabled = true
                    self.copyAllItem.isEnabled = true
                    self.clearQueueItem.isEnabled = true
                } else {
                    self.statusItem.button?.title = "✨ EchoMind"
                    self.queueStatusItem.title = "💬 Bubble Queue: Idle"
                    self.nextBubbleItem.isEnabled = false
                    self.copyAllItem.isEnabled = false
                    self.clearQueueItem.isEnabled = false
                }
            }
        }.resume()
    }

    func buildMenu() {
        mainMenu = NSMenu()
        mainMenu.autoenablesItems = false
        mainMenu.delegate = self

        mainMenu.addItem(NSMenuItem(title: "EchoMind AI: Active (Antigravity)", action: nil, keyEquivalent: ""))
        queueStatusItem = NSMenuItem(title: "💬 Bubble Queue: Idle", action: nil, keyEquivalent: "")
        mainMenu.addItem(queueStatusItem)

        nextBubbleItem = NSMenuItem(title: "⏭ Copy Next Bubble (⌥N)", action: #selector(nextBubbleAction), keyEquivalent: "")
        nextBubbleItem.target = self
        nextBubbleItem.isEnabled = false
        mainMenu.addItem(nextBubbleItem)

        copyAllItem = NSMenuItem(title: "📋 Copy Full Reply Together", action: #selector(copyFullAction), keyEquivalent: "")
        copyAllItem.target = self
        copyAllItem.isEnabled = false
        mainMenu.addItem(copyAllItem)

        clearQueueItem = NSMenuItem(title: "✕ Clear Bubble Queue", action: #selector(clearQueueAction), keyEquivalent: "")
        clearQueueItem.target = self
        clearQueueItem.isEnabled = false
        mainMenu.addItem(clearQueueItem)

        mainMenu.addItem(NSMenuItem.separator())

        let quickReplyItem = NSMenuItem(title: "💬 Quick Reply Prompt...", action: #selector(quickReplyAction), keyEquivalent: " ")
        quickReplyItem.keyEquivalentModifierMask = [.option, .shift]
        quickReplyItem.target = self
        mainMenu.addItem(quickReplyItem)

        let openDashItem = NSMenuItem(title: "🖥️ Open Dashboard...", action: #selector(openDashboard), keyEquivalent: "d")
        openDashItem.target = self
        mainMenu.addItem(openDashItem)

        mainMenu.addItem(NSMenuItem.separator())

        contactsMenu = NSMenu()
        let contactsItem = NSMenuItem(title: "👥 Active Contacts", action: nil, keyEquivalent: "")
        contactsItem.submenu = contactsMenu
        mainMenu.addItem(contactsItem)

        mainMenu.addItem(NSMenuItem.separator())

        let stopItem = NSMenuItem(title: "🚨 Emergency Stop", action: #selector(emergencyStop), keyEquivalent: "e")
        stopItem.target = self
        mainMenu.addItem(stopItem)

        let quitItem = NSMenuItem(title: "Quit EchoMind AI", action: #selector(quitApp), keyEquivalent: "q")
        quitItem.target = self
        mainMenu.addItem(quitItem)

        statusItem.menu = mainMenu
    }

    func menuWillOpen(_ menu: NSMenu) {
        refreshDynamicState()
    }

    func refreshDynamicState() {
        if let settingsUrl = URL(string: "\(apiBase)/api/settings") {
            URLSession.shared.dataTask(with: settingsUrl) { data, _, _ in
                if let data = data,
                   let json = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
                   let settings = json["settings"] as? [String: Any],
                   let owner = settings["owner_name"] as? String, !owner.isEmpty {
                    DispatchQueue.main.async {
                        self.cachedOwnerName = owner
                    }
                }
            }.resume()
        }

        if let contactsUrl = URL(string: "\(apiBase)/api/contacts") {
            URLSession.shared.dataTask(with: contactsUrl) { data, _, _ in
                guard let data = data,
                      let json = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
                      let list = json["contacts"] as? [[String: Any]] else { return }

                DispatchQueue.main.async {
                    self.cachedContacts = list
                    self.rebuildContactsSubmenu()
                }
            }.resume()
        }
    }

    func rebuildContactsSubmenu() {
        contactsMenu.removeAllItems()
        if cachedContacts.isEmpty {
            let addItem = NSMenuItem(title: "+ Add First Contact in Dashboard...", action: #selector(openDashboard), keyEquivalent: "")
            addItem.target = self
            contactsMenu.addItem(addItem)
            return
        }

        for (index, c) in cachedContacts.enumerated() {
            guard let cid = c["id"] as? Int,
                  let name = c["display_name"] as? String else { continue }
            let rel = (c["relationship"] as? String) ?? "contact"
            let keyEq = index < 9 ? "\(index + 1)" : ""
            let item = NSMenuItem(title: "\(name) (\(rel))", action: #selector(selectDynamicContact(_:)), keyEquivalent: keyEq)
            item.tag = cid
            item.representedObject = name
            item.target = self
            contactsMenu.addItem(item)
        }
    }

    @objc func openDashboard() {
        if let url = URL(string: apiBase) {
            NSWorkspace.shared.open(url)
        }
    }

    @objc func selectDynamicContact(_ sender: NSMenuItem) {
        let name = (sender.representedObject as? String) ?? "Contact"
        quickDraftForContact(contactId: sender.tag, contactName: name)
    }

    @objc func nextBubbleAction() {
        guard let url = URL(string: "\(apiBase)/api/queue/next") else { return }
        var req = URLRequest(url: url)
        req.httpMethod = "POST"
        URLSession.shared.dataTask(with: req) { [weak self] _, _, _ in
            self?.refreshQueueStatus()
        }.resume()
    }

    @objc func copyFullAction() {
        if !activeFullText.isEmpty {
            NSPasteboard.general.clearContents()
            NSPasteboard.general.setString(activeFullText, forType: .string)
        }
        clearQueueAction()
    }

    @objc func clearQueueAction() {
        guard let url = URL(string: "\(apiBase)/api/queue/clear") else { return }
        var req = URLRequest(url: url)
        req.httpMethod = "POST"
        URLSession.shared.dataTask(with: req) { [weak self] _, _, _ in
            self?.refreshQueueStatus()
        }.resume()
    }

    @objc func quickReplyAction() {
        if let first = cachedContacts.first,
           let cid = first["id"] as? Int,
           let name = first["display_name"] as? String {
            quickDraftForContact(contactId: cid, contactName: name)
        } else {
            openDashboard()
        }
    }

    func quickDraftForContact(contactId: Int, contactName: String) {
        let alert = NSAlert()
        alert.messageText = "Generate Reply for \(contactName)"
        alert.informativeText = "Paste incoming message to draft a reply as \(cachedOwnerName):"
        alert.alertStyle = .informational

        let input = NSTextField(frame: NSRect(x: 0, y: 0, width: 320, height: 24))
        alert.accessoryView = input
        alert.addButton(withTitle: "Generate & Copy")
        alert.addButton(withTitle: "Cancel")

        if alert.runModal() == .alertFirstButtonReturn {
            let msg = input.stringValue.trimmingCharacters(in: .whitespacesAndNewlines)
            if !msg.isEmpty {
                postGenerate(contactId: contactId, incomingText: msg)
            }
        }
    }

    func postGenerate(contactId: Int, incomingText: String) {
        guard let url = URL(string: "\(apiBase)/api/drafts/generate") else { return }
        var request = URLRequest(url: url)
        request.httpMethod = "POST"
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")

        let payload: [String: Any] = [
            "contact_id": contactId,
            "incoming_text": incomingText,
            "tone": "natural",
            "queue": true
        ]
        request.httpBody = try? JSONSerialization.data(withJSONObject: payload)

        URLSession.shared.dataTask(with: request) { data, _, _ in
            guard let data = data,
                  let json = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
                  let draft = json["recommended_draft"] as? String else { return }

            let queueDict = json["queue"] as? [String: Any]
            let stagedBubble = (queueDict?["current_bubble"] as? String) ?? draft

            DispatchQueue.main.async {
                NSPasteboard.general.clearContents()
                NSPasteboard.general.setString(stagedBubble, forType: .string)
                self.refreshQueueStatus()
                self.showNotification(title: "EchoMind Bubble Ready 📋", body: stagedBubble)
            }
        }.resume()
    }

    @objc func emergencyStop() {
        guard let url = URL(string: "\(apiBase)/api/emergency_stop") else { return }
        var req = URLRequest(url: url)
        req.httpMethod = "POST"
        URLSession.shared.dataTask(with: req).resume()
        showNotification(title: "EchoMind Emergency Stop", body: "All operations paused.")
    }

    func showNotification(title: String, body: String) {
        let safeTitle = title.replacingOccurrences(of: "\"", with: "'")
        let safeBody = String(body.prefix(120)).replacingOccurrences(of: "\"", with: "'")
        let task = Process()
        task.launchPath = "/usr/bin/osascript"
        task.arguments = ["-e", "display notification \"\(safeBody)\" with title \"\(safeTitle)\" sound name \"Glass\""]
        try? task.run()
    }

    @objc func quitApp() {
        NSApplication.shared.terminate(self)
    }
}

let app = NSApplication.shared
let delegate = EchoMindMenuController()
app.delegate = delegate
app.run()
