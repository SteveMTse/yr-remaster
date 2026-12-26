## ingame-player.yaml
button-sidebar-rail-menu = 菜单

## ingame-touch-hud.yaml
button-production-bar-groups-tooltip = 选择建造类别
button-production-bar-next-row-tooltip = 更多可建造项
button-command-column-more-tooltip = 更多命令和姿态

## touch.yaml: the closed iPhone Duo's button that opens the control groups, and the line below their pad.
label-touch-groups = 编队
label-touch-groups-hint = 轻点选中编队；按住将当前选择编入

## The sidebar's button that opens the Cheats tab keeps upstream's message id: a message here replaces upstream's.
button-top-buttons-debug-tooltip = 作弊

## ingame-cheats.yaml, CheatsMenuLogic
label-cheats-panel-title = 作弊
checkbox-cheats-panel-god-mode = 无敌模式
button-cheats-panel-promote-selected = 提升所选单位
button-cheats-panel-win-mission = 赢得任务

## The game menu's tabs are upstream's but for the Debug tab, which is our Cheats. A message here replaces upstream's
## whole.
menu-game-info =
    .objectives = 目标
    .briefing = 简报
    .options = 选项
    .debug = 作弊
    .chat = 聊天

## mainmenu.yaml, PreviewMenuLogic: main menu 2, its entries and the kind, headline, detail and button of each one's
## preview.
button-preview-menu-continue = 继续
label-preview-menu-continue-kicker = 上一局
label-preview-menu-skirmish-saved = 遭遇战，于离开时保存
label-preview-menu-mission-saved = 任务，于离开时保存

button-preview-menu-campaign = 战役
label-preview-menu-campaign-kicker = 战役
label-preview-menu-campaign-headline = 进行剧情任务
label-preview-menu-campaign-detail = 可从任意任务开始
button-preview-menu-choose-mission = 选择任务

button-preview-menu-skirmish = 遭遇战
label-preview-menu-skirmish-kicker = 遭遇战
label-preview-menu-skirmish-headline = 对战电脑
label-preview-menu-skirmish-detail = 选择地图和对手
button-preview-menu-set-up = 设置

button-preview-menu-multiplayer = 多人游戏
label-preview-menu-multiplayer-kicker = 多人游戏
label-preview-menu-multiplayer-headline = 在你的网络中对战
label-preview-menu-multiplayer-detail = 加入或创建游戏
button-preview-menu-find-games = 查找游戏

button-preview-menu-load = 读取游戏
label-preview-menu-load-kicker = 读取游戏
label-preview-menu-load-headline = 继续已保存的游戏
label-preview-menu-load-detail = 你保存过的所有游戏
button-preview-menu-open = 打开

button-preview-menu-replays = 录像
label-preview-menu-replays-kicker = 录像
label-preview-menu-replays-headline = 观看以往的对局
label-preview-menu-replays-detail = 你录制的对局
button-preview-menu-watch = 观看

button-preview-menu-settings = 设置
label-preview-menu-settings-kicker = 设置
label-preview-menu-settings-headline = 显示、声音和操作
label-preview-menu-settings-detail = 保留到下一局游戏

button-preview-menu-extras = 附加内容
label-preview-menu-extras-kicker = 附加内容
label-preview-menu-extras-headline = 音乐、制作人员等
label-preview-menu-extras-detail = 其余内容尽在此处
button-preview-menu-music = 音乐
button-preview-menu-credits = 制作人员
button-preview-menu-new-map = 新建地图
button-preview-menu-edit-map = 编辑地图
button-preview-menu-asset-browser = 资源浏览器
button-preview-menu-game-files = 游戏文件

button-preview-menu-quit = 退出
label-preview-menu-quit-kicker = 退出
label-preview-menu-quit-headline = 离开游戏
label-preview-menu-quit-detail = 你的设置会被保留

label-preview-menu-keys = 方向键选择，回车键开始

## hotkeys.yaml: the Mac's shortcuts on main menu 2.
hotkey-description-main-menu-load = 读取游戏
hotkey-description-main-menu-settings = 设置
hotkey-description-main-menu-quit = 退出

## hotkeys.yaml: saving the game at a key (D-416).
hotkey-description-quick-save = 快速保存

## The original's commands (docs/design/original-commands.md)
hotkey-description-next-unit = 下一个单位
hotkey-description-previous-unit = 上一个单位
hotkey-description-guard-area = 区域警戒
hotkey-description-waypoint-mode = 路径点模式
label-hotkeys-panel-key-layout-dropdown = 按键布局：
options-key-layout =
    .original = 原版
    .openra = OpenRA
    .custom = 自定义

## ingame-score.yaml: the score table at a game's end (D-418).
label-game-score-time = 游戏时长：{ $time }
label-game-score-units = 单位
label-game-score-buildings = 建筑
label-game-score-credits = 资金
label-game-score-destroyed = 摧毁
label-game-score-lost = 损失
label-game-score-earned = 收入

## ingame-menu.yaml: the game menu's speed slider (D-417).
label-game-speed = 游戏速度：{ $speed }

## GameSpeeds in mod.yaml: the two fastest say how much faster than Normal they are.
game-speed =
    .double = 2 倍速
    .triple = 3 倍速

## settings.yaml: the settings' tabs, as messages so that they are translated (D-423)
button-settings-tab-display = 显示
button-settings-tab-audio = 音频
button-settings-tab-input = 输入
button-settings-tab-hotkeys = 快捷键
button-settings-tab-advanced = 高级

## settings-display.yaml: the interface's language (D-423)
label-language-dropdown = 语言：
dialog-language-restart =
    .title = 重新启动以更改语言
    .prompt = 游戏重新启动后将显示新语言，进行中的游戏将会结束。是否立即重新启动？
    .confirm = 立即重启
    .cancel = 稍后

dialog-language-next-start =
    .title = 语言已更改
    .prompt = 游戏下次启动时将显示新语言。
    .confirm = 确定
