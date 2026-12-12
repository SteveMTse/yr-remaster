// swift-tools-version: 6.0

// The native layer of the game's Metal renderer: libyrmetal (docs/design/metal-renderer.md).
import PackageDescription

let package = Package(
	name: "YRMetal",
	platforms: [.macOS(.v15), .iOS(.v18)],
	products: [
		.library(name: "yrmetal", type: .dynamic, targets: ["YRMetal"]),
	],
	targets: [
		.target(name: "CYRMetal"),
		.target(
			name: "YRMetal",
			dependencies: ["CYRMetal"],
			swiftSettings: [.unsafeFlags(["-warnings-as-errors"])]
		),
		.testTarget(
			name: "YRMetalTests",
			dependencies: ["YRMetal", "CYRMetal"],
			swiftSettings: [.unsafeFlags(["-warnings-as-errors"])]
		),
	]
)
