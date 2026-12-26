import XCTest

/// M12's unit order on a connected iPhone or iPad, by the taps that a finger gives: the game starts on the ra2
/// mod's Dustbowl map, a tap on the player's MCV selects it, and a tap on open ground up and to its left sends it
/// there. XCUITest can read nothing in the game's view, which Metal draws, so the test keeps the screen from
/// before and after the order for a person to compare; it fails only where it can't play the order.
@MainActor
final class UnitOrderTests: GameTestCase {
	func testMcvDrivesToTappedGround() {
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
final class TouchTests: GameTestCase {
	/// How far the ring's buttons are from the spot held, in points (mods/yr/chrome/touch.yaml).
	private static let ringRadius: CGFloat = 48

	/// Where the game lays its UI out (gameArea), read once it has started.
	private var area = CGRect.zero

	/// Where the chrome puts what the test taps, in the game's area.
	private var screen: GameScreen {
		GameScreen(game: game, area: area)
	}

	func testEveryGesture() {
		game.launchForTest(with: ["Launch.Map=touch"] + XCUIApplication.testLayout)
		wait(20)
		area = game.gameArea
		keepScreen(named: "start")

		// tap: a tap on a tank selects it, and a tap on open ground sends it there.
		screen.map(-150, -45).tap()
		wait(1)
		screen.map(-240, -60).tap()
		wait(10)
		keepScreen(named: "tap")

		// double-tap: a double tap on a soldier selects every soldier on the screen, and a tap sends them. A tap
		// selects only what it lands on, and a soldier's figure stands above and right of its cell's centre.
		screen.map(10, 73).doubleTap()
		wait(1)
		screen.map(-300, 90).tap()
		wait(10)
		keepScreen(named: "double-tap")

		// box: one finger dragged around both tanks, the first where the tap sent it, selects them, and a tap sends
		// them. The drag starts at the box's right, on open ground.
		screen.map(-110, -100).press(forDuration: 0.1, thenDragTo: screen.map(-340, 45))
		wait(1)
		screen.map(-60, -90).tap()
		wait(10)
		keepScreen(named: "box")

		// strip and deselect: a hold on the first group's button makes the tanks its group; a two-finger tap, at the
		// centre of the game's area, deselects them, so the tap on open ground that follows sends nothing; a tap on the
		// button selects the group again, and a tap on open ground sends it. A closed iPhone Duo's group buttons are on
		// the pad, which its Groups button opens and a pick folds again (D-300).
		openGroups()
		firstGroup.press(forDuration: 1)
		wait(1)
		game.gameElement.twoFingerTap()
		wait(1)
		screen.map(60, 30).tap()
		// Long enough for a tank that the two-finger tap left selected to reach the ground tapped.
		wait(10)
		openGroups()
		firstGroup.tap()
		wait(1)
		screen.map(120, -90).tap()
		wait(10)
		keepScreen(named: "strip")

		// ring-force-move: with the group still selected, a hold on open ground opens the ring there, and its
		// force-move, left of the spot held, sends the tanks to the spot.
		screen.map(120, 0).press(forDuration: 1)
		wait(1)
		keepScreen(named: "ring")
		screen.map(120 - Self.ringRadius, 0).tap()
		wait(10)
		keepScreen(named: "ring-force-move")

		// ring-attack-move: the same with the ring's attack-move, right of the spot held.
		screen.map(120, 90).press(forDuration: 1)
		wait(1)
		screen.map(120 + Self.ringRadius, 90).tap()
		wait(10)
		keepScreen(named: "ring-attack-move")

		// fold-hold: a hold on the strip's fold button, or on a closed iPhone Duo's Groups button, leaves the group
		// selected, so a tap on open ground sends it.
		foldButton.press(forDuration: 1)
		wait(1)
		screen.map(-60, 30).tap()
		wait(10)
		keepScreen(named: "fold-hold")

		// minimap: a tap on the minimap's centre moves the view there and sends nothing; the script waits five
		// seconds after the view has moved before it looks at the group.
		minimapCentre.tap()
		wait(7)
		keepScreen(named: "minimap")

		// placement: by now the script has moved the view beside the base. A tap on the build bar's first card
		// builds it, in a few seconds on the test map; a tap on the card once it is ready shows its outline, a tap on
		// the ground moves the outline's lowest cell there, and the check mark below the outline places it.
		screen.buildIcon(column: 0).tap()
		wait(6)
		screen.buildIcon(column: 0).tap()
		wait(1)
		keepScreen(named: "placing")
		let placementSpot = screen.map(60, 0)
		placementSpot.tap()
		wait(1)
		screen.placingConfirm(under: placementSpot).tap()
		wait(2)
		keepScreen(named: "placement")

		// A tap on the first card starts its production again, and a hold puts it on hold.
		screen.buildIcon(column: 0).tap()
		wait(1)
		screen.buildIcon(column: 0).press(forDuration: 1)
		wait(1)
		keepScreen(named: "production-held")
		XCTAssertEqual(game.state, .runningForeground, "the game stopped during the gestures")

		// Fingers spread apart zoom in. XCUITest pinches at the centre of the game's area.
		game.gameElement.pinch(withScale: 2, velocity: 1)
		wait(2)
		keepScreen(named: "pinched")
	}

	/// Group 1's button (mods/yr/chrome/touch.yaml): in the strip, on an iPhone with buttons of 44 points right of the
	/// fold button's 44; on a closed iPhone Duo at the top left of the pad, which stands 6 points below the Groups button,
	/// its keys 44 points square and 8 points in.
	private var firstGroup: XCUICoordinate {
		if screen.isNarrow {
			return screen.point(screen.strip.x + 8 + 22, screen.strip.y + 44 + 6 + 8 + 22)
		}

		return screen.isCompact
			? screen.point(screen.strip.x + 48 + 22, screen.strip.y + 22)
			: screen.point(screen.strip.x + 28 + 19, screen.strip.y + 18)
	}

	/// The strip's fold button, left of its group buttons, or on a closed iPhone Duo the Groups button: a hold on either
	/// goes to the holder behind it rather than to the map.
	private var foldButton: XCUICoordinate {
		if screen.isNarrow {
			return groupsButton
		}

		return screen.isCompact
			? screen.point(screen.strip.x + 22, screen.strip.y + 22)
			: screen.point(screen.strip.x + 12, screen.strip.y + 18)
	}

	/// A closed iPhone Duo's Groups button, 148 by 44 points where the strip stands elsewhere.
	private var groupsButton: XCUICoordinate {
		screen.point(screen.strip.x + 74, screen.strip.y + 22)
	}

	/// Opens a closed iPhone Duo's pad of groups with its Groups button; the strip elsewhere is always open.
	private func openGroups() {
		guard screen.isNarrow else { return }
		groupsButton.tap()
		wait(1)
	}

	/// The centre of the minimap, in the top left corner (mods/yr/chrome/ingame-touch-hud.yaml).
	private var minimapCentre: XCUICoordinate {
		screen.point(screen.minimap.midX, screen.minimap.midY)
	}
}

/// A test of the game that ends the app once the test is over. Left running, the test's game would save itself over
/// the player's autosave, which device-test.sh puts back after the test, the next time the app left the screen
/// (InterruptedGame); terminate() ends the app without that save.
@MainActor
class GameTestCase: XCTestCase {
	let game = XCUIApplication()

	override func tearDown() {
		// XCTest tears a test down on the main thread. The engine writes its logs every five seconds, and the script
		// reads what the test left in them.
		MainActor.assumeIsolated {
			if game.state != .notRunning {
				wait(6)
				game.terminate()
			}
		}

		super.tearDown()
	}
}

/// The skirmish lobby, where M13b's tests of the menus play: the game started with the settings of a test, past the
/// preview's warning and through the main menu. The menus take an iPhone's compact layout there (D-283): the lobby
/// fills its screen, and stands 900 by 600 points in a larger screen's centre.
class LobbyTestCase: GameTestCase {
	/// Where the game lays its UI out (gameArea), read once it has started.
	private(set) var area = CGRect.zero

	/// Where the chrome puts what the test taps, in the game's area.
	private var gameScreen: GameScreen {
		GameScreen(game: game, area: area)
	}

	func openLobby() throws {
		game.launchForTest(with: XCUIApplication.testLayout)
		wait(20)
		area = game.gameArea
		try XCTSkipIf(
			area.isCompactGameArea && area.width < 700,
			"a compact screen under 700 points wide lays the lobby out narrower (D-287), where these tests don't play")

		let menu = MainMenu(screen: gameScreen)
		menu.closePreviewWarning()
		wait(2)
		keepScreen(named: "menu")

		// Skirmish, the menu's second entry, as no game waits (device-test.sh makes sure of it), and then its preview's
		// button, Set up.
		menu.entry(1).tap()
		wait(1)
		menu.button.tap()
		wait(5)
		keepScreen(named: "lobby")
	}

	/// The point at an offset in points from the top left corner of the lobby, which fills an iPhone's game area and
	/// stands 900 by 600 in a larger one's centre.
	func lobby(_ x: CGFloat, _ y: CGFloat) -> XCUICoordinate {
		area.isCompactGameArea ? screen(x, y) : gameScreen.centred(900, 600, x, y)
	}

	/// The point at an offset in points from the top left corner of the lobby's players' list, which stands 20 into
	/// the lobby, and 84 below its top on an iPhone, under its tabs (mods/yr/chrome/lobby.yaml).
	func players(_ x: CGFloat, _ y: CGFloat) -> XCUICoordinate {
		lobby(20 + x, (area.isCompactGameArea ? 84 : 67) + y)
	}

	/// The height of a row of the lobby's players and of a dropdown's list, and of the controls in it: a touch
	/// target's on an iPhone (mods/yr/chrome/lobby-players.yaml, dropdowns.yaml).
	var rowHeight: CGFloat {
		area.isCompactGameArea ? 44 : 25
	}

	/// The point at an offset in points from the top left corner of the game's area.
	func screen(_ x: CGFloat, _ y: CGFloat) -> XCUICoordinate {
		gameScreen.point(x, y)
	}
}

/// M13b's on-screen keyboard (docs/design/touch-input.md): it comes up for a tap on a text field, and not for a field
/// that takes the keyboard's focus by itself, as the skirmish lobby's chat field does when the lobby opens, hidden
/// on an iPhone; a tap elsewhere and the keyboard's return key put it away. iOS draws the keyboard, so XCUITest sees
/// it: iOS's own as a keyboard, and one from another app that the device types with, such as Google's, only as its
/// keys. With a hardware keyboard, as on a simulator with this Mac's keyboard connected, iOS lists its keyboard off
/// the screen while SDL takes text, so the checks follow SDL's text input rather than a keyboard on the screen.
@MainActor
final class KeyboardTests: LobbyTestCase {
	func testKeyboardFollowsTaps() throws {
		try openLobby()
		XCTAssertFalse(keyboardShows(), "the keyboard came up with the lobby, untapped")

		// The local player's name, in the first row of the players' list: its field is 165 points wide and as high as
		// the row, 15 into a row that stands 5 into the list (lobby-players.yaml). The keyboard leaves it in sight, as
		// it comes up from the bottom of the screen.
		let nameField = players(5 + 15 + 82, 5 + rowHeight / 2)
		nameField.tap()
		XCTAssertTrue(keyboardShows(), "a tap on the name field raised no keyboard")
		keepScreen(named: "keyboard")

		// The lobby's top takes no tap there: its title, and on an iPhone its bar past the skirmish lobby's three tabs.
		lobby(460, 32).tap()
		XCTAssertFalse(keyboardShows(), "a tap outside the name field left the keyboard up")

		nameField.tap()
		XCTAssertTrue(keyboardShows(), "a second tap on the name field raised no keyboard")
		keepScreen(named: "keyboard-again")

		// SDL's text field is hidden, so XCUITest can't type into it: the test taps the on-screen keyboard's return
		// key, which iOS lists off the screen with a hardware keyboard.
		let returnKey = shownReturnKey()
		if !returnKey.exists {
			let labels = game.keys.allElementsBoundByIndex.map(\.label)
			XCTFail("the keyboard that shows has no return key the test knows; its keys: \(labels)")
		} else if returnKey.isHittable {
			returnKey.tap()
			XCTAssertFalse(keyboardShows(), "the return key left the keyboard up")
			keepScreen(named: "returned")
		} else if game.frame.intersects(returnKey.frame) {
			XCTFail("the return key is on the screen, but something covers it")
		} else {
			XCTContext.runActivity(named: "No on-screen keyboard, so the return key isn't played") { _ in }
		}
		XCTAssertEqual(game.state, .runningForeground, "the game stopped")
	}

	/// Whether iOS shows a keyboard once it has had the time to bring it up or put it away: its own, or another app's,
	/// of which XCUITest sees the keys but no keyboard.
	private func keyboardShows() -> Bool {
		wait(2)
		return game.keyboards.count > 0 || game.keys.count > 0
	}

	/// The return key of the keyboard that shows: a button of iOS's own keyboard, or a key of another app's.
	private func shownReturnKey() -> XCUIElement {
		let isReturn = NSPredicate(format: "label ==[c] %@", "return")
		let ownReturnKey = game.keyboards.buttons.matching(isReturn).firstMatch
		return ownReturnKey.exists ? ownReturnKey : game.keys.matching(isReturn).firstMatch
	}
}

/// M13b's lists (docs/design/touch-input.md, engine patch 0131): a finger dragged over a list's items scrolls it and
/// chooses nothing, and a tap on an item still chooses it. The test plays the list of the local player's faction
/// dropdown in the lobby, longer than the 154 points that it is given. It drags the list to its end, so the row that
/// it taps is the list's last, wherever the list began. The game draws the list, which XCUITest doesn't see: the
/// screens kept show whether it scrolled and what was chosen.
@MainActor
final class ListTests: LobbyTestCase {
	func testFingerDragsAList() throws {
		try openLobby()

		// The local player's row is the first of the players' list; its faction dropdown is 140 points wide and as high
		// as the row. Its list hangs below it, as wide, with its scroll bar at its right (lobby-players.yaml).
		let dropdownX: CGFloat = 5 + 270
		let listTop = 5 + rowHeight
		players(dropdownX + 70, listTop - rowHeight / 2).tap()
		wait(2)
		keepScreen(named: "list")

		// Three drags of 200 points take the list to its end, from wherever it began: the lobby opens it at the faction
		// chosen last, and on an iPhone, whose rows are 44 points high, the list scrolls 474. Each ends within the
		// lobby, on an iPhone over its tabs.
		let dragStart = players(dropdownX + 50, listTop + 140)
		let dragEnd = players(dropdownX + 50, listTop - 60)
		for _ in 0..<3 {
			dragStart.press(forDuration: 0.1, thenDragTo: dragEnd)
			wait(1)
		}
		wait(1)
		keepScreen(named: "list-dragged")

		// The middle of the last row, which ends 2 points above the bottom of the list's 154: the scroll panel's
		// spacing at its top and bottom.
		players(dropdownX + 50, listTop + 154 - 2 - rowHeight / 2).tap()
		wait(2)
		keepScreen(named: "list-chosen")
		XCTAssertEqual(game.state, .runningForeground, "the game stopped")
	}
}

/// M13d's import of the game's files from the Files app (docs/design/ios-port.md, D-289, D-304), as a player makes it:
/// device-test.sh takes the archives that the import installs out of the game's files, and puts two folders in the
/// Documents of the app that runs the test, where the Files app shows them, a copy of the game's folder and an empty
/// one. The test answers the installer's folder picker with a cancel, the empty folder and then the game's, installs
/// the packages that the installer ticks and starts the game, keeping a screen of each step; device-test.sh then reads
/// install.log and checks each installed archive against the game's own.
@MainActor
final class ImportTests: GameTestCase {
	/// The folders that device-test.sh puts in the Documents of the app that runs the test.
	private static let gameFolder = "YR game files"
	private static let emptyFolder = "YR empty folder"

	/// The folder in which the Files app shows those Documents, among the device's own: the app's name.
	private static let runnerFolder =
		(Bundle.main.object(forInfoDictionaryKey: "CFBundleDisplayName")
			?? Bundle.main.object(forInfoDictionaryKey: "CFBundleName")) as? String ?? ""

	// The installer's windows are the engine's (mods/common-content/content.yaml, InstallFromSourceLogic): boxes 500
	// points wide in the game area's centre, whose buttons are 32 points high and stand 52 above their bottom edge.
	// The first two grow by the height of their header text (ModContentPromptLogic, ModContentInstallerLogic), which
	// yr-content's texts (mods/yr-content/fluent/chrome.ftl) fill with 10 rows, a blank one between two paragraphs
	// among them, and 2 rows of 14 points at this UI scale: a row more or less moves their buttons by 7 points,
	// still on them.
	private static let promptHeight: CGFloat = 140 + 10 * 14
	private static let packagesHeight: CGFloat = 290 + 2 * 14

	/// The window that looks for the game's files, as it lists the sources of which it found none, and the packages
	/// that it installs from the one that it found (InstallFromSourceLogic's ShowList).
	private static let listHeight: CGFloat = 338

	/// Where the game lays its UI out (gameArea), read once it has started.
	private var area = CGRect.zero

	func testImportFromTheFilesApp() {
		// A step that fails leaves the installer where the next one's taps mean nothing.
		continueAfterFailure = false
		XCTAssertFalse(Self.runnerFolder.isEmpty, "the app that runs the test has no name for the Files app to show")
		game.launchForTest(with: XCUIApplication.testLayout)
		wait(15)
		area = game.gameArea
		keepScreen(named: "prompt")

		// The prompt for the game's files: its Advanced Install opens the list of packages, whose Detect Disc or
		// Installation asks for the game's folder.
		installerButton(x: 30, width: 140, windowHeight: Self.promptHeight).tap()
		wait(2)
		keepScreen(named: "packages")
		installerButton(x: 30, width: 200, windowHeight: Self.packagesHeight).tap()

		// A cancel, and then a folder without the game, each leave the list of sources of which the installer found
		// none, whose Retry asks again.
		answerPicker(opening: nil, step: "cancel")
		keepScreen(named: "cancelled")
		installerButton(x: 30, width: 110, windowHeight: Self.listHeight).tap()
		answerPicker(opening: Self.emptyFolder, step: "empty")
		keepScreen(named: "not-found")
		installerButton(x: 30, width: 110, windowHeight: Self.listHeight).tap()

		// The game's folder: the installer lists what it installs from it, the packages that the game needs ticked,
		// and its Continue installs them. Done, it closes, back to the list of packages, whose Back leads to the
		// prompt again, where the button that quit without the game's files now starts the game.
		answerPicker(opening: Self.gameFolder, step: "game")
		keepScreen(named: "found")
		installerButton(x: 30, width: 110, windowHeight: Self.listHeight).tap()
		wait(10)
		keepScreen(named: "installing")
		wait(120)
		keepScreen(named: "installed")
		installerButton(x: 360, width: 110, windowHeight: Self.packagesHeight).tap()
		wait(2)
		keepScreen(named: "prompt-again")
		installerButton(x: 360, width: 110, windowHeight: Self.promptHeight).tap()
		wait(20)
		keepScreen(named: "started")
		XCTAssertEqual(game.state, .runningForeground, "the game ended as it started with the files that it installed")
	}

	/// The centre of the button so many points from the left edge of one of the installer's windows of this height.
	private func installerButton(x: CGFloat, width: CGFloat, windowHeight: CGFloat) -> XCUICoordinate {
		GameScreen(game: game, area: area).centred(500, windowHeight, x + width / 2, windowHeight - 52 + 16)
	}

	/// Answers the Files app's folder picker, which iOS shows over the installer and XCUITest sees: cancels it, or
	/// opens the named folder of the app that runs the test, from wherever the picker starts.
	private func answerPicker(opening folder: String?, step: String) {
		let cancel = game.buttons["Cancel"].firstMatch
		let shown = cancel.waitForExistence(timeout: 30)
		keepScreen(named: "picker-\(step)")
		XCTAssertTrue(shown, "no folder picker showed")
		guard let folder else {
			cancel.tap()
			wait(3)
			return
		}

		openStorage()
		open(Self.runnerFolder)
		open(folder)
		keepScreen(named: "picked-\(step)")
		tap(game.buttons["Open"].firstMatch)
		wait(5)
	}

	/// Opens the device's own storage among the picker's places: in its sidebar where the screen is wide, as on an
	/// iPad or a Max iPhone in landscape, whose first screenful may not reach it, or under Browse where it is narrow.
	private func openStorage() {
		let storage = UIDevice.current.userInterfaceIdiom == .pad ? "On My iPad" : "On My iPhone"
		let places = game.collectionViews["Browse View"]
		if !places.waitForExistence(timeout: 5) {
			tap(game.buttons["Browse"].firstMatch)
		}
		tap(reveal(places.cells[storage], in: places))
	}

	/// Opens a folder that the picker shows, which may sort below the first screenful of the folder that it shows.
	private func open(_ name: String) {
		let files = game.collectionViews["File View"]
		tap(reveal(files.cells.matching(NSPredicate(format: "label BEGINSWITH %@", name)).firstMatch, in: files))
	}

	/// The most half screenfuls that a list of the picker's scrolls to show what the test opens in it.
	private static let mostScrolls = 8

	/// Scrolls a list of the picker's half its height at a time until it shows the element. Each drag holds still
	/// at its end, so that the list stops there: one that coasted on could carry the element past the screen.
	private func reveal(_ element: XCUIElement, in list: XCUIElement) -> XCUIElement {
		var scrolls = 0
		while !(element.waitForExistence(timeout: 2) && element.isHittable) && scrolls < Self.mostScrolls {
			list.coordinate(withNormalizedOffset: CGVector(dx: 0.75, dy: 0.8)).press(
				forDuration: 0.1, thenDragTo: list.coordinate(withNormalizedOffset: CGVector(dx: 0.75, dy: 0.3)),
				withVelocity: .slow, thenHoldForDuration: 0.5)
			scrolls += 1
		}
		return element
	}

	/// Taps what the folder picker shows, once it shows it, or keeps the screen where it doesn't.
	private func tap(_ element: XCUIElement) {
		guard element.waitForExistence(timeout: 10) else {
			keepScreen(named: "missing")
			XCTFail("the folder picker shows no \(element)")
			return
		}
		element.tap()
	}
}

/// The frame rate and memory of a skirmish of four AIs on the device (D-260): the renderers' benchmark map,
/// perf-skirmish, played to its end in the engine's benchmark mode at the device's own settings. The game quits at its
/// end, after 12 minutes, and device-test.sh copies the logs back and sums them up with tools/perf/device_summary.py.
@MainActor
final class PerformanceTests: GameTestCase {
	/// The game ends at tick 18000, at 25 ticks a second: on a device that keeps up, 12 minutes after the map has
	/// loaded.
	private static let longestRun: TimeInterval = 25 * 60

	func testSkirmishOfFourAIs() throws {
		// device-test.sh names the run, so that its logs are its own: the engine writes its series only at the game's
		// end.
		let prefix = try XCTUnwrap(
			ProcessInfo.processInfo.environment["YR_BENCHMARK_PREFIX"], "device-test.sh names the run")
		let started = Date()
		game.launchForTest(with: ["Launch.Map=perf-skirmish", "Launch.Benchmark=\(prefix)"])

		// A screen in each window that the summary reads: the early game, the mid-game and the late game.
		for (name, minutes) in [("early-game", 2.0), ("mid-game", 7.0), ("late-game", 11.0)] {
			wait(max(0, started.addingTimeInterval(minutes * 60).timeIntervalSinceNow))
			XCTAssertEqual(game.state, .runningForeground, "the game stopped before the \(name)")
			keepScreen(named: name)
		}

		let left = started.addingTimeInterval(Self.longestRun).timeIntervalSinceNow
		XCTAssertTrue(game.wait(for: .notRunning, timeout: left), "the game hadn't ended after 25 minutes")
	}
}

/// M13a's life cycle on the device (docs/design/ios-port.md, "The app's life cycle"): a skirmish of four AIs,
/// perf-skirmish, spends ten minutes in the background and goes on once the app is back, which the run's log shows by
/// its ticks; then, sent to the background again and ended there, as iOS ends a suspended app, the game is continued
/// from its autosave by the next start's main menu, and a screen every ten seconds shows how long the restore of its
/// minutes takes.
@MainActor
final class LifecycleTests: GameTestCase {
	private static let timeAway: TimeInterval = 10 * 60

	func testLongTimeAwayAndRestore() throws {
		// device-test.sh names the run, so that its log is its own.
		let prefix = try XCTUnwrap(
			ProcessInfo.processInfo.environment["YR_BENCHMARK_PREFIX"], "device-test.sh names the run")
		game.launchForTest(with: ["Launch.Map=perf-skirmish", "Launch.Benchmark=\(prefix)"])
		// The map loads in under a minute, and the AIs play for three.
		wait(4 * 60)
		keepScreen(named: "before-away")

		XCUIDevice.shared.press(.home)
		wait(Self.timeAway)
		XCTAssertNotEqual(game.state, .notRunning, "iOS ended the app in the background")
		game.activate()
		wait(60)
		keepScreen(named: "back")

		// iOS ends a suspended app without telling it: the second time away ends with the app's end, once the
		// autosave is written.
		XCUIDevice.shared.press(.home)
		wait(15)
		game.terminate()

		// The next start opens on the main menu, whose first entry, Continue, chosen as the menu opens, offers the
		// autosave, and the preview's button loads it (D-294). The restore ends as the game opens on its in-game menu:
		// the screens, named by the seconds since the launch, show when.
		let launched = Date()
		game.launchForTest(with: XCUIApplication.testLayout)
		wait(20)
		let menu = MainMenu(screen: GameScreen(game: game, area: game.gameArea))
		menu.closePreviewWarning()
		wait(2)
		keepScreen(named: "menu")
		menu.button.tap()
		while Date().timeIntervalSince(launched) < 4 * 60 {
			wait(10)
			keepScreen(named: "restore-\(Int(Date().timeIntervalSince(launched)))s")
		}
		XCTAssertEqual(game.state, .runningForeground, "the game stopped during the restore")
	}
}

/// A short skirmish by touch alone (D-261): on the touch-skirmish test map the player deploys the MCV, builds a power
/// plant and barracks from the build bar, trains soldiers, leaves the app for half a minute and comes back, then sends
/// the soldiers against the enemy's reactor until the game declares the victory. The map's script judges each step by
/// what the game shows and writes its verdicts to lua.log, which device-test.sh reads; the test keeps the screens. Its
/// points on the map are the script's cells, at 30 * (dx - dy) points across and 15 * (dx + dy) down from the centre
/// cell, which the camera shows 90 points above the screen's centre, so that the points fit between the HUD's top
/// and its build bar.
@MainActor
final class SkirmishTests: GameTestCase {
	/// Where the game lays its UI out (gameArea), read once it has started.
	private var area = CGRect.zero

	/// Where the chrome puts what the test taps, in the game's area.
	private var screen: GameScreen {
		GameScreen(game: game, area: area)
	}

	/// How far right of the centre cell the test's points reach: the box's first corner.
	private static let rightmostPoint: CGFloat = 290

	/// How far above and below the centre cell they reach: the enemy's reactor, and the box's first corner.
	private static let topPoint: CGFloat = -60
	private static let bottomPoint: CGFloat = 175

	/// How far above the screen's centre the camera shows the centre cell (touch-skirmish.lua).
	private static let centreAboveScreen: CGFloat = 90

	func testSkirmishByTouch() throws {
		game.launchForTest(with: ["Launch.Map=touch-skirmish"] + XCUIApplication.testLayout)
		wait(20)
		area = game.gameArea
		// The points clear the HUD's strip at the top, its build bar at the bottom and its command column at the right
		// on an iPhone Pro Max and on an iPad, not on a smaller screen, such as a closed iPhone Duo's or an iPhone 18
		// Pro's.
		let centre = CGPoint(x: game.frame.width / 2, y: game.frame.height / 2 - Self.centreAboveScreen)
		try XCTSkipIf(
			centre.x + Self.rightmostPoint > screen.barRight
				|| centre.y + Self.topPoint < screen.stripBottom
				|| centre.y + Self.bottomPoint > screen.barTopOnScreen,
			"the skirmish's points don't fit between the HUD's parts on a game area "
				+ "\(Int(area.width)) by \(Int(area.height)) points")
		keepScreen(named: "start")

		// deploy: a tap selects the MCV, at the centre cell, and a tap on it once it is selected deploys it.
		cell(0, 0).tap()
		wait(1)
		cell(0, 0).tap()
		wait(6)
		keepScreen(named: "deploy")

		// power-plant and barracks: the build bar's first and second buildings, each placed right of the yard.
		build(column: 0, at: cell(180, 0), named: "power-plant")
		build(column: 1, at: cell(90, 105), named: "barracks")

		// soldiers: a tap selects the barracks and a tap on open ground sets their rally point; the infantry tab's
		// first icon, tapped once for each soldier, trains them, and they gather at the rally point.
		cell(90, 105).tap()
		wait(1)
		cell(210, 135).tap()
		wait(1)
		screen.choose(.infantry)
		for _ in 1...5 {
			screen.buildIcon(column: 0).tap()
			wait(0.5)
		}
		wait(25)
		keepScreen(named: "soldiers")

		// The app leaves the screen for half a minute, as for a call, and the game goes on where it was once it is
		// back.
		XCUIDevice.shared.press(.home)
		wait(30)
		game.activate()
		// A device takes seconds to bring the app back and turn its screen to landscape again: five on an iPhone 17
		// Pro Max, where a check after a fixed wait of five found the app still in the background.
		XCTAssertTrue(game.wait(for: .runningForeground, timeout: 30), "the game didn't come back from the background")
		wait(5)
		keepScreen(named: "returned")

		// victory: one finger's box around the rally point selects the soldiers, and a tap on the enemy's reactor sends
		// them against it. The box starts at its bottom right, on open ground.
		cell(Self.rightmostPoint, Self.bottomPoint).press(forDuration: 0.1, thenDragTo: cell(130, 95))
		wait(1)
		cell(240, Self.topPoint).tap()
		wait(40)
		keepScreen(named: "victory")
		XCTAssertEqual(game.state, .runningForeground, "the game stopped")
	}

	/// The point at an offset in points from the centre cell.
	private func cell(_ x: CGFloat, _ y: CGFloat) -> XCUICoordinate {
		screen.map(x, y - Self.centreAboveScreen)
	}

	/// Builds the building in this column of the build bar's cards and places it at the spot: a tap on its card starts
	/// it, in a few seconds on the test map; a tap once it is ready shows its outline, a tap on the ground moves the
	/// outline's lowest cell there, and the check mark below the outline places it.
	private func build(column: Int, at spot: XCUICoordinate, named name: String) {
		screen.buildIcon(column: column).tap()
		wait(6)
		screen.buildIcon(column: column).tap()
		wait(1)
		spot.tap()
		wait(1)
		screen.placingConfirm(under: spot).tap()
		wait(3)
		keepScreen(named: name)
	}
}

extension CGRect {
	/// Whether a game area this size takes an iPhone's compact layout: one under 600 points high (D-279).
	var isCompactGameArea: Bool {
		height < 600
	}
}

extension XCUIApplication {
	/// The game view's accessibility element, which covers where the game lays its UI out: its view's safe area
	/// (docs/design/adaptive-ui.md, D-285). The gestures that XCUITest makes at an element's centre go to it, not to
	/// the window: XCUITest finds no point of a window that the element covers to touch.
	@MainActor
	var gameElement: XCUIElement {
		let element = descendants(matching: .any)["game"].firstMatch
		XCTAssertTrue(element.waitForExistence(timeout: 5), "the game's view shows no accessibility element")
		return element
	}

	/// Where the game lays its UI out, in points from the app's top left corner.
	@MainActor
	var gameArea: CGRect {
		gameElement.frame.offsetBy(dx: -frame.minX, dy: -frame.minY)
	}

	/// The settings at which the touch, lobby and skirmish tests find their points: the first zoom, at a UI scale of 1.
	static let testLayout = ["Graphics.ViewportDistance=Native", "Graphics.UIScale=1"]

	/// Launches the game in landscape with these settings and past the engine's prompts. The engine saves the settings
	/// that launch arguments change: device-test.sh keeps the app's settings aside for the run and puts them back after
	/// it.
	@MainActor
	func launchForTest(with settings: [String]) {
		launchArguments = (settings + [
			"Game.IntroductionPromptVersion=1",
			"Debug.SystemInformationVersionPrompt=6",
			"Debug.SendSystemInformation=False",
		]).map { "--app-arg=\($0)" }
		XCUIDevice.shared.orientation = .landscapeLeft
		launch()
	}
}

/// Where the game's chrome puts what the tests tap, in its game area at a UI scale of 1: the touch HUD
/// (mods/yr/chrome/ingame-touch-hud.yaml, touch.yaml), whose build bar runs along the bottom. An iPhone folds the
/// production tabs behind one button.
@MainActor
struct GameScreen {
	/// The production tabs, in their order.
	enum ProductionTab: Int {
		case building, support, infantry, vehicle, aircraft, naval
	}

	let game: XCUIApplication

	/// Where the game lays its UI out (XCUIApplication.gameArea).
	let area: CGRect

	/// Whether the game lays its chrome out for an iPhone: a game area under 600 points high (D-279).
	var isCompact: Bool {
		area.isCompactGameArea
	}

	/// Whether the screen is a closed iPhone Duo's too: compact, and under 700 points wide.
	var isNarrow: Bool {
		isCompact && area.width < 700
	}

	/// The HUD's margin from the game area's edges.
	private var margin: CGFloat {
		isNarrow ? 12 : isCompact ? 10 : 16
	}

	/// The minimap's frame, in the game area's top left corner.
	var minimap: CGRect {
		CGRect(
			x: margin, y: margin, width: isNarrow ? 124 : isCompact ? 148 : 240, height: isNarrow ? 86 : isCompact ? 108 : 170)
	}

	/// The control groups' strip's top left corner, right of the minimap at the top. A closed iPhone Duo shows its
	/// Groups button there instead, as high as an iPhone's strip, which opens the groups in a pad below it (D-300).
	var strip: CGPoint {
		isNarrow ? CGPoint(x: 144, y: 12) : isCompact ? CGPoint(x: 164, y: 10) : CGPoint(x: 264, y: 16)
	}

	/// The strip's bottom, or the Groups button's, from the app's top, with a few points to spare: the world below
	/// it is clear.
	var stripBottom: CGFloat {
		area.minY + strip.y + (isCompact ? 44 : 36) + 6
	}

	/// The build bar's top, from the app's top: the world above it is clear.
	var barTopOnScreen: CGFloat {
		area.minY + barTop
	}

	/// The build bar's right end, from the app's left, left of the command column.
	var barRight: CGFloat {
		area.maxX - (isNarrow ? 74 : isCompact ? 70 : 86) + margin
	}

	/// The point at an offset in points from the centre of the screen, where the map's centre cell is: the world's
	/// view fills the screen, under what covers its edges too (D-285).
	func map(_ x: CGFloat, _ y: CGFloat) -> XCUICoordinate {
		game.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.5)).withOffset(CGVector(dx: x, dy: y))
	}

