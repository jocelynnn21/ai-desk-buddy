# HUZZAH + displays + buzzer

**Pi 4 communication check:** [USB serial round-trip test](PI_COMM_TEST.md) verifies a matching Feather reply before running the existing status demo.

**Current hardware: four-wire I2C OLED. Start with [I2C OLED wiring and test](I2C_OLED.md).** The ST7789 instructions below are retained for the previous screen; do not use its eight-wire mapping for the OLED.

Architecture: Mac (or later Pi) runs MediaPipe/YOLO/classifier → USB serial → Feather drives LCD and buzzer. HUZZAH is not ESP32-EYE: this implementation does not capture images on the Feather. No Wi-Fi credentials needed.

## Upload failure: flash connection / serial port disconnect

If compilation succeeds but upload reports `Unable to verify flash chip connection` after switching to 921600 baud, first change Arduino IDE Tools → Upload Speed to **115200**, close Serial Monitor/Python serial programs, unplug USB, disconnect LCD and buzzer wires from the Feather, and retry with only USB connected. Try a direct USB port and a known-good data cable if needed. These steps isolate baud/USB/power/external-wiring causes; the error alone does not establish which one caused the failure.

A reported `ESP32-PICO-V3-02` suggests this may be **Adafruit Feather ESP32 V2**, rather than the original HUZZAH32 pictured earlier. Confirm the physical board marking. For V2 select **Adafruit Feather ESP32 V2** (`esp32:esp32:adafruit_feather_esp32_v2`); the original uses **Adafruit ESP32 Feather** (`esp32:esp32:featheresp32`). Do not change flash size/mode at random. Our selected GPIO13/14/27/33/32 and A1=GPIO25 are exposed on both boards, but other SPI/UART pin mappings differ.

