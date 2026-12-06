# 外接按钮：开启 / 关闭 Focus 模式（I²C OLED 固件）

## 接线

先断开 USB 电源。使用**常开瞬时按钮**：

```text
Feather ESP32 V2 的 D27 ── 按钮 ── GND
```

不要接 3V 或 5V。固件使用 `INPUT_PULLUP`：松开为 HIGH，按下接地为 LOW，不需要外接上拉电阻。D27 在目前的 I²C OLED 方案中空闲；旧 SPI 屏曾用它作 RS，旧屏必须断开。OLED 的 GND/VCC/SCL/SDA 和蜂鸣器 A1/GPIO25 接线保持不变。

四脚轻触按钮的同一侧两个脚通常内部相通，按下连接两组。用万用表通断档确认选到“松开不通、按下导通”的两脚；不要将原本已连通的两脚误当作开关。若需换 GPIO，改 `desk_buddy_i2c.ino` 的 `FOCUS_BUTTON_PIN`，并选支持数字输入且有内部上拉的空闲引脚。

## 使用

重新上传 `firmware/desk_buddy_i2c/desk_buddy_i2c.ino`，选择 **Adafruit Feather ESP32 V2**、实际 USB 串口、Upload Speed **115200**。不需要修改 Python 模型，也不需要重训。

- 开机默认 **FOCUS OFF / Idle**，禁止蜂鸣提醒。
- 短按一次 → **FOCUS ON**；再按一次 → **FOCUS OFF**，立即停止蜂鸣。
- 按钮有 35 ms 去抖；长按只触发一次，松开后才能再次切换。
- 开启后显示最新检测状态，只有收到新鲜且连续的 Distracted 状态满 **5 秒**才短鸣 150 ms，后续提醒间隔至少 **30 秒**。
- Focused、Absent、Unknown 或主机断连都会清除连续分心计时。断连超过 3 秒自动退出 Focus 模式并静音；恢复连接后需要重新按按钮开始。
- 重新开启 Focus 模式会重置本次提醒计时/冷却，不会继承关闭前的持续分心时间。
- **按钮控制设备上的 Focus 提醒会话，不会启动/暂停 Mac/Pi 的摄像头或 Python 程序。** 主机未运行时可以切换按钮，但不会根据旧结果鸣叫。此版本没有番茄钟时长、会话存盘或跨重启记忆。

## 测试

先只上电：确认 Idle，按下开启、再按关闭；按住不应反复切换。然后关闭 Arduino Serial Monitor，在项目目录运行：

```bash
source .venv/bin/activate
python serial_demo.py --port /dev/cu.usbserial-5B8E6151121
```

端口按本机实际值替换。演示各状态持续 8 秒，开始后按按钮开启 Focus：Focused 不响；若在 Distracted 阶段剩余不足 5 秒，需重新演示，不应强制立即鸣叫。再次按按钮关闭时不应再响。

实时检测仍用：

```bash
python predict_live.py --serial-port /dev/cu.usbserial-5B8E6151121
```

OLED 为 FOCUS ON 时验证持续分心提醒；切回 OFF 后保持分心也不应鸣叫。停止 Python 后，最多约 3 秒自动回到 OFF。打开串口可能重置开发板，重置后默认 OFF。

## 通信与验证范围

`BUDDY1` 和 `PING1/PONG1` 兼容保留。为确保按钮开启后从零计时，I²C 固件现在自行计算持续分心/冷却，接收的 BUDDY1 alert 字段仅做格式校验，不再直接触发蜂鸣。Python 的原有 alert 请求不需要修改；旧 SPI 固件仍保持原有行为。

切换时串口输出 `FOCUS1,1` 或 `FOCUS1,0`，它是诊断事件，不是 Python 启停命令。GPIO27 外接按钮不使用板载 SW38/RESET。

原生状态机回归检查（有 C++ 编译器时）：

```bash
c++ -std=c++11 -Wall -Wextra -Werror tests/focus_control_test.cpp -o /tmp/desk-focus-control-test
/tmp/desk-focus-control-test
```

测试覆盖默认关闭、去抖、长按不重复、切换、5 秒持续时间、30 秒冷却、断连停止、重启计时和 millis 回绕。Arduino 编译验证另行执行；按钮物理接线、实物按键响应和实际蜂鸣仍需按上述步骤验证。
