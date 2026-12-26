## Buttons
button-cancel = 取消
button-retry = 重试
button-back = 返回
button-continue = 继续
button-quit = 退出

## Server Orders
notification-custom-rules = 此地图包含自定义规则，游戏体验可能有所不同。
notification-map-bots-disabled = 此地图已禁用电脑玩家。
notification-two-humans-required = 此服务器至少需要两名真人玩家才能开始对局。
notification-unknown-server-command = 未知的服务器命令：{ $command }。
notification-admin-start-game = 只有主机可以开始游戏。
notification-no-start-until-required-slots-full = 必需的位置未满，无法开始游戏。
notification-no-start-without-players = 没有玩家，无法开始游戏。
notification-insufficient-enabled-spawn-points = 需要启用更多出生点才能开始游戏。
notification-malformed-command = { $command } 命令格式错误。
notification-state-unchanged-ready = 已准备时无法更改状态。
notification-invalid-faction-selected = 所选阵营无效：{ $faction }。
notification-state-unchanged-game-started = 游戏开始后无法更改状态（{ $command }）。
notification-requires-host = 只有主机可以执行此操作。
notification-invalid-bot-slot = 无法将电脑玩家添加到有其他客户端的位置。
notification-invalid-bot-type = 电脑玩家类型无效。
notification-admin-change-map = 只有主机可以更换地图。
notification-player-disconnected = { $player } 已断开连接。
notification-team-player-disconnected = { $player }（队伍 { $team }）已断开连接。
notification-observer-disconnected = { $player }（观察者）已断开连接。
notification-unknown-map = 服务器上未找到该地图。
notification-searching-map = 正在资源中心搜索地图……
notification-admin-change-configuration = 只有主机可以更改配置。
notification-changed-map = { $player } 将地图更换为 { $map }。
notification-option-changed = { $player } 将 { $name } 更改为 { $value }。
notification-you-were-kicked = 你已被踢出服务器。
notification-admin-kicked = { $admin } 将 { $player } 踢出了服务器。
notification-kicked = { $player } 已被踢出服务器。
notification-temp-ban = { $admin } 临时封禁了 { $player }。
notification-admin-transfer-admin = 只有管理员可以将管理员权限转交给其他玩家。
notification-admin-move-spectators = 只有主机可以将玩家移至观察者。
notification-empty-slot = 该位置没有人。
notification-move-spectators = { $admin } 将 { $player } 移至观察者。
notification-nick-changed = { $player } 已改名为 { $name }。
notification-player-dropped = 一名玩家因超时被断开。
notification-connection-problems = { $player } 的连接出现问题。
notification-timeout-dropped = { $player } 因超时被断开。
notification-timeout-dropped-in =
    { $timeout ->
        [one] { $player } 将在 { $timeout } 秒后被断开。
       *[other] { $player } 将在 { $timeout } 秒后被断开。
    }
notification-error-game-started = 游戏已经开始。
notification-requires-password = 服务器需要密码。
notification-incorrect-password = 密码错误。
notification-incompatible-mod = 服务器运行的模组不兼容。
notification-incompatible-version = 服务器运行的版本不兼容。
notification-incompatible-protocol = 服务器运行的协议不兼容。
notification-you-were-banned = 你已被服务器封禁。
notification-you-were-temp-banned = 你已被服务器临时封禁。
notification-game-full = 游戏人数已满。
notification-new-admin = { $player } 现在是管理员。
notification-option-locked = { $option } 无法更改。
notification-invalid-configuration-command = 配置命令无效。
notification-admin-option = 只有主机可以设置该选项。
notification-error-number-teams = 无法解析队伍数量：{ $raw }。
notification-admin-kick = 只有主机可以踢出玩家。
notification-kick-self = 主机不能踢出自己。
notification-kick-none = 该位置没有人。
notification-no-kick-game-started = 游戏开始后只能踢出观察者和已战败的玩家。
notification-admin-clear-spawn = 只有管理员可以清除出生点。
notification-spawn-occupied = 你不能与其他玩家占用同一个出生点。
notification-spawn-locked = 该出生点已锁定给其他玩家位置。
notification-admin-lobby-info = 只有主机可以设置大厅信息。
notification-invalid-lobby-info = 发送的大厅信息无效。
notification-player-color-terrain = 颜色已调整，以免与地形过于相似。
notification-player-color-player = 颜色已调整，以免与其他玩家过于相似。
notification-invalid-player-color = 无法确定有效的玩家颜色，已随机选择一种颜色。
notification-invalid-error-code = 无法解析错误信息。
notification-master-server-connected = 已与主服务器建立通信。
notification-master-server-error = 与主服务器通信失败。
notification-game-offline = 游戏尚未在线公布。
notification-no-port-forward = 无法从互联网访问服务器端口。
notification-blacklisted-server-name = 服务器名称包含被禁止的词语。
notification-requires-authentication = 服务器要求玩家拥有 OpenRA 论坛账号。
notification-no-permission-to-join = 你没有加入此服务器的权限。
notification-slot-closed = 你的位置已被主机关闭。

