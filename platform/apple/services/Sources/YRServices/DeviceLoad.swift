import Foundation
#if os(iOS)
import os
#endif

/// What the app weighs on the device, for the host's performance log (D-260): its memory as iOS counts it, the
/// memory left to it, how hot the device is and whether it saves energy. Every part may be read on any thread.
struct DeviceLoad: Equatable {
	/// The app's physical footprint in bytes, the number that iOS holds against the app's memory limit.
	var footprint: UInt64

	/// The bytes left to the app before iOS ends it: 0 on macOS, which sets apps no such limit.
	var available: UInt64

	/// The thermal state as `number(of:)` gives it.
	var thermalState: Int32

	/// Whether Low Power Mode is on.
	var lowPower: Bool

	/// The load now, with the kernel's answer to the call for the footprint: `KERN_SUCCESS`, or the error that
	/// left the footprint at 0.
	static func now() -> (load: DeviceLoad, footprintResult: kern_return_t) {
		let (footprint, result) = currentFootprint()
		let process = ProcessInfo.processInfo
		let load = DeviceLoad(
			footprint: footprint, available: availableMemory(), thermalState: number(of: process.thermalState),
			lowPower: process.isLowPowerModeEnabled)
		return (load, result)
	}

	/// A thermal state as a number for C: 0 nominal, 1 fair, 2 serious, 3 critical, and -1 for a state that a
	/// later iOS adds.
	static func number(of state: ProcessInfo.ThermalState) -> Int32 {
		switch state {
		case .nominal:
			0
		case .fair:
			1
		case .serious:
			2
		case .critical:
			3
		@unknown default:
			-1
		}
	}

	/// The footprint as the kernel reports it in the task's VM information, which is what Xcode's memory gauge
	/// and iOS's limit both read.
	private static func currentFootprint() -> (UInt64, kern_return_t) {
		var info = task_vm_info_data_t()
		var count = mach_msg_type_number_t(MemoryLayout<task_vm_info_data_t>.size / MemoryLayout<natural_t>.size)
		let result = withUnsafeMutablePointer(to: &info) {
			$0.withMemoryRebound(to: integer_t.self, capacity: Int(count)) {
				task_info(mach_task_self_, task_flavor_t(TASK_VM_INFO), $0, &count)
			}
		}

		return (result == KERN_SUCCESS ? info.phys_footprint : 0, result)
	}

	private static func availableMemory() -> UInt64 {
		#if os(iOS)
		UInt64(os_proc_available_memory())
		#else
		0
		#endif
	}
}
