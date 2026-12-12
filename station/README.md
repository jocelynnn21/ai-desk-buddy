# Desk Buddy 手机使用检测

## 开机离线语音

Desk Buddy 服务启动后自动监听摄像头麦克风，使用 Pi 上的英文 Vosk 模型。手机可以断开热点，面板也可以关闭。旧 records/microphone.json 的开关已停用。面板 Mute microphone 只对本次服务运行生效，重启服务或重启 Pi 后自动恢复监听。标定期间暂停监听。录音设备尚未就绪时每两秒重试。标定期间只响应 Home，其他口令忽略。

已有组员版本且启动分区放有 install-buddy.sh 和更新包时，使用 buddy 账户在 Pi 终端运行一次：

    bash /boot/firmware/install-buddy.sh

脚本使用原有服务、模型和虚拟环境，备份被替换文件并启用开机启动。看到 Offline voice commands ready 后可以说 Clock、Start、Fishing 或 Quit。Clock 默认显示 Pi 系统本地时间，打开面板后按浏览器时间校准。离线断电重启后，时钟准确度取决于 Pi 系统时间。可用 journalctl -u desk-buddy -n 30 --no-pager 查看启动日志。

## 语音切换与屏幕兼容

在游戏中可以直接说 Music 或 Sleep。Sleep 息屏并保持监听。单独说 Home、Exit 或 Quit 通过中间识别结果返回眼睛主屏。

**Home**：任何时候单独说 Home 都会立即结束钓鱼、接星星、音乐模式或正在进行的标定，OLED 回到 Buddy 眼睛页面。已保存的标定和鱼缸保留。面板 Music mode 卡片里也有 Home 按钮。和 Game 一样，Home、Music 只接受单个词，不加 Hey Buddy 等前缀，避免说话或歌词误触。识别到 home 的中间结果就会立即响应。

**Music**：单独说 Music 进入音乐模式。Buddy 用摄像头麦克风录制七秒，在屏幕上显示 Listening 和倒计时。录满后在 Pi 上离线估计节拍，OLED 上方显示表情，下方显示 BPM、音量条和心情：

- 低于 70 BPM：CHILL，闭眼陶醉、慢慢摇摆、飘音符
- 70–130 BPM：GROOVE，^ ^ 开心眼，随每拍跳动
- 高于 130 BPM：FIRE!，眼睛变成火焰，每拍剧烈抖动

说 Stop music、Quit、Exit 或 Home 退出；面板切换 Stats / Clock / Eyes / Screen off 也会退出。音乐模式和标定期间语音改用只含打断词的小语法（home、quit、exit、stop music 等），歌词不会切换其他模式。音频只在内存中处理，仅保留 BPM 和音量。程序比较不同频段的周期和整段音乐的重音。节拍不清楚时显示 No clear beat。结果保留到退出或再次说 Music。音乐模式下姿态检测照常计时。不支持 MUSIC1 的旧屏使用文字 MUSIC_LISTEN、MUSIC_CHILL、MUSIC_GROOVE 或 MUSIC_FIRE 显示当前状态。

**钓鱼修复**：

1. 闪屏（游戏和时间页来回切换）：上一版在 OLED 未确认 FISH1 时，每秒插发 MODE,STATS + TIME1，旧固件每秒重画一次时间页。新版本先发送 FISH1 并等待设备确认；没有确认时，仅用 TIME1 显示 FISH_LEFT、FISH_RIGHT、FISH_HOLD 或 FISH_CAUGHT。
2. Waiting for Pi：摄像头读帧原来在主循环里，USB 摄像头卡住时整个循环停住，串口 5 秒无帧，Feather 显示 Waiting for Pi。现在摄像头在独立线程读取，主循环、串口、语音始终运行；6 秒没有新帧会自动重开摄像头。游戏用 V4L2 打开时请求 MJPG，给同一 USB 摄像头的麦克风留带宽。串口写超时不再关闭重开端口（重开可能复位 Feather）。
3. 游戏中再说 Fish / Fishing 被忽略，不会重开或切页。

**固件**：完整鱼塘和音乐表情都需要刷写本包的 feather/feather.ino（同目录需有 oled_display.h、buddy_face.h、fishing.h、music.h）。新增 MUSIC1,<bpm>,<音量>,<麦克风>,<进度> 协议，回执 DISPLAY1,MUSIC。钓鱼帧不再每包强制整屏重画，游戏 / 鱼塘 / 音乐统一走只发送变化字节的 present()。支持 TIME1 的旧屏可查看钓鱼和音乐的文字状态，面板可查看完整画面。

**测试**：`python -m unittest test_voice test_music test_fishing test_stars`（含 48–180 BPM、69/70、130/131 边界和噪声）；主循环回归 `python tests/station_check.py`（模拟卡死摄像头、旧固件串口、语音 Fish / Home / Music，无需硬件）。


## 更新已有树莓派

