# Status

_Claude Code updates this file at the end of every session and every milestone._

## Current

- **Milestone:** the Mac version is complete (24 December). M11b, the app's final check, ran by itself at Wenbo's
  word (D-248): the app in `/Applications` played test maps and two skirmishes of AIs as a new account. The iOS
  port goes on in M13, in a session and worktree of its own, and M14, the films, in another. M11d, at his word
  of the same day, makes a disk image that installs the game on his other Macs, gives every game the cheats
  (D-249, D-246 amended), and stops the text input that made the pointer flicker on his second MacBook: a Mac's
  window takes text only for the widget that has the keyboard's focus (D-262). M11e fixes what his play-test video
  of 24 December showed: airships in a crowd that never bombed (D-263), the shadows of models in the air (D-264,
  D-265), and a short game's victory, which a test map now proves; and it gives the Mac version trackpad controls
  (D-266).
- **Merged into `main`:** everything up to #137 (26 December): M0 to M4, M5a to M5k, M6a to M6g, M7 to M10, M11a to
  M11h, M11i's first three parts, M12, M13a to M13g and M14's two parts. Before M9's six PRs went in, each of their
  commits passed CI's checks on its own, and so did their merge with `main`.
- **Merged as #126 (25 December):** M13f2 (`m13f2-placing-menu`), the rest of the iOS layouts that Wenbo
  picked (D-291): placing by drag, then confirm (D-293), and main menu 2 with its Continue entry (D-294, D-295), on
  the Mac as well, after the Mac's board (D-297). The lead session approved the Mac's menu, and every device test
  passed on the iPhone and the iPad, with `main`'s M11e merged in. GitHub runs no CI while the account's free
  Actions minutes for December are spent: CI's checks ran on this Mac, on every commit.
