import Foundation
import Testing
@testable import YRMetal

/// The shortest time between two frames that the window presenter asks for on iOS.
struct FramePacingTests {
	@Test(arguments: [ProcessInfo.ThermalState.nominal, .fair])
	func sixtyFramesASecondNormally(thermalState: ProcessInfo.ThermalState) {
		#expect(WindowPresenter.minimumFrameDuration(lowPowerMode: false, thermalState: thermalState) == 1.0 / 60)
	}

	@Test(arguments: [ProcessInfo.ThermalState.nominal, .fair, .serious, .critical])
	func thirtyFramesASecondInLowPowerMode(thermalState: ProcessInfo.ThermalState) {
		#expect(WindowPresenter.minimumFrameDuration(lowPowerMode: true, thermalState: thermalState) == 1.0 / 30)
	}

	@Test(arguments: [ProcessInfo.ThermalState.serious, .critical])
	func thirtyFramesASecondWhileHot(thermalState: ProcessInfo.ThermalState) {
		#expect(WindowPresenter.minimumFrameDuration(lowPowerMode: false, thermalState: thermalState) == 1.0 / 30)
	}
}
