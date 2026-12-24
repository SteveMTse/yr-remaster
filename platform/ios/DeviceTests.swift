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

	/// The game's height in points under which its chrome takes an iPhone's compact layout (D-279).
	private static let compactHeight: CGFloat = 600

	private let game = XCUIApplication()

	/// Where the game draws (gameArea), read once it has started.
	private var area = CGRect.zero

	/// Whether the game lays its chrome out for an iPhone, with the sidebar in a drawer that a tap on its tab opens.
	private var isCompact: Bool {
		area.height < Self.compactHeight
	}

	func testEveryGesture() {
		// The engine saves the settings that launch arguments change: device-test.sh keeps the app's settings
		// aside for the run and puts them back after it.
		game.launchArguments = [
			"Launch.Map=touch",
			"Graphics.ViewportDistance=Native",
			"Graphics.UIScale=1",
			"Game.IntroductionPromptVersion=1",
			"Debug.SystemInformationVersionPrompt=6",
			"Debug.SendSystemInformation=False",
		].map { "--app-arg=\($0)" }
		XCUIDevice.shared.orientation = .landscapeLeft
		game.launch()
		wait(20)
		area = game.gameArea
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

		// box: one finger dragged around both tanks, the first where the tap sent it, selects them, and a tap sends
		// them. The drag starts at the box's right, on open ground: its left is under an iPhone's command column.
		map(-110, -100).press(forDuration: 0.1, thenDragTo: map(-340, 45))
		wait(1)
		map(-60, -90).tap()
		wait(10)
		keepScreen(named: "box")

		// strip and deselect: a hold on the strip's first button makes the tanks its group; a two-finger tap, at
		// the centre of the game's area, deselects them, so the tap on open ground that follows sends nothing; a tap
		// on the button selects the group again, and a tap on open ground sends it.
		firstGroup.press(forDuration: 1)
		wait(1)
		game.gameElement.twoFingerTap()
		wait(1)
		map(60, 30).tap()
		// Long enough for a tank that the two-finger tap left selected to reach the ground tapped.
		wait(10)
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
		// seconds after the view has moved before it looks at the group. On an iPhone the minimap is in the
		// sidebar's drawer, which a tap on its tab opens.
		if isCompact {
			drawerTab(whileOpen: false).tap()
			wait(1)
			keepScreen(named: "drawer-open")
		}
		minimapCentre.tap()
		wait(7)
		keepScreen(named: "minimap")

		// placement: by now the script has moved the view beside the base. A tap on the sidebar's first build icon
		// builds it, in a few seconds on the test map; a tap on the icon once it is ready starts its placement,
		// which closes an iPhone's drawer, and a tap on the ground places it there, where the drawer was.
		firstBuildIcon.tap()
		wait(6)
		firstBuildIcon.tap()
		wait(1)
		keepScreen(named: "placing")
		map(60, 0).tap()
		wait(2)
		keepScreen(named: "placement")

		// A tap on the first build icon starts its production again, and a hold puts it on hold.
		if isCompact {
			drawerTab(whileOpen: false).tap()
			wait(1)
		}
		firstBuildIcon.tap()
		wait(1)
		firstBuildIcon.press(forDuration: 1)
		wait(1)
		keepScreen(named: "production-held")
		XCTAssertEqual(game.state, .runningForeground, "the game stopped during the gestures")
		// The engine writes its logs to disk every five seconds, and the run ends the game.
		wait(6)

		// Fingers spread apart zoom in. XCUITest pinches at the centre of the game's area, which an iPhone's drawer,
		// open since the hold, covers: the drawer closes first.
		if isCompact {
			drawerTab(whileOpen: true).tap()
			wait(1)
		}
		game.gameElement.pinch(withScale: 2, velocity: 1)
		wait(2)
		keepScreen(named: "pinched")
	}

	/// The strip's button of group 1, at the top left beside the support powers' column (mods/yr/chrome/touch.yaml):
	/// on an iPhone right of the command column, with buttons of 44 points.
	private var firstGroup: XCUICoordinate {
		isCompact ? screen(124 + 48 + 22, 10 + 22) : screen(80 + 28 + 19, 10 + 18)
	}

	/// The strip's fold button, left of its group buttons.
	private var foldButton: XCUICoordinate {
		isCompact ? screen(124 + 22, 10 + 22) : screen(80 + 12, 10 + 18)
	}

	/// The centre of the minimap, in the top right corner of the sidebar's top part
	/// (mods/yr/chrome/ingame-player.yaml): 219 to 17 points from the part's right edge, 49 to 206 from the top. In an
	/// iPhone's drawer, 468 points wide, the part stands left of the production.
	private var minimapCentre: XCUICoordinate {
		fromRight(isCompact ? 234 + 118 : 118, 127)
	}

	/// The first icon of the sidebar's production palette, 210 points from the right edge and 2 below the top of the
	/// production, 60 by 48. The production stands 275 points from the top, or 30 in an iPhone's drawer.
	private var firstBuildIcon: XCUICoordinate {
		fromRight(210 - 30, (isCompact ? 30 : 275) + 2 + 24)
	}

	/// The tab of an iPhone's drawer, in the middle of the rail at the right edge while the drawer is closed and at the
	/// drawer's left edge while it is open (SidebarDrawerLogic).
	private func drawerTab(whileOpen open: Bool) -> XCUICoordinate {
		fromRight((open ? 468 : 0) + 22, area.height / 2)
	}

	/// The point at an offset in points from the centre of the game's area, where the map's centre cell is.
	private func map(_ x: CGFloat, _ y: CGFloat) -> XCUICoordinate {
		screen(area.width / 2 + x, area.height / 2 + y)
	}

	/// The point at an offset in points from the top left corner of the game's area.
	private func screen(_ x: CGFloat, _ y: CGFloat) -> XCUICoordinate {
		game.coordinate(withNormalizedOffset: .zero).withOffset(CGVector(dx: area.minX + x, dy: area.minY + y))
	}

	/// The point at points left of the game area's right edge and below its top.
	private func fromRight(_ x: CGFloat, _ y: CGFloat) -> XCUICoordinate {
		screen(area.width - x, y)
	}

	/// Gives the game the time that what it was given takes to show: nothing in its view, which Metal draws, can say.
	private func wait(_ seconds: TimeInterval) {
		Thread.sleep(forTimeInterval: seconds)
	}
}