	/// The point at an offset in points from the top left corner of the game's area.
	func point(_ x: CGFloat, _ y: CGFloat) -> XCUICoordinate {
		game.coordinate(withNormalizedOffset: .zero).withOffset(CGVector(dx: area.minX + x, dy: area.minY + y))
	}

	/// The point at an offset in points from the top left corner of a box of this size in the game area's centre.
	func centred(_ width: CGFloat, _ height: CGFloat, _ x: CGFloat, _ y: CGFloat) -> XCUICoordinate {
		point((area.width - width) / 2 + x, (area.height - height) / 2 + y)
	}

	/// The check mark that places a building whose outline's lowest cell has its middle at this point
	/// (docs/design/ios-layouts.md, "Placing by drag, then confirm"): the X and the check mark, 44 points square and 8
	/// apart, hang 8 below the outline's lowest point, the cell's foot 15 below its middle, centred under it
	/// (mods/yr/chrome/touch.yaml).
	func placingConfirm(under cellMiddle: XCUICoordinate) -> XCUICoordinate {
		cellMiddle.withOffset(CGVector(dx: 8 / 2 + 44 / 2, dy: 15 + 8 + 44 / 2))
	}

	/// A card in the build bar's row, by its column: 60 by 48 points with 4 between, the first 60 points right of the
	/// bar's left end on an iPhone, past the tabs' button, and 324 on an iPad, past the six tabs.
	func buildIcon(column: Int) -> XCUICoordinate {
		point(margin + (isCompact ? 60 : 324) + 30 + CGFloat(column) * 64, barTop + barHeight / 2)
	}