## LobbySettingsNotification
notification-lobby-option = { $name }：{ $value }。

## ServerOrders, UnitOrders
notification-joined = { $player } 加入了游戏。
notification-lobby-disconnected = { $player } 已离开。

## UnitOrders
notification-game-has-started = 游戏已开始。
notification-game-saved = 游戏已保存。
notification-game-paused = { $player } 暂停了游戏。
notification-game-unpaused = { $player } 取消了暂停。

## Server
notification-game-started = 游戏开始。

## PlayerMessageTracker
notification-chat-temp-disabled =
    { $remaining ->
        [one] 聊天已禁用，请在 { $remaining } 秒后重试。
       *[other] 聊天已禁用，请在 { $remaining } 秒后重试。
    }

## VoteKickTracker
notification-unable-to-start-a-vote = 无法发起投票。
notification-insufficient-votes-to-kick = 票数不足，未能踢出玩家 { $kickee }。
notification-kick-already-voted = 你已经投过票了。
notification-vote-kick-started = 玩家 { $kicker } 发起了踢出玩家 { $kickee } 的投票。
notification-vote-kick-in-progress = { $percentage }% 的玩家已投票踢出玩家 { $kickee }。
notification-vote-kick-ended = 踢出玩家 { $kickee } 的投票未通过。

## GameInfoLogic
menu-game-info =
    .objectives = 目标
    .briefing = 简报
    .options = 选项
    .debug = 调试
    .chat = 聊天

## GameInfoObjectivesLogic, GameInfoStatsLogic
label-mission-in-progress = 进行中
label-mission-accomplished = 已完成
label-mission-failed = 失败

## GameInfoStatsLogic
label-client-state-disconnected = 已离开
label-mute-player = 屏蔽此玩家
label-unmute-player = 取消屏蔽此玩家
button-kick-player = 踢出此玩家
button-vote-kick-player = 投票踢出此玩家

dialog-kick =
    .title = 踢出 { $player }？
    .prompt = 该玩家将无法重新加入游戏。
    .confirm = 踢出

dialog-vote-kick =
    .title = 投票踢出 { $player }？
    .prompt = 该玩家将无法重新加入游戏。
    .prompt-break-bots =
    { $bots ->
        [one] 踢出游戏管理员也会同时踢出 1 个电脑玩家。
       *[other] 踢出游戏管理员也会同时踢出 { $bots } 个电脑玩家。
    }
    .vote-start = 发起投票
    .vote-for = 赞成
    .vote-against = 反对
    .vote-cancel = 弃权

notification-vote-kick-disabled = 此服务器已禁用投票踢人。

## GameTimerLogic
label-paused = 已暂停
label-max-speed = 最快速度
label-replay-speed = { $percentage }% 速度
label-replay-complete = 已完成 { $percentage }%

## LobbyLogic, InGameChatLogic
label-chat-disabled = 聊天已禁用
label-chat-availability =
    { $seconds ->
        [one] { $seconds } 秒后可以聊天……
       *[other] { $seconds } 秒后可以聊天……
    }

## LobbyLogic, ServerListLogic
label-bot-player = 电脑玩家

## IngameMenuLogic
menu-ingame =
    .leave = 离开
    .abort = 放弃任务
    .restart = 重新开始
    .surrender = 投降
    .load-game = 读取游戏
    .save-game = 保存游戏
    .music = 音乐
    .settings = 设置
    .return-to-map = 返回地图
    .resume = 继续游戏
    .save-map = 保存地图
    .exit-map = 退出地图编辑器

dialog-leave-mission =
    .title = 离开任务
    .prompt = 离开本局游戏并返回菜单？
    .confirm = 离开
    .cancel = 留下

dialog-restart-mission =
    .title = 重新开始
    .prompt = 确定要重新开始吗？
    .confirm = 重新开始
    .cancel = 留下

