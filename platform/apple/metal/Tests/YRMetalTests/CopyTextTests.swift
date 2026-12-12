import Testing
@testable import YRMetal

/// The C characters of `text`, to compare a buffer against.
private func bytes(_ text: String) -> [CChar] {
	text.utf8.map { CChar(bitPattern: $0) }
}

@Test func textThatFitsIsCopiedWhole() {
	var buffer = [CChar](repeating: 0x7F, count: 8)
	let copied = buffer.withUnsafeMutableBufferPointer { copyText("abc", to: $0.baseAddress, capacity: Int32($0.count)) }

	#expect(copied == 3)
	#expect(Array(buffer[0..<4]) == bytes("abc") + [0])
	#expect(buffer[4] == 0x7F)
}

@Test func textTooLongIsCutToLeaveRoomForTheTerminator() {
	var buffer = [CChar](repeating: 0x7F, count: 4)
	let copied = buffer.withUnsafeMutableBufferPointer { copyText("abcdef", to: $0.baseAddress, capacity: Int32($0.count)) }

	#expect(copied == 3)
	#expect(buffer == bytes("abc") + [0])
}

@Test func aCharacterIsNeverSplit() {
	// "é" is two UTF-8 bytes; after "a" and before the terminator only one fits.
	var buffer = [CChar](repeating: 0x7F, count: 3)
	let copied = buffer.withUnsafeMutableBufferPointer { copyText("a\u{E9}", to: $0.baseAddress, capacity: Int32($0.count)) }

	#expect(copied == 1)
	#expect(Array(buffer[0..<2]) == bytes("a") + [0])
	#expect(buffer[2] == 0x7F)
}

@Test func aCombiningSequenceIsOneCharacter() {
	// An "e" and a combining acute accent are one Character of three bytes: copied whole or not at all.
	var buffer = [CChar](repeating: 0x7F, count: 3)
	let copied = buffer.withUnsafeMutableBufferPointer { copyText("e\u{301}", to: $0.baseAddress, capacity: Int32($0.count)) }

	#expect(copied == 0)
	#expect(buffer[0] == 0)
}

@Test func withoutABufferNothingIsCopied() {
	#expect(copyText("abc", to: nil, capacity: 8) == 0)
}

@Test func aBufferOfNoBytesIsLeftAlone() {
	var buffer = [CChar](repeating: 0x7F, count: 1)
	let copied = buffer.withUnsafeMutableBufferPointer { copyText("abc", to: $0.baseAddress, capacity: 0) }

	#expect(copied == 0)
	#expect(buffer[0] == 0x7F)
}
