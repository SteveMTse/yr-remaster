
## ingame-debug.yaml
label-debug-panel-title = 调试选项
checkbox-debug-panel-instant-build = 瞬间建造
checkbox-debug-panel-enable-tech = 解锁全部建造
checkbox-debug-panel-build-anywhere = 随处建造
checkbox-debug-panel-unlimited-power = 无限电力
checkbox-debug-panel-instant-charge = 瞬间充能
checkbox-debug-panel-disable-visibility-checks = 关闭视野检查
button-debug-panel-give-cash = 给予 $20,000
button-debug-panel-grow-resources = 资源生长
button-debug-panel-give-exploration = 清除迷雾
button-debug-panel-reset-exploration = 重置迷雾
label-debug-panel-visualizations-title = 可视化
checkbox-debug-panel-show-unit-paths = 显示单位路径
checkbox-debug-panel-show-customterrain-overlay = 显示自定义地形
checkbox-debug-panel-show-actor-tags = 显示对象标签
checkbox-debug-panel-show-depth-preview = 显示深度数据
checkbox-debug-panel-show-combatoverlay = 显示战斗几何
checkbox-debug-panel-show-geometry = 显示渲染几何
checkbox-debug-panel-show-terrain-overlay = 显示地形几何
checkbox-debug-panel-show-screenmap = 显示屏幕映射

## ingame-observer.yaml
button-observer-widgets-options = 选项 (Esc)
button-replay-player-pause-tooltip = 暂停
button-replay-player-play-tooltip = 播放

button-replay-player-slow =
    .tooltip = 慢速
    .label = 50%

button-replay-player-regular =
    .tooltip = 正常速度
    .label = 100%

button-replay-player-fast =
    .tooltip = 快速
    .label = 200%

button-replay-player-maximum =
    .tooltip = 最快速度
    .label = 最快

label-basic-stats-player-header = 玩家
label-basic-stats-cash-header = 资金
label-basic-stats-power-header = 电力
label-basic-stats-kills-header = 击杀
label-basic-stats-deaths-header = 阵亡
label-basic-stats-assets-destroyed-header = 摧毁
label-basic-stats-assets-lost-header = 损失
label-basic-stats-experience-header = 得分
label-basic-stats-actions-min-header = APM
label-economy-stats-player-header = 玩家
label-economy-stats-cash-header = 资金
label-economy-stats-income-header = 收入
label-economy-stats-assets-header = 资产
label-economy-stats-earned-header = 赚取
label-economy-stats-spent-header = 花费
label-economy-stats-harvesters-header = 矿车
label-production-stats-player-header = 玩家
label-production-stats-header = 生产
label-support-powers-player-header = 玩家
label-support-powers-header = 支援能力
label-army-player-header = 玩家
label-army-header = 军队
label-combat-stats-player-header = 玩家
label-combat-stats-assets-destroyed-header = 摧毁
label-combat-stats-assets-lost-header = 损失
label-combat-stats-units-killed-header = 击杀单位
label-combat-stats-units-dead-header = 损失单位
label-combat-stats-buildings-killed-header = 摧毁建筑
label-combat-stats-buildings-dead-header = 损失建筑
label-combat-stats-army-value-header = 军队价值
label-combat-stats-vision-header = 视野

## ingame-player.yaml
supportpowers-support-powers-palette =
    .ready = 就绪
    .hold = 暂停

button-command-bar-attack-move =
    .tooltip = 攻击移动
    .tooltipdesc = 所选单位将移动到目标位置，
    并攻击途中遇到的任何敌人。
    
    瞄准时按住 <(Ctrl)> 可下达突击移动命令，
    攻击途中遇到的任何单位或建筑。
    
    左键点击图标，然后右键点击目标位置。

button-command-bar-force-move =
    .tooltip = 强制移动
    .tooltipdesc = 所选单位将移动到目标位置
     - 不执行对目标的默认行动
     - 车辆会尝试碾压目标位置的敌人
    
    左键点击图标，然后右键点击目标。
    指挥单位时按住 <(Alt)> 可临时启用。

