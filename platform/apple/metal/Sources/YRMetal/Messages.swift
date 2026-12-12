/// Reports the engine's C# side reads and logs (yrm_context_next_message). Each kind of
/// problem is reported once, so a misuse repeated every frame doesn't flood the log.
struct Messages {
	private var reported: Set<String> = []
	private var unread: [String] = []
	private var nextUnread = 0

	/// Queues `message` unless a report of `kind` was queued before.
	mutating func report(_ kind: String, _ message: String) {
		guard reported.insert(kind).inserted else {
			return
		}

		unread.append(message)
	}

	/// The oldest unread report, or nil when every report was read.
	mutating func next() -> String? {
		guard nextUnread < unread.count else {
			return nil
		}

		defer {
			nextUnread += 1
			if nextUnread == unread.count {
				unread.removeAll()
				nextUnread = 0
			}
		}

		return unread[nextUnread]
	}
}