dialog-surrender =
    .title = 投降
    .prompt = 确定要投降吗？
    .confirm = 投降
    .cancel = 留下

dialog-error-max-player =
    .title = 错误：超过最大玩家数
    .prompt = 定义的玩家过多（{ $players }/{ $max }）。
    .confirm = 返回

## IngamePowerBarLogic
## IngamePowerCounterLogic
label-power-usage = 电力使用：{ $usage }/{ $capacity }
label-infinite-power = 无限

## IngameSiloBarLogic
## IngameCashCounterLogic
label-silo-usage = 储存使用：{ $usage }/{ $capacity }

## ObserverShroudSelectorLogic
options-shroud-selector =
    .all-players = 所有玩家
    .disable-shroud = 关闭迷雾
    .other = 其他

## ObserverStatsLogic
options-observer-stats =
    .none = 信息：无
    .basic = 基本
    .economy = 经济
    .production = 生产
    .support-powers = 支援能力
    .combat = 战斗
    .army = 军队
    .earnings-graph = 收入（图表）
    .army-graph = 军队（图表）

## WorldTooltipLogic
label-unrevealed-terrain = 未探索的地形

## DownloadPackageLogic
label-downloading = 正在下载 { $title }
label-fetching-mirror-list = 正在获取镜像列表……
label-downloading-from = 正在从 { $host } 下载 { $received } { $suffix }
label-downloading-from-progress = 正在从 { $host } 下载 { $received } / { $total } { $suffix }（{ $progress }%）
label-unknown-host = 未知主机
label-download-failed = 下载失败
label-verifying-archive = 正在校验压缩包……
label-archive-validation-failed = 压缩包校验失败
label-extracting-archive = 正在解压……
label-extracting-archive-entry = 正在解压 { $entry }
label-archive-extraction-failed = 压缩包解压失败
label-mirror-selection-failed = 在线镜像不可用，请从原版光盘安装。

## InstallFromSourceLogic
label-detecting-sources = 正在检测驱动器
label-checking-sources = 正在检查来源
label-searching-source-for = 正在搜索 { $title }
label-content-package-installation = 选择要安装的内容包：
label-game-sources = 游戏来源
label-digital-installs = 数字版安装
label-game-content-not-found = 未找到游戏内容
label-alternative-content-sources = 请插入或安装以下任一内容来源：
label-installing-content = 正在安装内容
label-copying-filename = 正在复制 { $filename }
label-copying-filename-progress = 正在复制 { $filename }（{ $progress }%）
label-installation-failed = 安装失败
label-check-install-log = 详情请参阅日志目录中的 install.log。
label-extracting-filename = 正在解压 { $filename }
label-extracting-filename-progress = 正在解压 { $filename }（{ $progress }%）

## ModContentLogic
button-manual-install = 手动安装

## KickClientLogic
dialog-kick-client =
    .prompt = 踢出 { $player }？

## KickSpectatorsLogic
dialog-kick-spectators =
    .prompt =
    { $count ->
        [one] 确定要踢出 1 名观察者吗？
       *[other] 确定要踢出 { $count } 名观察者吗？
    }

## LobbyLogic
options-slot-admin =
    .add-bots = 添加
    .remove-bots = 移除
    .configure-bots = 配置电脑玩家
    .teams-count = { $count } 队
    .humans-vs-bots = 真人对电脑
    .free-for-all = 各自为战
    .configure-teams = 配置队伍

## LobbyLogic, InGameChatLogic
button-general-chat = 全体
button-team-chat = 队伍

## LobbyOptionsLogic, MissionBrowserLogic
label-not-available = 不可用

## LobbyUtils
options-lobby-slot =
    .slot = 位置
    .open = 开放
    .closed = 关闭
    .bots = 电脑玩家
    .bots-disabled = 已禁用电脑玩家

## MapPreviewLogic
label-connecting = 正在连接……
label-downloading-map = 正在下载 { $size } kB
label-downloading-map-progress = 正在下载 { $size } kB（{ $progress }%）
button-retry-install = 重试安装
button-retry-search = 重试搜索
## also MapChooserLogic
label-created-by = 作者：{ $author }

## SpawnSelectorTooltipLogic
label-disabled-spawn = 已禁用的出生点
label-available-spawn = 可用的出生点

## DisplaySettingsLogic
options-camera =
    .close = 近
    .medium = 中
    .far = 远
    .furthest = 最远