Sources: [Espressif upload troubleshooting](https://docs.espressif.com/projects/esptool/en/latest/esp32/troubleshooting.html), [Feather V2 setup](https://learn.adafruit.com/adafruit-esp32-feather-v2/arduino-ide-setup), [V2 pinouts](https://learn.adafruit.com/adafruit-esp32-feather-v2/pinouts).

## Confirm hardware before wiring

The sketch is compiled for **original Adafruit HUZZAH32 ESP32 Feather** (`esp32:esp32:featheresp32`). The name “HUZZAH Feather” alone is ambiguous: if the board says ESP8266, this pin table and build target do not apply. Check the chip/board marking first. Do not upload to an unidentified board.

User-provided LCD labels: `GND 3V3 BL RESET RS MOSI SCK CS`. These are SPI pins, not I2C; RS is DC. Below is the proposed mapping for the original HUZZAH32 only. Numbers are GPIO numbers, not header positions.

| LCD label | HUZZAH32 connection |
| --- | --- |
| GND | GND |
| 3V3 | 3V (3.3 V supply) |
| BL | Confirm module backlight input specifications first; if rated as a 3.3 V backlight-enable/supply input, connect per module instructions to 3V. Not controlled by this firmware. |
| RESET | GPIO33 |
| RS | GPIO27 |
| MOSI | GPIO13 (shares onboard LED) |
| SCK | GPIO14 |
| CS | GPIO32 |

Disconnect USB/power while wiring. GPIO13/14 are explicitly selected software SPI pins, not the board's default hardware SPI mapping. The LCD has a 3V3 label: do not connect it to USB/5V. Match labels rather than physical pin order. This generic Fsuoech module has not been electrically verified; Adafruit's screen guide documents the driver, not this module's backlight circuit. `hardware_config.h` holds the mapping and rotation. Current sketch uses SPI_MODE3; a blank display may require module-specific SPI mode/rotation after confirming power, BL and wiring.

## Confirmed buzzer: Adafruit #1740

[Adafruit Small Enclosed Piezo w/Wires #1740](https://www.adafruit.com/product/1740) is a passive piezo element, not an active DC buzzer. The manufacturer states that 3 V square waves can drive it; resonance is 8 kHz and maximum rated current is 3 mA. It does not require a 9 V supply for this project.

With USB disconnected, connect:

| Connection | Wiring |
| --- | --- |
| HUZZAH32 GPIO25 (header A1) | → **3.3 kΩ series resistor** → piezo red wire |
| Piezo black wire       | → HUZZAH32 GND |

This is a conservative low-volume direct-drive test: 3.3 kΩ limits edge current to roughly 1 mA at 3.3 V; actual loudness depends on mounting and frequency. The resistor has no polarity. Use a breadboard/secure connector for the thin wires. Do not wire the piezo to 5 V/USB/BAT or substitute a magnetic speaker using this connection. For a louder output, design a separate suitable driver rather than removing current limiting or increasing supply voltage on the GPIO.

Firmware now sets `BUZZER_PIN=25`, `BUZZER_PASSIVE=true`, `BUZZER_FREQUENCY_HZ=2000`. It produces a 150 ms tone on an allowed reminder, then calls `noTone()`. The 2 kHz setting is an initial reminder pitch, not the part's resonant frequency; real loudness still needs testing. To test the LCD silently first, set `BUZZER_PIN=-1` and re-upload. No sound is expected just from applying constant DC.

## Build/upload using Arduino IDE

1. Install the Espressif ESP32 board package; select **Adafruit ESP32 Feather** for the original HUZZAH32.
2. Library Manager: install **Adafruit ST7735 and ST7789 Library**, **Adafruit GFX Library**, and **Adafruit BusIO** (accept dependencies).
3. Open `firmware/desk_buddy/desk_buddy.ino`, with `hardware_config.h` alongside it. Verify configuration, compile, select the connected board's port, and upload.
4. LCD should show `Waiting`. Close Serial Monitor before starting Python; only one program can open the port.

CLI equivalent if arduino-cli and the libraries are installed:

```bash
arduino-cli compile --fqbn esp32:esp32:featheresp32 firmware/desk_buddy
arduino-cli board list
```

Upload only after confirming board type and copying its actual port (replace the example PORT value):

```bash
arduino-cli upload --fqbn esp32:esp32:featheresp32 --port PORT firmware/desk_buddy
```

## Test without webcam

From project root:

```bash
source .venv/bin/activate
python -m pip install -r requirements-hardware.txt
python serial_demo.py --list
```

Set the actual listed USB serial port; this value is an example, not a literal device to assume:

```bash
export DESK_BUDDY_PORT=/dev/cu.YOUR_ACTUAL_USB_PORT
python serial_demo.py --port "$DESK_BUDDY_PORT"
```

The demo sends Focused → Distracted → Absent → Unknown for 8 seconds each. With buzzer properly configured, a 150 ms reminder occurs after 5 seconds of continuous Distracted, with a 30-second cooldown. Normal prediction score is not calibrated confidence. Absent and Unknown never request a beep.

## Link live inference

```bash
python predict_live.py --serial-port "$DESK_BUDDY_PORT"
```

No serial flag means the original preview-only behavior. Opening USB serial may reset Feather; host waits 2 seconds before sending. If serial writes fail, the preview exits and cleanup runs; it does not silently continue displaying stale hardware status. On Ctrl-C/Q, host sends Unknown. If heartbeats stop for 3 seconds, firmware shows Disconnected and silences the buzzer. A long model stall also resets the host distraction timer. LCD displays the smoothed classification, not a direct “phone appeared → distracted” rule.

## Protocol and validation

115200 baud; ASCII newline-delimited packets: `BUDDY1,Focused,88,0\n` (state, integer score 0–100, alert 0/1). States: Focused/Distracted/Absent/Unknown. Firmware rejects malformed/oversized packets; alert requests only apply to Distracted and have a second device-side cooldown. It prints `BUDDY_READY,1` at boot; host does not implement receipt acknowledgments or automatic reconnect yet.

Verified locally: firmware compiles for esp32 core 3.3.8 / Feather ESP32; Python protocol, distraction duration/cooldown, shutdown and existing pipeline tests pass with a simulated serial device. No board was flashed and no physical display/buzzer was tested. Check real display, backlight, serial delivery, disconnect behavior and buzzer before relying on them.

Sources: [HUZZAH32 official pinouts](https://learn.adafruit.com/adafruit-huzzah32-esp32-feather/pinouts), [Adafruit ST7789 Arduino guide](https://learn.adafruit.com/adafruit-1-3-and-1-54-240-x-240-wide-angle-tft-lcd-displays/arduino-wiring-test), [ST7789 driver example](https://github.com/adafruit/Adafruit-ST7735-Library/blob/master/examples/graphicstest_st7789/graphicstest_st7789.ino).

## LCD blank after successful upload

First distinguish no backlight from a lit but blank panel. Confirm power was removed before reconnecting all LCD wires after the upload-isolation test. For this project's software SPI, LCD MOSI must go to **D13**, SCK to **D14**, RS to D27, RESET to D33, CS to D32. The Feather's separately labeled MO/MOSI and SCK headers are not the pins used by this sketch. The red D13 LED may respond to LCD SPI traffic; a charge LED alone also does not indicate a firmware error.

A standalone diagnostic sketch is provided at `firmware/lcd_test/lcd_test.ino`. Upload it using the confirmed board target and Upload Speed 115200. It does not use the buzzer or Python. Open Serial Monitor at 115200, press RESET, and observe the screen for at least 30 seconds. It cycles red/green/blue backgrounds every 5 seconds: first using SPI_MODE0 (15 seconds), then SPI_MODE3 (15 seconds), repeating. Printed `Draw complete` only confirms software executed, not that the LCD received the commands. Report which mode, if either, produces an image. If only MODE0 works, change the main sketch's `tft.init` mode to SPI_MODE0 before uploading it again. If neither works, investigate backlight, power, RESET, RS/CS/SPI wiring and module-specific initialization before declaring the screen faulty.

If no serial diagnostic text appears after RESET, check selected port/baud and startup logs first. If diagnostic text repeats from the start, check for reboot/power issues. The generic display's BL circuitry has not been verified from a schematic; the suggested 1 kΩ series connection to 3V is a conservative initial test, not proof that it provides sufficient backlight drive.
