# Ambit USB-C adapter (CH9102F)

A dongle that plugs straight into an Android phone's USB-C port and bridges it to the
**Ambit** board through the Ambit's 8-pin, 0.5 mm FFC. A WCH **CH9102F** does the
USB-to-UART conversion. The board also powers the Ambit from the phone's 5 V and can
reset the ESP8685 or put it into bootloader mode through DTR/RTS, the same way
AmbitFlasher does.

Generated using claude fable 5.2 

![top](fab/ambit-usbC-adapter-top.png)

| | |
|---|---|
| Revision | **1.1**: re-laid out to 14 mm wide, with the case holes beside the FFC connector (1.0 was 17 × 27 mm) |
| Board | 14 × 27 mm, 2 layers, **0.8 mm**, 70 µm Cu, ENIG ([AISLER](https://aisler.net)). The plug sticks out about 10.8 mm beyond the board edge |
| USB | USB-C **male plug**, USB 2.0 full speed. Rd = 5.1 kΩ on CC, so the phone becomes host and turns on VBUS |
| UART | 3.3 V logic, 50 bps … 4 Mbps; enumerates as standard **CDC-ACM** (no driver needed) |
| LED | Lights once the phone (or a PC) has **enumerated** the adapter (CH9102F `ACT#`) |
| Case | 2 × Ø2.0 mm NPTH holes on both sides of the FFC connector, at (±5.2 mm, 24.0 mm from the plug-side board edge), 10.4 mm apart. Each has a Ø4 mm keep-out for a screw head or boss |

## Ambit FFC pinout (J2)

J2 uses the **AmbitFlasher "FLIPPED" connector pinout**. It is the mirror of the
Ambit's own J1, because the FFC cable is same-side contact. Use the same cables as
with AmbitFlasher.

| J2 pin | Net | Function | Ambit J1 pin |
|---|---|---|---|
| 1, 2 | VBUS | phone 5 V → Ambit V+ (NCP167 / LP5910 LDOs) | 8, 7 |
| 3, 4 | GND | | 6, 5 |
| 5 | reset_EN | ESP8685 CHIP_EN, pulled low by Q1 | 4 |
| 6 | Txd | ESP U0TXD → CH9102F RXD | 3 |
| 7 | Rxd | CH9102F TXD → ESP U0RXD | 2 |
| 8 | BOOT | ESP GPIO9, pulled low by Q2 | 1 |

The silkscreen marks the +5V / pin-1 side and the word "FLIPPED".

## Using it from Android

- The CH9102F is a CDC-ACM device: [usb-serial-for-android](https://github.com/mik3y/usb-serial-for-android)
  picks it up with its generic `CdcAcmSerialDriver`, and any "USB serial terminal" app works.
- Some phones need **OTG** switched on in their settings, and some switch it off again after a while.
- **DTR/RTS control the Ambit's reset and boot pins** through the classic ESP auto-reset circuit.
  The CH9102F outputs are active-low. "on" below means asserted in software (`setDTR(true)`).

| DTR | RTS | Ambit |
|---|---|---|
| off | off | runs |
| on | on | runs |
| off | **on** | **held in reset** (EN low) |
| **on** | off | BOOT (GPIO9) low, so the next reset enters the ROM bootloader |

  An app must not leave the port with only RTS asserted. To reset into the application, pulse
  RTS on for about 100 ms with DTR off. `esptool --chip esp32c3 ...` handles the
  bootloader sequence itself.

## Ordering the PCB (AISLER)

Upload `ambit-usbC-adapter.kicad_pcb`, which AISLER reads natively, or
`fab/ambit-usbC-adapter-gerbers.zip`. Choose **2 layers, 0.8 mm**. That option only comes
with 70 µm copper and ENIG, and the design rules (`ambit-usbC-adapter.kicad_dru` plus the
project constraints) are set for it:

- 0.175 mm track and space
- vias 0.65 / 0.3 mm
- 0.3 mm copper to edge
- vias are not tented

The 0.8 mm thickness is **required**: the USB-C plug straddles the board edge.

## Parts

See `fab/ambit-usbC-adapter-bom.csv`. Key parts:

| Ref | Part | Notes |
|---|---|---|
| J1 | XKB **U261-241N-4BS60** (LCSC C319150) | USB-C 24P male plug, straddle mount, PCB 0.80 mm. Same pads: SHOU HAN TYPE-C 24P-GTJB 040 (C3151751) |
| U1 | WCH **CH9102F** (LCSC C2858418) | QFN-24 4×4. No crystal needed; internal 3.3 V LDO (V3) also feeds VIO |
| J2 | Molex **503480-0800** | 0.5 mm 8-pin FFC. Land pattern reused from `ambit_v1.0` |
| U2 | ST USBLC6-2SC6 | ESD on D+/D−, **optional** (can be left unfitted) |
| Q1, Q2 | BC846B (BC847 / MMBT3904 also fine) | SOT-23 |
| D1 | 0603 LED, **red or yellow-green (Vf ≈ 2 V)** | Driven from 3.3 V: blue, white or pure-green LEDs will be dim or dark |
| R1 5.1k, R2/R3 10k, R4 1k, C1 1 µF, C2/C3 100 nF | 0603 | |

## Hand assembly

All parts sit on the top side, except the plug's bottom contact row. The footprints are
the hand-solder variants. `fab/ambit-usbC-adapter-assembly-top.pdf` shows reference
designators, which the silkscreen omits on a board this small.

1. **U1 (CH9102F)** first. Use hot air or paste. Then solder the exposed pad from the back
   through the Ø0.9 mm plated hole in the middle of the pad (it has a thermal relief on the
   bottom). Check the pins for bridges.
2. U2 (optional), Q1, Q2, then the passives and D1. The LED cathode, marked on the
   assembly drawing, faces the CH9102F.
3. **J2 (FFC connector)**. Drag-solder the 0.5 mm pins and check the pin-1 mark.
4. **J1 (USB-C plug) last**. Slide the plug onto the board tongue and align it. Solder
   the top row and one shell tab, flip the board, then solder the bottom row and the
   other shell tab.

## Bring-up

1. Before connecting anything, check that there is no short between VBUS and GND
   (J2 pin 1 ↔ pin 3).
2. Plug the adapter into a PC. It should enumerate as a CH9102 serial port
   (`COMx` / `ttyACMx`) and the LED should light.
3. Loopback test: short J2 pins 6 and 7 (or the FFC ends) and type into a terminal. The text should echo back.
4. Connect the Ambit with the usual FFC. Check that `esptool --chip esp32c3 chip_id`
   resets into the bootloader on its own.
5. Plug into the phone and check that the LED lights and a serial terminal app talks to the Ambit.

## Repository layout

| Path | |
|---|---|
| `ambit-usbC-adapter.kicad_pro/.kicad_sch/.kicad_pcb/.kicad_dru` | KiCad 10 project |
| `ambit_usbc.pretty/`, `ambit_usbc.3dshapes/` | local footprints: USB-C plug (checked against the XKB drawing), CH9102F QFN with back-solder hole, Molex FFC (copied from `ambit_v1.0`), Ø2 mm hole |
| `fab/` | Gerber/drill zip, schematic PDF, BOM, assembly drawing, placement file, **STEP** (for the 3D-printed case), renders, ERC/DRC reports |
| `scripts/` | generators and checks (below) |

The schematic and PCB were **generated by scripts**, so the design can be rebuilt and checked:

The scripts need KiCad 10. Set `KICAD_DIR` to the KiCad 10 install folder if it is not
`C:/Program Files/KiCad/10.0`.

```sh
python scripts/gen_sch.py                                          # schematic
"$KICAD_DIR/bin/python.exe" scripts/gen_pcb.py                     # PCB: placement, routing, pours
python scripts/check_netlist.py                                    # every pin vs. the intended pinout
python scripts/run_drc.py                                          # DRC + schematic parity summary
python scripts/export_fab.py                                       # all fab/ outputs, ERC/DRC reports
python scripts/render_pcb.py out.png F.Cu,Edge.Cuts                # layer render with mm grid
```

> `gen_pcb.py` rebuilds the board from scratch. Once you edit the PCB by hand in KiCad,
> stop running it, or your edits will be lost. `gen_sch.py` works the same way for the schematic.

## Design notes

- **Layout.** The board is as narrow as the FFC connector plus the two case holes beside it
  allow. Every other part is packed into the plug end, within 13.8 mm of the plug edge.
  The 7.7 mm band in front of the FFC connector carries only the FFC traces.
- **Plug choice.** At AISLER, 0.8 mm boards are 70 µm copper only, which needs ≥ 0.175 mm
  copper gaps. The Molex 105444 plug, which has a stock KiCad footprint, has 0.12 mm pad gaps,
  so the XKB/SHOU HAN plug (0.30 mm pads, 0.20 mm gaps) is used instead.
  The board tongue (6.1 mm wide, 0.9 mm long, R0.3) follows the XKB "cable side PCB layout".
- **D+/D− crossover.** The plug and the CH9102F have mirrored D+/D− order, so D−
  crosses under D+ through two vias. The ESD array taps D− before the crossover and D+
  after it; that is why its channel 1 (pin 1) is D− and channel 2 (pin 3) is D+.
  Pins 4/6 are the same two channels internally and are left open.
- **VBUS runs on the bottom layer** from the plug to the CH9102F, C1/C2 and the FFC.
  On the CH9102F the VDD5/VBUS pins sit between V3 and ACT#, so a top-layer feed would cut
  the V3 → R4 → D1 → ACT# LED path. The bottom layer is otherwise a GND plane, stitched to the top pour.
- **Auto-reset.** The circuit is the same as AmbitFlasher's: Q1 pulls EN low and Q2 pulls BOOT low,
  cross-driven by DTR/RTS. DTR and RTS each cross the UART pair through a short bottom-layer hop.
  The Ambit already has 10 k + 2.2 µF on EN, so no extra EN capacitor is fitted.
- No fuse on VBUS; the phone's OTG current limit protects it. Total VBUS capacitance is
  about 1.1 µF here plus 8.8 µF on the Ambit.

## Not yet verified

- No hardware has been built yet. The design is checked by ERC, DRC (AISLER rules plus
  schematic parity) and a netlist check against the pinout above.
- The FFC 3D model is a Hirose FH12 stand-in (the land pattern is the proven Molex one).
  For a precise case design, use Molex's 503480 STEP.
- Check the clearance between the board edge and the phone body or phone case. The plug
  tip is about 10.8 mm from the board edge, and USB-C plugs insert about 6.6 mm.
