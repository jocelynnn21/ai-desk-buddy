# Current display: four-wire I2C OLED (JMD1.3A)

Selected project display, replacing the ST7789. User confirmed the I2C display works. The photo suggests a 128×64 monochrome OLED; controller is not confirmed. Prepared SH1106 driver by default, with SSD1306 option. An I2C scan cannot identify which controller it is.

## Wiring — Adafruit Feather ESP32 V2

Disconnect USB before changing wires; disconnect the old SPI screen entirely. User confirmed display labels in order: GND, VCC, SCL, SDA. Follow labels, not wire colors or a mirrored rear-view order.

| OLED label | Feather V2 label | GPIO |
| --- | --- | --- |
| GND | GND | — |
| VCC | 3V | 3.3 V supply |
| SCL | SCL | 20 |
| SDA | SDA | 22 |

Use board **Adafruit Feather ESP32 V2**. Code uses `SDA`/`SCL` board definitions, not generic ESP32 pins 21/22. Start at 3.3 V; no 5 V supply or 5 V pull-ups on ESP32 signal pins. The generic module's exact voltage specification remains unconfirmed; if it fails at 3.3 V, check its documentation instead of increasing voltage. No BL, CS, RS or RESET wire is used on this four-wire module. Unlike the TFT, this OLED has no separate backlight: it may look completely off until pixels are written.

## First: scan and show a counter (no Python required)

Arduino Library Manager: install **Adafruit SH110X**, **Adafruit SSD1306**, **Adafruit GFX Library**, **Adafruit BusIO**, including dependencies. Open `firmware/i2c_oled_test/i2c_oled_test.ino`; keep its `oled_display.h` in the same directory.

Select the V2 board, actual `/dev/cu.usbserial-...` port and **Tools → Upload Speed → 115200**. Upload, then open Serial Monitor at 115200 and press RESET. The sketch scans the bus, expects 0x3C or 0x3D, and should show a border, OLED OK and a seconds counter. The board's 0x78/0x7A markings are 8-bit address forms; use 7-bit 0x3C/0x3D with Wire.

- No I2C ACK: check labels, electrical connection, supply, SDA/SCL and pull-ups. If required by module documentation, add pull-ups to 3.3 V, never 5 V.
- ACK at 0x3C/0x3D but no readable image: address does not establish chip type. In that sketch's `oled_display.h`, change `#define OLED_USE_SH1106 1` to `0`, re-upload and try the SSD1306 driver. Confirm 128×64/controller from product documentation if neither works.
- Init complete only means driver setup returned, not physical proof of display operation. Report serial output and visible result.

## Then: status + buzzer

Open `firmware/desk_buddy_i2c/desk_buddy_i2c.ino`. Set its own `oled_display.h` to the same driver choice that worked above and upload with the same settings. Screen should show Waiting immediately. It uses the existing BUDDY1 serial protocol, so no Python changes are needed:

```bash
source .venv/bin/activate
python -m pip install -r requirements-hardware.txt
python serial_demo.py --list
```

Close Serial Monitor, then use the actual listed port:

```bash
export DESK_BUDDY_PORT=/dev/cu.usbserial-5B8E6151121
python serial_demo.py --port "$DESK_BUDDY_PORT"
```

Demo cycles Focused/Distracted/Absent/Unknown. Buzzer remains Adafruit #1740: A1/GPIO25 → 3.3 kΩ → red wire, black → GND. It pulses after sustained Distracted, as in the SPI version. Set `BUZZER_PIN=-1` in the I2C sketch for silent testing. If display initialization fails, reminder beeps are suppressed. Loss of host messages for 3 seconds shows Disconnected and silences sound.

Once demo works, run the classifier:

```bash
python predict_live.py --serial-port "$DESK_BUDDY_PORT"
```

This remains exploratory classification, not a validated attention measurement. Existing SPI sketches are retained for reference; for this screen use only the new I2C sketch. Only one firmware is on the board at a time.

Compile locally (does not upload):

```bash
arduino-cli compile --fqbn esp32:esp32:adafruit_feather_esp32_v2 firmware/i2c_oled_test
arduino-cli compile --fqbn esp32:esp32:adafruit_feather_esp32_v2 firmware/desk_buddy_i2c
```

User confirmed the display works after the I2C test. Keep the working driver selection when moving to the main sketch; this does not establish the chip identity from a part marking. Full status/serial/buzzer integration remains to be checked on hardware.

References: [Feather V2 official pinouts](https://learn.adafruit.com/adafruit-esp32-feather-v2/pinouts), [Adafruit SH110X driver](https://github.com/adafruit/Adafruit_SH110x), [Adafruit SSD1306 driver](https://github.com/adafruit/Adafruit_SSD1306).

## Focus 模式外接按钮（当前主固件）

已加入 D27↔按钮↔GND 的启停控制，默认 FOCUS OFF；上传当前主固件后需要先按按钮开启才会鸣叫。接线、去抖、断连策略和测试见 [按钮说明](FOCUS_BUTTON.md)。主机继续传送状态，当前 I²C 固件自行计时提醒；上文演示中的蜂鸣须在 Focus 开启后验证。