- **M13g1 was merged (#129):** M13g, from Wenbo's two requests of 24 December, goes in two parts, after
  his four picks of 25 December (D-298, D-299). The first makes the panels flat, dark navy with amber for what is
  chosen and no red (1A), and on a phone every panel that the menus open is a sheet that fills the screen, its way
  back at the top left (4A); the iPad keeps dialogs. Drawn at the iPhone's, the closed Duo's and the iPad's sizes;
  the review approves on its second round.
- **M13g2 was merged (#131):** the second part. The menu's preview shows a lively base of yr's own (2B, D-302),
  which engine patch 0139 lets the engine choose; the closed Duo folds its control groups into a pad behind one
  button (3A, D-300); the touch HUD's buttons are flat with line icons, without each side's red art (D-301); and an
  iPhone's sheets, lobby and dropdowns make their controls touch targets of 44 points (D-303). Drawn at the
  iPhone's, the closed Duo's and the iPad's sizes; every device test passes on the iPhone and the iPad, with a
  median of 60 frames a second and memory peaks of 1,097 MiB and 1,152 MiB; the review approves on its second round.
- **M13h, PR #136:** M13's last criterion, the import from the Files app. Its test runs on Wenbo's iPhone and
  iPad (D-304): the game's `Documents` are kept aside on the Mac, all but the five archives of the required packages,
  and copied back without them; the archives and an empty folder go into the test runner's `Documents`, which the
  Files app shows. The test cancels the picker and chooses the empty folder and then the archives' folder; each
  archive installed is the game's own byte for byte, and the game started afterwards loads `yr`. It passed on both
  devices on 25 and 26 December; the review approves on its third round. M13 is complete with it, and with it every
  milestone of `docs/PLAN.md`.
- **Next:** China, a full fourth side, is done: M11l ([report](reports/M11l.md)) gave every Soviet type a China twin,
  with China's own flag, crew, paradrop and AI; M11m ([report](reports/M11m.md)) gives China five units of its own and
  a side's bonus, and a China bot beats a Russian bot in five of five balance runs. Next is the DMG 1.6 with China.
  The simulators' run of the import's test waits for a restart of the Mac.
- **Played again after the true speeds:** on `main`, every mission of both campaigns of Yuri's Revenge is still won
  and lost on hard, now that units move at the original's speeds (task 112).
- **Left for the Mac version:** nothing. What Wenbo notes when he plays becomes an issue (D-248); the known gaps
  are in [M11b's report](reports/M11b.md).
- **Scope (22 December):** each milestone stops at PLAN.md's acceptance criteria, and what a review finds beyond them
  is a known gap in its report. Wenbo: "High quality work is still expected. But don't overdo it."
- **In parallel (D-087):** sessions work in worktrees of their own under the main checkout's git-ignored
  `build/worktrees/`, and the local cluster's agent works a queue of its own.
- **The pause of 16 to 18 December:** Wenbo paused all work to save the plan's allowance, and
  started it again on the evening of 18 December. In between, the local models worked through
  a queue of their own, on drafts for M4e to M11 and reviews of committed code. None of it
  is in the tree, and none goes in before Claude has reviewed, built and tested it. The
  direction for whoever continues is in the main checkout's git-ignored `build/HANDOFF.md`.
- **The local-model runner** (`tools/llm/continuation.py`) is merged into `main` as six PRs
  (#27 to #32), and runs the delegations.
- **Sizes:** M3 went past double PLAN.md's estimate: M3a came to about 10,400 changed lines,
  M3b to about 5,970 and M3c to about 7,650. M4a came to 5,901 changed lines of code and
  tests, M4b to 8,411 and M4c to 5,107, past the ~3,000 lines at which a PR is split
  (CLAUDE.md §7a), so M4a went up as two PRs, M4b as four and M4c as two. M4d came to
  2,950 changed lines of code and tests, one PR.

## Milestones

| # | Milestone | Status | Report |
|---|-----------|--------|--------|
| M0 | Bootstrap | ✅ merged (#3) | [M0](reports/M0.md) |
| M1 | Stock RA2 on Mac | ✅ merged (#4) | [M1](reports/M1.md) |
| M2 | Engine, yr skeleton, importers | ✅ merged (#5) | [M2](reports/M2.md) |
| M2b | Metal renderer in Swift (D-013, D-014) | ✅ merged (#6–#14) | [M2b](reports/M2b.md) |
| M3 | YR Allied + Soviet | ✅ merged: M3a (#15–#18), M3b (#20, #21), M3c (#22–#24) | [M3a](reports/M3a.md), [M3b](reports/M3b.md), [M3c](reports/M3c.md) |
| M4 | Yuri faction | ✅ merged: M4a (#25, #26), M4b (#33–#36), M4c (#37, #38), M4d (#40), M4e (#43–#45), M4f (#46–#50), M4g (#51–#53) | [M4a](reports/M4a.md), [M4b](reports/M4b.md), [M4c](reports/M4c.md), [M4d](reports/M4d.md), [M4e](reports/M4e.md), [M4f](reports/M4f.md), [M4g](reports/M4g.md) |
| M5 | Skirmish complete + fidelity | ✅ merged: M5a (#39, #41, #42), M5b (#57), M5c (#63, #64), M5d to M5f (#67), M5g (#89), M5h (#91), M5i (#95), M5j (#97, #98, #100), M5k (#106); closed on 23 Dec at your word, your two skirmishes move to M11's final check (D-227); the values still unchecked are known gaps (22 Dec) | [M5a](reports/M5a.md), [M5b](reports/M5b.md), [M5c to M5f](reports/M5.md), [M5g](reports/M5g.md), [M5h](reports/M5h.md), [M5i](reports/M5i.md), [M5j](reports/M5j.md), [M5j part 2](reports/M5j-2.md), [M5j part 3](reports/M5j-3.md) |
| M6 | HD art | ✅ merged: M6a (#54–#56), M6b (#65, #66), M6c (#96), M6d (#99), M6e (#102), M6f (#103) and M6g (#104, main 2af86791), in the two styles you picked (D-162) | [M6a](reports/M6a.md), [M6b](reports/M6b.md) |
| M7 | Campaign framework + YR Allied | ✅ merged (#69–#83) | [M7](reports/M7.md) |
| M8 | YR Soviet campaign | ✅ merged (#84–#88, #90, #92, #94) | [M8](reports/M8.md) |
| M9 | RA2 Allied campaign | ✅ merged (#111–#116); every mission won and lost by its own triggers on every difficulty | [M9](reports/M9.md) |
| M10 | RA2 Soviet campaign | ✅ merged (#118); every mission won and lost by its own triggers on every difficulty | [M10](reports/M10.md) |
| M11 | macOS .app — Mac version complete | ✅ merged: M11a (#61); M11b (#120), the app's final check as a new account, by itself (D-248) | [M11a](reports/M11a.md), [M11b](reports/M11b.md) |
| M11c | Cheats (D-246) | ✅ merged (#110): the game clicks through the Cheats tab by itself, in the development build and in the installed app (D-247); every game has them since M11d | [M11c](reports/M11c.md) |
| M11d | A disk image for his other Macs (D-249); the cheats in every game (D-246, amended); text input only for the focused widget (D-262) | ✅ merged (#125): tried with the real tools on his second MacBook, where the swapping is gone outside text fields; typing in a lobby tried on this Mac; CI's checks ran on this Mac, as GitHub's free minutes had run out | [M11d](reports/M11d.md) |
| M11e | Fixes from his play-test: airships in a crowd (D-263), shadows of models in the air (D-264, D-265), a short game's victory; trackpad controls (D-266) | ✅ merged (#127): each fix first reproduced by a test map or render parity; the trackpad's swipe and glide tried in the game by scrolls posted into its own queue, which found SDL 2 dropping the glide; CI's checks ran on this Mac | [M11e](reports/M11e.md) |
| M11f | A speed at three times Normal; the two fastest speeds say 2× and 3× (D-400) | ✅ merged (#128) | [M11f](reports/M11f.md) |
| M11g | A friend's findings: mixed-selection deploy (D-401, D-404), harvesters' reach (D-402), what keeps a player in (D-403), a garrison's promotions and the stance button's names, each with a test | 🟡 PR open | [M11g](reports/M11g.md) |
| M11h | The original's commands: its keys and a choice of layout, waypoint loops, next and previous unit, guard area (D-405 to D-408) | ✅ done | — |
| M11i | The original's mechanics: ore growth, high bridges, Random's Yuri, fog and lobby options, spies, low power, crates | ✅ done: part 1 (lobby, low power, promotion sounds, spies; [report](reports/M11i-1.md)), part 2 (crates; [report](reports/M11i-2.md)), part 3 (ore growth; [report](reports/M11i-3.md)), part 4 (high bridges; [report](reports/M11i-4.md)) | — |
| M11j | A playtester's third round: saves, speed slider, score table, prism support, anti-air missiles, the AI's base defence, bridge shadows | ✅ done ([report](reports/M11j.md)) |
| M11k | The interface in Chinese: a language setting, fallback fonts, CJK line breaks, translations | ✅ done ([report](reports/M11k.md)) |
| M11l | China, a fourth side (part 1): Soviet twins, flag, crew, paradrop, AI | ✅ done ([report](reports/M11l.md)) |
| M11m | China's own units and its edge over Russia (part 2) | ✅ done ([report](reports/M11m.md)) |
| M12 | iOS feasibility spike | ✅ merged (#105): passes on the iPad and iPhone simulators and on Wenbo's iPhone, the menu, a map, units ordered by touch; a Go for M13 | [M12](reports/M12.md) |
| M13 | iOS full port | ✅ complete with M13h: M13a (#107), M13b (#108), M13c1 (#109), M13c2 (#117), M13d (#119), M13e (#121), M13f1, the touch HUD (#124), and M13f2, placing by drag and main menu 2 (#126), merged; M13g1, the flat panels and sheets (#129), merged; M13g2, the lively menu, the Duo's group pad, the flat touch HUD and touch targets (#131), merged; M13h, the import's test on the iPhone and the iPad (#136) | [M13a](reports/M13a.md), [M13b](reports/M13b.md), [M13c1](reports/M13c1.md), [M13c2](reports/M13c2.md), [M13d](reports/M13d.md), [M13e](reports/M13e.md), [M13f1](reports/M13f1.md), [M13f2](reports/M13f2.md), [M13g1](reports/M13g1.md), [M13g2](reports/M13g2.md), [M13h](reports/M13h.md) |
| M14 | Cutscenes (stretch) | ✅ merged (#122, #123), in two stacked parts: part 1, the Bink decoder in C# (D-230), `m14a-bink-decoder`; part 2, the films' playing, `m14b-film-playback`: every film of both games passes the films' check, and a mission's films played in a drawn run | [M14](reports/M14.md) |

## Current milestone tasks (M4d)

- [x] Design note `design/yuri-infantry.md`, each edge case with its test-map case;
      D-084 to D-086, and D-088 after the review; D-087 builds M4e to M6 beside it
- [x] Importer: the bio reactor's power for each occupant, and a building drawn from its
      art sized from the same foundation (D-088)
- [x] The bio reactor, the cloning vats on the Yuri side, the initiate and the two dogs;
      the crews and the dominator's survivors
- [x] Test maps for the reactor, the vats and the infantry, 28 cases, each but the three
      that only the engine's code decides shown to fail when what it checks is broken
- [x] Every commit built and tested on its own, `pytest` in a clean tree as CI runs it;
      every test map on the last commit
- [x] Screenshots; the independent reviews and their fixes; report; PR

M3c's report outlines M4e to M4g, which D-087 builds beside M5 and M6.

## M10 tasks

Branch `m10-soviet-campaign`, begun on M9's tip `ff18e7f1`: the first game's Soviet campaign, whose missions M9's
import builds beside its Allied ones ([report](reports/M10.md)). It began on 24 December, beside M9's pull requests.

- [x] A worktree on M9's final tree, its engine and import cloned from M9's; built; a test map of M9's played
- [x] Every mission played by the driver to a win and to a loss on easy, medium and hard, goal by goal: every game
      passed, with no script error and no crash
- [x] The objectives against the owner's strings, the first game's tech, the menu, the play-through notes (private
      checks; those of the objectives and the tech fail on a planted mistake)
- [x] The start of each mission as the game draws it, from a replay, because the screen was locked
- [x] The feature inventory's rows that the campaigns settle
- [x] The independent review; report

## M12 tasks

Branch `m12-ios-spike`: the iOS feasibility spike, beside the campaigns (D-250). Design note
`design/ios-spike.md`.

- [x] Design note; D-250, D-252, D-253; the engine scanned for code made at run time
- [x] Engine patch 0120: a host gives the engine the assemblies it has built in, with tests
- [x] The Metal layer built as an iOS framework; the game's files staged by a helper that the
      Mac app shares
- [x] The host (`platform/ios/YRHost`), its build and simulator scripts, the native-library
      resolver and Info.plist, written and reviewed
- [x] Wenbo: Xcode 27.3's first launch (sudo), .NET 10.0.405 with the iOS workload, CMake and
      the libraries' source releases (22 December)
- [x] SDL for UIKit's scene life cycle, which the iOS 27 SDK requires: SDL 3 under sdl2-compat
      (D-254)
- [x] The native libraries built and their hashes pinned; engine patches 0121 and 0122 for
      what iOS lacks (D-255, D-256); the test maps' folder optional
- [x] The app on the iPad and iPhone simulators: the menu, a skirmish map, the background and
      back; landscape size and no edge scrolling from the host
- [x] `main` merged in again (23 December) and imported anew; the review's findings answered:
      the host calls no Apple API (D-257) and logs its own setup's errors into Documents, the
      stale docs, a test that keeps `platform/`'s scripts executable
- [x] `platform/ios/provision.sh`: the device's development profile, from an empty Xcode
      project; it runs once Wenbo's team is in Xcode
- [x] Units ordered on both simulators, by clicks in Device Hub (23 Dec): on the iPad from the
      menu through the skirmish lobby; on the iPhone, whose 402 points the first start's settings
      window and the lobby overrun, on a map started with `Launch.Map`; the engine's classic mouse
      style, as a touch is a left click
- [x] One device, Wenbo's iPhone, signed with his free Apple ID team (23 Dec): his Apple ID in
      Xcode, the team picked once in `provision.sh`'s placeholder project, as Xcode 27 shows its
      ID nowhere else; the signed app installed, the content copied into its Documents
- [x] The app's first start on the device aborted in Mono, on modules compiled ahead of time
      against two builds of the engine: `build-app.sh` builds from scratch (D-258)
- [x] On the device (23 Dec): the menu and a skirmish map at 60 frames a second, and the MCV
      driving where XCUITest's taps sent it (`platform/ios/device-test.sh`, after Wenbo turned on
      UI Automation in the phone's Developer settings); a footprint of 1.3 GiB at the menu and on
      the map, about 1 GiB of it the GPU's; no crash since the rebuild
- [x] Report M12 with the go/no-go, a Go for M13; the independent review, nothing blocking, its
      findings fixed or answered in the report; every commit checked as CI checks it; PR #105

Next: Wenbo merges #105, then M13, the iOS full port. Its touch scheme and UI scale need his
approval first; the report's sixteen risks are its starting list.

## M13 tasks

Branch `m13-ios-port`, on M12, which #105 merged into main: the iOS full port, at Wenbo's word of
23 Dec. Design notes: `design/touch-controls.md` for the touch scheme, and `design/ios-port.md` for
the rest. Its parts are PRs of their own, in this order:

- [x] The touch scheme (`design/touch-controls.md`), approved by Wenbo on 23 Dec with its three
      choices as proposed (D-274)
- [x] M13a, iOS foundations (D-270–D-273): Retina, 60 FPS and 30 on low power or heat, the audio
      session, `Content/` kept out of backups, autosave on leaving and resume at the next start,
      `resign.sh`. Built and tested on the iPad and iPhone simulators (`reports/M13a.md`); the
      independent review approves; merged as #107 on 23 Dec. On the devices with M13e
- [x] M13b, the touch controls as approved, with a device test of every gesture. Branch
      `m13b-touch-controls`, on main after #107; design note `design/touch-input.md`
      (D-275–D-277); merged as #108 on 23 Dec:
  - [x] the gesture recognizer and its tests, the touch window, engine patch 0131 for lists
  - [x] the command ring, the control-group strip, their chrome and their loading
  - [x] the touch test map, played by XCUITest on the iPad and iPhone simulators
  - [x] the review's fixes: fingers from an SDL event watch, vanished fingers, the keyboard by
        taps, the minimap's tap, the fold button's hold, the timers below the strip, and a
        keyboard device test
  - [x] a device test of a list dragged by a finger (patch 0131 seen working); the touch test's
        nine cases pass on both simulators, the lobby's two tests on the iPad's
  - [x] the second review's fixes: the keyboard for a release or a key that gives a field the
        focus, the two-finger drag past the view's deadzone at every angle, the minimap's lookup,
        the timers' place on the screen
  - [x] the third review approves; its smaller findings fixed (the keyboard for a move too, a
        test of the key rule's guard, the design note); the lobby's tests keep the skirmish lobby
        that the engine saves aside, so a run leaves Wenbo's lobby as it was
  - [x] the last simulator runs, with the app built after the third review: the touch test's
        nine cases on both simulators, the lobby's two tests on the iPad's; every commit checked
  - [x] report (`reports/M13b.md`)
  - [x] PR #108, against main
  - [x] every gesture on Wenbo's iPhone and iPad: the touch test's nine cases pass on his iPhone
        (23 Dec, 21:58), after M13c1 fixed the device test, whose copies with devicectl's removal
        option emptied the game's whole container on a device (D-281); on both devices since M13e
        (24 Dec), and M13f2's ten cases on both on 25 Dec
- [x] M13c, the adaptive UI: the iPhone's drawer, 44-point targets, the safe area, the iPad's
      layout, and the iPad's UI scale, 125 % at Wenbo's pick. Design note
      `design/adaptive-ui.md` (D-278–D-282); two PRs:
  - [x] the design note: a letterbox inside the safe area, the compact rule (under 600 points
        high), yr's own copy of ra2's in-game chrome
  - [x] M13c1, branch `m13c-adaptive-ui`, on main after #108; merged as #109 on 24 Dec:
    - [x] the minimap's taps stop while a parent hides it
    - [x] the safe area: the Metal layer's two calls, the touch window, the game view's
          accessibility element
    - [x] the iPhone's game screen: the drawer, the command column and stance row, 44-point
          targets (D-280)
    - [x] the touch test's placement case; the touch test's ten cases and M12's unit order pass
          on the iPhone's and the iPad's simulators, with four flaws that their screens showed
          fixed, the drawer's stale tooltip among them; the Mac keeps ra2's layout
    - [x] the review's fixes: the safe area from the window, for SDL's keyboard; the closed
          drawer's sidebar ticks on, for its sounds; a switch of placement closes the drawer
    - [x] the second review approves
    - [x] the device test removes no file from a device (D-281), found by M13b's first two runs
          on Wenbo's iPhone; then M13c1's touch test, all ten cases, passes on his iPhone too
    - [x] report (`reports/M13c1.md`)
    - [x] PR #109, against main
    - [x] Wenbo's pick of the iPad's UI scale: 125 % (23 Dec), which the host asks for at the
          first start (D-282); the smaller iPads and the iPhones stay at 100 %
  - [x] M13c2, branch `m13c2-iphone-menus`, on main after #109 (D-283–D-288); merged as #117 on
        24 Dec:
    - [x] the menus on a skirmish's path on a compact screen, in yr's copies of twelve upstream
          chrome files (D-283): the main menu, the first start's prompts, the notice, the lobby
          with its map beside its options, the map chooser, the settings, the game menu and its
          info window, and the observer's view, whose tables hide what they cover
    - [x] the input settings that the host forces hidden on iOS, and given back after the input
          panel's reset (D-284)
    - [x] at Wenbo's word, the full screen: the world under the island and the corners, the UI
          inside the safe area (D-285, superseding D-278; engine patch 0132)
    - [x] at Wenbo's word, the iPhone Duo: the game follows a fold (D-286, engine patch 0133),
          and the outer screen closes the menus' columns up (D-287)
    - [x] the world's tooltip hidden on a touch screen (D-288); the keyboard down when its
          field hides; the observer's minimap taken by taps on iOS
    - [x] the Duo's simulator: each menu, a skirmish watched and one played, closed, half open
          and open, folded on the way; the minimaps drawn and tapped where they stand
    - [x] the review's fixes: ra2's power meter stands its bars from the corner of the UI's root,
          which the safe area moves; the lobby options' lists keep their margin through a fold;
          the forced settings' arguments checked on every platform; the safe area read once a frame
    - [x] the device tests' keyboard, list and touch tests pass on the iPhone's and the iPad's
          simulators, the lobby's two on an iPhone for the first time; the touch test's drawer
          shows the meter's bars by the palette; a drawn skirmish passes on the Mac
    - [x] the second review approves; of its notes, the lobby's device tests skip themselves on
          a narrow screen and the follower's summary names its 40 ms; the Mac's lock is answered
          in the report; every commit checked
    - [x] report (`reports/M13c2.md`)
    - [x] PR #117, against main
- [x] M13d, the game's files installed from the Files app, checked by name and hash. Branch
      `m13d-files-import`, on main after #117; its section of `design/ios-port.md` (D-289); merged
      as #119 on 24 Dec:
  - [x] the engine's installer asks for the game's folder in the Files app; the ID files and each
        copy are downloaded from iCloud Drive first, a missing file is named, and each copy is
        compared with the game's file, as `install_content.py` does
  - [x] engine patch 0134: a path taken as written where it is there, and any other resolved below
        the deepest of its directories that is, so nothing above the folder that the player gives
        an iOS app is read
  - [x] the Files app's folder picker and the downloads in Swift; the host's wiring; the texts
  - [x] three reviews, the last of which approves; their fixes: any failure of the host's gives no
        folder, a file that iCloud shows as a hidden stand-in is downloaded by the name in its own
        case, the file is named while it downloads, a sheet that UIKit drops doesn't keep the
        picker busy; the installer's tests also on a disk that minds case, as an iPhone's
  - [x] the import's run on the iPhone's and the iPad's simulators, an automated test, handed to
        M13e: it waits for a restart of the Mac, whose simulator service hangs (a known gap)
  - [x] report (`reports/M13d.md`)
  - [x] PR #119, against main
- [x] M13e, on the devices: a mid-game skirmish's frame rate and memory; a full skirmish on the
      iPhone and iPad, by an automated test; report; PR. Branch `m13e-devices`, on main after #119
      (D-260, D-261, D-290):
  - [x] the device's load read in Swift, the host's log under the engine's benchmark, and
        `device_summary.py`, which reports each time away, suspended or not
  - [x] `PerformanceTests`, `LifecycleTests` and `SkirmishTests`; the restore's lines in
        `debug.log`; `device-test.sh` keeps the player's files aside and puts them back
  - [x] on the iPhone 17 Pro Max and the iPad Pro 11-inch (M4): every test passes; 60 FPS in the
        mid-game, 30 in Low Power Mode; footprint peaks of 1,059 and 1,189 MiB
  - [x] the suspension without Xcode: the game's connection survived ten minutes (D-290);
        `resign.sh` on the iPhone
  - [x] six reviews, a final look and two more on the summary's change, all approving
  - [x] the import's runs, handed to M13's next part: on the simulators after a restart of the
        Mac, and from iCloud Drive on a device once Wenbo puts the game's folder there
  - [x] report (`reports/M13e.md`)
  - [x] PR #121, against main; merged on 24 Dec
- [x] M13f, the layouts that Wenbo picked in the canvas (D-291, `design/ios-layouts.md`):
  - [x] M13f1, branch `m13f-layouts`, on main after #121: the touch HUD of option A on every touch
        screen (engine patch 0135, D-292); drawn on the Mac at the iPhone's, the closed Duo's and the
        iPad's sizes; the touch and skirmish device tests pass on the iPhone and the iPad; the review
        approves on its second round; report (`reports/M13f1.md`); PR #124, merged on 24 Dec
  - [x] M13f2, branch `m13f2-placing-menu`, on main after #125: placing by drag, then confirm, main menu 2
        on iOS and the Mac, and Continue (D-293–D-297, engine patches 0136 and 0137); drawn on the Mac at its
        window and four screens' sizes, both of the Duo's included; every device test passes on the iPhone
        and the iPad; the review approves on its seventh round; report (`reports/M13f2.md`); PR #126, merged
        on 25 Dec
- [x] M13g, Wenbo's requests of 24 Dec: made for the touch screen, the Duo's outer screen, no red; the import's runs
  - [x] M13g1, branch `m13g-touch-screen`, on main after #127, with #128 merged in: the panels flat (1A,
        D-298) and full-screen sheets on a phone (4A, D-299); drawn at the iPhone's, the closed Duo's and
        the iPad's sizes; every device test passes on the iPhone and the iPad; the review approves on its
        second round; report (`reports/M13g1.md`); PR #129
  - [x] M13g2, branch `m13g2-menu-groups`, on main after #129, with #130, #132 and #133 merged in: the menu's
        lively base (2B, D-302, engine patch 0139), the closed Duo's groups in a pad (3A, D-300), the touch
        HUD's flat buttons (D-301), and touch targets of 44 points in an iPhone's sheets, lobby and dropdowns
        (D-303); drawn at the iPhone's, the closed Duo's and the iPad's sizes; every device test passes on the
        iPhone and the iPad; the review approves on its second round; report (`reports/M13g2.md`); PR #131
  - [x] M13h, branch `m13h-files-import`, on main after #131, with #134 merged in: the import's test on the
        iPhone and the iPad (D-304), with `tools/ios/import_stage.py` and its tests; it passes on both; the
        review approves on its third round; report (`reports/M13h.md`); PR #136

## M14 tasks

The films, by a Bink decoder in C# (`design/bink-films.md`, D-230 to D-235).

- [x] The options with estimates brought to Wenbo; he chose the decoder in C# (24 December)
- [x] Design note `design/bink-films.md`, decisions D-230 to D-233, FFmpeg in `CREDITS.md`
- [x] The bit reader, the Huffman trees, the tables and the inverse DCT, with tests
- [x] The header and the frame index, with tests
- [x] The picture's decoder, with tests on synthetic streams
- [x] The sound's decoder and the inverse real DFT, with tests
- [x] `BinkVideo` and `BinkLoader`, registered in `mod.yaml`
- [x] The films' archives as optional content, in both installers
- [x] The missions' films: `MissionData`, `MissionFilms`, the film actions; a test map
- [x] Every film decoded headless; a mission's films played and pictured
- [x] The report and the review; FEATURES lists the rules' types, to which the films add none

## M5 tasks

M5, skirmish complete and the faithfulness harness, runs beside M4e to M4g (D-087) on
`m5-skirmish-fidelity` in `build/worktrees/m5`, in six parts
([plan](design/m5-skirmish.md)): M5a the rules diff, M5b the combat checks, M5c the
countries and tech buildings, M5d the superweapons' warnings and sounds, M5e the Allied
and Soviet bots, M5f the Yuri bot, the four-player game and Wenbo's play-test.

- [x] Part plan and design notes `design/m5-skirmish.md`, `design/fidelity-harness.md`;
      D-130 to D-133
- [x] M5a: `--effective-rules-json`, `tools/fidelity/` (normalize, findings,
      explanations, report, effective, rules_diff, the CLI), their tests
- [x] M5a: the first run; fixes and explanations until nothing is unexplained;
      `docs/reports/fidelity.md`. The importer's rows for aircraft turn rate (D-134),
      carriers' aircraft and a disguise's own name; the harness's own fixes; key families
      committed, per-type reasons private (D-130). The four test maps with aircraft pass
      with the new turn rates
- [x] M5a: three review rounds (the last approves), M4d merged in, every commit checked,
      `docs/reports/M5a.md`; PR open against `m4d-yuri-infantry`
- [x] M5a: a fourth and a fifth review asked for changes: the diff accounts for every key of the
      sections it answers for, by the importer's own record, and for the keys they leave out
      (D-135), in the rules as they load; each committed reason says what it doesn't compare.
      The sixth approves the three parts, and its smaller findings are fixed
- [ ] M5a: three stacked PRs, to be merged together and in order once M4d is on `main`: #39, then
      the later reviews' fixes on `m5a-2-every-key` and `m5a-3-fifth-review`
- [x] M5b, on `m5b-combat-checks`: the combat map (`cases.lua`, `combat.lua`), `tools/fidelity/combat.py`,
      the report's renderers and the `combat` subcommand; four reviews and their fixes
- [x] M5b: the map and its three breaks on the stack's last build; [report](reports/M5b.md); PR on
      `m6a-3-batch-memory`
- [x] M5c, on `m5c-1-garrisons`: soldiers garrison neutral buildings and the battle bunker
      ([design](design/civilian-garrisons.md), D-139); test maps `garrison` and `bunker`
- [x] M5c: a weapon refuses the armors that it can't harm, and the brute's second blow
      ([design](design/weapons-by-armor.md), D-140); test map `brute`
- [x] M5c: tech buildings and secret labs ([design](design/tech-buildings.md), D-141), each type's
      prerequisites, and the weapons that upstream's units lack; test maps `tech-buildings`, `countries`
      and `armaments`
- [x] M5d: the superweapons' announcements, the Yuri side's announcer, and the import of voices and
      sounds ([design](design/announcements.md), D-142)
- [x] Build times (D-144) and speeds over land (D-145) from the game's rules, and the buildings'
      animations at the art rules' rate
- [x] M5e and M5f: three bots that use every side's units, powers and tech buildings, with modules for
      the slave miner and the grinder, and engine patches 0051 and 0052, which have them aim powers where
      they found something and count slave miners on the drive ([design](design/bots.md), D-143, D-146,
      D-148); test maps `bots`, `yuri-bot` and `four-sides`
- [x] M5c to M5f: four rounds of review, and the [report](reports/M5.md)
- [x] M5g, on `m5g-uncompared-values`: how far a blast reaches, how it falls off and what lying down saves
      come from the game's rules, and prism beams and elite Tesla bolts throw shrapnel
      ([design](design/blasts.md), D-149, D-150); test map `blasts`; [report](reports/M5g.md)
- [x] M5h, on `m5h-promotion`: what a unit has to destroy for each rank, what each rank brings it and
      whether it is trained come from the game's rules ([design](design/promotion.md), D-151); test map
      `promotion`; [report](reports/M5h.md)
- [x] M5i, on `m5i-speeds`: a factory plant discounts every kind it builds, buildings by their tab;
      civilian buildings see a cell; a unit moves as far a tick as the original's frame
      ([design](design/discounts.md), D-152, D-153); test map `plant`; [report](reports/M5i.md).
      M7's and M8's mission plays must run again once it is merged
- [x] M5j part 1, on `m5j-abilities`: Tesla troopers charge a coil by the original's count, only by
      aiming at it, and only a building the files call overpowerable takes a charge
      ([design](design/tesla-charge.md), D-154); test maps `tesla-charge` and `disc-drain`;
      [report](reports/M5j.md)
- [x] M5j part 2, on `m5j-crews`: a sold or destroyed building lets out a crew by the original's count,
      its owner's side's soldiers, an engineer and a technician by chance ([design](design/building-crews.md),
      D-155); test map `building-crews`, and `rules/test-no-crews.yaml` for maps that want none;
      [report](reports/M5j-2.md)
- [x] M5j part 3, on `m5j-values`: turn rates held to 127, the derrick's pay and capture sum, the gap's
      reach (D-156), and radiation as the original leaves it ([design](design/radiation.md), D-157); test map
      `radiation`; [report](reports/M5j-3.md)
- [x] M5k, on `m5k-four-choices`: what Wenbo left to Claude on 23 December. The industrial plant discounts
      without power, as the original's does (D-158); radiation's tint shows at every level (D-244); the game
      keeps its default speed (D-245); [report](reports/M5k.md)
- [ ] The rest of the values that nothing compares: how a unit aims (primary sources found), what a hit does
      beside its damage and the abilities whose unit only ModEnc gives
- [x] Wenbo's two skirmishes: played by four AIs in the installed app, at his word (D-248, M11b)

## M4e tasks

M4e, mutation, brute and reveal, ran beside M4d (D-087). It goes up as three stacked PRs, to be
merged in order after M4d and M5a: `m4e-1-mutation-mechanics` (the design and the code),
`m4e-2-test-maps` (the test maps and the first review's fixes) and `m4e-mutation-reveal` (the
later reviews' fixes and the [report](reports/M4e.md)).

 - [x] Design notes: `docs/design/genetic-mutation.md`, `brute.md`, `psychic-reveal.md`;
       D-090 to D-099
 - [x] Interfaces as compiling stubs, then core tests: `DetonateWeaponPower`,
       `MutatesOnDeath` and its effect, `RevealsAttackOrders`, the dashed line, the
       scripting properties
 - [x] Implementations delegated to the local models and reviewed
 - [x] Importer rows (NotHuman, Crushable, GuardRange, the mutator's weapon and its mode, the
       sensor's two ranges, the reveal's radius, the powers) with their tests; art rows
 - [x] Rules: `brute`, `yagntc`, `napsis` on the Yuri side, `camera.psychicreveal`,
       weapons, sequences; the AI's lists; two lints, for death animations and the
       mutation's search range
 - [x] Test maps `genetic-mutation` (20 cases), `brute` (9) and `psychic-reveal` (12, and one since),
       each case shown to fail under a break, or named in the report where none can show it;
       the mutator and the sensor added to `yuri-infantry`'s crew check
 - [x] Every commit checked; screenshots; four independent reviews and their fixes; report
 - [x] Every test map once on the whole stack, at M4g's tip ([M4g's report](reports/M4g.md))
 - [ ] PRs merged in order once M4d and M5a are on `main`, CI is green and every test map has passed
       at M4g's tip; `make import` after part 1 and again after part 3

## M4f tasks

M4f, the Yuri side's vehicles and ships (D-087): the gattlings, the tractor beam, the tank
bunker, the submarine and its missile, and ships' repair at a naval yard. It is finished
([report](reports/M4f.md)) and goes up as five stacked PRs on M4e's, to be merged in order:
`m4f-1-gattling-ship-repair`, `m4f-2-gattling-boomer`, `m4f-3-tank-bunker`,
`m4f-4-magnetron` and `m4f-vehicles-ships`.

- [x] Gattlings (`YTNK`, `YAGGUN`): design note `design/gattling.md`, D-100 and D-101; the
      trait and its rate, their tests; the importer's `[[gattling]]` row; the rules, art and
      the AI's lists; test map `gattling`, each case shown to fail when what it checks is
      broken
- [x] The submarine and its missile (`BSUB`, `CMISL`), test map `boomer`; ships' repair beside
      a naval yard (D-102), test map `ship-repair`
- [x] The tank bunker (`NATBNK`): design note `design/tank-bunker.md`, D-104 and D-105; the
      bunker's and the vehicle's traits, the move wrapper and the click properties for test
      maps; the importer's bonus and removal rows; test map `tank-bunker` and its breaks
- [x] The tractor beam (`TELE`): design note `design/tractor-beam.md`, D-106 to D-111; the
      lift's trait and motion, the beam's warhead, the lint and their tests; the importer's
      `[[unit_weapon]]` rows, the jumpjet rows and their three conversions; test map
      `tractor-beam` and its breaks
- [x] Every commit built and tested on its own, `pytest` in a clean tree as CI runs it, CI's
      own targets at each part's tip; M4f's five maps on its last part. Every map of the mod is
      played once more on the tip of M4's stack, in M4g
- [x] Screenshots; four independent reviews and their fixes; report
- [ ] The five PRs merged in order, after M4e's

## M4g tasks

M4g, the effects left behind (D-087): the chaos drone's gas, the virus's poison cloud and the
floating disc's drain. It is finished ([report](reports/M4g.md)) and goes up as three stacked
PRs on M4f's, to be merged in order: `m4g-1-berserk-gas`, `m4g-2-virus-cloud` and
`m4g-effects`.

- [x] The berserk gas (`CAOS`): design note `design/berserk-gas.md`, D-120 and D-121; the gas's
      warhead, the berserk unit, the area fire, the lint and their tests; the importer's rows for
      its time and its immunities; the drone and the AI's lists; test map `berserk-gas`
- [x] The poison cloud (`VIRUS`): design note `design/virus-cloud.md`, D-122 and D-123; the gas
      puffs, their motion and their cell's damage, their tests; the importer's `[[gas]]` and
      `[[effect]]` rows, D-126 and D-128; test map `virus-cloud`
- [x] The drain (`DISK`): design note `design/disc-drain.md`, D-124, D-125 and D-127; the drain's
      warhead and the drainable buildings, their tests; the importer's `[[drain]]` row; the disc,
      its dome and the AI's lists; test map `disc-drain`
- [x] A template's heirs that don't want it are reported (D-129); the slaves that a beam or the gas
      interrupts as they unload go back to work, two more cases of `slave-miner`
- [x] Each case that a break of the rules can fail fails under its break, 42 of them; the rest are
      named in the report
- [x] Every commit built and tested on its own; CI's own targets at each part's tip; every
      self-checking map of the mod once on M4's whole stack, 49 maps
- [x] Screenshots; five independent reviews and their fixes; report
- [ ] The three PRs merged in order, after M4f's; `make import` after each

## M6 tasks

M6, the HD art pipeline, runs beside M4 (D-087), in two parts with Wenbo's pick of the art
style between them ([design](design/hd-art.md)).

M6a, the pipeline and the pick ([report](reports/M6a.md)), goes up as three stacked PRs on
M4g's: `m6a-1-formats`, `m6a-2-palette-way` and `m6a-3-batch-memory`.

- [x] Design note `design/hd-art.md` and the format spec `design/classic-art-formats.md`
- [x] Decoders (PAL, SHP, TMP), Scale2x, colour maths, scenes, sheet, upscaler adapters and the
      prototype driver, with tests on synthetic sprites
- [x] Real-ESRGAN's ncnn build in `build/upscalers/`; MetalFX tool `yr-metalfx-upscale`
- [x] First sheet, 16 December; the first review found its frames misplaced, its edges coarse
      and its batch able to keep old art, so **it is not to be judged by**
- [x] The review's fixes; HD art stays in the game's palettes and formats (D-160); estimate of
      the texture memory at x1, x2 and x4
- [x] The second review's fixes; the new sheet of 19 December, with a walk cycle, and beside it
      the same pictures in the models' own colours
- [x] The third and fourth reviews and their fixes; report
- [ ] The three PRs merged in order, after M4g's
- [x] **Wenbo's pick, 19 December:** two styles and a setting that chooses (D-162)

M6b, the batch and the run time, for both styles:

- [x] Batch and its list of files (D-165); the world's render scale (engine patch 0060, D-163);
      HD sprites and terrain (0061, D-164); the setting with its three values
- [x] All art made and installed in both styles
- [x] Player colour and edges in HD (screenshots); texture memory measured at x2 and x4
- [x] Four reviews and their fixes; report; two PRs

M6d, the files whose colours drift (task 117): Wenbo's pick of 22 December, Scale2x for any HD file
whose colours drift from its classic one's (D-166; [design](design/hd-art.md), "Colours that drift").

- [x] The measure and each model's limit, from sheets of both styles' files on either side of it
- [x] Installing draws the files past their model's limit with Scale2x; tests
- [x] Installed on this Mac, and sheets of the files it picked for Wenbo; three reviews; PR, whose body is the report

M6e, the listing's odd palettes (task 123, found by M6d's third review): the art listing gave a few
fields the wrong palette or none, so the batch made some of their art in colours that the game doesn't
draw it in, and measured some in too few palettes ([design](design/hd-art.md), "The batch").

- [x] Garrisoned soldiers' muzzle flashes, the footprint of a power that grants a condition, an order's
      flash, the tiles that show where a building goes and a sequence preview's own sequence, each in the
      palette that the game draws it in; a test for each, and one that every field the tables name is
      declared where they say
- [x] The tiles that the engine looks up by theater, in each theater as it does; of what a wall, a
      gate or a low bridge draws, only its body joined to its neighbours (elevated bridges: task 127)
- [x] The files that changed made again and installed, and checked on a sheet
- [x] Four reviews; PR, whose body is the report

M6f, a high bridge's hard edges (task 127, found by M6e's fourth review): the art listing didn't know a high
bridge's pieces, so the batch made them with soft edges, unlike a low bridge's ([design](design/hd-art.md), "The
batch"; D-167).

- [x] The pieces known by their radar colour, the bridge's terrain, and the map world's trait taken off the
      joined list, a test for each; a lint fails the YAML check if upstream's rules stop giving the pieces
      that the mission importer places that colour; the high-bridge test map draws its deck
- [x] The files that changed made again and installed, and the deck looked at in each style: the lines
      where pieces meet are fainter in most places, not gone, a seam of colour (known gap, task 128)
- [x] A building's placement grid looked at in HD: no seams; a few single pixels overlap near corners
- [x] Two reviews; PR, whose body is the report

M6g, a high bridge's pieces among copies of themselves (task 128, M6f's known gap): each piece was
upscaled on its own, so where two meet, its edges had colours bled from its own pixels, not its
neighbour's ([design](design/hd-art.md), "The pipeline"; D-168). And task 129, the look at where
walls' and low bridges' pieces meet, which found the low bridges see-through in HD (D-169).

- [x] A trial against decks upscaled whole: among its copies, a piece meets its neighbours as in the
      whole deck; alone, with a wider rim, or drawn over its copies, it doesn't
- [x] The listing gives each piece's frames the step to the next piece, by the importer's table, now
      shared with the lint, on an isometric grid; the batch upscales each such frame among its copies
      and takes what shows; tests, and planted bugs
- [x] The pieces' files made again and installed; the high-bridge test map lays a deck of each
      piece, and in each style no line shows where pieces meet, nor at a deck's ends
- [x] Where the pieces of walls and low bridges meet, looked at in each style (task 129): in HD, both
      kinds of low bridge showed the ground through every other row, which won the depth test against
      their lift of half a pixel. Lifted a pixel more, they are whole in every style, and classic
      draws them as before, on the new low-bridges test map (D-169). A concrete low bridge's centre
      lines still jog where pieces meet, and a faint line shows where `cakrmw`'s meet in the natural
      style (known gaps)
- [x] Five reviews; PR, whose body is the report

## M7 tasks

M7, the campaign framework and the Allied campaign of Yuri's Revenge, is finished and up for merge
as `m7-01-mission-dump` to `m7-15-report`, on top of M5c's `m5c-3-bots` ([report](reports/M7.md)).
It plays a mission's own triggers, teams and houses instead of a script written for each mission
(D-190; [the player](design/mission-player.md), [the triggers](design/mission-triggers.md)).

- [x] Design notes; D-190 to D-192; engine patch 0070
- [x] The import of a mission's triggers, teams, scripts, houses and strings; its first review's findings
- [x] The trigger engine, the teams with their script steps, the houses with their bases; their first
      reviews' findings
- [x] The campaign's rules: difficulty, crates, blasts, cheering
- [x] Test maps: `mission-triggers`, `mission-teams`, `mission-arrivals`, `mission-houses`, each with its
      planted faults
- [x] Occupying a tank bunker, teams that arrive by plane, what the destroying actions' damage counts as
- [x] Garrisoning neutral buildings and a house's own battle bunker, on M5c's garrisons
- [x] Ten rounds of independent review; the last one approved
- [x] The map importer for missions: theaters, civilian buildings, the map's own rules, the game's own AI
      triggers (D-196 to D-199, D-201)
- [x] The seven missions, each played from its start to a win and to a loss on every difficulty
      (`play_mission.py`, D-200)
- [x] The campaign menu, briefings and objectives
- [x] Report, PRs

## M8 tasks

M8, the Soviet campaign of Yuri's Revenge, is finished and up for merge as `m8a-mission-kinds` to `m8h-soviet-campaign`,
on top of M7's `m7-15-report` ([report](reports/M8.md)). Its missions are built and played by M7's tools. Most of the
work was what those missions showed to be missing in the player ([its note](design/mission-player.md)).

- [x] Events, actions and script steps that M7's missions didn't have; engine patch 0080 (D-210 to D-212)
- [x] What stands on the maps, and the real values of the missions' buildings, the Allied campaign's too
- [x] The expansion's own music (D-213)
- [x] What a building's flags say of it (D-214)
- [x] Captures and gifts, a second house under the player's orders, teams that change sides or come again; engine
      patch 0081 (D-215 to D-218)
- [x] Who may build what, in missions and in skirmishes (D-219)
- [x] The seven missions, each played goal by goal to a win, and to a loss, on every difficulty (D-220)
- [x] A house's base plan also puts up what nobody builds otherwise, which the first Allied mission needs (D-207)
- [x] Test maps, each with its planted mistakes; independent reviews of every part; report, PRs

## M9 tasks

M9, the Allied campaign of the first Red Alert 2, is finished and up for merge as `m9a-first-game-maps` to
`m9f-particle-systems` ([report](reports/M9.md)). Its missions are the same kind of data as the expansion's (D-190),
built and played by M7's and M8's tools; the work was what they ask of the game that the expansion's missions never did.

- [x] The first game's mission maps, built beside the expansion's, each with its own game's rules (D-221)
- [x] What the player discovers by their own means, also after a spy darkens the map (D-223)
- [x] The ship, the plane and the animations that only these missions name (D-224 to D-226)
- [x] Six events of the later campaigns' triggers (task 97); more steps of the computer's scripts and actions of its
      triggers
- [x] Slave miners that stay at their work; buildings that can be neither sold nor repaired, in what a house must lose
- [x] Lightning storms that triggers start
- [x] Crates that give to all around them
- [x] What scripts play by number (task 98)
- [x] Particle systems that put smoke and sparks at a waypoint (D-222)
- [x] A controller's takeover is an attack that does no harm (D-228); the test driver gets into buildings
- [x] The bugs that playing found, each fixed with a case that fails without the fix
- [x] Every mission won and lost by its own triggers on every difficulty; test maps with planted mistakes; an
      independent review; report, PRs

## M11 tasks

Branch `m11-mac-app`: the steps of the packaged app that depend on no other milestone. The
rest waits for the campaigns and for M6's art. M11b, on `m11b-app-trial`: the final check. M11d, on
`m11d-dmg`: the disk image.

- [x] Design note `design/mac-app.md`; D-240 to D-243
- [x] The app, archives of it and copies of the imported files kept out of git
- [x] The category and the oldest macOS of both apps
- [x] `platform/macos/package-app.sh`, `platform/macos/start-game.sh` and
      `tools/macos/check_app.py`, tested with stand-ins
- [x] The content installer finds the game's folder, as the app has no checkout to install
      from, and gives no file its name before it is whole
- [x] Rehearsed offline, with the installed .NET runtime in place of the published one: the app
      runs without its checkout, draws with Metal, also after it restarts itself, and installs
      stand-ins for the archives, also after an installation that was cut off
- [x] After a fatal error the launcher offers the logs (engine patch 0110), tried with the
      rehearsal's app
- [x] On top of the stack, after the answers to the reviews; report M11a and its PR
- [x] The first real build (21 Dec, his word for the downloads): one fault of the packaging
      mended; the first click on a button stops the game until #67 is merged
- [x] The menus clicked through and a skirmish played in the packaged app, with #67's line
      borrowed (21 Dec)
- [x] On a screen: Retina in the app's own pictures; full screen and Game Mode in M11a. The
      installer's buttons with the real archives, the Dock's icon and a restart from the
      settings are known gaps of M11b
- [x] The switch between classic and HD art (M6b); no game controller, by Wenbo's answer of
      24 Dec. The app's own icon is a known gap
- [x] Wenbo's two skirmishes, played by four AIs in the installed app at his word (D-248)
- [x] The acceptance as a new account, by itself (D-248); M11b's report and PR
- [x] A disk image for his other Macs, with an installer of the game's files, the cheats in every game, and
      text input only for the focused widget (D-249, D-246 amended, D-262); M11d's report and PR

## Left for later

- **The dominator and a submarine under water** (open question 8 of the design note): no map
  that carries the power has water yet; M5's skirmish maps will.
- **Mind control's sounds**, the dominator's warnings and EVA notifications: M5, with the
  faithfulness pass.
- **Units that upstream leaves without `MindControllable`**: M5's faithfulness pass compares
  every unit's immunity with the original's rules for it.
- **The design note's open questions**, eight on how the original game behaves at mind
  control's edges: M5's faithfulness pass checks each against the game.
- **The AI's count of slave miners**, the sound of a slave freed and a slave's voice: M5
  (D-072); the dominator, which the bot neither builds nor fires yet, and the Yuri side's
  stolen technology, which no type asks for yet: M5, which tunes the bot and compares every
  side's prerequisites.
- **What a Yuri type takes from its counterpart** (D-083): a key its section leaves out
  keeps the counterpart's imported value, and a removal row's removal reaches it whatever
  its section says: M5's rules diff, which compares every type's effective values with the
  original's.
- **Which transports take the slave miner** (D-077), whether the AI grinds, and M4b's
  choices that ModEnc doesn't settle: M5's faithfulness pass.
- **The M4d note's open questions** (the reactor's occupants on its death and under damage,
  who may board it, whether the vats copy every soldier), the vats' cash for a soldier who
  walks in, an initiate aboard an IFV, every side's crews (D-085, D-086), and the initiate's
  voice and its blast's sound and the dogs' own voices: M5's faithfulness pass.
- **Test maps play on the OpenGL fallback**, whose Apple layer sometimes kills a game
  before its script starts (exit 139: 18 of the 2,120 runs whose logs remain, from 12 to
  16 December, ten of them on the 16th, when six sessions and the local models shared the
  Mac's memory); the parallel tracks play such a game again (`build/parallel/README.md`).
- **`yuri-base` waits a fixed three seconds** before it packs the Yuri yard up, for the
  yard's build-up, whose length the import gives; offering the pack-up until it takes, as
  `sale-ejects-alive` now offers its sale, would end that dependence.
- **CI's Python tools aren't pinned** (M4c's report): `requirements-dev.txt` gives only the
  lowest versions, so a new release of `ruff` or `mypy` can fail a PR on code it didn't
  change; pinning them, and raising them on purpose, is a change of its own.

## Blockers / waiting on Wenbo

- **M13's import from the Files app:** its test on a simulator waits for a restart of the Mac, whose simulators
  have answered no app call since a disk image wedged a system service on 24 December; a run on the iPhone or the
  iPad needs the game's folder in iCloud Drive.
- **`make import` after pulling `main`:** since M4c, `make` requires the lobby's flags
  image, which the import writes from your files.
- **The Yuri flag's layout (D-082),** a visual choice: the original's icon keeps its emblem
  on the left, so in the lobby's list it reads the other way round from upstream's nine
  flags; taking every country's flag from your files instead would make them agree.
- **M1's screenshots in the history:** `57fc309` took the three game screenshots out of
  `m1-stock-ra2`, but the merges of #4 and #5 brought that branch's earlier commits, and the
  screenshots with them, into `main`'s history. Taking them out of it needs a rewrite of
  `main`, which only you can decide on.
- While the Mac's screen is locked, the game can't show a window, and with VSync on OpenGL
  stops at the first frame: SDL's Cocoa swap waits for a display-link tick that never
  comes. With `Graphics.VSync=False` it runs. Metal's pacing doesn't block there, as the
  hidden-window pacing tests show (`5f37791`).
- `screencapture` has no Screen Recording permission. Screenshots go through the dev app
  (`platform/macos/dev-app.sh`) and computer use instead; nothing needed unless you want
  full-screen captures.
- **Power cuts:** the Mac mini and LM Studio come back without their models, and Wenbo
  reloads them. Suggested, not done: the Mac mini's "Start up automatically after a power
  failure", LM Studio's server auto-start, and a UPS.

## Toolchain

Checked 2026-12-11 on the MacBook Pro (Apple M5 Max, 64 GB).

| Tool | Version | Notes |
|------|---------|-------|
| macOS | 27.2.1 (26B8132), arm64 | |
| Xcode | 27.3 (27C47), checked 2026-12-22 | installed; `xcode-select` points at the CLT, and scripts pick Xcode with `DEVELOPER_DIR`. Its first-launch components were installed by Wenbo on 22 December (M12); the iOS 27.3 SDK and the iOS 27.2 simulator runtime are there |
| Swift | 6.4.2 (Xcode 27.2's toolchain, through `DEVELOPER_DIR`; the CLT's is 6.3.1) | `platform/apple/metal` needs Swift 6.4 for `@c @implementation` (D-028); checked 2026-12-12 |
| Metal Shading Language | 3.2, compiled at run time (D-020) | the offline Metal Toolchain isn't installed |
| Xcode CLT | xcode-select 2418, Apple clang 21.0.0 | |
| .NET SDK | 6.0.428 (runtime 6.0.36), osx-arm64, in `~/.dotnet`, on PATH via `~/.zprofile` | matches the pinned engine; the repository's `global.json` picks it |
| .NET SDK for iOS | 10.0.405 (runtime 10.0.16) beside 6.0 in `~/.dotnet`, with the iOS workload set 10.0.405.2 (`ios` 27.3.10074), checked 2026-12-22 | only `platform/ios` builds with it, picked by its own `global.json` (D-251, M12) |
| OpenRA engine | `release-20250330` since M2 (targets .NET 6, `net6.0`; D-015) | native libs SDL2, FreeType, OpenAL Soft, Lua 5.1 are arm64 |
| Python | 3.12.16 venv for tooling (`.venv`); Homebrew default 3.15.3; system 3.9.6 | D-008 |
| Python tooling | ruff 0.17.7, mypy 2.4.1, pytest 9.2.0, pytest-cov 7.1.0, mcp 2.3.0 | CI installs the newest that `requirements-dev.txt` allows: mypy 2.5.0 on 16 December |
| Homebrew | 7.0.21 | |
| CMake | 4.5.2 (Homebrew), checked 2026-12-22 | builds the iOS app's native libraries (`platform/ios/native`, M12) |
| git / gh | 2.50.1 (Apple) / 2.107.0 | `gh` signed in |
| ShellCheck / Luacheck / Lua | 0.12.0 / 1.2.0 / 5.5.1 (`luac -p` for `make check-scripts`) | |
| LM Studio / `lms` | 0.4.30+2, server on `localhost:1234` | |
| Model | `qwen4-35b-a3b-uncensored`, loaded with 128k context, 1 slot (D-010) | reasoning model; ~37 GiB resident |
| HD upscalers (M6) | `realesrgan-ncnn-vulkan` 20220424 (Real-ESRGAN v0.2.5.0, universal), in a worktree's `build/upscalers/`; MetalFX through `yr-metalfx-upscale` (Swift package, macOS 15 API) | checked 2026-12-16; D-161 |
| Other delegation machines | MacBook Pro (2) at `MacBook-Pro-2.local:12345` (Qwen 35B, 8K, 4 slots); Mac mini at `wenbo-mac-mini-2024.local:1234` (Gemma 26B, 8K, 4 slots) | all three LM Studios are linked, so any server reaches any loaded model; see `docs/LOCAL_LLM.md`; checked 2026-12-12 with `lms ps` |
