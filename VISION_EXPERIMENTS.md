# AI Desk Buddy — pre-hardware collection

> **当前采集已升级到 schema 3（含人体特征）**。新数据写入 `data/recordings_v3/`，训练输出 `models/presence/`；旧 `data/recordings/` 与 `models/baseline/` 保留。请优先按文末“新版人体特征采集”操作。文中 schema-2 训练结果属于历史实验，不能当作新版模型结果。

Ready-to-record Python pipeline: webcam → MediaPipe Face Landmarker + YOLO11n → face / phone features → labeled CSV. Collection remains available separately; an optional exploratory Random Forest training and live prediction workflow is now included below. This folder was empty at implementation time.

## macOS 组员运行指南

每位组员在自己的 Mac 上安装、运行；以下命令适用于 macOS Terminal（默认 zsh）

### 0. 获取项目并打开 Terminal

1. 从小组共享位置下载完整项目文件夹并解压。需要包含 `camera.py`、`feature_extractor.py`、`collect_data.py`、`config.py`、`setup_model.py`、`object_detector.py`、`requirements.txt`、`tests/` 和本 README；不要只复制 README。
2. 不要传递或复用别人的 `.venv`；每台 Mac 按下面步骤创建自己的环境。`models/` 会由下载脚本创建，不必传递模型文件，也不必传递其他人的数据。
3. 安装 **Python 3.11 或 3.12**。打开 Terminal，运行 `python3 --version` 检查；若找不到命令或版本不符合，请先安装对应版本，再继续。
4. 在 Finder 中选中解压后的项目文件夹，右键 → 服务 → **新建位于文件夹位置的终端窗口**（名称可能略有不同）。也可以在 Terminal 输入 `cd `（后面有一个空格），将自己的项目文件夹拖入窗口，然后按回车。这样无需复制别人的电脑路径。
5. 运行下面命令，确认当前目录里有项目文件；后续所有命令都在这个目录运行。

```bash
pwd
ls README.md requirements.txt collect_data.py setup_model.py
python3 --version
```

### 1. 首次安装与检查

```bash
python3 -m venv .venv &&
source .venv/bin/activate &&
python -m pip install -r requirements.txt &&
python setup_model.py &&
python -m pip check &&
python -m unittest discover -s tests -v
```

安装步骤中任何一条命令失败时，先解决错误再继续。`&&` 会在失败处停止后续命令。安装依赖和下载预训练模型需要网络；后续本地录制不需要网络。

### 2. 先试录 10 秒

测试数据单独放在 `data/practice`，不会混入正式录制目录。首次运行请允许 Terminal 使用摄像头。

```bash
source .venv/bin/activate &&
python collect_data.py --participant P1 --behavior computer --duration 10 --output data/practice
```

### 3. 正式录制：每个行为复制一段

每次打开新的 Terminal 窗口，先按第 0 步进入自己的项目文件夹，再运行下面这段。**P1、P2、P3 分别代表三位组员**，请修改最后一行的 ID；同一位组员始终使用同一个 ID。

```bash
source .venv/bin/activate
export DESK_BUDDY_PARTICIPANT=P1
```

每段录制 60 秒，有 10 秒准备时间。一次只复制下面一个代码块，完成后再选择下一种行为。五种行为各完成一遍后，改变光线、距离或坐姿，再各录一遍，达到每人每种行为 120 秒。每次运行自动生成新的 session ID。

看电脑、正常打字：

```bash
python collect_data.py --participant "${DESK_BUDDY_PARTICIPANT:?请先运行上面的组员设置命令}" --behavior computer --duration 60 --countdown 10 --output data/recordings_v3
```

低头阅读、写笔记：

```bash
python collect_data.py --participant "${DESK_BUDDY_PARTICIPANT:?请先运行上面的组员设置命令}" --behavior reading_writing --duration 60 --countdown 10 --output data/recordings_v3
```

持续看向学习材料以外的地方：

