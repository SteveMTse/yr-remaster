## MissionViewLogic
label-mission-countdown = { $text } { $time }

## ingame-player.yaml
button-sidebar-rail-menu = Menu

## ingame-touch-hud.yaml
button-production-bar-groups-tooltip = Choose what to build
button-production-bar-next-row = >
button-production-bar-next-row-tooltip = More to build
button-command-column-more = ...
button-command-column-more-tooltip = More commands and stances

## touch.yaml: the closed iPhone Duo's button that opens the control groups, and the line below their pad.
label-touch-groups = Groups
label-touch-groups-hint = Tap selects; hold puts the selection in it

## The sidebar's button that opens the Cheats tab keeps upstream's message id: a message here replaces upstream's.
button-top-buttons-debug-tooltip = Cheats

## ingame-cheats.yaml, CheatsMenuLogic
label-cheats-panel-title = Cheats
checkbox-cheats-panel-god-mode = God Mode
button-cheats-panel-promote-selected = Promote Selected
button-cheats-panel-win-mission = Win Mission

## The game menu's tabs are upstream's but for the Debug tab, which is our Cheats. A message here replaces upstream's
## whole.
menu-game-info =
    .objectives = Objectives
    .briefing = Briefing
    .options = Options
    .debug = Cheats
    .chat = Chat

## mainmenu.yaml, PreviewMenuLogic: main menu 2, its entries and the kind, headline, detail and button of each one's
## preview.
button-preview-menu-continue = Continue
label-preview-menu-continue-kicker = LAST GAME
label-preview-menu-skirmish-saved = Skirmish, saved when you left it
label-preview-menu-mission-saved = Mission, saved when you left it

button-preview-menu-campaign = Campaign
label-preview-menu-campaign-kicker = CAMPAIGN
label-preview-menu-campaign-headline = Play the story missions
label-preview-menu-campaign-detail = Choose any mission to start
button-preview-menu-choose-mission = Choose a mission

button-preview-menu-skirmish = Skirmish
label-preview-menu-skirmish-kicker = SKIRMISH
label-preview-menu-skirmish-headline = Against the computer
label-preview-menu-skirmish-detail = Pick a map and your opponents
button-preview-menu-set-up = Set up

button-preview-menu-multiplayer = Multiplayer
label-preview-menu-multiplayer-kicker = MULTIPLAYER
label-preview-menu-multiplayer-headline = Play on your network
label-preview-menu-multiplayer-detail = Find a game or host one
button-preview-menu-find-games = Find games

button-preview-menu-load = Load game
label-preview-menu-load-kicker = LOAD GAME
label-preview-menu-load-headline = Pick up a saved game
label-preview-menu-load-detail = Every game you have saved
button-preview-menu-open = Open

button-preview-menu-replays = Replays
label-preview-menu-replays-kicker = REPLAYS
label-preview-menu-replays-headline = Watch past games
label-preview-menu-replays-detail = Your recorded games
button-preview-menu-watch = Watch

button-preview-menu-settings = Settings
label-preview-menu-settings-kicker = SETTINGS
label-preview-menu-settings-headline = Display, sound and controls
label-preview-menu-settings-detail = Kept for your next game

button-preview-menu-extras = Extras
label-preview-menu-extras-kicker = EXTRAS
label-preview-menu-extras-headline = Music, credits and more
label-preview-menu-extras-detail = Everything else, in one place
button-preview-menu-music = Music
button-preview-menu-credits = Credits
button-preview-menu-new-map = New map
button-preview-menu-edit-map = Edit a map
button-preview-menu-asset-browser = Asset browser
button-preview-menu-game-files = Game files

button-preview-menu-quit = Quit
label-preview-menu-quit-kicker = QUIT
label-preview-menu-quit-headline = Leave the game
label-preview-menu-quit-detail = Your settings are kept

label-preview-menu-keys = Arrow keys to choose, Return to start

## hotkeys.yaml: the Mac's shortcuts on main menu 2.
hotkey-description-main-menu-load = Load game
hotkey-description-main-menu-settings = Settings
hotkey-description-main-menu-quit = Quit

## hotkeys.yaml: saving the game at a key (D-416).
hotkey-description-quick-save = Quick save

## The original's commands (docs/design/original-commands.md)
hotkey-description-next-unit = Next unit
hotkey-description-previous-unit = Previous unit
hotkey-description-guard-area = Guard area
hotkey-description-waypoint-mode = Waypoint mode
label-hotkeys-panel-key-layout-dropdown = Key layout:
options-key-layout =
    .original = Original
    .openra = OpenRA
    .custom = Custom

## ingame-score.yaml: the score table at a game's end (D-418).
label-game-score-time = Game time: { $time }
label-game-score-units = Units
label-game-score-buildings = Buildings
label-game-score-credits = Credits
label-game-score-destroyed = Destroyed
label-game-score-lost = Lost
label-game-score-earned = Earned

## ingame-menu.yaml: the game menu's speed slider (D-417).
label-game-speed = Game speed: { $speed }

## GameSpeeds in mod.yaml: the two fastest say how much faster than Normal they are.
game-speed =
    .double = 2× speed
    .triple = 3× speed

## settings.yaml: the settings' tabs, as messages so that they are translated (D-423)
button-settings-tab-display = Display
button-settings-tab-audio = Audio
button-settings-tab-input = Input
button-settings-tab-hotkeys = Hotkeys
button-settings-tab-advanced = Advanced

## settings-display.yaml: the interface's language (D-423)
label-language-dropdown = Language:
options-language =
    .own = English

dialog-language-restart =
    .title = Restart to change the language
    .prompt = The game shows the new language once it starts again, and a game in progress ends. Restart now?
    .confirm = Restart now
    .cancel = Later

dialog-language-next-start =
    .title = Language changed
    .prompt = The game shows the new language the next time it starts.
    .confirm = OK