options-display-mode =
    .windowed = 窗口
    .legacy-fullscreen = 全屏（旧式）
    .fullscreen = 全屏

label-video-display-index = 显示器 { $number }

options-status-bars =
    .standard = 标准
    .show-on-damage = 受损时显示
    .always-show = 始终显示

options-target-lines =
    .automatic = 自动
    .manual = 手动
    .disabled = 关闭

checkbox-frame-limiter = 启用帧率限制（{ $fps } FPS）

## HotkeysSettingsLogic
label-original-notice = 默认为“{ $key }”
label-duplicate-notice = 此快捷键已在“{ $context }”场景中用于“{ $key }”
hotkey-context-any = 任意

## InputSettingsLogic
options-mouse-scroll-type =
    .disabled = 关闭
    .standard = 标准
    .inverted = 反向
    .joystick = 摇杆

## InputSettingsLogic, IntroductionPromptLogic
options-control-scheme =
    .classic = 经典
    .modern = 现代

## SettingsLogic
dialog-settings-save =
    .title = 需要重新启动
    .prompt = 部分更改需要在重新启动游戏后
    才会生效。
    .cancel = 继续

dialog-settings-restart =
    .title = 立即重新启动？
    .prompt = 部分更改需要在重新启动游戏后
    才会生效。是否立即重新启动？
    .confirm = 立即重启
    .cancel = 稍后重启

dialog-settings-reset =
    .title = 重置{ $panel }
    .prompt = 确定要重置此面板中的
    所有设置吗？
    .confirm = 重置
    .cancel = 取消

## AssetBrowserLogic
label-all-packages = 所有资源包
label-length-in-seconds = { $length } 秒

## ConnectionLogic
label-connecting-to-endpoint = 正在连接到 { $endpoint }……
label-could-not-connect-to-target = 无法连接到 { $target }
label-unknown-error = 未知错误
label-password-required = 需要密码
label-connection-failed = 连接失败
notification-mod-switch-failed = 切换模组失败。

## GameSaveBrowserLogic
dialog-rename-save =
    .title = 重命名存档
    .prompt = 输入新的文件名：
    .confirm = 重命名

dialog-delete-save =
    .title = 删除所选存档？
    .prompt = 删除“{ $save }”。
    .confirm = 删除

dialog-delete-all-saves =
    .title = 删除所有存档？
    .prompt =
    { $count ->
        [one] 删除 { $count } 个存档。
       *[other] 删除 { $count } 个存档。
    }
    .confirm = 全部删除

notification-save-deletion-failed = 无法删除存档文件“{ $savePath }”。详情请参阅日志。

dialog-overwrite-save =
    .title = 覆盖存档？
    .prompt = 覆盖 { $file }？
    .confirm = 覆盖

## MainMenuLogic
label-loading-news = 正在加载新闻
label-news-retrieval-failed = 获取新闻失败：{ $message }
label-news-parsing-failed = 解析新闻失败：{ $message }
label-author-datetime = { $author } 发布于 { $datetime }

## MapChooserLogic
label-all-maps = 所有地图
label-no-matches = 没有匹配项
label-player-count =
    { $players ->
        [one] { $players } 名玩家
       *[other] { $players } 名玩家
    }
label-map-size-huge = （超大）
label-map-size-large = （大）
label-map-size-medium = （中）
label-map-size-small = （小）
label-map-searching-count =
    { $count ->
        [one] 正在 OpenRA 资源中心搜索 { $count } 张地图……
       *[other] 正在 OpenRA 资源中心搜索 { $count } 张地图……
    }
label-map-unavailable-count =
    { $count ->
        [one] 在 OpenRA 资源中心未找到 { $count } 张地图
       *[other] 在 OpenRA 资源中心未找到 { $count } 张地图
    }

notification-map-deletion-failed = 无法删除地图“{ $map }”。详情请参阅 debug.log 文件。

dialog-delete-map =
    .title = 删除地图
    .prompt = 删除地图“{ $title }”？
    .confirm = 删除

dialog-delete-all-maps =
    .title = 删除地图
    .prompt = 删除此页上的所有地图？
    .confirm = 删除

options-order-maps =
    .player-count = 玩家数
    .title = 标题
    .date = 日期
    .size = 大小

## MissionBrowserLogic
dialog-no-video =
    .title = 未安装视频
    .prompt = 游戏视频可以通过模组选择器中的
    “管理内容”菜单安装。
    .cancel = 返回

dialog-cant-play-video =
    .title = 无法播放视频
    .prompt = 视频播放时出现问题。
    .cancel = 返回