	/// Shows a production tab's cards. An iPad's six tabs stand in the bar, 48 points square with 4 between; an
	/// iPhone's fold behind a button of 44 at the bar's left end, which opens them three by two 100 points above the
	/// bar's top, and choosing one folds them again.
	func choose(_ tab: ProductionTab) {
		if isCompact {
			point(margin + 8 + 22, barTop + barHeight / 2).tap()
			Thread.sleep(forTimeInterval: 1)
			let column = CGFloat(tab.rawValue % 3)
			let row = CGFloat(tab.rawValue / 3)
			point(margin + 8 + column * 48 + 22, barTop - 100 + row * 48 + 22).tap()
		} else {
			point(margin + 8 + CGFloat(tab.rawValue) * 52 + 24, barTop + barHeight / 2).tap()
		}

		Thread.sleep(forTimeInterval: 1)
	}

	/// The build bar's height: 80 points on an iPhone, 76 on a closed iPhone Duo, 104 on an iPad.
	private var barHeight: CGFloat {
		isNarrow ? 76 : isCompact ? 80 : 104
	}

	/// The build bar's top, in the game area.
	private var barTop: CGFloat {
		area.height - margin - barHeight
	}
}

/// Main menu 2 as the touch layout lays it out at a UI scale of 1 (mods/yr/chrome/mainmenu.yaml,
/// docs/design/ios-layouts.md, "Main menu 2"): the list of entries at the left, and the chosen entry's preview at the
/// right, whose button stands at the preview's bottom right beside its text, or under the text and as wide as it where
/// standing beside it would leave the text less than 240 points.
@MainActor
struct MainMenu {
	/// Where the chrome puts the list, its entries, the preview and its button, by the screen's class.
	private struct Layout {
		let listLeft, listTop, listWidth, entriesTop, entryHeight: CGFloat
		let previewLeft, previewRightInset, previewBottomInset, margin: CGFloat
		let buttonWidth, buttonHeight: CGFloat
	}