button-command-bar-force-attack =
    .tooltip = 强制攻击
    .tooltipdesc = 所选单位将攻击目标单位或位置，
    忽略对该目标的默认行动。
    
    左键点击图标，然后右键点击目标。
    指挥单位时按住 <(Ctrl)> 可临时启用。

button-command-bar-guard =
    .tooltip = 警戒
    .tooltipdesc = 所选单位将跟随目标单位。
    
    左键点击图标，然后右键点击目标单位。

button-command-bar-deploy =
    .tooltip = 部署
    .tooltipdesc = 所选单位将执行默认的部署行动
     - 基地车展开为建造厂
     - 建造厂收起为基地车
     - 运输工具卸下乘员
     - 爆破卡车和震荡坦克自毁
     - 飞行器返回基地
    
    立即作用于所选单位。

button-command-bar-scatter =
    .tooltip = 散开
    .tooltipdesc = 所选单位将停止当前行动，
    并移动到附近的位置。
    
    立即作用于所选单位。

button-command-bar-stop =
    .tooltip = 停止
    .tooltipdesc = 所选单位将停止当前行动。
    所选建筑将重置集结点。
    
    立即作用于所选目标。

button-command-bar-queue-orders =
    .tooltip = 路径点模式
    .tooltipdesc = 使用路径点模式可向所选单位
    下达多条连续命令。单位收到命令后
    会立即执行。
    
    左键点击图标，然后在游戏世界中下达命令。
    指挥单位时按住 <(Shift)> 可临时启用。

button-stance-bar-attackanything =
    .tooltip = 主动攻击姿态
    .tooltipdesc = 将所选单位设为主动攻击姿态：
     - 单位发现敌方单位和建筑即会攻击
     - 单位会在战场上追击攻击者

button-stance-bar-defend =
    .tooltip = 防守姿态
    .tooltipdesc = 将所选单位设为防守姿态：
     - 单位发现敌方单位即会攻击
     - 单位不会移动或追击敌人

button-stance-bar-returnfire =
    .tooltip = 还击姿态
    .tooltipdesc = 将所选单位设为还击姿态：
     - 单位会反击攻击它们的敌人
     - 单位不会移动或追击敌人

button-stance-bar-holdfire =
    .tooltip = 停火姿态
    .tooltipdesc = 将所选单位设为停火姿态：
     - 单位不会向敌人开火
     - 单位不会移动或追击敌人

button-top-buttons-debug-tooltip = 调试菜单
button-top-buttons-options-tooltip = 选项
button-top-buttons-repair-tooltip = 维修
button-top-buttons-beacon-tooltip = 放置信标
button-top-buttons-sell-tooltip = 出售

productionpalette-sidebar-production-palette =
    .ready = 就绪
    .hold = 暂停

button-production-types-building-tooltip = 建筑
button-production-types-support-tooltip = 防御
button-production-types-infantry-tooltip = 步兵
button-production-types-vehicle-tooltip = 车辆
button-production-types-aircraft-tooltip = 空军
button-production-types-naval-tooltip = 海军
button-production-types-scroll-up-tooltip = 向上滚动
button-production-types-scroll-down-tooltip = 向下滚动
dropdownbutton-hpf-overlay-locomotor = 选择移动方式
dropdownbutton-hpf-overlay-check = 选择 BlockedByActor

## mainmenu-prerelease-notification.yaml
label-mainmenu-prerelease-notification-prompt-title = 红色警戒 2 开发者预览版
label-mainmenu-prerelease-notification-prompt-text-a = 此版本是 OpenRA 红色警戒 2 模组的早期测试版，
label-mainmenu-prerelease-notification-prompt-text-b = 供社区关注开发进度，也可作为模组制作者的范例。
label-mainmenu-prerelease-notification-prompt-text-c = 许多功能尚未完成或缺失，性能尚未优化，
label-mainmenu-prerelease-notification-prompt-text-d = 平衡性将在未来的测试版中才会调整。
button-mainmenu-prerelease-notification-continue = 我知道了