## MusicPlayerLogic
label-sound-muted = 声音已在设置中静音。
label-no-song-playing = 没有正在播放的歌曲

## MuteHotkeyLogic
label-audio-muted = 已静音。
label-audio-unmuted = 已取消静音。

## PlayerProfileLogic
label-loading-player-profile = 正在加载玩家资料……
label-loading-player-profile-failed = 加载玩家资料失败。

## ProductionTooltipLogic, EncyclopediaLogic
label-requires = 需要 { $prerequisites }。

## ReplayBrowserLogic
label-duration = 时长：{ $time }

options-replay-type =
    .singleplayer = 单人游戏
    .multiplayer = 多人游戏

options-winstate =
    .victory = 胜利
    .defeat = 失败

options-replay-date =
    .today = 今天
    .last-week = 最近 7 天
    .last-fortnight = 最近 14 天
    .last-month = 最近 30 天

options-replay-duration =
    .very-short = 5 分钟以内
    .short = 短（10 分钟）
    .medium = 中（30 分钟）
    .long = 长（60 分钟以上）

dialog-rename-replay =
    .title = 重命名录像
    .prompt = 输入新的文件名：
    .confirm = 重命名

dialog-delete-replay =
    .title = 删除所选录像？
    .prompt = 删除录像 { $replay }？
    .confirm = 删除

dialog-delete-all-replays =
    .title = 删除所有选中的录像？
    .prompt =
    { $count ->
        [one] 删除 { $count } 个录像。
       *[other] 删除 { $count } 个录像。
    }
    .confirm = 全部删除

notification-replay-deletion-failed = 无法删除录像文件“{ $file }”。详情请参阅 debug.log 文件。

## ReplayUtils
-incompatible-replay-recorded = 此录像录制于

dialog-incompatible-replay =
    .title = 不兼容的录像
    .prompt = 无法读取录像元数据。
    .confirm = 确定
    .prompt-unknown-version = { -incompatible-replay-recorded }未知版本。
    .prompt-unknown-mod = { -incompatible-replay-recorded }未知模组。
    .prompt-unavailable-mod = { -incompatible-replay-recorded }不可用的模组：{ $mod }。
    .prompt-incompatible-version = { -incompatible-replay-recorded }不兼容的版本：
    { $version }。
    .prompt-unavailable-map = { -incompatible-replay-recorded }不可用的地图：
    { $map }。

# SelectUnitsByTypeHotkeyLogic
nothing-selected = 未选择任何单位。

## SelectUnitsByTypeHotkeyLogic, SelectAllUnitsHotkeyLogic
selected-units-across-screen =
    { $units ->
        [one] 已选中屏幕内的 1 个单位。
       *[other] 已选中屏幕内的 { $units } 个单位。
    }

selected-units-across-map =
    { $units ->
        [one] 已选中地图上的 1 个单位。
       *[other] 已选中地图上的 { $units } 个单位。
    }

## ServerCreationLogic
label-internet-server-nat-A = 互联网服务器（UPnP/NAT-PMP
label-internet-server-nat-B-enabled = 已启用
label-internet-server-nat-B-not-supported = 不支持
label-internet-server-nat-B-disabled = 已禁用
label-internet-server-nat-C = ）：

label-local-server = 本地服务器：

dialog-server-creation-failed =
    .prompt = 无法监听端口 { $port }。
    .prompt-port-used = 请检查该端口是否已被占用。
    .prompt-error = 错误信息：“{ $message }”（{ $code }）。
    .title = 创建服务器失败
    .cancel = 返回

## ServerListLogic
label-players-online-count =
    { $players ->
        [one] { $players } 名玩家在线
       *[other] { $players } 名玩家在线
    }

label-search-status-failed = 查询服务器列表失败。
label-search-status-no-games = 未找到游戏，请尝试更改筛选条件。
label-no-server-selected = 未选择服务器

label-map-status-searching = 正在搜索……
label-map-classification-unknown = 未知地图

label-players-count =
    { $players ->
        [0] 没有玩家
        [one] 1 名玩家
       *[other] { $players } 名玩家
    }

label-bots-count =
    { $bots ->
        [0] 没有电脑玩家
        [one] 1 个电脑玩家
       *[other] { $bots } 个电脑玩家
    }

## ServerListLogic, ReplayBrowserLogic, ObserverShroudSelectorLogic
label-players = 玩家