	let screen: GameScreen

	/// An iPad's and an open iPhone Duo's layout, 40 in from the game area's edges; or an iPhone's, the list at its
	/// left edge and the preview 18 in from the others and from the list, of which a closed iPhone Duo's, under 700
	/// points wide, takes points off.
	private var layout: Layout {
		guard screen.isCompact else {
			return Layout(
				listLeft: 40, listTop: 40, listWidth: 320, entriesTop: 68, entryHeight: 56, previewLeft: 400,
				previewRightInset: 40, previewBottomInset: 40, margin: 32, buttonWidth: 200, buttonHeight: 56)
		}

		let narrow: CGFloat = screen.area.width < 700 ? 1 : 0
		return Layout(
			listLeft: 0, listTop: 18 - 6 * narrow, listWidth: 280 - 80 * narrow, entriesTop: 46 - 6 * narrow,
			entryHeight: 52 - 4 * narrow, previewLeft: 298 - 86 * narrow, previewRightInset: 18 - 6 * narrow,
			previewBottomInset: 18 - 6 * narrow, margin: 24 - 8 * narrow, buttonWidth: 170, buttonHeight: 52 - 8 * narrow)
	}

	/// Closes the warning that a build which isn't a development one shows over the menu at each start, that it is a
	/// preview (mods/yr/chrome/mainmenu-prerelease-notification.yaml): its button is at the bottom right of a box 520
	/// points wide, 195 high or on an iPhone 214, where the button is 44 high.
	func closePreviewWarning() {
		if screen.isCompact {
			screen.centred(520, 214, 380 + 60, 160 + 22).tap()
		} else {
			screen.centred(520, 195, 380 + 60, 150 + 12).tap()
		}
	}

