/// The objects the engine holds through the C API. A handle is a retained Swift object behind
/// an opaque pointer, released by the matching destroy function.
enum Handle {
	static func retain(_ object: AnyObject) -> OpaquePointer {
		OpaquePointer(Unmanaged.passRetained(object).toOpaque())
	}

	/// A handle the caller doesn't own and never destroys, such as a framebuffer's texture.
	static func borrow(_ object: AnyObject) -> OpaquePointer {
		OpaquePointer(Unmanaged.passUnretained(object).toOpaque())
	}

	/// The object behind `handle`, which must be a handle of an `Object`; nil for NULL.
	static func object<Object: AnyObject>(_ handle: OpaquePointer?, as type: Object.Type = Object.self) -> Object? {
		guard let handle else {
			return nil
		}

		return Unmanaged<Object>.fromOpaque(UnsafeRawPointer(handle)).takeUnretainedValue()
	}

	/// Gives up the reference `retain` made; NULL is ignored, as C's free ignores it.
	static func release<Object: AnyObject>(_ handle: OpaquePointer?, as type: Object.Type) {
		guard let handle else {
			return
		}

		Unmanaged<Object>.fromOpaque(UnsafeRawPointer(handle)).release()
	}
}

/// Copies `text` into `buffer`, a C buffer of `capacity` bytes: NUL-terminated and, to fit, cut
/// between characters. Returns the bytes copied, the NUL not counted; 0 without a buffer.
@discardableResult
func copyText(_ text: String, to buffer: UnsafeMutablePointer<CChar>?, capacity: Int32) -> Int32 {
	guard let buffer, capacity > 0 else {
		return 0
	}

	var length = 0
	for character in text {
		let size = character.utf8.count
		guard length + size < Int(capacity) else {
			break
		}

		length += size
	}

	for (index, byte) in text.utf8.prefix(length).enumerated() {
		buffer[index] = CChar(bitPattern: byte)
	}

	buffer[length] = 0
	return Int32(length)
}