```bash
python collect_data.py --participant "${DESK_BUDDY_PARTICIPANT:?请先运行上面的组员设置命令}" --behavior looking_away --duration 60 --countdown 10 --output data/recordings_v3
```

举起手机使用（手机须进入摄像头画面，尽量同时保留脸部）：

```bash
python collect_data.py --participant "${DESK_BUDDY_PARTICIPANT:?请先运行上面的组员设置命令}" --behavior phone --duration 60 --countdown 10 --output data/recordings_v3
```

离开座位及摄像头画面（倒计时结束前离开，录制结束后再回来）：

```bash
python collect_data.py --participant "${DESK_BUDDY_PARTICIPANT:?请先运行上面的组员设置命令}" --behavior absent --duration 60 --countdown 10 --output data/recordings_v3
```

需要提前结束时，在预览窗口按 **Q / Esc**，或在 Terminal 按 **Ctrl-C**。提前结束的片段会保留，请检查 JSON 中的状态，必要时重新录制。

### 4. 打开录制文件夹

```bash
open data/recordings_v3
```

每次录制会生成同名的 `.csv` 和 `.json` 文件。检查 JSON 的 `status` 是否为 `completed`、`rows` 是否约为 300（60 秒 × 5 FPS）、`achieved_fps` 是否接近 5。除 `absent` 外，还要检查 `valid_feature_rows`；大量无效行应先检查光线和摄像头位置。实际 FPS 可能低于目标值。

## 录制要求与检查清单

这里的“录制”是采集摄像头画面并保存特征 CSV 和 session JSON，**目前不会保存原始视频、照片或声音**。若课程要求提交演示视频，需要另外录制。

### 摄像头和环境

- 摄像头放在桌面正前方，尽量接近最终部署位置；如果最终外接摄像头位置更低，优先用那个位置采集。仅有 Mac 内置摄像头时可先采集，但以后需要在实际低机位补录并验证，不要为了模拟角度刻意改变坐姿。无需将已经偏高的电脑继续垫高。先以脸距摄像头约 **50–70 cm** 作为起点，再根据预览调整；这不是硬性测量标准。
- 坐直时，整张脸和双眼应清楚出现在画面中央，头部周围留出活动空间。避免切掉额头、下巴或一只眼睛，保持画面基本水平。
- 正面或侧前方照明，避免背后有强光窗户、脸部过暗或屏幕反光遮住眼睛。佩戴平常使用的眼镜即可；如果反光严重，先调整灯光或屏幕角度。
- 画面中只保留一位参与者；背景里不要出现其他人的脸。电脑放稳，不要手持摄像头。
- **同一轮五种行为中固定摄像头位置和屏幕角度**。第二轮可改变光线、距离或坐姿，并记录条件；不要在一段录制中移动摄像头。
- 以后 ESP32-EYE 尽量采用类似视角；若最终改为桌角等明显不同角度，需要用最终位置补录数据。

### 手机行为的项目假设

本项目将 `phone` 限定为：**用户举起手机使用，且手机进入摄像头画面**。桌下使用、画面外使用和手机被完全遮挡不在当前识别范围内；报告中应明确这一限制，不应宣称可以识别所有手机使用。

- 录制前在预览中检查手机和脸能否同时出现；如果当前机位只能拍到脸，应调整距离或取景，再固定机位录制整轮五种行为。
- 在倒计时结束前举起手机，录制期间自然使用。不要只展示手机背面或对着镜头摆拍，也不要用手机长时间遮住整张脸。
- 非 `phone` 片段中可以在桌上放置闲置手机（若取景允许），但不要举起使用，以便以后检验“出现手机”与“使用手机”的区别。
- 第二轮可改变手机的自然高度、左右位置或握持方式，保持手机可见；不要所有片段都采用完全相同的姿势。