	/// The middle of the entry at this place in the list, from 0: Continue while a game waits, then Campaign, Skirmish,
	/// Load game, Settings and Extras, 4 points apart.
	func entry(_ index: Int) -> XCUICoordinate {
		let layout = layout
		return screen.point(
			layout.listLeft + layout.listWidth / 2,
			layout.listTop + layout.entriesTop + CGFloat(index) * (layout.entryHeight + 4) + layout.entryHeight / 2)
	}

	/// The middle of the preview's button, which does what the chosen entry offers. Its foot is as far above the
	/// preview's foot as the text starts in from the preview's left edge; beside the text, 16 points from it, it ends as
	/// far in from the preview's right edge.
	var button: XCUICoordinate {
		let layout = layout
		let previewRight = screen.area.width - layout.previewRightInset
		let textWidth = previewRight - layout.previewLeft - 2 * layout.margin
		let middleY = screen.area.height - layout.previewBottomInset - layout.margin - layout.buttonHeight / 2
		return textWidth - layout.buttonWidth - 16 >= 240
			? screen.point(previewRight - layout.margin - layout.buttonWidth / 2, middleY)
			: screen.point(layout.previewLeft + layout.margin + textWidth / 2, middleY)
	}
}

extension XCTestCase {
	/// Gives the game the time that what it was given takes to show: nothing in its view, which Metal draws, can say.
	func wait(_ seconds: TimeInterval) {
		Thread.sleep(forTimeInterval: seconds)
	}

	/// Keeps the screen as it is now among the test's results, where device-test.sh finds it by its name.
	@MainActor
	func keepScreen(named name: String) {
		let attachment = XCTAttachment(
			uniformTypeIdentifier: "public.png", name: name, payload: XCUIScreen.main.screenshot().pngRepresentation)
		attachment.lifetime = .keepAlways
		add(attachment)
	}
}
