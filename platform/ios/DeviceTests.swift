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
}

/// M13b's touch controls on the touch test map (mods/yr/maps/test/touch), played by a finger: the map's script passes
/// each case once the units that the gestures order arrive where they were sent, and device-test.sh reads the verdicts
/// back from the game's lua.log. The camera starts on the map's centre cell at the zoom of the native distance and a UI
/// scale of one, where a cell's offset from the centre is 30 * (dx - dy) points across and 15 * (dx + dy) down; the
/// offsets below are those of the units and spots that the script places, and its header lists them. The screen after
/// each step is kept, for the gestures that only a person can judge: a hold on a build icon and a pinch.
@MainActor
final class TouchTests: XCTestCase {
	/// How far the ring's buttons are from the spot held, in points (mods/yr/chrome/touch.yaml).
	private static let ringRadius: CGFloat = 48

	private let game = XCUIApplication()

	func testEveryGesture() {
		// The engine saves the settings that launch arguments change: device-test.sh keeps the app's settings
		// aside for the run and puts them back after it.
		game.launchArguments = [
			"Launch.Map=touch",
			"Graphics.ViewportDistance=Native",
			"Game.IntroductionPromptVersion=1",
			"Debug.SystemInformationVersionPrompt=6",
			"Debug.SendSystemInformation=False",
		].map { "--app-arg=\($0)" }
		XCUIDevice.shared.orientation = .landscapeLeft
		game.launch()
		wait(20)
		keepScreen(named: "start")

		// tap: a tap on a tank selects it, and a tap on open ground sends it there.
		map(-150, -45).tap()
		wait(1)
		map(-300, -60).tap()
		wait(10)
		keepScreen(named: "tap")

		// double-tap: a double tap on a soldier selects every soldier on the screen, and a tap sends them. A tap
		// selects only what it lands on, and a soldier's figure stands above and right of its cell's centre.
		map(10, 73).doubleTap()
		wait(1)
		map(-300, 90).tap()
		wait(10)
		keepScreen(named: "double-tap")

		// box: one finger dragged around both tanks selects them, and a tap sends them.
		map(-340, -100).press(forDuration: 0.1, thenDragTo: map(-110, 45))
		wait(1)
		map(-60, -90).tap()
		wait(10)
		keepScreen(named: "box")

		// strip and deselect: a hold on the strip's first button makes the tanks its group; a two-finger tap, at
		// the centre of the screen, deselects them, so the tap on open ground that follows sends nothing; a tap on
		// the button selects the group again, and a tap on open ground sends it.
		firstGroup.press(forDuration: 1)
		wait(1)
		game.windows.firstMatch.twoFingerTap()
		wait(1)
		map(60, 30).tap()
		wait(3)
		firstGroup.tap()
		wait(1)
		map(120, -90).tap()
		wait(10)
		keepScreen(named: "strip")

		// ring-force-move: with the group still selected, a hold on open ground opens the ring there, and its
		// force-move, left of the spot held, sends the tanks to the spot.
		map(120, 0).press(forDuration: 1)
		wait(1)
		keepScreen(named: "ring")
		map(120 - Self.ringRadius, 0).tap()
		wait(10)
		keepScreen(named: "ring-force-move")

		// ring-attack-move: the same with the ring's attack-move, right of the spot held.
		map(120, 90).press(forDuration: 1)
		wait(1)
		map(120 + Self.ringRadius, 90).tap()
		wait(10)
		keepScreen(named: "ring-attack-move")

		// fold-hold: a hold on the strip's fold button leaves the group selected, so a tap on open ground sends it.
		foldButton.press(forDuration: 1)
		wait(1)
		map(-60, 30).tap()
		wait(10)
		keepScreen(named: "fold-hold")

		// minimap: a tap on the minimap's centre moves the view there and sends nothing; the script waits five
		// seconds after the view has moved before it looks at the group.
		minimapCentre.tap()
		wait(7)
		keepScreen(named: "minimap")

		// A tap on the sidebar's first build icon starts its production, and a hold puts it on hold.
		firstBuildIcon.tap()
		wait(1)
		firstBuildIcon.press(forDuration: 1)
		wait(1)
		keepScreen(named: "production-held")
		XCTAssertEqual(game.state, .runningForeground, "the game stopped during the gestures")
		// The engine writes its logs to disk every five seconds, and the run ends the game.
		wait(6)

		// Fingers spread apart zoom in.
		game.windows.firstMatch.pinch(withScale: 2, velocity: 1)
		wait(2)
		keepScreen(named: "pinched")
	}

	/// The strip's button of group 1, at the top left beside the support powers' column (mods/yr/chrome/touch.yaml).
	private var firstGroup: XCUICoordinate {
		screen(80 + 28 + 19, 10 + 18)
	}

	/// The strip's fold button, left of its group buttons.
	private var foldButton: XCUICoordinate {
		screen(80 + 12, 10 + 18)
	}

	/// The centre of the minimap, in the sidebar's top right corner (mods/ra2/chrome/ingame-player.yaml): 219 to 17
	/// points from the right edge, 49 to 206 from the top.
	private var minimapCentre: XCUICoordinate {
		game.coordinate(withNormalizedOffset: CGVector(dx: 1, dy: 0)).withOffset(CGVector(dx: -118, dy: 127))
	}

	/// The first icon of the sidebar's production palette (mods/ra2/chrome/ingame-player.yaml), 210 points from the
	/// right edge and 277 from the top, 60 by 48.
	private var firstBuildIcon: XCUICoordinate {
		game.coordinate(withNormalizedOffset: CGVector(dx: 1, dy: 0)).withOffset(CGVector(dx: -210 + 30, dy: 277 + 24))
	}

	/// The point at an offset in points from the centre of the screen, where the map's centre cell is.
	private func map(_ x: CGFloat, _ y: CGFloat) -> XCUICoordinate {
		game.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.5)).withOffset(CGVector(dx: x, dy: y))
	}

	/// The point at an offset in points from the top left corner of the screen.
	private func screen(_ x: CGFloat, _ y: CGFloat) -> XCUICoordinate {
		game.coordinate(withNormalizedOffset: .zero).withOffset(CGVector(dx: x, dy: y))
	}

	/// Gives the game the time that what it was given takes to show: nothing in its view, which Metal draws, can say.
	private func wait(_ seconds: TimeInterval) {
		Thread.sleep(forTimeInterval: seconds)
	}
}

extension XCTestCase {
	/// Keeps the screen as it is now among the test's results, where device-test.sh finds it by its name.
	@MainActor
	func keepScreen(named name: String) {
		let attachment = XCTAttachment(
			uniformTypeIdentifier: "public.png", name: name, payload: XCUIScreen.main.screenshot().pngRepresentation)
		attachment.lifetime = .keepAlways
		add(attachment)
	}
}