## ServerListLogic, GameInfoStatsLogic
label-spectators = 观察者
label-spectators-count =
    { $spectators ->
        [0] 没有观察者
        [one] 1 名观察者
       *[other] { $spectators } 名观察者
    }

## ServerlistLogic, GameInfoStatsLogic, ObserverShroudSelectorLogic, SpawnSelectorTooltipLogic, ReplayBrowserLogic
label-team-name = 队伍 { $team }
label-no-team = 无队伍

label-playing = 游戏中
label-waiting = 等待中

label-other-players-count =
    { $players ->
        [one] 另外 1 名玩家
       *[other] 另外 { $players } 名玩家
    }

label-in-progress-for =
    { $minutes ->
        [0] 已进行不到 1 分钟。
        [one] 已进行 { $minutes } 分钟。
       *[other] 已进行 { $minutes } 分钟。
    }

label-password-protected = 有密码保护
label-waiting-for-players = 等待玩家加入
label-server-shutting-down = 服务器正在关闭
label-unknown-server-state = 服务器状态未知

## Game
notification-saved-screenshot = 已保存截图 { $filename }

## ChatCommands
notification-invalid-command = { $name } 不是有效的命令。

## DebugVisualizationCommands
description-combat-geometry = 切换战斗几何叠加层。
description-render-geometry = 切换渲染几何叠加层。
description-screen-map-overlay = 切换屏幕映射叠加层。
description-depth-buffer = 切换深度缓冲叠加层。
description-actor-tags-overlay = 切换对象标签叠加层。

## DevCommands
notification-cheats-disabled = 作弊已禁用。
notification-invalid-cash-amount = 资金数额无效。
description-toggle-visibility = 切换视野检查和小地图。
description-give-cash = 给予默认或指定数额的资金。
description-give-cash-all = 给予所有玩家和电脑默认或指定数额的资金。
description-instant-building = 切换瞬间建造。
description-build-anywhere = 切换随处建造。
description-unlimited-power = 切换无限电力。
description-enable-tech = 切换解锁全部建造。
description-fast-charge = 切换支援能力近乎瞬间充能。
description-dev-cheat-all = 切换所有作弊，并附送一些资金。
description-dev-crash = 使游戏崩溃。
description-levelup-actor = 为所选对象提升指定的等级数。
description-player-experience = 为所选对象的所有者增加指定数量的玩家经验。
description-power-outage = 使所选对象的所有者停电 5 秒。
description-kill-selected-actors = 消灭所选对象。
description-dispose-selected-actors = 移除所选对象。

## HelpCommands
notification-available-commands = 可用的命令如下：
description-no-description = 没有说明。
description-help-description = 提供各命令的使用说明。

## PlayerCommands
description-pause-description = 暂停或继续游戏。
description-surrender-description = 自毁全部单位和建筑并输掉游戏。

## DeveloperMode
notification-cheat-used = { $player }{ $suffix } 使用了作弊：{ $cheat }。

## CustomTerrainDebugOverlay
description-custom-terrain-debug-overlay = 切换自定义地形调试叠加层。

## CellTriggerOverlay
description-cell-triggers-overlay = 切换脚本触发器叠加层。

## ExitsDebugOverlay
description-exits-overlay = 显示工厂的出口。

## HierarchicalPathFinderOverlay
description-hpf-debug-overlay = 切换分层寻路叠加层。

## PathFinderOverlay
description-path-debug-overlay = 切换寻路搜索的可视化。

## TerrainGeometryOverlay
description-terrain-geometry-overlay = 切换地形几何叠加层。

## MapOptions, MissionBrowserLogic
options-game-speed =
    .slowest = 最慢
    .slower = 较慢
    .normal = 正常
    .fast = 快
    .faster = 较快
    .fastest = 最快

## TimeLimitManager
options-time-limit =
    .no-limit = 无限制
    .options =
        { $minutes ->
            [one] { $minutes } 分钟
           *[other] { $minutes } 分钟
        }

notification-time-limit-expired = 时间已到。

## ConquestVictoryConditions, StrategicVictoryConditions
notification-player-is-victorious = { $player } 获胜。
notification-player-is-defeated = { $player } 战败。

## OrderManager
notification-desync-compare-logs = 第 { $frame } 帧不同步。
    请与其他玩家对比 syncreport.log。

## SupportPowerTimerWidget
support-power-timer = { $player } 的 { $support-power }：{ $time }

## WidgetUtils
label-win-state-won = 胜利
label-win-state-lost = 失败
