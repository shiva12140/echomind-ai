import Cocoa

class EchoMindMenuController: NSObject, NSApplicationDelegate, NSMenuDelegate {
    var statusItem: NSStatusItem!
    var contactsMenu: NSMenu!
    var mainMenu: NSMenu!
    let apiBase = "http://127.0.0.1:8765"

    var cachedOwnerName: String = "Me"
    var cachedContacts: [[String: Any]] = []

    func applicationDidFinishLaunching(_ aNotification: Notification) {
        statusItem = NSStatusBar.system.statusItem(withLength: NSStatusItem.variableLength)
        if let button = statusItem.button {
            button.title = "✨ EchoMind"
            button.toolTip = "EchoMind AI — Personal Messaging Intelligence Copilot"
        }
        buildMenu()
        refreshDynamicState()
    }

    func buildMenu() {
        mainMenu = NSMenu()
        mainMenu.delegate = self

        mainMenu.addItem(NSMenuItem(title: "EchoMind AI: Active (Antigravity)", action: nil, keyEquivalent: ""))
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
            "tone": "natural"
        ]
        request.httpBody = try? JSONSerialization.data(withJSONObject: payload)

        URLSession.shared.dataTask(with: request) { data, _, _ in
            guard let data = data,
                  let json = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
                  let draft = json["recommended_draft"] as? String else { return }

            DispatchQueue.main.async {
                NSPasteboard.general.clearContents()
                NSPasteboard.general.setString(draft, forType: .string)
                self.showNotification(title: "EchoMind Draft Copied 📋", body: draft)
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
