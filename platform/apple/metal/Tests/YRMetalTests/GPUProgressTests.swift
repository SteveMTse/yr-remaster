import Testing
@testable import YRMetal

@Test func aNewProgressHasCompletedNothing() {
	let progress = GPUProgress()

	#expect(progress.completedSerial == 0)
	#expect(progress.isIdle(lastUse: 0))
	#expect(!progress.isIdle(lastUse: 1))
}

@Test func completingASerialMakesItAndEveryEarlierOneIdle() {
	let progress = GPUProgress()
	progress.complete(5)

	#expect(progress.isIdle(lastUse: 1))
	#expect(progress.isIdle(lastUse: 5))
	#expect(!progress.isIdle(lastUse: 6))
}

@Test func completingAnEarlierSerialLaterDoesNotGoBack() {
	let progress = GPUProgress()
	progress.complete(7)
	progress.complete(3)

	#expect(progress.completedSerial == 7)
}

@Test func concurrentCompletionsEndAtTheHighestSerial() async {
	let progress = GPUProgress()
	// Highest first, so a completion that overwrote instead of keeping the highest would end low.
	await withTaskGroup(of: Void.self) { group in
		for serial in (1...1000).reversed() {
			group.addTask {
				progress.complete(UInt64(serial))
			}
		}
	}

	#expect(progress.completedSerial == 1000)
}
