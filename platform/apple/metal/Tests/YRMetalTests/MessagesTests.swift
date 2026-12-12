import Testing
@testable import YRMetal

@Test func aKindIsReportedOnlyOnce() {
	var messages = Messages()

	messages.report("a", "first")
	messages.report("a", "second")

	#expect(messages.next() == "first")
	#expect(messages.next() == nil)
}

@Test func reportsAreReadOldestFirst() {
	var messages = Messages()

	messages.report("a", "1")
	messages.report("b", "2")
	messages.report("c", "3")

	#expect(messages.next() == "1")
	#expect(messages.next() == "2")
	#expect(messages.next() == "3")
	#expect(messages.next() == nil)
}

@Test func aNewKindIsQueuedAfterEveryReportWasRead() {
	var messages = Messages()

	messages.report("a", "1")
	// Reading the last unread report empties the queue, so a report queued afterwards
	// has to be found in a queue that was reset underneath it.
	#expect(messages.next() == "1")

	messages.report("b", "2")

	#expect(messages.next() == "2")
	#expect(messages.next() == nil)
}

@Test func aKindStaysReportedAfterItsReportWasRead() {
	var messages = Messages()

	messages.report("a", "1")
	#expect(messages.next() == "1")

	// The kind stays reported once its message was read, so repeating the same kind
	// is dropped even though the queue is empty again.
	messages.report("a", "again")

	#expect(messages.next() == nil)
}
