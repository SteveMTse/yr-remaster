import Testing

@testable import YRServices

/// What AudioInterruptions asks of the audio session and OpenAL as the session's events come.
@MainActor struct AudioInterruptionsTests {
	@MainActor final class Recorder {
		private(set) var calls: [String] = []
		var activationFails = false

		func record(_ call: String) {
			calls.append(call)
		}

		func activateSession() throws {
			record("activate")
			if activationFails {
				throw ActivationRefused()
			}
		}

		func pauseOutput() {
			record("pause")
		}

		func resumeOutput() {
			record("resume")
		}
	}

	struct ActivationRefused: Error {}

	private func makeMachine(_ recorder: Recorder) -> AudioInterruptions {
		AudioInterruptions(
			activateSession: { try recorder.activateSession() },
			pauseOutput: { recorder.pauseOutput() },
			resumeOutput: { recorder.resumeOutput() }
		)
	}

	@Test func startsWithTheOutputPlaying() {
		let recorder = Recorder()
		let machine = makeMachine(recorder)

		#expect(recorder.calls == [])
		#expect(machine.isOutputPaused == false)
	}

	@Test func anInterruptionPausesTheOutput() {
		let recorder = Recorder()
		let machine = makeMachine(recorder)

		machine.handle(.interruptionBegan)

		#expect(recorder.calls == ["pause"])
		#expect(machine.isOutputPaused == true)
	}

	@Test func aSecondInterruptionPausesNothingMore() {
		let recorder = Recorder()
		let machine = makeMachine(recorder)

		machine.handle(.interruptionBegan)
		machine.handle(.interruptionBegan)

		#expect(recorder.calls == ["pause"])
		#expect(machine.isOutputPaused == true)
	}

	@Test func theInterruptionsEndResumesTheOutput() {
		let recorder = Recorder()
		let machine = makeMachine(recorder)

		machine.handle(.interruptionBegan)
		machine.handle(.interruptionEnded)

		#expect(recorder.calls == ["pause", "activate", "resume"])
		#expect(machine.isOutputPaused == false)
	}

	@Test func anEndWithoutAnInterruptionDoesNothing() {
		let recorder = Recorder()
		let machine = makeMachine(recorder)

		machine.handle(.interruptionEnded)

		#expect(recorder.calls == [])
		#expect(machine.isOutputPaused == false)
	}

	@Test func becomingActiveWhilePlayingDoesNothing() {
		let recorder = Recorder()
		let machine = makeMachine(recorder)

		machine.handle(.appBecameActive)

		#expect(recorder.calls == [])
		#expect(machine.isOutputPaused == false)
	}

	@Test func becomingActiveResumesTheOutputWithoutTheInterruptionsEnd() {
		let recorder = Recorder()
		let machine = makeMachine(recorder)

		machine.handle(.interruptionBegan)
		machine.handle(.appBecameActive)

		#expect(recorder.calls == ["pause", "activate", "resume"])
		#expect(machine.isOutputPaused == false)
	}

	@Test func aRefusedActivationKeepsTheOutputPausedUntilTheNextChance() {
		let recorder = Recorder()
		let machine = makeMachine(recorder)

		machine.handle(.interruptionBegan)
		recorder.activationFails = true
		machine.handle(.interruptionEnded)

		#expect(recorder.calls == ["pause", "activate"])
		#expect(machine.isOutputPaused == true)

		recorder.activationFails = false
		machine.handle(.appBecameActive)

		#expect(recorder.calls == ["pause", "activate", "activate", "resume"])
		#expect(machine.isOutputPaused == false)
	}

	@Test func returningFromTheBackgroundRestartsTheOutput() {
		let recorder = Recorder()
		let machine = makeMachine(recorder)

		machine.handle(.returnedFromBackground)

		#expect(recorder.calls == ["pause", "activate", "resume"])
		#expect(machine.isOutputPaused == false)
	}

	@Test func returningFromTheBackgroundDuringAnInterruptionResumesTheOutput() {
		let recorder = Recorder()
		let machine = makeMachine(recorder)

		machine.handle(.interruptionBegan)
		machine.handle(.returnedFromBackground)

		#expect(recorder.calls == ["pause", "activate", "resume"])
		#expect(machine.isOutputPaused == false)
	}

	@Test func aRefusedActivationOnReturningKeepsTheOutputPausedUntilTheNextChance() {
		let recorder = Recorder()
		let machine = makeMachine(recorder)

		recorder.activationFails = true
		machine.handle(.returnedFromBackground)

		#expect(recorder.calls == ["pause", "activate"])
		#expect(machine.isOutputPaused == true)

		recorder.activationFails = false
		machine.handle(.appBecameActive)

		#expect(recorder.calls == ["pause", "activate", "activate", "resume"])
		#expect(machine.isOutputPaused == false)
	}

	@Test func eachInterruptionPausesAndResumesOnce() {
		let recorder = Recorder()
		let machine = makeMachine(recorder)

		machine.handle(.interruptionBegan)
		machine.handle(.interruptionEnded)
		machine.handle(.interruptionBegan)
		machine.handle(.interruptionEnded)

		#expect(recorder.calls == ["pause", "activate", "resume", "pause", "activate", "resume"])
		#expect(machine.isOutputPaused == false)
	}

	@Test func aSecondEndResumesNothingMore() {
		let recorder = Recorder()
		let machine = makeMachine(recorder)

		machine.handle(.interruptionBegan)
		machine.handle(.interruptionEnded)
		machine.handle(.interruptionEnded)

		#expect(recorder.calls == ["pause", "activate", "resume"])
		#expect(machine.isOutputPaused == false)
	}
}
