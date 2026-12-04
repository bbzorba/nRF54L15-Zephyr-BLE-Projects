# TSL2591 wiring (nRF54L15 DK)

Sensor: Adafruit TSL2591 (I2C address 0x29). Bus: I2C22 (TWIM22), 3.3 V logic.

| TSL2591 pin | nRF54L15 DK | Note |
|---|---|---|
| VIN | VDD pin (not VDD:IO; never 3Vo) | 3.3 V (DK VDD set to 3300 mV); verified 2026-12-04 |
| GND | GND | |
| SDA | P1.12 | 10k pull-up on the breakout |
| SCL | P1.11 | 10k pull-up on the breakout |
| 3Vo, INT | not connected | INT unused (polling) |

Pins chosen because they are unused by LEDs (P1.10, P1.14, P2.07, P2.09), buttons (P1.08, P1.09, P1.13, P0.04), console UART20 (P1.04-P1.07), 32 kHz crystal (P1.00/01) and NFC (P1.02/03). Verify P1.11/P1.12 header positions against the DK user guide before connecting.

## Files
- `light_sensor_tsl2591.fzz` Fritzing sketch (breadboard wiring only)
- `wiring_diagram.png` viewable diagram
- `parts/Adafruit_TSL2591.fzpz` official part from github.com/adafruit/Fritzing-Library (CC BY-SA 3.0)
- `parts/nRF54L15_DK_simplified.fzpz` self-made simplified part (3V3, GND, P1.04-P1.14; pin placement is schematic, not the real header layout; not official). No official nRF54L15 DK part exists. Sketch not opened in Fritzing (XML validated only).