/// The skirmish lobby, where M13b's tests of the menus play: the game started with the settings of a test, past the
/// preview's warning and through the main menu. The lobby needs a screen of 900 by 600 points, which an iPhone's is
/// not until M13c fits the lobby to it, so on an iPhone these tests skip themselves.
@MainActor
class LobbyTestCase: XCTestCase {
	let game = XCUIApplication()

	/// Where the game draws (gameArea), read once it has started.
	private(set) var area = CGRect.zero

	func openLobby() throws {
		game.launchArguments = [
			"Graphics.ViewportDistance=Native",
			"Graphics.UIScale=1",
			"Game.IntroductionPromptVersion=1",
			"Debug.SystemInformationVersionPrompt=6",
			"Debug.SendSystemInformation=False",
		].map { "--app-arg=\($0)" }
		XCUIDevice.shared.orientation = .landscapeLeft
		game.launch()
		wait(20)
		area = game.gameArea
		try XCTSkipIf(area.width < 900 || area.height < 600, "the skirmish lobby doesn't fit this screen")

		// A build that isn't a development one warns that it is a preview at each start (mods/ra2/chrome/
		// mainmenu-prerelease-notification.yaml): its button is 520 by 195 points' bottom right.
		centred(520, 195, 380 + 60, 150 + 12).tap()
		wait(2)
		keepScreen(named: "menu")

		// The main menu's singleplayer button, and in its place then the skirmish button (common's mainmenu.yaml).
		let menuButton = screen(13 + (area.width - 522) / 4, area.height / 2 - 85)
		menuButton.tap()
		wait(2)
		menuButton.tap()
		wait(5)
		keepScreen(named: "lobby")
	}

	/// The point at an offset in points from the top left corner of the lobby, 900 by 600 in the game area's centre.
	func lobby(_ x: CGFloat, _ y: CGFloat) -> XCUICoordinate {
		centred(900, 600, x, y)
	}

	/// The point at an offset in points from the top left corner of the game's area.
	func screen(_ x: CGFloat, _ y: CGFloat) -> XCUICoordinate {
		game.coordinate(withNormalizedOffset: .zero).withOffset(CGVector(dx: area.minX + x, dy: area.minY + y))
	}

	func wait(_ seconds: TimeInterval) {
		Thread.sleep(forTimeInterval: seconds)
	}

	/// The point at an offset in points from the top left corner of a box of this size in the game area's centre.
	private func centred(_ width: CGFloat, _ height: CGFloat, _ x: CGFloat, _ y: CGFloat) -> XCUICoordinate {
		screen((area.width - width) / 2 + x, (area.height - height) / 2 + y)
	}
}