**当前实现状态：** 已加入预训练 YOLO11n 手机目标检测，和 MediaPipe 对同一采样帧运行。`--behavior phone` 仍由操作者指定，不会被检测结果改写。模型检测的是手机出现，不代表已经识别“使用手机”或心理分心；没有训练行为分类器。旧 CSV 没有手机特征且不保存原始画面，无法补提取，需要重新采集。
后续手机检测应作为额外特征，与位置、持续时间和脸部特征结合验证；单纯检测到手机不直接等于正在使用手机。

### 每段开始前

1. 三位组员分别使用 P1、P2、P3，同一人始终使用同一个 ID；确认 Terminal 中的组员设置正确。
2. 确认选择的 `--behavior` 与接下来实际动作一致。程序按选择自动标注，**不会检查你是否做对动作**。
3. 先试录 10 秒，确认画面清晰、正常看屏幕时能稳定检测到脸。关闭其他占用摄像头的软件。
4. 倒计时期间摆好姿势，录制开始后再计入正式数据。`absent` 要在倒计时结束前离开画面。
5. 用 `--notes` 记录有用条件，例如 `--notes 'daylight; approximately 60cm; glasses; take 1'`。不要写姓名或其他身份信息。

### 动作与时长

| 行为 | 录制要求 |
| --- | --- |
| `computer` | 自然看电脑、打字或操作鼠标，不必一直盯着摄像头。 |
| `reading_writing` | 将书本或笔记放在电脑前方，正常低头阅读和写字；不要为了露出脸刻意抬头。 |
| `looking_away` | 持续看向学习材料以外的位置，可自然向左右或其他方向看；不要只快速转一下头就恢复学习。 |
| `phone` | 举起手机看屏幕、滑动或打字，保持手机进入摄像头画面，尽量同时保留脸部；不要在桌下或画面外使用。 |
| `absent` | 离开座位并完全退出画面，保持空座位；等录制结束后再回来，不要用手遮镜头代替离开。 |

- 每人每种行为建议录 **两段独立的 60 秒**，即每人 10 分钟，三人合计 30 分钟，不含准备时间。每次运行都会生成独立 session。
- 一段内保持同一种行为，不要混入聊天、吃东西或其他任务。动作自然，避免刻意夸张头部角度。
- 若选错行为、录制中断或明显混入其他动作，记下对应 session 并重新录制；不要把这段当作完整有效片段。
- 低头或转头造成的检测失败应保留；不要把这些行改成 `Absent`，也不要只保留“容易识别”的画面。

### 每段结束后

- 确认同名 CSV 和 JSON 都已生成，JSON 的 `status` 为 `completed`。提前按 Q/Esc 或 Ctrl-C 的片段需要单独检查。
- 60 秒目标约为 300 行，`achieved_fps` 应接近 5；它是目标速率，慢速摄像头或推理可能使实际行数更少。
- 对非 `absent` 行为检查 `valid_feature_rows`。若正常正视屏幕也频繁失败，先改善光线、距离或遮挡，再录；低头或转头的失败不能单凭行数判断为无效片段。
- `absent` 片段通常应没有人脸检测；如果大量行检测到脸，检查是否有人留在背景或参与者过早返回。
- 检查一次练习数据：自然转头时头部角度应变化，闭眼时 EAR 通常下降，离开画面时 `face_detected` 应为 0。它们是合理性检查，不是准确率验证。
- 保留原始 CSV/JSON，不要手动填补缺失特征或修改标签来迎合预期。练习数据保存在 `data/practice`，正式数据保存在 `data/recordings`。

参与者应知情同意数据采集，文件保存在小组约定的位置。后续训练时按完整 session 或参与者划分训练/测试集，避免将同一段相邻帧随机分到两边；采集流程本身不训练模型；需要试用分类时，按文末的探索版训练步骤另行运行。

## 环境与常见问题（macOS）

