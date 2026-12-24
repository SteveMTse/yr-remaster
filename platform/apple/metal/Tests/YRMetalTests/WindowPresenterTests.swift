#if os(macOS)
import AppKit
import CYRMetal
import Metal
import QuartzCore
import Testing
@testable import YRMetal

/// A layer-hosting view, as SDL makes the game window's, in no window.
@MainActor private func makeView() -> NSView {
	let view = NSView(frame: NSRect(x: 0, y: 0, width: 64, height: 32))
	view.layer = CAMetalLayer()
	view.wantsLayer = true
	return view
}

/// The opaque pointer to a view, which the C API receives.
private func pointer(to view: NSView) -> UnsafeMutableRawPointer {
	Unmanaged.passUnretained(view).toOpaque()
}

/// A presenter of a new view, returned with the view: the presenter holds it weakly, and a test that let
/// it go would test a view that no longer exists.
@MainActor private func makePresenter() throws -> (view: NSView, presenter: WindowPresenter) {
	let device = try #require(MTLCreateSystemDefaultDevice())
	let view = makeView()
	let presenter = try WindowPresenter(view: pointer(to: view), device: device)
	return (view, presenter)
}

/// The game makes its context from its window's view, so the context's settings must reach that view's layer.
@MainActor @Test func aContextMadeFromAViewPresentsToItsLayer() throws {
	let view = makeView()
	let layer = try #require(view.layer as? CAMetalLayer)
	let context = try Context(view: pointer(to: view), shaderDirectory: repositoryShaders)

	context.setVSync(false)

	#expect(!layer.displaySyncEnabled)
}

/// A view that hosts no CAMetalLayer has nothing for the renderer to draw into.
@MainActor @Test func aViewWithoutAMetalLayerIsRefused() throws {
	let device = try #require(MTLCreateSystemDefaultDevice())
	let view = NSView(frame: NSRect(x: 0, y: 0, width: 64, height: 32))
	let error = #expect(throws: RendererError.self) { try WindowPresenter(view: pointer(to: view), device: device) }
	#expect(error?.description == "the game window's view has no CAMetalLayer")
}

/// The layer must be configured the way the renderer expects before it draws into it.
@MainActor @Test func thePresenterSetsTheLayerUpForTheRenderer() throws {
	let (view, _) = try makePresenter()
	let layer = try #require(view.layer as? CAMetalLayer)

	#expect(layer.device?.registryID == MTLCreateSystemDefaultDevice()?.registryID)
	#expect(layer.pixelFormat == .bgra8Unorm)
	#expect(layer.framebufferOnly)
}

/// Whether the layer waits for the display decides how a frame is paced.
@MainActor @Test func vsyncDecidesWhetherTheLayerWaitsForTheDisplay() throws {
	let (view, presenter) = try makePresenter()
	let layer = try #require(view.layer as? CAMetalLayer)

	presenter.vsync = false
	#expect(!layer.displaySyncEnabled)

	presenter.vsync = true
	#expect(layer.displaySyncEnabled)
}

/// Nothing covers a Mac's window, so the engine lays its UI out over all of it, as it did before the safe area.
@MainActor @Test func aMacWindowHasNoSafeArea() throws {
	let view = makeView()
	var error = [CChar](repeating: 0, count: 256)
	let made = error.withUnsafeMutableBufferPointer {
		yrm_context_create(pointer(to: view), repositoryShaders, $0.baseAddress, Int32($0.count))
	}
	let context = try #require(made, "no context: \(text(of: error))")
	defer { yrm_context_destroy(context) }

	#expect(safeArea(context) == [0, 0, 0, 0])
}

/// A view in no window can never be seen, so no frame needs a drawable.
@MainActor @Test func aViewInNoWindowIsNotVisible() throws {
	let (view, presenter) = try makePresenter()

	withExtendedLifetime(view) {
		#expect(!presenter.isVisible)
	}
}

/// A new depth texture every frame would allocate every frame, but one of the old size can't serve a
/// window that changed size.
@MainActor @Test func theDepthTextureIsKeptForOneSizeAndRemadeForAnother() throws {
	let (_, presenter) = try makePresenter()

	let first = try #require(presenter.depthTexture(width: 64, height: 32))
	let again = try #require(presenter.depthTexture(width: 64, height: 32))
	#expect(first === again)

	let other = try #require(presenter.depthTexture(width: 32, height: 32))
	#expect(other !== first)
	#expect(other.width == 32)
	#expect(other.pixelFormat == .depth32Float)
}

/// A hidden game with vsync on must not spin at full speed: a view in no window has no screen to
/// give a refresh rate, so it waits a sixtieth of a second.
@MainActor @Test func aHiddenFrameWaitsOutARefreshWhileVsyncIsOn() throws {
	let (view, presenter) = try makePresenter()

	let start = ContinuousClock.now
	withExtendedLifetime(view) {
		presenter.endFrame(visible: false)
	}
	#expect(ContinuousClock.now - start >= .milliseconds(10))
}

/// A screen that reports no refresh rate must not stretch a hidden frame to a second or more.
@Test(arguments: [(nil, 60), (0, 60), (-1, 60), (24, 24), (120, 120)] as [(Int?, Int)])
func aHiddenGameIsPacedByTheScreensRateOrSixtyHertz(reported: Int?, paced: Int) {
	#expect(WindowPresenter.refreshRate(reported: reported) == paced)
}

/// The window's scissor and whole-window clears are measured in this size until the frame has a drawable, so it
/// must be the layer's own.
@MainActor @Test func theDrawableSizeIsTheLayers() throws {
	let (view, presenter) = try makePresenter()
	let layer = try #require(view.layer as? CAMetalLayer)
	layer.drawableSize = CGSize(width: 128, height: 64)

	withExtendedLifetime(view) {
		#expect(presenter.drawableSize == (128, 64))
	}
}

/// The window pass draws into the drawable and presents it, so it must come in the layer's size and format.
@MainActor @Test func aLayerInNoWindowStillHandsOutDrawablesOfItsSize() throws {
	let (view, presenter) = try makePresenter()
	let layer = try #require(view.layer as? CAMetalLayer)
	layer.drawableSize = CGSize(width: 128, height: 64)

	try withExtendedLifetime(view) {
		let drawable = try #require(presenter.nextDrawable())
		#expect(drawable.texture.width == 128)
		#expect(drawable.texture.height == 64)
		#expect(drawable.texture.pixelFormat == .bgra8Unorm)
	}
}

/// The presenter holds SDL's view weakly, so once the window is gone it must report nothing to see, not reach for
/// the view.
@MainActor @Test func aPresenterWhoseViewIsGoneIsNotVisible() throws {
	weak var released: NSView?
	let presenter = try autoreleasepool {
		let made = try makePresenter()
		released = made.view
		return made.presenter
	}

	#expect(released == nil)
	#expect(!presenter.isVisible)
}

/// A hidden game whose window is gone has no screen to pace it, so it must still wait out a sixtieth of a second.
@MainActor @Test func aPresenterWhoseViewIsGonePacesHiddenFramesAtSixtyHertz() throws {
	weak var released: NSView?
	let presenter = try autoreleasepool {
		let made = try makePresenter()
		released = made.view
		return made.presenter
	}

	#expect(released == nil)
	presenter.endFrame(visible: false)

	let start = ContinuousClock.now
	presenter.endFrame(visible: false)
	#expect(ContinuousClock.now - start >= .milliseconds(10))
}
#endif