/// M13b's on-screen keyboard (docs/design/touch-input.md): it comes up for a tap on a text field, and not for a field
/// that takes the keyboard's focus by itself, as the skirmish lobby's chat field does when the lobby opens; a tap
/// elsewhere and the keyboard's return key put it away. iOS draws the keyboard, so XCUITest sees it; on a simulator
/// with this Mac's keyboard connected iOS shows none, and XCUITest sees only that SDL takes text.
@MainActor
final class KeyboardTests: LobbyTestCase {
	func testKeyboardFollowsTaps() throws {
		try openLobby()
		XCTAssertFalse(keyboardShows(), "the keyboard came up with the lobby, untapped")

		// The lobby's chat field, at its bottom left (common's lobby.yaml).
		let chatField = lobby(20 + 55 + 272, 321 + 234 + 12)
		chatField.tap()
		XCTAssertTrue(keyboardShows(), "a tap on the chat field raised no keyboard")
		keepScreen(named: "keyboard")

		// The view moves up while the keyboard shows; this corner of the screen stays clear of the lobby.
		screen(100, 100).tap()
		XCTAssertFalse(keyboardShows(), "a tap outside the chat field left the keyboard up")

		chatField.tap()
		XCTAssertTrue(keyboardShows(), "a second tap on the chat field raised no keyboard")
		keepScreen(named: "keyboard-again")

		// SDL's text field is hidden, so XCUITest can't type into it: the test taps the on-screen keyboard's return
		// key, which a simulator with this Mac's keyboard connected lists but doesn't show.
		let returnKey = game.keyboards.buttons.matching(NSPredicate(format: "label ==[c] %@", "return")).firstMatch
		if returnKey.exists && returnKey.isHittable {
			returnKey.tap()
			XCTAssertFalse(keyboardShows(), "the return key left the keyboard up")
			keepScreen(named: "returned")
		} else {
			XCTContext.runActivity(named: "No on-screen keyboard, so the return key isn't played") { _ in }
		}
		XCTAssertEqual(game.state, .runningForeground, "the game stopped")
	}

	/// Whether iOS shows its keyboard once it has had the time to bring it up or put it away.
	private func keyboardShows() -> Bool {
		wait(2)
		return game.keyboards.count > 0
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

		// The local player's row is the first of the players' list; its faction dropdown is 140 by 25 points. Its list
		// hangs below it, as wide, with its scroll bar at its right (common's lobby.yaml and lobby-players.yaml).
		let dropdownX: CGFloat = 20 + 5 + 270
		let listTop: CGFloat = 67 + 5 + 25
		lobby(dropdownX + 70, listTop - 12).tap()
		wait(2)
		keepScreen(named: "list")

		// Two drags of 200 points take the list to its end, from wherever it began: the lobby opens it at the faction
		// chosen last. Each ends within the lobby, which every screen that the lobby fits has room for.
		let dragStart = lobby(dropdownX + 50, listTop + 140)
		let dragEnd = lobby(dropdownX + 50, listTop - 60)
		for _ in 0..<2 {
			dragStart.press(forDuration: 0.1, thenDragTo: dragEnd)
			wait(1)
		}
		wait(1)
		keepScreen(named: "list-dragged")

		// The middle of the last row, 25 points high, which ends 2 points above the bottom of the list's 154: the
		// scroll panel's spacing at its top and bottom.
		lobby(dropdownX + 50, listTop + 154 - 2 - 12).tap()
		wait(2)
		keepScreen(named: "list-chosen")
		XCTAssertEqual(game.state, .runningForeground, "the game stopped")
	}
}

extension XCUIApplication {
	/// The game view's accessibility element, which covers just where the game draws: its view's safe area, around
	/// which it draws black (docs/design/adaptive-ui.md, D-278). The gestures that XCUITest makes at an element's
	/// centre go to it, not to the window: XCUITest finds no point of a window that the element covers to touch.
	@MainActor
	var gameElement: XCUIElement {
		let element = descendants(matching: .any)["game"].firstMatch
		XCTAssertTrue(element.waitForExistence(timeout: 5), "the game's view shows no accessibility element")
		return element
	}

	/// Where the game draws, in points from the app's top left corner.
	@MainActor
	var gameArea: CGRect {
		gameElement.frame.offsetBy(dx: -frame.minX, dy: -frame.minY)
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
