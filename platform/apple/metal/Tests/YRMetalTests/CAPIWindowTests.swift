import CYRMetal
import Testing

@testable import YRMetal

// The window's safe area and insets, through the C API as the engine calls it. A context made through the C API on a
// test's own layer would have to be visible to draw, so the tests that need a window borrow a handle to a rig's
// context, whose window is always visible.

/// The safe area read through the C API as the engine reads it: top, left, bottom and right, each 7 if unwritten.
func safeArea(_ context: OpaquePointer) -> [Float] {
	var top: Float = 7
	var left: Float = 7
	var bottom: Float = 7
	var right: Float = 7
	yrm_window_safe_area(context, &top, &left, &bottom, &right)
	return [top, left, bottom, right]
}

/// Without a window nothing covers the game, so the engine lays its UI out over all of the window.
@Test func aWindowlessContextHasNoSafeArea() throws {
	try withContext { context in
		#expect(safeArea(context) == [0, 0, 0, 0])
		#expect(nextMessage(context) == nil)
	}
}

/// The engine may ask for one edge alone, and a NULL for the others must be skipped, not written through.
@Test func aSafeAreaReadIntoSomePointersWritesOnlyThose() throws {
	try withContext { context in
		var left: Float = 7
		yrm_window_safe_area(context, nil, &left, nil, nil)
		yrm_window_safe_area(context, nil, nil, nil, nil)
		#expect(left == 0)
		#expect(nextMessage(context) == nil)
	}
}

/// The safe area comes from the window's view, in the order the header gives: an edge in another's place would lay
/// the engine's UI out under the island.
@Test func theSafeAreaComesFromTheWindowInTheHeadersOrder() throws {
	let rig = try GPURig(window: (width: 8, height: 6))
	let window = try #require(rig.window)
	window.safeAreaInsets = SafeAreaInsets(top: 1, left: 2.5, bottom: 3, right: 4)

	withExtendedLifetime(rig) {
		#expect(safeArea(Handle.borrow(rig.context)) == [1, 2.5, 3, 4])
	}
}

/// The engine passes its insets as left, top, right and bottom, and each must keep its own edge of the drawable.
@Test func windowInsetsSetThroughTheCAPIKeepTheirEdges() throws {
	let rig = try GPURig(window: (width: 8, height: 6))
	let window = try #require(rig.window)
	try withExtendedLifetime(rig) {
		let context = Handle.borrow(rig.context)
		yrm_set_window_insets(context, 1, 2, 3, 0)
		try rig.fill(GPURig.quad(left: -1, bottom: -1, right: 1, top: 1, color: blue))
		yrm_present(context)
		try rig.waitForGPU()
		#expect(nextMessage(context) == nil)
	}

	// The window is 4 × 4 at (1, 2): rows 2 to 5, columns 1 to 4.
	let row = [blackPixel, bluePixel, bluePixel, bluePixel, bluePixel, blackPixel, blackPixel, blackPixel]
	let band = Array(repeating: blackPixel, count: 8)
	#expect(try window.lastDrawablePixels() == [band, band, row, row, row, row])
}
