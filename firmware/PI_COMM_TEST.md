# Feather ↔ Raspberry Pi 4：USB 往返测试

现有项目使用 USB Serial（115200），因此沿用这条链路，不需要 GPIO UART 接线、Wi-Fi 或传感器。Pi 替代 Mac 运行 Python。此次目标是验证 Pi 发出的随机编号能由 Feather 原样回复；light/temperature 数据发送属于后续传感器链路，不在这个测试中。

## 1. 确认硬件并上传

- Pi 正常供电、能打开终端；Feather 用能传数据的 USB 线连接 Pi 的 USB-A 端口。仅亮电源灯不能证明 USB 数据连接正常。
- 不需要将 Pi 的 TX/RX/5V GPIO 接到 Feather。保留已验证的 OLED 接线；变更接线前断电。
- 旧记录提示可能是 **Feather ESP32 V2**。先看板上型号：原 HUZZAH32 用 `esp32:esp32:featheresp32`，V2 用 `esp32:esp32:adafruit_feather_esp32_v2`。
- 在 Mac Arduino IDE 打开更新后的 `desk_buddy_i2c/desk_buddy_i2c.ino`，保持已经成功的 OLED 驱动配置；选择核实后的板型、实际 USB 端口、上传速度 115200，然后上传。旧 SPI 屏使用 `desk_buddy/desk_buddy.ino`。
- 上传会替换板上固件。此次只在两个现有状态固件中增加 PING/PONG，不改屏幕与蜂鸣器行为。不要上传 `i2c_oled_test` 来做回执测试，它没有 PONG。

本机也可以先验证：

```bash
source .venv/bin/activate
python serial_roundtrip.py --list
```

关闭 Serial Monitor 和其他占用串口的程序，然后将实际端口填入：

```bash
python serial_roundtrip.py --port /dev/cu.YOUR_ACTUAL_USB_PORT
```

## 2. 在 Pi 上准备

将项目文件夹复制到 Pi（可使用 U 盘或已有的 SSH 文件传输）；最低只需 `serial_roundtrip.py`。在 Pi 终端进入该文件所在目录：

```bash
sudo apt update
sudo apt install -y python3-serial
python3 serial_roundtrip.py --list
ls -l /dev/serial/by-id/
```

将下面的示例值替换成实际枚举出的完整设备路径，优先选 `/dev/serial/by-id/` 下的设备：

```bash
export DESK_BUDDY_PORT=/dev/serial/by-id/YOUR_ACTUAL_DEVICE
python3 serial_roundtrip.py --port "$DESK_BUDDY_PORT" --count 10
echo $?
```

成功标准：连续十行 `PASS n/10: PONG1,<本次编号> ... ms`，退出码 0。这证明当前 Pi→USB→Feather→USB→Pi 双向链路；不证明 Wi-Fi、传感器、分类器或 OLED/蜂鸣器正常。脚本不会发送提醒或更新显示。

若权限不足，先用 `id -nG` 和 `ls -l "$DESK_BUDDY_PORT"` 检查。Raspberry Pi OS 通常需加入 dialout：

```bash
sudo usermod -aG dialout "$USER"
```

注销并重新登录后再测试，不要用修改设备为所有人可写的方式绕过权限。

若没有串口设备：检查 USB 数据线、端口及 `lsusb`，再用 `sudo dmesg | tail -n 30` 查看插拔日志。若出现设备但 `FAIL: No matching PONG1`：核对是否已烧录更新后的状态固件、是否选错端口、是否有其他程序占用；检查 115200 串口启动信息，必要时复位再重试。脚本首次打开端口等 3 秒以留出重启时间。

## 3. 验证既有应用方向

Pi 上另需同目录的 `serial_demo.py` 和 `hardware_output.py`：

```bash
python3 serial_demo.py --port "$DESK_BUDDY_PORT"
```

预期屏幕依次显示 Focused → Distracted → Absent → Unknown，每种约 8 秒；蜂鸣器若已按项目说明接好，会在持续 Distracted 后请求短鸣。不要同时运行往返测试和 demo。停止状态发送约 3 秒后应显示 Disconnected。逐项记录实际看到的结果。

## 验证记录

2026-12-04 初次检查：开发 Mac 未识别到明确的 Feather USB 串口；Python 匹配回执和拒绝旧编号测试通过。

2026-12-04 接线后实测：Mac 识别到 `/dev/cu.usbserial-5B8E6151121`。esptool 读出 ESP32-PICO-V3-02 rev v3.1，与项目 V2 记录一致；用户称板名 HUZZAH32，外观型号仍应核对。使用 `esp32:esp32:adafruit_feather_esp32_v2`、上传速度 115200 成功烧录更新后的 `desk_buddy_i2c`，写入校验通过。执行 `serial_roundtrip.py --count 10`，十次全部收到对应编号的 PONG，往返耗时 5.3–6.6 ms，退出码 0。这是 Mac↔Feather 的实物 USB 通讯结果；未验证 Pi↔Feather、OLED 画面或蜂鸣器。Mac USB 枚举没有出现 Pi，当前没有可用的 Pi SSH 地址。

参考：[HUZZAH32 官方 USB-to-Serial 说明](https://learn.adafruit.com/adafruit-huzzah32-esp32-feather/overview)、[V2 官方引脚说明](https://learn.adafruit.com/adafruit-esp32-feather-v2/pinouts)。
