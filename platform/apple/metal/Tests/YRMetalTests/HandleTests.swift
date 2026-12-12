import Testing
@testable import YRMetal

/// An object whose lifetime a test watches through a weak reference.
private final class Probe {}

/// The engine owns what a create function returns, so the object must outlive every Swift reference
/// to it until the engine destroys it.
@Test func aRetainedHandleKeepsItsObjectUntilReleased() {
	weak var watched: Probe?
	let handle: OpaquePointer
	do {
		let probe = Probe()
		watched = probe
		handle = Handle.retain(probe)
	}

	#expect(watched != nil)
	#expect(Handle.object(handle, as: Probe.self) === watched)

	Handle.release(handle, as: Probe.self)
	#expect(watched == nil)
}

/// A framebuffer lends its texture to the engine, which never destroys it, so lending must not keep it.
@Test func aBorrowedHandleDoesNotKeepItsObject() {
	weak var watched: Probe?
	do {
		let probe = Probe()
		watched = probe
		_ = Handle.borrow(probe)
	}

	#expect(watched == nil)
}

/// The engine may pass NULL where a create function failed, and C's free ignores NULL too.
@Test func nullHandlesAreIgnored() {
	#expect(Handle.object(nil, as: Probe.self) == nil)
	Handle.release(nil, as: Probe.self)
}
