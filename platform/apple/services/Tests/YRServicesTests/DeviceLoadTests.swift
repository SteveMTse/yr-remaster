import CYRServices
import Foundation
import Testing
@testable import YRServices

/// What the app weighs on the device, through the C API that the host's performance log calls.
struct DeviceLoadTests {
	@Test
	func readsTheFootprint() {
		var load = yrs_device_load()
		#expect(yrs_read_device_load(&load) == 0)
		#expect(load.footprint > 0)
	}

	@Test
	func countsMemoryThatTheAppWrites() {
		// Large enough that what the tests running beside this one free can't hide it.
		let size = 256 << 20
		var before = yrs_device_load()
		#expect(yrs_read_device_load(&before) == 0)

		// Memory counts once it is written: an allocation alone is only promised.
		let block = UnsafeMutableRawPointer.allocate(byteCount: size, alignment: 16)
		defer { block.deallocate() }
		block.initializeMemory(as: UInt8.self, repeating: 1, count: size)

		var after = yrs_device_load()
		#expect(yrs_read_device_load(&after) == 0)
		#expect(after.footprint >= before.footprint + UInt64(size / 2))
	}

	@Test
	func readsTheSystemsState() {
		var load = yrs_device_load()
		#expect(yrs_read_device_load(&load) == 0)
		#expect((0...3).contains(load.thermal_state))
		#expect(load.low_power == (ProcessInfo.processInfo.isLowPowerModeEnabled ? 1 : 0))
		#if os(macOS)
		#expect(load.available == 0)
		#endif
	}

	@Test
	func readsOnAnyThread() async {
		let result = await Task.detached {
			var load = yrs_device_load()
			return yrs_read_device_load(&load)
		}.value
		#expect(result == 0)
	}

	@Test
	func refusesNoLoad() {
		#expect(yrs_read_device_load(nil) == -1)
	}

	@Test(arguments: [
		(ProcessInfo.ThermalState.nominal, Int32(0)), (.fair, 1), (.serious, 2), (.critical, 3),
	])
	func numbersEachThermalState(state: ProcessInfo.ThermalState, number: Int32) {
		#expect(DeviceLoad.number(of: state) == number)
	}
}
