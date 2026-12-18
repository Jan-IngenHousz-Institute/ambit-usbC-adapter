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
| Revision | **1.2**: 10.2 × 12.6 mm, for a case 12 mm wide outside and for machine assembly (1.1 was 14 × 27 mm, hand-soldered) |
| Board | 10.2 × 12.6 mm plus the 0.9 mm plug tongue, 4 layers, **0.8 mm**, 35 µm Cu, ENIG ([AISLER](https://aisler.net)) |
| With the plug | 23.3 mm long, 3.75 mm high. The plug tip is 10.7 mm past the board edge |
| USB | USB-C **male plug**, USB 2.0 full speed. Rd = 5.1 kΩ on CC, so the phone becomes host and turns on VBUS |
| UART | 3.3 V logic, 50 bps … 4 Mbps; enumerates as standard **CDC-ACM** (no driver needed) |
| LED | Lights once the phone (or a PC) has **enumerated** the adapter (CH9102F `ACT#`) |
| Case | No holes. The case holds the board by its edges and the plug shell. See [Case](#case) |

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
| 8 | BOOT | ESP GPIO9, pulled low by Q1 | 1 |

The silkscreen has `+5V` on the pin-1 side and `FLPPD` on the other side.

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

## Ordering (AISLER)

Upload `ambit-usbC-adapter.kicad_pcb`, which AISLER reads natively. Choose
**4 Layer, 0.8 mm, 35 µm, ENIG** with the Budget service. AISLER no longer lists a 2-layer
board in 0.8 mm, and the USB-C plug needs 0.8 mm because it straddles the board edge.

The design rules are in `ambit-usbC-adapter.kicad_dru` and the project constraints. The
board stays inside AISLER's limits:

| | This board | AISLER limit |
|---|---|---|
| Track | 0.15 mm | 0.125 mm |
| Copper gap | 0.13 mm | 0.125 mm |
| Via | 0.5 / 0.25 mm | 0.45 / 0.25 mm |
| Copper to edge | 0.3 mm | 0.3 mm |
| Shortest side | 10.2 mm | over 10 mm |

### Assembly

Nine parts go on the top side by machine. The plug is the tenth. It solders to both sides,
and it is the only part with solder paste on the bottom.

The plug reaches further past the board edge than AISLER's standard panel leaves room for,
so **ask AISLER how it wants to fit the plug before you order**. The pads and the paste
openings are there on both sides, so either way works. The bottom row only repeats 5 V and GND.

AISLER fills the BOM from the `MPN` field of each part. Resistors, capacitors and the LED
carry a [Smart Match](https://community.aisler.net/t/documenting-parts/56) text such as
`5.1k 0402 1%` instead of a part number.

AISLER holds small boards in the panel with a break-off bridge in the middle of the left and
right edges, here about 6 mm from the plug-side edge. C1 and C3 sit away from it because ceramic
capacitors crack when the board bends.

## Case

- 10.4 mm inside width gives the board 0.1 mm of play per side, with 0.8 mm walls.
- The tallest part on top is U2, 1.55 mm above the board in the 3D model. The plug housing
  is the lowest point, 1.4 mm below the board.
- Leave a small pocket at the two break-off bridges, or file the stubs flat.
- The FFC latch opens upwards to 1.87 mm, so insert the cable before you close the case.
- The STEP model is not in the repository. Download `ambit-usbC-adapter.step` from the
  release, or export it with `python scripts/export_fab.py`.

## Parts

See `fab/ambit-usbC-adapter-bom.csv`. Key parts:

| Ref | Part | Notes |
|---|---|---|
| J1 | SHOU HAN **TYPE-C 24P-GTJB 040** (LCSC C3151751) | USB-C 24P male plug, straddle mount, for a 0.80 ± 0.05 mm board. Same pads: XKB U261-241N-4BS60 (C319150) |
| U1 | WCH **CH9102F** (LCSC C2858418) | QFN-24 4×4. No crystal needed; internal 3.3 V LDO (V3) also feeds VIO |
| J2 | Molex **503480-0800** | 0.5 mm 8-pin FFC, contacts on both sides. [Drawing](https://www.farnell.com/cad/4812862.pdf) |
| U2 | ST USBLC6-2SC6 | ESD on D+/D−, **optional** (can be left unfitted) |
| Q1 | ROHM **UMH3NTN** | Two NPN transistors with 4.7 kΩ base resistors in one SOT-363 |
| D1 | 0402 LED, **red (Vf ≈ 2 V)** | Driven from 3.3 V: blue, white or pure-green LEDs will be dim or dark |
| R1 5.1k, R4 1k, C1 1 µF, C3 100 nF | 0402 | |

`fab/ambit-usbC-adapter-assembly-top.pdf` shows the reference designators. The silkscreen
leaves them out because the board is too small for them.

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
| `ambit_usbc.pretty/`, `ambit_usbc.3dshapes/` | local footprints: USB-C plug (checked against the SHOU HAN drawing), Molex FFC (Molex's own land pattern), and KiCad's stock QFN, SOT and 0402 footprints with only the pin-1 mark left on the silkscreen |
| `fab/` | Gerber/drill zip, schematic PDF, BOM, assembly drawing, placement file, renders, ERC/DRC reports |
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

- **Layers.** Parts and most signals are on top. Inner layer 1 is all GND and inner layer 2 is
  all 5 V, so each 5 V pad needs only a via next to it. D−, Txd, Rxd and DTR each make one
  short hop on the bottom layer.
- **Length.** The CH9102F and the FFC connector sit directly behind each other, and that sets
  the 12.6 mm. At 12.45 mm their courtyards touch. The closed FFC latch reaches 0.4 mm past the
  connector's pads, so Q1 stays clear of it.
- **FFC pads.** Earlier revisions used the long hand-solder pads from `ambit_v1.0`. Revision 1.2
  uses the pads from Molex's drawing, which saved about 1.5 mm.
- **Plug pads.** The board tongue is 6.1 mm wide and 0.9 mm long with R0.3 corners, as in the
  SHOU HAN and XKB drawings.
- **D+/D− crossover.** The plug and the CH9102F have mirrored D+/D− order, so D−
  crosses under D+ through two vias. U2 takes D− on pin 3 and D+ on pin 6. Pins 1 and 4 are
  the same two channels inside the chip and stay open.
- **Auto-reset.** The circuit is the same as AmbitFlasher's: one half of Q1 pulls EN low and the
  other pulls BOOT low, cross-driven by DTR/RTS.
  The Ambit already has 10 k + 2.2 µF on EN, so no extra EN capacitor is fitted.
- No fuse on VBUS; the phone's OTG current limit protects it. Total VBUS capacitance is
  about 1 µF here plus 8.8 µF on the Ambit.

## Not yet verified

- Nobody has built any revision yet. Build a small batch and go through the bring-up steps
  before you order in volume. ERC, DRC with AISLER's rules, and a netlist check against the
  pinout above all pass. DRC gives three warnings because the bottom text crosses three
  open vias, so those letters will have small gaps.
- **Board thickness and the plug.** The plug is made for 0.80 ± 0.05 mm. AISLER's boards are
  0.8 mm ± 10 %, so a board at the edge of that range may be tight or loose in the plug.
- How AISLER fits the plug, and what the assembly costs.
- U2 ends 0.1 mm from the board edge, close to a break-off bridge. We found no AISLER rule for
  this distance, so read the board notes after the upload.
- The FFC 3D model is a plain block with Molex's outer dimensions and the latch closed.
- Check the clearance between the board edge and the phone body or phone case. The plug
  tip is about 10.7 mm from the board edge, and USB-C plugs insert about 6.6 mm.