本更新包适用于已有完整 ~/station 的组员版本，需要原有 presence.py、stars.py、voice.py 和模型文件。先将 ZIP 解压到独立目录，进入解压目录执行以下命令。备份目录名请使用新名称。

    cp -a ~/station ~/station-before-phone-$(date +%Y%m%d-%H%M%S)
    sudo systemctl stop desk-buddy
    cp station.py stars.py fishing.py voice.py index.html phone.py phone.onnx palm.onnx phone_filter.json test_phone.py test_voice.py test_stars.py test_fishing.py install.sh README.md ~/station/
    cp feather/* ~/station/feather/
    cd ~/station
    bash install.sh
    .envpi/bin/python -m unittest test_voice test_phone test_stars test_fishing

安装脚本检查两个模型能否推理，必要时升级虚拟环境中的 OpenCV。已有 records 继续使用。网页可直接查看。OLED 新统计页需要用对应板型刷写 feather/feather.ino。Pi 每秒在 TIME1 前发送 FOCUS1、状态、专注秒数、手机秒数、离席秒数。旧屏幕仍可接收 TIME1。

## 英文面板与互动钓鱼

更新 Pi 后刷新网页。OLED 钓鱼画面需要刷写本包的 feather/feather.ino，保持 fishing.h 和其他头文件在同一目录。网页可独立游玩。仅支持 TIME1 的屏幕显示方向、保持和收鱼提示。

点击 Go fishing，轻点或拖动池面放好鱼钩。鱼靠近后保持约 0.75 秒，鱼就会自动收入鱼缸。想换目标可以直接移开鱼钩。点击 Exit game 退出。整个流程可静音操作，有摄像头时也可左右挥手移动鱼钩。

珊瑚鱼、斑纹鱼、皇冠鱼分别得 1、2、5 分。分数按每局计算。网页 My aquarium 展示每种最多三条，全部数量保存在 records/aquarium.json，跨局和重启保留。游戏期间暂停检测计时。

## 接星星移动平滑

树莓派在 stars.py 中合并手部运动边缘，过滤短暂跳点和小幅抖动。连续横移时优先跟随最新位置。网页和 OLED 使用同一份盘子坐标。更新 Pi 程序即可使用新的跟踪逻辑，刷写配套 Feather 固件后 OLED 也会在两次串口更新之间平滑移动。实测时可依次尝试轻微手抖、左右横移和突然反向。

## 语音启动接星星

开机等待麦克风就绪。单独说 “Game” 开始，左右挥手接星星。说 “Stop game” 或 “Exit game” 退出，也可以点网页的退出游戏按钮。单独说 “Start” 仍用于开始检测。

语音启动后，关闭网页仍可在 OLED 上玩。重新打开网页会接入当前游戏。网页按钮启动的游戏仍使用网页心跳。游戏中暂停检测计时，接星星时麦克风只响应退出游戏指令，退出后恢复之前的检测设置。标定期间暂停语音。沿用树莓派已有的英文 Vosk 模型和摄像头麦克风。

## 如何解读

每约 0.5 秒异步采样一次，实际频率取决于 Pi 性能。YOLO11n 使用 640×480 输入，取置信度至少 0.25 的最高分手机框。逻辑回归按置信度和相对面积筛选，再检查手掌是否靠近手机。抬头且可见脸时还要求手机接近脸部高度或更高。连续符合 3 秒后开始累计 PHONE。手掌遮挡、小手机容易漏检，手放在闲置手机附近可能误判。

FOCUS 表示在座且本次未检出使用手机。连续缺少在场证据 3 秒后累计 AWAY。确认中、未知、暂停、游戏、标定和断流期间停止这三项计时。UP 和 DOWN 并行累计。历史记录缺少新字段时显示横线。

## 训练与评估

固定预训练 YOLO11n 权重。原项目中运行 python train_phone.py 输出路径/phone_filter.json 即可复现决策层训练。使用 P1 两版正式记录，按 behavior == phone 定义正类。每版每种行为留出最后一整段，训练集内部按采集段交叉验证选择 F1 阈值。只对 YOLO 检出的候选训练逻辑回归。JSON 包含参数、来源哈希、划分和评估。

留出 2625 帧中有 525 帧标为使用手机。原始候选误报 7 帧，筛选后误报 4 帧，两者都漏掉 192 帧。此评估仅覆盖已保存的逐帧特征。手掌、头姿、持续时间和不同用户需要新录像或实机验证。

实测时依次尝试阅读、手机放桌上、低头操作手机、举起手机、离席和暂停，核对网页与 OLED。若一直等待检测，检查服务日志和 Pi 单次推理是否超过 2 秒。

## 原有左侧机位说明

## 接线

USB 摄像头插 Pi 4。Feather 用支持数据传输的 USB 线接 Pi。Pi 使用合适的独立电源。首次测试只需 Pi 和摄像头。显示屏型号和 Feather 具体版本确认后再接屏幕。不要将 5V 信号接到 3.3V GPIO。

## 树莓派安装

建议使用 64 位 Raspberry Pi OS，首次安装需联网。将压缩包解压到用户目录下的 station 文件夹。普通用户执行以下命令。

    cd ~/station
    bash install.sh
    systemctl status desk-buddy --no-pager

服务安装后立即运行，之后开机自动启动，无需登录或打开网页。检查日志用 journalctl -u desk-buddy -n 40。停止自启用 sudo systemctl disable --now desk-buddy。不要同时运行第二份程序占用摄像头。

树莓派本机打开 http://127.0.0.1:8765 。若使用 Windows 查看，打开 PowerShell 执行下面的命令并保持窗口开启，然后在电脑浏览器打开相同地址。替换用户名和 IP。仅在 SSH 窗口输入登录密码。

    ssh -L 8765:127.0.0.1:8765 用户名@树莓派IP

## 左侧机位

放在显示器左侧，镜头斜向座位，尽量靠近屏幕边缘而非正侧面。让看屏幕和低头时眼鼻嘴都留在画面内。绿框表示几何特征可用。橙框时尝试后移、调整俯仰或补光。点击两个标定按钮分别采集。保持自然姿势，不必看镜头。标定按摄像头编号保存，移动后重新采集。标定后各保持两种姿势约 30 秒检查计时。

本版使用 OpenCV YuNet 的眼、鼻、嘴位置估计相对于个人参考的头姿。仅眼球移动、严重侧脸或半脸不足以可靠分类。没有沿用实验版的单眼外观猜测。低头看手机与低头阅读都属于低头。未检出脸不能证明离席。当前不测真实专注度。摄像头误检仍可能造成错误累计。

## 记录

records/boot-*.json 每次 Linux 开机一个文件。uptime 是系统启动以来秒数，UP、DOWN 是两类头姿累计秒数。OTHER、UNCLEAR、NO_FACE、CALIBRATE、OFFLINE 分别是其他、无法判断、未检出脸、标定和未采集。网页只列最近 30 次，旧文件保留。服务重启仍按同一开机编号累计，间隔算未采集。每约 10 秒写盘，正常停止会再保存。突然断电可能损失末尾记录或损坏 SD 卡，建议 sudo poweroff 后断电。Windows Preview.cmd 只用于原开发电脑，每次启动程序独立计时。

## 可选 OLED

feather/feather.ino 是新 TIME1 固件，不兼容旧 BUDDY1。确认板型、屏幕规格后使用 Arduino IDE 和相应 ESP32 板支持包，安装 Adafruit GFX 和对应屏幕库。oled_display.h 默认 128x64 SH1106，SSD1306 需将 OLED_USE_SH1106 改为 0。刷写会替换板上旧程序。未确认硬件前可先不用。统计页显示手机状态、姿态及累计时长。

用 ls -l /dev/serial/by-id/ 和 ls /dev/video* 确认端口。在 sudoedit /etc/default/desk-buddy 中写入一行，将示例路径替换为真实端口。

    OPTIONS="--camera 0 --serial /dev/ttyUSB0"

    sudo systemctl restart desk-buddy

可用 /dev/serial/by-id/ 下的稳定路径替代 ttyUSB0。关闭 Arduino 串口监视器。网页显示串口打开只表示主机成功打开端口。核对 OLED 上 BOOT、UP、DOWN 与网页一致。拔掉板子不影响 Pi 计时。

## 验收

标定后关闭网页，等待一分钟再查看。重启服务确认同次累计，安全重启 Pi 后确认新记录从零开始且旧记录仍在。实际树莓派性能、系统依赖、USB 摄像头和 OLED 均需实机验证。

模型来自 https://github.com/opencv/opencv_zoo/tree/main/models/face_detection_yunet ，许可见 LICENSE-YuNet。

## 手机 Wi-Fi 控制

手机和 Pi 接同一可信家庭 Wi-Fi。安装后执行 sudoedit /etc/default/desk-buddy，把 --lan 加到原 OPTIONS 中。没有 ESP 时使用 OPTIONS="--lan"，有 ESP 时例如 OPTIONS="--lan --serial /dev/ttyUSB0"。保存后执行

    sudo systemctl restart desk-buddy
    hostname -I
    cat ~/station/records/wifi-key

用手机浏览器访问 http://树莓派IPv4地址:8765/ 。用户名 buddy，密码为上面最后一行命令显示的随机字符串。不要分享密码。可用浏览器的添加到主屏幕功能。建议在路由器固定 Pi 地址。访客网络可能禁止设备互访。

局域网模式使用 HTTP Basic 登录，传输未加密，仅在可信私网使用，不开放公网端口。去掉 --lan 并重启服务可恢复本机访问。需要重置密码时停服务，将 wifi-key 移到私人备份位置，再启动服务。不要分享 records 文件夹。

暂停会释放检测摄像头并保存暂停状态。游戏会单独使用摄像头。黑屏只清空 OLED，不切断电源。显示选择会保存。新版 Feather 固件接收 MODE 和 TIME1，旧版无法切换页面。串口打开不代表屏幕已执行。手机预览默认隐藏，登录后可查看。关闭手机页面不影响运行。


## 英文语音指令表

开机后即可直接说指令。除接星星的单词 Game 外，大多数其他指令也可以加 Hey Buddy、Please 或 Could you。钓鱼时可以语音收竿，两个游戏都可以语音退出，标定时仍可用 Home 或 Exit 返回主屏。

以下按程序实际匹配规则去重，省略冠词、语气词和同一指令的重复形式。每组展开后可以查看完整的去重列表。

钓鱼口令在上一版使用 Vosk small-en-us-0.15 对 Mac 合成语音逐条解码，下列口令至少一次触发了对应游戏。实际麦克风表现还取决于距离、口音和背景噪声。

<details>
<summary>FISH · 合成语音通过 167 种</summary>

- aquarium
- begin fishing
- begin the fish game
- begin the fishing game
- bring up the aquarium
- bring up the fish game
- bring up the fish pond
- bring up the fish tank
- bring up the fishing challenge
- bring up the fishing game
- bring up the fishing lake
- bring up the fishing mode
- bring up the fishing pond
- bring up the fishing scene
- bring up the fishing screen
- bring up the fishing simulator
- bring up the fishing spot
- bring up the virtual aquarium
- cast a line
- cast my line
- catch fish
- display the aquarium
- display the fish game
- display the fish pond
- display the fish tank
- display the fishing challenge
- display the fishing game
- display the fishing lake
- display the fishing mode
- display the fishing pond
- display the fishing scene
- display the fishing screen
- display the fishing simulator
- display the fishing spot
- display the virtual aquarium
- fish
- fish game
- fish tank
- fishing
- fishing game
- fishing mode
- fishing pond
- fishing time
- go fishing
- go to the aquarium
- go to the fish game
- go to the fish pond
- go to the fish tank
- go to the fishing challenge
- go to the fishing game
- go to the fishing lake
- go to the fishing mode
- go to the fishing pond
- go to the fishing scene
- go to the fishing screen
- go to the fishing simulator
- go to the fishing spot
- go to the virtual aquarium
- launch fishing
- launch the fish game
- launch the fishing game
- let me see the aquarium
- let me see the fish game
- let me see the fish pond
- let me see the fish tank
- let me see the fishing challenge
- let me see the fishing game
- let me see the fishing lake
- let me see the fishing mode
- let me see the fishing pond
- let me see the fishing scene
- let me see the fishing screen
- let me see the fishing simulator
- let me see the fishing spot
- let me see the virtual aquarium
- let us fish
- let us go fishing
- open the aquarium
- open the fish game
- open the fish pond
- open the fish tank
- open the fishing challenge
- open the fishing game
- open the fishing lake
- open the fishing mode
- open the fishing pond
- open the fishing scene
- open the fishing screen
- open the fishing simulator
- open the fishing spot
- open the virtual aquarium
- play fishing
- play the fish game
- play the fishing game
- pull up the aquarium
- pull up the fish game
- pull up the fish pond
- pull up the fish tank
- pull up the fishing challenge
- pull up the fishing game
- pull up the fishing lake
- pull up the fishing mode
- pull up the fishing pond
- pull up the fishing scene
- pull up the fishing screen
- pull up the fishing simulator
- pull up the fishing spot
- pull up the virtual aquarium
- put up the aquarium
- put up the fish game
- put up the fish pond
- put up the fish tank
- put up the fishing challenge
- put up the fishing game
- put up the fishing lake
- put up the fishing mode
- put up the fishing pond
- put up the fishing scene
- put up the fishing screen
- put up the fishing simulator
- put up the fishing spot
- put up the virtual aquarium
- show me the aquarium
- show me the fish game
- show me the fish pond
- show me the fish tank
- show me the fishing challenge
- show me the fishing game
- show me the fishing lake
- show me the fishing mode
- show me the fishing pond
- show me the fishing scene
- show me the fishing screen
- show me the fishing simulator
- show me the fishing spot
- show me the virtual aquarium
- show the aquarium
- show the fish game
- show the fish pond
- show the fish tank
- show the fishing challenge
- show the fishing game
- show the fishing lake
- show the fishing mode
- show the fishing pond
- show the fishing scene
- show the fishing screen
- show the fishing simulator
- show the fishing spot
- show the virtual aquarium
- start fishing
- start the fish game
- start the fishing game
- switch to the aquarium
- switch to the fish game
- switch to the fish pond
- switch to the fish tank
- switch to the fishing challenge
- switch to the fishing game
- switch to the fishing lake
- switch to the fishing mode
- switch to the fishing pond
- switch to the fishing scene
- switch to the fishing screen
- switch to the fishing simulator
- switch to the fishing spot
- switch to the virtual aquarium

</details>


<details>
<summary>开始钓鱼 · FISH · 167 种</summary>

- aquarium
- begin fishing
- begin the fish game
- begin the fishing game
- bring up the aquarium
- bring up the fish game
- bring up the fish pond
- bring up the fish tank
- bring up the fishing challenge
- bring up the fishing game
- bring up the fishing lake
- bring up the fishing mode
- bring up the fishing pond
- bring up the fishing scene
- bring up the fishing screen
- bring up the fishing simulator
- bring up the fishing spot
- bring up the virtual aquarium
- cast a line
- cast my line
- catch fish
- display the aquarium
- display the fish game
- display the fish pond
- display the fish tank
- display the fishing challenge
- display the fishing game
- display the fishing lake
- display the fishing mode
- display the fishing pond
- display the fishing scene
- display the fishing screen
- display the fishing simulator
- display the fishing spot
- display the virtual aquarium
- fish
- fish game
- fish tank
- fishing
- fishing game
- fishing mode
- fishing pond
- fishing time
- go fishing
- go to the aquarium
- go to the fish game
- go to the fish pond
- go to the fish tank
- go to the fishing challenge
- go to the fishing game
- go to the fishing lake
- go to the fishing mode
- go to the fishing pond
- go to the fishing scene
- go to the fishing screen
- go to the fishing simulator
- go to the fishing spot
- go to the virtual aquarium
- launch fishing
- launch the fish game
- launch the fishing game
- let me see the aquarium
- let me see the fish game
- let me see the fish pond
- let me see the fish tank
- let me see the fishing challenge
- let me see the fishing game
- let me see the fishing lake
- let me see the fishing mode
- let me see the fishing pond
- let me see the fishing scene
- let me see the fishing screen
- let me see the fishing simulator
- let me see the fishing spot
- let me see the virtual aquarium
- let us fish
- let us go fishing
- open the aquarium
- open the fish game
- open the fish pond
- open the fish tank
- open the fishing challenge
- open the fishing game
- open the fishing lake
- open the fishing mode
- open the fishing pond
- open the fishing scene
- open the fishing screen
- open the fishing simulator
- open the fishing spot
- open the virtual aquarium
- play fishing
- play the fish game
- play the fishing game
- pull up the aquarium
- pull up the fish game
- pull up the fish pond
- pull up the fish tank
- pull up the fishing challenge
- pull up the fishing game
- pull up the fishing lake
- pull up the fishing mode
- pull up the fishing pond
- pull up the fishing scene
- pull up the fishing screen
- pull up the fishing simulator
- pull up the fishing spot
- pull up the virtual aquarium
- put up the aquarium
- put up the fish game
- put up the fish pond
- put up the fish tank
- put up the fishing challenge
- put up the fishing game
- put up the fishing lake
- put up the fishing mode
- put up the fishing pond
- put up the fishing scene
- put up the fishing screen
- put up the fishing simulator
- put up the fishing spot
- put up the virtual aquarium
- show me the aquarium
- show me the fish game
- show me the fish pond
- show me the fish tank
- show me the fishing challenge
- show me the fishing game
- show me the fishing lake
- show me the fishing mode
- show me the fishing pond
- show me the fishing scene
- show me the fishing screen
- show me the fishing simulator
- show me the fishing spot
- show me the virtual aquarium
- show the aquarium
- show the fish game
- show the fish pond
- show the fish tank
- show the fishing challenge
- show the fishing game
- show the fishing lake
- show the fishing mode
- show the fishing pond
- show the fishing scene
- show the fishing screen
- show the fishing simulator
- show the fishing spot
- show the virtual aquarium
- start fishing
- start the fish game
- start the fishing game
- switch to the aquarium
- switch to the fish game
- switch to the fish pond
- switch to the fish tank
- switch to the fishing challenge
- switch to the fishing game
- switch to the fishing lake
- switch to the fishing mode
- switch to the fishing pond
- switch to the fishing scene
- switch to the fishing screen
- switch to the fishing simulator
- switch to the fishing spot
- switch to the virtual aquarium

</details>

<details>
<summary>收竿 · REEL · 127 种</summary>

- bring in my catch
- bring in my fish
- bring in my hook
- bring in my line
- bring in the bait
- bring in the catch
- bring in the fish
- bring in the fishing line
- bring in the hook
- bring in the line
- bring in the lure
- bring up my catch
- bring up my fish
- bring up my hook
- bring up my line
- bring up the bait
- bring up the catch
- bring up the fish
- bring up the fishing line
- bring up the hook
- bring up the line
- bring up the lure
- catch it
- draw up my catch
- draw up my fish
- draw up my hook
- draw up my line
- draw up the bait
- draw up the catch
- draw up the fish
- draw up the fishing line
- draw up the hook
- draw up the line
- draw up the lure
- haul in my catch
- haul in my fish
- haul in my hook
- haul in my line
- haul in the bait
- haul in the catch
- haul in the fish
- haul in the fishing line
- haul in the hook
- haul in the line
- haul in the lure
- hook it
- hook the fish
- lift
- lift my catch
- lift my fish
- lift my hook
- lift my line
- lift the bait
- lift the catch
- lift the fish
- lift the fishing line
- lift the hook
- lift the line
- lift the lure
- lift the rod
- pull
- pull in my catch
- pull in my fish
- pull in my hook
- pull in my line
- pull in the bait
- pull in the catch
- pull in the fish
- pull in the fishing line
- pull in the hook
- pull in the line
- pull in the lure
- pull it in
- pull my catch
- pull my fish
- pull my hook
- pull my line
- pull the bait
- pull the catch
- pull the fish
- pull the fishing line
- pull the hook
- pull the line
- pull the lure
- pull the rod up
- pull up
- pull up my catch
- pull up my fish
- pull up my hook
- pull up my line
- pull up the bait
- pull up the catch
- pull up the fish
- pull up the fishing line
- pull up the hook
- pull up the line
- pull up the lure
- raise my catch
- raise my fish
- raise my hook
- raise my line
- raise the bait
- raise the catch
- raise the fish
- raise the fishing line
- raise the hook
- raise the line
- raise the lure
- raise the rod
- real in
- real it in
- reel
- reel in
- reel in my catch
- reel in my fish
- reel in my hook
- reel in my line
- reel in the bait
- reel in the catch
- reel in the fish
- reel in the fishing line
- reel in the hook
- reel in the line
- reel in the lure
- reel it in
- set the hook
- strike

</details>

<details>
<summary>开始或继续检测 · RESUME · 140 种</summary>

- activate activity tracking
- activate focus tracking
- activate monitoring
- activate my study session
- activate phone detection
- activate posture detection
- activate the focus session
- activate the focus timer
- activate the study timer
- activate the timer
- activate time tracking
- activate tracking
- back to studying
- back to work
- begin
- begin activity tracking
- begin counting
- begin focus tracking
- begin monitoring
- begin my study session
- begin phone detection
- begin posture detection
- begin the focus session
- begin the focus timer
- begin the study timer
- begin the timer
- begin time tracking
- begin tracking
- carry on
- continue
- continue activity tracking
- continue counting time
- continue focus tracking
- continue monitoring
- continue monitoring me
- continue my study session
- continue phone detection
- continue posture detection
- continue studying
- continue the focus session
- continue the focus timer
- continue the study timer
- continue the timer
- continue time tracking
- continue tracking
- continue tracking my focus
- continue tracking my time
- continue watching my posture
- enable activity tracking
- enable detection
- enable focus tracking
- enable monitoring
- enable my study session
- enable phone detection
- enable posture detection
- enable the focus session
- enable the focus timer
- enable the study timer
- enable the timer
- enable time tracking
- enable tracking
- get started
- go ahead
- go back to counting time
- go back to monitoring me
- go back to studying
- go back to tracking my focus
- go back to tracking my time
- go back to watching my posture
- keep going
- keep tracking
- restart
- restart activity tracking
- restart focus tracking
- restart monitoring
- restart my study session
- restart phone detection
- restart posture detection
- restart the focus session
- restart the focus timer
- restart the study timer
- restart the timer
- restart time tracking
- restart tracking
- resume
- resume activity tracking
- resume counting time
- resume detection
- resume focus tracking
- resume monitoring
- resume monitoring me
- resume my study session
- resume phone detection
- resume posture detection
- resume studying
- resume the focus session
- resume the focus timer
- resume the study timer
- resume the timer
- resume time tracking
- resume tracking
- resume tracking my focus
- resume tracking my time
- resume watching my posture
- start
- start a session
- start activity tracking
- start counting
- start counting time
- start detection
- start focus
- start focus tracking
- start monitoring
- start monitoring me
- start my study session
- start phone detection
- start posture detection
- start studying
- start the focus session
- start the focus timer
- start the study timer
- start the timer
- start time tracking
- start tracking
- start tracking my focus
- start tracking my time
- start watching my posture
- track me
- turn on activity tracking
- turn on focus tracking
- turn on monitoring
- turn on my study session
- turn on phone detection
- turn on posture detection
- turn on the focus session
- turn on the focus timer
- turn on the study timer
- turn on the timer
- turn on time tracking
- turn on tracking

</details>

<details>
<summary>暂停检测 · PAUSE · 125 种</summary>

- break time
- disable activity tracking
- disable detection
- disable focus tracking
- disable monitoring
- disable my study session
- disable phone detection
- disable posture detection
- disable the focus session
- disable the focus timer
- disable the study timer
- disable the timer
- disable time tracking
- disable tracking
- end activity tracking
- end focus tracking
- end monitoring
- end my study session
- end phone detection
- end posture detection
- end session
- end the focus session
- end the focus timer
- end the study timer
- end the timer
- end time tracking
- end tracking
- freeze activity tracking
- freeze focus tracking
- freeze monitoring
- freeze my study session
- freeze phone detection
- freeze posture detection
- freeze the focus session
- freeze the focus timer
- freeze the study timer
- freeze the timer
- freeze time tracking
- freeze tracking
- halt activity tracking
- halt focus tracking
- halt monitoring
- halt my study session
- halt phone detection
- halt posture detection
- halt the focus session
- halt the focus timer
- halt the study timer
- halt the timer
- halt time tracking
- halt tracking
- hold
- hold on
- hold tracking
- pause
- pause activity tracking
- pause counting
- pause counting time
- pause detection
- pause focus
- pause focus tracking
- pause monitoring
- pause monitoring me
- pause my study session
- pause phone detection
- pause posture detection
- pause studying
- pause the focus session
- pause the focus timer
- pause the study clock
- pause the study timer
- pause the timer
- pause time tracking
- pause tracking
- pause tracking my focus
- pause tracking my time
- pause watching my posture
- stop
- stop activity tracking
- stop counting
- stop counting time
- stop detection
- stop focus tracking
- stop for now
- stop monitoring
- stop monitoring me
- stop my study session
- stop phone detection
- stop posture detection
- stop studying
- stop the focus session
- stop the focus timer
- stop the study timer
- stop the timer
- stop time tracking
- stop tracking
- stop tracking my focus
- stop tracking my time
- stop watching my posture
- suspend activity tracking
- suspend focus tracking
- suspend monitoring
- suspend my study session
- suspend phone detection
- suspend posture detection
- suspend the focus session
- suspend the focus timer
- suspend the study timer
- suspend the timer
- suspend time tracking
- suspend tracking
- take a break
- take five
- turn off activity tracking
- turn off focus tracking
- turn off monitoring
- turn off my study session
- turn off phone detection
- turn off posture detection
- turn off the focus session
- turn off the focus timer
- turn off the study timer
- turn off the timer
- turn off time tracking
- turn off tracking

</details>

<details>
<summary>查看统计 · STATS · 179 种</summary>

- away time
- breakdown
- bring up my activity
- bring up my focus time
- bring up my phone time
- bring up my progress
- bring up my results
- bring up my stats
- bring up my study report
- bring up my study time
- bring up my totals
- bring up the dashboard
- bring up the session report
- bring up the statistics
- bring up the summary
- bring up the time breakdown
- dashboard
- display my activity
- display my focus time
- display my phone time
- display my progress
- display my results
- display my stats
- display my study report
- display my study time
- display my totals
- display the dashboard
- display the session report
- display the statistics
- display the summary
- display the time breakdown
- focus time
- go to my activity
- go to my focus time
- go to my phone time
- go to my progress
- go to my results
- go to my stats
- go to my study report
- go to my study time
- go to my totals
- go to the dashboard
- go to the session report
- go to the statistics
- go to the summary
- go to the time breakdown
- how am i doing
- how did i do
- how long
- how long have i been away
- how long have i been studying
- how long have i been using my phone
- how long have i been working
- how much time
- how much time have i spent
- let me see my activity
- let me see my focus time
- let me see my phone time
- let me see my progress
- let me see my results
- let me see my stats
- let me see my study report
- let me see my study time
- let me see my totals
- let me see the dashboard
- let me see the session report
- let me see the statistics
- let me see the summary
- let me see the time breakdown
- my activity
- my progress
- my results
- numbers
- open my activity
- open my focus time
- open my phone time
- open my progress
- open my results
- open my stats
- open my study report
- open my study time
- open my totals
- open the dashboard
- open the session report
- open the statistics
- open the summary
- open the time breakdown
- overview
- phone time
- progress
- pull up my activity
- pull up my focus time
- pull up my phone time
- pull up my progress
- pull up my results
- pull up my stats
- pull up my study report
- pull up my study time
- pull up my totals
- pull up the dashboard
- pull up the session report
- pull up the statistics
- pull up the summary
- pull up the time breakdown
- put up my activity
- put up my focus time
- put up my phone time
- put up my progress
- put up my results
- put up my stats
- put up my study report
- put up my study time
- put up my totals
- put up the dashboard
- put up the session report
- put up the statistics
- put up the summary
- put up the time breakdown
- report
- report card
- results
- session data
- session summary
- session time
- show me my activity
- show me my focus time
- show me my phone time
- show me my progress
- show me my results
- show me my stats
- show me my study report
- show me my study time
- show me my totals
- show me the dashboard
- show me the session report
- show me the statistics
- show me the summary
- show me the time breakdown
- show my activity
- show my focus time
- show my phone time
- show my progress
- show my results
- show my stats
- show my study report
- show my study time
- show my totals
- show the dashboard
- show the session report
- show the statistics
- show the summary
- show the time breakdown
- stat
- statistics
- stats
- status
- study report
- study stats
- study time
- summary
- switch to my activity
- switch to my focus time
- switch to my phone time
- switch to my progress
- switch to my results
- switch to my stats
- switch to my study report
- switch to my study time
- switch to my totals
- switch to the dashboard
- switch to the session report
- switch to the statistics
- switch to the summary
- switch to the time breakdown
- time breakdown
- time report
- time spent
- totals
- usage

</details>

<details>
<summary>显示时钟 · CLOCK · 146 种</summary>

- bring up clock mode
- bring up the clock
- bring up the clock display
- bring up the clock screen
- bring up the current time
- bring up the digital clock
- bring up the local time
- bring up the time
- bring up the time of day
- bring up the time screen
- bring up the wall clock
- check the current time
- check the local time
- check the time
- check what time it is
- clock
- clock face
- clock mode
- clock screen
- current time
- digital clock
- display clock mode
- display the clock
- display the clock display
- display the clock screen
- display the current time
- display the digital clock
- display the local time
- display the time
- display the time of day
- display the time screen
- display the wall clock
- give me the current time
- give me the local time
- give me the time
- give me what time it is
- go to clock mode
- go to the clock
- go to the clock display
- go to the clock screen
- go to the current time
- go to the digital clock
- go to the local time
- go to the time
- go to the time of day
- go to the time screen
- go to the wall clock
- hours and minutes
- let me see clock mode
- let me see the clock
- let me see the clock display
- let me see the clock screen
- let me see the current time
- let me see the digital clock
- let me see the local time
- let me see the time
- let me see the time of day
- let me see the time screen
- let me see the wall clock
- local time
- open clock mode
- open the clock
- open the clock display
- open the clock screen
- open the current time
- open the digital clock
- open the local time
- open the time
- open the time of day
- open the time screen
- open the wall clock
- pull up clock mode
- pull up the clock
- pull up the clock display
- pull up the clock screen
- pull up the current time
- pull up the digital clock
- pull up the local time
- pull up the time
- pull up the time of day
- pull up the time screen
- pull up the wall clock
- put up clock mode
- put up the clock
- put up the clock display
- put up the clock screen
- put up the current time
- put up the digital clock
- put up the local time
- put up the time
- put up the time of day
- put up the time screen
- put up the wall clock
- read out the current time
- read out the local time
- read out the time
- read out what time it is
- show clock mode
- show me clock mode
- show me the clock
- show me the clock display
- show me the clock screen
- show me the current time
- show me the digital clock
- show me the local time
- show me the time
- show me the time of day
- show me the time screen
- show me the wall clock
- show the clock
- show the clock display
- show the clock screen
- show the current time
- show the digital clock
- show the local time
- show the time
- show the time of day
- show the time screen
- show the wall clock
- switch to clock mode
- switch to the clock
- switch to the clock display
- switch to the clock screen
- switch to the current time
- switch to the digital clock
- switch to the local time
- switch to the time
- switch to the time of day
- switch to the time screen
- switch to the wall clock
- tell me the current time
- tell me the local time
- tell me the time
- tell me what time it is
- tell the time
- time
- time check
- time now
- time of day
- wall clock
- what hour
- what is the current time
- what is the time
- what time
- what time is it
- what time is it now

</details>

<details>
<summary>息屏 · DARK · 146 种</summary>

- activate dark mode
- activate screen off mode
- activate sleep mode
- bedtime
- black out the buddy screen
- black out the desk display
- black out the device screen
- black out the display
- black out the front display
- black out the little screen
- black out the main screen
- black out the monitor
- black out the panel
- black out the screen
- black out your display
- black out your screen
- black screen
- blackout
- blank
- blank screen
- blank the buddy screen
- blank the desk display
- blank the device screen
- blank the display
- blank the front display
- blank the little screen
- blank the main screen
- blank the monitor
- blank the panel
- blank your display
- blank your screen
- close eyes
- close your eyes
- dark
- dark mode
- darken the buddy screen
- darken the desk display
- darken the device screen
- darken the display
- darken the front display
- darken the little screen
- darken the main screen
- darken the monitor
- darken the panel
- darken the screen
- darken your display
- darken your screen
- dim the screen
- disable the buddy screen
- disable the desk display
- disable the device screen
- disable the display
- disable the front display
- disable the little screen
- disable the main screen
- disable the monitor
- disable the panel
- disable the screen
- disable your display
- disable your screen
- display off
- display sleep
- enter dark mode
- enter screen off mode
- enter sleep mode
- go dark
- go into dark mode
- go into screen off mode
- go into sleep mode
- go to sleep
- good night
- hide the display
- hide your eyes
- lights down
- lights off
- lights out
- rest your eyes
- screen off
- screen sleep
- shut off the buddy screen
- shut off the desk display
- shut off the device screen
- shut off the display
- shut off the front display
- shut off the little screen
- shut off the main screen
- shut off the monitor
- shut off the panel
- shut off the screen
- shut off your display
- shut off your screen
- sleep
- sleep mode
- switch off the buddy screen
- switch off the desk display
- switch off the device screen
- switch off the display
- switch off the front display
- switch off the little screen
- switch off the main screen
- switch off the monitor
- switch off the panel
- switch off the screen
- switch off your display
- switch off your screen
- switch the screen off
- switch to dark mode
- switch to screen off mode
- switch to sleep mode
- the buddy screen off
- the buddy screen to sleep
- the desk display off
- the desk display to sleep
- the device screen off
- the device screen to sleep
- the display to sleep
- the front display off
- the front display to sleep
- the little screen off
- the little screen to sleep
- the main screen off
- the main screen to sleep
- the monitor off
- the monitor to sleep
- the panel off
- the panel to sleep
- the screen to sleep
- turn it off
- turn off the buddy screen
- turn off the desk display
- turn off the device screen
- turn off the display
- turn off the front display
- turn off the little screen
- turn off the main screen
- turn off the monitor
- turn off the panel
- turn off the screen
- turn off your display
- turn off your screen
- turn the display off
- turn the screen off
- your display off
- your display to sleep
- your screen off
- your screen to sleep

</details>

<details>
<summary>显示眼睛 · EYES · 162 种</summary>

- awake
- back to normal
- bring up face mode
- bring up the animated eyes
- bring up the buddy face
- bring up the eyes
- bring up the eyes screen
- bring up the face
- bring up your eyes
- bring up your face
- buddy face
- come alive
- come back
- display face mode
- display on
- display the animated eyes
- display the buddy face
- display the eyes
- display the eyes screen
- display the face
- display your eyes
- display your face
- enable the buddy screen
- enable the desk display
- enable the device screen
- enable the display
- enable the front display
- enable the little screen
- enable the main screen
- enable the monitor
- enable the panel
- enable the screen
- enable your display
- enable your screen
- eyes
- eyes on
- face
- face mode
- go to face mode
- go to the animated eyes
- go to the buddy face
- go to the eyes
- go to the eyes screen
- go to the face
- go to your eyes
- go to your face
- good morning
- let me see face mode
- let me see the animated eyes
- let me see the buddy face
- let me see the eyes
- let me see the eyes screen
- let me see the face
- let me see your eyes
- let me see your face
- light up the buddy screen
- light up the desk display
- light up the device screen
- light up the display
- light up the front display
- light up the little screen
- light up the main screen
- light up the monitor
- light up the panel
- light up the screen
- light up your display
- light up your screen
- lights on
- open eyes
- open face mode
- open the animated eyes
- open the buddy face
- open the eyes screen
- open the face
- open your eyes
- open your face
- pull up face mode
- pull up the animated eyes
- pull up the buddy face
- pull up the eyes
- pull up the eyes screen
- pull up the face
- pull up your eyes
- pull up your face
- put up face mode
- put up the animated eyes
- put up the buddy face
- put up the eyes
- put up the eyes screen
- put up the face
- put up your eyes
- put up your face
- screen on
- show eyes
- show face mode
- show me face mode
- show me the animated eyes
- show me the buddy face
- show me the eyes
- show me the eyes screen
- show me the face
- show me your eyes
- show me your face
- show the animated eyes
- show the buddy face
- show the eyes screen
- show the face
- show your eyes
- show your face
- switch on the buddy screen
- switch on the desk display
- switch on the device screen
- switch on the display
- switch on the front display
- switch on the little screen
- switch on the main screen
- switch on the monitor
- switch on the panel
- switch on the screen
- switch on your display
- switch on your screen
- switch the screen on
- switch to face mode
- switch to the animated eyes
- switch to the buddy face
- switch to the eyes
- switch to the eyes screen
- switch to the face
- switch to your eyes
- switch to your face
- turn it on
- turn on the buddy screen
- turn on the desk display
- turn on the device screen
- turn on the display
- turn on the front display
- turn on the little screen
- turn on the main screen
- turn on the monitor
- turn on the panel
- turn on the screen
- turn on your display
- turn on your screen
- turn the display on
- turn the screen on
- wake
- wake buddy
- wake the buddy screen
- wake the desk display
- wake the device screen
- wake the display
- wake the front display
- wake the little screen
- wake the main screen
- wake the monitor
- wake the panel
- wake the screen
- wake up
- wake up buddy
- wake your display
- wake your screen
- wake yourself up

</details>

<details>
<summary>开始接星星 · PLAY · 1 种</summary>

- game

</details>

<details>
<summary>退出游戏 · END · 175 种</summary>

- back to tracking
- close game
- close star catch
- close the catch game
- close the catching game
- close the falling stars game
- close the game with stars
- close the hand game
- close the mini game
- close the shooting stars game
- close the star catch game
- close the star catcher
- close the star game
- close the stars game
- close the waving game
- done playing
- end catching stars
- end fishing
- end game
- end game mode
- end play
- end playing
- end playing stars
- end star catch
- end the catch game
- end the catching game
- end the falling stars game
- end the game with stars
- end the hand game
- end the mini game
- end the shooting stars game
- end the star catch game
- end the star catcher
- end the star game
- end the stars game
- end the waving game
- exit
- exit catching stars
- exit fishing
- exit game
- exit game mode
- exit playing
- exit playing stars
- exit star catch
- exit the catch game
- exit the catching game
- exit the falling stars game
- exit the fishing game
- exit the game with stars
- exit the hand game
- exit the mini game
- exit the shooting stars game
- exit the star catch game
- exit the star catcher
- exit the star game
- exit the stars game
- exit the waving game
- finish
- finish playing
- finish star catch
- finish the catch game
- finish the catching game
- finish the falling stars game
- finish the game
- finish the game with stars
- finish the hand game
- finish the mini game
- finish the shooting stars game
- finish the star catch game
- finish the star catcher
- finish the star game
- finish the stars game
- finish the waving game
- game off
- game over
- get out of star catch
- get out of the catch game
- get out of the catching game
- get out of the falling stars game
- get out of the game
- get out of the game with stars
- get out of the hand game
- get out of the mini game
- get out of the shooting stars game
- get out of the star catch game
- get out of the star catcher
- get out of the star game
- get out of the stars game
- get out of the waving game
- leave fishing
- leave star catch
- leave the catch game
- leave the catching game
- leave the falling stars game
- leave the game
- leave the game with stars
- leave the hand game
- leave the mini game
- leave the shooting stars game
- leave the star catch game
- leave the star catcher
- leave the star game
- leave the stars game
- leave the waving game
- quit
- quit catching stars
- quit fishing
- quit game
- quit game mode
- quit playing
- quit playing stars
- quit star catch
- quit the catch game
- quit the catching game
- quit the falling stars game
- quit the fishing game
- quit the game with stars
- quit the hand game
- quit the mini game
- quit the shooting stars game
- quit the star catch game
- quit the star catcher
- quit the star game
- quit the stars game
- quit the waving game
- return to work
- shut down star catch
- shut down the catch game
- shut down the catching game
- shut down the falling stars game
- shut down the game
- shut down the game with stars
- shut down the hand game
- shut down the mini game
- shut down the shooting stars game
- shut down the star catch game
- shut down the star catcher
- shut down the star game
- shut down the stars game
- shut down the waving game
- stop catching stars
- stop fishing
- stop game
- stop game mode
- stop playing
- stop playing stars
- stop star catch
- stop stars
- stop the catch game
- stop the catching game
- stop the falling stars game
- stop the fishing game
- stop the game with stars
- stop the hand game
- stop the mini game
- stop the shooting stars game
- stop the star catch game
- stop the star catcher
- stop the star game
- stop the stars game
- stop the waving game
- turn off star catch
- turn off the catch game
- turn off the catching game
- turn off the falling stars game
- turn off the game
- turn off the game with stars
- turn off the hand game
- turn off the mini game
- turn off the shooting stars game
- turn off the star catch game
- turn off the star catcher
- turn off the star game
- turn off the stars game
- turn off the waving game

</details>