- 新开 Terminal 后必须先进入项目文件夹，再执行 `source .venv/bin/activate`。提示找不到该文件通常表示当前目录不对，或尚未创建环境。
- 如果 `python3` 指向其他版本，可在首次创建环境时使用已安装的 `python3.12 -m venv .venv` 或 `python3.11 -m venv .venv`；激活后其余步骤仍使用 `python`。不要直接用 Python 3.13/3.14 代替本项目指定版本。
- `ModuleNotFoundError`：确认已激活本机 `.venv`，然后重新执行 `python -m pip install -r requirements.txt`。不要安装 headless 版 OpenCV，否则无法显示预览窗口。
- 缺少模型：在项目目录执行 `python setup_model.py`，成功后应有 `models/face_landmarker.task`。这是 Google 的预训练关键点模型，不是我们训练的行为分类器。[官方模型与 API 说明](https://ai.google.dev/edge/mediapipe/solutions/vision/face_landmarker/python)。
- 摄像头打不开：在系统设置 → 隐私与安全性 → 摄像头中允许运行程序的应用（Terminal、iTerm 或编辑器）使用摄像头；按系统提示重启该应用，并关闭 FaceTime、Zoom 等可能占用摄像头的软件。使用外接摄像头时，可在录制命令末尾添加 `--source 1` 尝试其他设备编号。
- 默认分辨率是 640×480、目标采样率 5 FPS；默认时长 120 秒、准备时间 5 秒，上面的正式录制命令明确改为 60 秒和 10 秒。
- 三位组员预先约定 P1/P2/P3，避免不同人使用同一个 ID。采集结束后将自己的 `data/recordings/` 中配对的 CSV 和 JSON 复制到小组共享位置，建议分为 P1/P2/P3 子文件夹，保留文件名和 session ID；无需分享 `.venv` 或模型。
- 数据、模型和虚拟环境默认被 Git 忽略；使用 Git 分享代码时，数据需要按小组约定另外传递。

## 手机检测安装与检查

已安装旧版项目的组员也需要在自己的项目目录更新依赖和下载手机模型：

```bash
source .venv/bin/activate
python -m pip install -r requirements.txt
python setup_model.py
python -m pip check
python -m unittest discover -s tests -v
```

`setup_model.py` 现在准备两个预训练模型：`models/face_landmarker.task` 和 `models/yolo11n.pt`。下载完成后，原有录制命令无需改变，每种行为都会采集手机特征，即使没有检测到人脸也照常检测手机。不要把首次模型下载留到正式录制时。检测器在倒计时前进行预热。

新增 CSV 列（schema version 2）：`phone_detected`、`phone_count`、`phone_confidence`、`phone_x1/y1/x2/y2`、`phone_area`。坐标为相对画面宽高的 0–1 比例，面积为画面占比；多部手机时，位置和置信度取最高置信度目标。未检出时 count/confidence 为 0，位置/面积留空。未检出不等于没有手机。阈值 0.25 是检测参数，不是验证过的行为判定阈值。

练习时分别检查：空画面、桌上闲置手机、举起使用手机。预览应在检出时显示橙色框；检查 CSV 的手机列和 JSON 的 `phone_model`、实际 FPS。两模型运行可能使 FPS 低于 5，特别是在较旧 Mac 上，需实测。手机被遮挡、太小或角度极端仍可能漏检。

采用 [Ultralytics YOLO11](https://docs.ultralytics.com/models/yolo11/) 的预训练检测模型，调用官方 [predict API](https://docs.ultralytics.com/modes/predict/)，不执行训练。Ultralytics 提供 AGPL-3.0 与企业许可，分发或部署前按其[许可说明](https://www.ultralytics.com/license)确认项目用途。

## Files and schema

- `camera.py`: `FrameSource` protocol (`read()` returns a BGR image, `close()` releases resources), OpenCV webcam/stream adapter. Frames are resized to exactly 640×480.
- `feature_extractor.py`: MediaPipe Tasks VIDEO mode, strictly increasing timestamps, one face, iris landmarks and face transformation matrix.
- `collect_data.py`: five-second preparation, target 5 Hz sampling without catch-up bursts, exclusive CSV creation, flush after every row, cleanup and JSON status on completion/interruption/failure.
- `object_detector.py`: pretrained YOLO11n phone detection, confidence threshold 0.25, CPU inference; preview shows the highest-confidence box from the last sampled frame.
- `config.py`: behavior mapping, dimensions, sampling rate and CSV field names.

Every session has a UTC/UUID ID and its own CSV + JSON. Rows include participant/session IDs, behavior, label, UTC timestamp, monotonic elapsed seconds, sample index, dimensions, detection/validity flags and features. Missing features are empty CSV cells; detection failure is retained even in Focused/Distracted takes. `face_detected=0` is not automatically labeled Absent. `feature_valid=0` means feature columns must not be interpreted as measurements.

Head pose is XYZ Euler decomposition of the MediaPipe canonical-to-camera rotation (`Rz Ry Rx`), in degrees, without per-person neutral calibration. EAR is the two vertical eyelid distances divided by twice eye width, in pixel coordinates; left/right refer to the subject. `gaze_x/y` average iris displacement from the eye-corner midpoint projected onto eye-local axes and normalized by eye width; zero is the midpoint, not calibrated screen fixation. It is a proxy, not eye tracking. Axes use an unmirrored image; verify signs with a practice take before interpreting angles. No clinical blink/drowsiness threshold is applied.

## Future ESP32-EYE

The extractor accepts BGR arrays independently of the camera. An OpenCV-compatible HTTP/MJPEG endpoint can be supplied via `--source http://DEVICE/stream`; this is an adapter seam, not tested firmware integration. For another transport implement `FrameSource` and supply it to `collect(..., source_factory=...)`, maintaining fresh 640×480 BGR frames. Network blocking/timeouts, reconnect behavior and actual hardware FPS need validation on the device. Capture an independent ESP32 dataset later to measure camera/domain shift.

## Validation and limits

```bash
python -m unittest discover -s tests -v
python collect_data.py --help
```

Tests use synthetic landmarks and an injected camera to check geometry, no-face blanks, labels, session metadata, sampling and resource cleanup. These do not validate real-world feature accuracy. Five FPS is a target maximum; slow capture/inference reduces achieved FPS, reported per session. Camera frames are drained between samples; backend buffering may still add latency. The detector handles only one person; keep other people out of view. Occlusion, glasses, low light, head rotation and looking down can cause landmark failures. Face features alone can confuse phone use with reading; phone presence is also recorded now, but a phone-use classifier has not been trained. Avoid stretching a non-4:3 camera view if accurate geometric comparisons matter; select a native 640×480 camera mode.

Manual readiness check: practice each behavior, confirm the preview and CSV, verify head turns/eye closure change features, confirm face flags become zero when leaving, and check the achieved rate. A real webcam session and ESP32 validation require the operator/hardware. No study data is collected automatically during setup. Keep participants and entire sessions separate in future train/test splits; adjacent frames are highly correlated. Use the optional exploratory training workflow below after completing initial recordings.

Verified in this workspace: Python 3.12.2 on Apple M2 Pro; dependency installation and `pip check` passed; the original five automated tests passed (before phone detection was added); compilation and CLI help passed; official model downloaded and a real MediaPipe inference on a synthetic blank 640×480 frame returned the expected no-face result. The webcam was not opened and no participant data was recorded. Camera permission, real-face accuracy, preview behavior, and sustained live 5 FPS remain manual readiness checks.

Phone detection update verified locally: seven automated tests and `pip check` passed; YOLO11n weights downloaded and blank-frame inference returned no phone. A real MediaPipe + YOLO + CSV smoke test with synthetic blank frames also passed. No webcam or participant data was used; positive phone detection accuracy and sustained live FPS still require a practice recording.

## 下一步：用已录数据训练并实时试用（探索版）

现在可以自愿进入模型训练阶段。采集本身仍只需 `requirements.txt`；要训练或运行分类预览，在自己的项目目录执行：

```bash
source .venv/bin/activate
python -m pip install -r requirements-training.txt
python train_model.py
```

训练只读取 `data/recordings/` 直属目录中的完整 schema-2 CSV/JSON 配对文件，要求五种行为齐全。schema-1 和未完成 session 会跳过；不要把废弃或重复备份的片段放在此目录。原始数据不会被改写。输出为 `models/baseline/focus_model.joblib` 和 `training_report.json`，再次训练会更新这两个派生文件。

分类目标是 Focused / Distracted / Absent；只使用脸部与手机数值特征，不输入 participant/session ID、行为标签或时间。使用 median imputation + missing indicators + Random Forest；缺失脸部特征仍保留，手机检测误报不手工清零。参考 [scikit-learn Pipeline 数据泄漏说明](https://scikit-learn.org/stable/common_pitfalls.html)。

目前每种行为只有一个独立 session 时，训练全部数据供试用，**不生成测试准确率**。随机拆分相邻帧会夸大结果，训练成功也不等于识别可靠。每种行为至少有两段完整 session 后，脚本会自动留出各行为最新的一整段用于测试；模型只用其余 session 训练，报告保存划分和混淆矩阵。该方式仍不是跨参与者验证；正式实验应另行按参与者划分，不应在查看结果后反复调参并继续将同一批数据称为独立测试集。

打开实时分类预览：

```bash
python predict_live.py
```

外接摄像头可用 `python predict_live.py --source 1`。程序使用同样的 MediaPipe + YOLO 特征，对最近 5 个采样点的类别分数取平均；在约 5 FPS 时对应约 1 秒，低 FPS 时更久。界面展示类别、未校准的模型分数、脸部/手机检测状态和手机检测框及置信度。按 Q/Esc 或 Ctrl-C 退出。不会保存画面或新的采集数据，也不会触发提醒设备。只加载自己本机生成的 joblib 模型。

建议逐个试：正常操作电脑、读写（含 Apple Pencil）、举起手机、看向别处、离开画面。观察错判和延迟，不要把一次试用当作准确率测试；若出现“转头就 Absent”或“拿笔就 Distracted”，保留这些案例，在后续独立录制中覆盖。不要立刻依靠该模型提醒或评价真实学习状态。

```bash
python -m unittest discover -s tests -v
```

## 硬件输出：Feather ESP32 V2 + I²C OLED + 蜂鸣器

当前固定采用四线 I²C OLED，用户已确认该屏幕可以工作。主固件是 `firmware/desk_buddy_i2c/desk_buddy_i2c.ino`，`i2c_oled_test` 仅用于屏幕测试，旧 ST7789/SPI 程序不再是主流程。

下一步：在 Arduino IDE 打开并上传主固件，选择 **Adafruit Feather ESP32 V2**、实际 USB 串口及 **Upload Speed 115200**。上传后无需 Python 就应显示 `Waiting`。关闭 Serial Monitor，再从项目文件夹运行：

```bash
source .venv/bin/activate
python -m pip install -r requirements-hardware.txt
export DESK_BUDDY_PORT=/dev/cu.usbserial-5B8E6151121
python serial_demo.py --port "$DESK_BUDDY_PORT"
```

端口是这台 Mac 目前的值；其他电脑先用 `python serial_demo.py --list` 查询。演示会依次显示 Focused、Distracted、Absent、Unknown。蜂鸣器接法为 A1/GPIO25 → 3.3 kΩ → 红线，黑线 → GND；持续 Distracted 5 秒后短鸣，冷却 30 秒。蜂鸣器及完整串口链路仍待实物验证。

演示正常后连接摄像头实时预测：

```bash
python predict_live.py --serial-port "$DESK_BUDDY_PORT"
```

OLED 接线为 GND→GND、VCC→3V、SCL→SCL、SDA→SDA，不需要 BL 电阻。完整接线、驱动选项及排查见 [当前硬件指南](firmware/I2C_OLED.md)。

## 实时错判诊断

若实时结果不准，先不要随意提高手机阈值或把所有无脸帧标成离座。当前数据只有 P1 的每种行为一个 session；无脸且无手机的转头/读写片段可能与空座位具有相同输入，面部特征无法独立区分这些情况。解决离座歧义需要额外的人体/座位存在特征或独立传感器，并在所有行为重新采集，而不是仅调整分类器。

可选记录实时诊断 CSV（特征、原始与平滑后的类别分数/预测，不保存图像或声音，不含人工真实行为标签）：

```bash
source .venv/bin/activate
python predict_live.py --serial-port /dev/cu.usbserial-5B8E6151121 --diagnostic-log "data/diagnostic_$(date +%Y%m%d_%H%M%S).csv"
```

不接硬件时去掉 `--serial-port` 参数。只在显式指定 `--diagnostic-log` 时保存；文件独占创建，不覆盖已有日志。日志不放进 `data/recordings/`，也不能直接作为有标签训练数据。按顺序各保持约 10 秒：看电脑、读写、拿 Apple Pencil、举手机、转头、离座；记下实际动作及对应 elapsed_s 时间区间，再对照检测旗标和分数定位问题。没有人工动作记录，仅凭预测日志不能计算准确率。日志中的 score 是未校准的模型分数。

截至本次排查：已录转头的 105 行无脸样本中，当前模型将 74 行判为 Absent；已录读写的 27 行无脸样本中，21 行判为 Absent。这是训练数据上的故障定位回放，不是测试准确率。初步硬件跑通不表示行为分类已验证可靠。

### 转头误判离座：实时人体存在保护

针对已确认的“持续转头仍输出 Absent”，实时程序现在让同一个 YOLO 推理同时检测 `person` 与 `cell phone`，没有加载第二个模型。仅手机框计入原手机特征；人体信息不进入已有 Random Forest，不改写旧 CSV、不自动重新训练。

`presence_guard.py` 在平滑后的模型输出之后处理：

- 模型预测 Absent，但有脸或有人 → 输出 **Unknown**，不自动改成 Distracted，因为低头读写也可能没有脸。
- 模型预测 Absent，且连续至少 3 秒既无脸也无人 → 才允许 Absent；采样间隔超过 2 秒会重置计时。
- 其他模型分类保持原状；该策略并未解决所有 Focused/Distracted 混淆。

预览增加 `person=0/1`，OLED、串口和蜂鸣器使用保护后的同一个结果。Unknown 的 score=0 代表没有给出可信类别分数，并非测量得到的注意力值。Unknown 不触发分心提醒。诊断日志同时保留原始/平滑预测、人体存在/置信度、最终 output_label、output_score 和 guard_reason，便于区分模型错误与保护规则。

更新后关闭旧预测进程，再运行原命令即可，不用烧录 OLED 固件或重训。测试时先保持坐姿转头超过 5 秒：若 `person=1`，最终结果不应是 Absent。再真正离开画面：模型预测 Absent 且无脸无人持续 3 秒后才会显示 Absent。

人体检测阈值仍为 0.25，尚未做实际准确率验证。只拍到局部头部、遮挡或光线不好时可能漏检人；连续漏检仍可能误判离座。画面中的其他人/人像也可能阻止离座判断。本逻辑只适用于单人画面，不能证明椅子上是否有人。采集范围应尽量含头部与肩部；后续若要把人体特征用于分类，需要扩展正式数据 schema 并重新录制。

## 外接按钮开启 Focus 模式

当前 I²C OLED 固件支持外接常开按钮：**D27 → 按钮 → GND**，内部上拉，不接电源。短按开启，再按关闭；开机默认关闭。开启后连续 Distracted 5 秒才短鸣，冷却 30 秒；关闭立即静音，串口断连超过 3 秒自动退出。按钮仅控制提醒会话，Mac/Pi 的检测程序仍须手动启动。

重新上传 `firmware/desk_buddy_i2c/desk_buddy_i2c.ino` 后生效；无需改动现有 Python 命令。此前演示程序直接鸣叫的步骤，现在需要先按按钮开启。完整接线与测试见 [Focus 按钮指南](firmware/FOCUS_BUTTON.md)。


## 新版人体特征采集（schema 3，当前推荐流程）

为处理“转头无脸被判离座”，采集器现在对同一帧同时提取人体与手机特征，保持 640×480、目标 5 FPS。新增 `person_detected`、`person_count`、`person_confidence`、`person_x1/y1/x2/y2`、`person_area`。框坐标按画面归一化，选最高置信度的人体框；未检出时 count/confidence=0、几何留空。这是检测结果，不是座位占用真值。

### 先检查预览

机位固定并尽量拍到头部和肩膀。先试录 10 秒，观察人体框及 `person=1`；保持坐姿转头、低头时也应能检测到人。若只拍到局部头部导致频繁漏检，先改善取景，再正式录。画面只保留一人，避免背景人像。

```bash
source .venv/bin/activate
python collect_data.py --participant P1 --behavior computer --duration 10 --countdown 10 --output data/practice_v3
```

### 按提示录两轮对照数据

```bash
python record_round.py --participant P1 --duration 45 --takes 2
```

P2/P3 改成各自 ID，外接摄像头可加 `--source 1`。每段开始前在 Terminal 按 Enter，并可填写动作/光线备注，再有 10 秒准备时间；不会自动训练。两轮共十段，每段 45 秒，目标约 225 行。

- 电脑操作：自然看屏幕、打字和鼠标操作。
- 阅读写字：一段可用 Apple Pencil、一段用普通笔，在备注中区分；不使用手机。自然低头，避免刻意迎合镜头。
- 看向别处：保持坐在座位中，转头看左右；尽量保持人体在画面，不用离开座位代替转头。
- 手机：举起并实际使用，手机应在画面里，尽量保留脸部；检查橙色框是否确实框到手机，不是笔/手。换自然握持角度，记录遮挡条件。
- 离座：倒计时结束前离开整个画面，结束后再回来；检查人脸和人体检测都为 0。

不要因为检测失败就修改真实行为标签。以上动作仍映射原五种行为、三种状态；人体特征有助于区分离座，但无法独立判断阅读和看向别处，所以不能保证直接提高准确率。

### 用新版数据训练

```bash
python train_model.py
```

默认仅读取 `data/recordings_v3/` 中完整的 schema-3 CSV/JSON；五种行为必须齐全。只有一轮时会训练供试用但不报告独立测试准确率；至少两段/行为时，留出每种行为最新一整个 session 做测试。后续正式评估仍需另一位参与者或未用于调参的新数据，不能把反复查看过的测试集当作最终验证。

输出 `models/presence/focus_model.joblib` 与报告，**不会覆盖旧 baseline 模型**。旧 schema-2 数据没有人体特征且无原始画面，不能补成“没有人”，本次训练不混用它们。如确需重跑旧实验，显式执行：

```bash
python train_model.py --schema 2 --data data/recordings --output models/baseline
```

实时预测在新版模型存在时默认加载它，否则仍加载旧 baseline；启动会打印实际模型和 schema。也可明确指定：

```bash
python predict_live.py --model models/presence/focus_model.joblib --serial-port /dev/cu.usbserial-5B8E6151121
```

缺少新版数据时训练会给出错误，不会生成虚假的新版模型。无需更新 ESP32 固件。诊断日志也会记录人体框/数量等字段，但它没有真实行为标签，不能直接当训练数据。

## GitHub 已包含的数据与模型

当前仓库已包含 P1 的 **25 段完整特征录制（6,747 行）**、schema-2/schema-3 两个项目训练分类器和评估报告。之前关于“数据/分类模型只保留本机”的说明已由本节取代；试录、失败录制、备份、虚拟环境及上游 MediaPipe/YOLO 权重仍不上传。

克隆后可以直接使用已有分类模型；仍需安装依赖并执行 `python setup_model.py` 下载特征提取器。数据版本、模型限制和划分说明见 [共享数据与模型](DATASET.md)。
