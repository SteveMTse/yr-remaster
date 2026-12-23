import XCTest

/// M12's unit order on a connected iPhone or iPad, by the taps that a finger gives: the game starts on the ra2
/// mod's Dustbowl map, a tap on the player's MCV selects it, and a tap on open ground up and to its left sends it
/// there. XCUITest can read nothing in the game's view, which Metal draws, so the test keeps the screen from
/// before and after the order for a person to compare; it fails only where it can't play the order.
@MainActor
final class UnitOrderTests: XCTestCase {
	func testMcvDrivesToTappedGround() {
		let game = XCUIApplication()
		// The first start's two windows are taken as answered, without the system information, as the
		// simulators' runs have them; a touch is a left click, which orders only in the classic mouse style.
		game.launchArguments = [
			"Launch.Map=dustbowl",
			"Game.UseClassicMouseStyle=True",
			"Game.IntroductionPromptVersion=1",
			"Debug.SystemInformationVersionPrompt=6",
			"Debug.SendSystemInformation=False",
			"Debug.PerfText=True",
		].map { "--app-arg=\($0)" }
		// The game runs in landscape only. With the device held the same way, a tap lands where the screen
		// shows the point, whichever way the device lies on the desk.
		XCUIDevice.shared.orientation = .landscapeLeft
		game.launch()
		// The map is up within seconds; nothing in the game's view could say so sooner.
		Thread.sleep(forTimeInterval: 15)
		keepScreen(named: "before")
		// The game centres its view on the player's start, where the MCV stands.
		game.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.48)).tap()
		Thread.sleep(forTimeInterval: 1)
		game.coordinate(withNormalizedOffset: CGVector(dx: 0.35, dy: 0.36)).tap()
		// The MCV is slow: it needs a few seconds to cover the distance.
		Thread.sleep(forTimeInterval: 8)
		keepScreen(named: "after")
		XCTAssertEqual(game.state, .runningForeground, "the game stopped during the order")
	}

	private func keepScreen(named name: String) {
		let attachment = XCTAttachment(
			uniformTypeIdentifier: "public.png", name: name, payload: XCUIScreen.main.screenshot().pngRepresentation)
		attachment.lifetime = .keepAlways
		add(attachment)
	}
}
