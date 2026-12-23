// swift-tools-version: 6.0

// What the iOS app needs of the system, for its C# host: libyrservices (docs/design/ios-port.md).
import PackageDescription

let package = Package(
	name: "YRServices",
	platforms: [.macOS(.v15), .iOS(.v18)],
	products: [
		.library(name: "yrservices", type: .dynamic, targets: ["YRServices"]),
	],
	targets: [
		.target(name: "CYRServices"),
		.target(
			name: "YRServices",
			dependencies: ["CYRServices"],
			swiftSettings: [.unsafeFlags(["-warnings-as-errors"])],
			// The audio session pauses and resumes OpenAL Soft's device. On iOS the app ships OpenAL Soft
			// as a framework (platform/ios/native/build-openal.sh), whose folder the build script gives the
			// linker. The Mac's build of this package has no audio session, so it calls none of OpenAL.
			linkerSettings: [.linkedFramework("soft_oal", .when(platforms: [.iOS]))]
		),
		.testTarget(
			name: "YRServicesTests",
			dependencies: ["YRServices"],
			swiftSettings: [.unsafeFlags(["-warnings-as-errors"])]
		),
	]
)
