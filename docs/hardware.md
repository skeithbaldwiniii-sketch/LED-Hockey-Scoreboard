# Hardware wiring and power arrangement

[Back to the README](../README.md#hardware-wiring-overview)

This is a conceptual view of the reported physical installation. It documents the signal chain and separate power paths, not a complete electrical build guide. No photographs or recordings of the installation are included.

## Components

| Component | Configuration |
| --- | --- |
| Controller | Raspberry Pi 4 Model B (4 GB) |
| Signal interface | GPIO ribbon connection to HUB75 |
| Display | Two 64 x 32 HUB75 RGB LED panels |
| Signal chain | Right panel first, left panel second |
| Panel power | Two independent 5 V supplies, one per panel |
| Pi power | Separate Raspberry Pi power supply |
| Logical display | 128 x 32 pixels; one chain of two panels |

## Signal and power paths

```mermaid
flowchart TD
    subgraph CTRL["Controller"]
        PP["Pi power supply"] --> PI["Raspberry Pi 4"]
    end
    subgraph PANELS["Panel signal chain"]
        RIGHT["Right panel<br/>HUB75 IN / OUT<br/>First in chain"]
        LEFT["Left panel<br/>HUB75 IN<br/>Second in chain"]
        RIGHT -->|OUT to IN ribbon| LEFT
    end
    PI -->|GPIO ribbon to HUB75 IN| RIGHT
    subgraph POWER["Independent panel supplies"]
        A["5 V supply A"]
        B["5 V supply B"]
    end
    A -->|5 V and return| RIGHT
    B -->|5 V and return| LEFT
    G["Common signal ground reference<br/>Required; continuity not verified"]
    PI -.- G
    RIGHT -.- G
    LEFT -.- G
```

Solid arrows show signal or power paths, as labeled. Dotted lines represent the required shared ground reference, not extra verified ground wires or a prescribed grounding topology.

The Pi drives the right panel through its input connection. The right panel's HUB75 output connects to the left panel's input. The diagram uses the reported physical right/left naming, independent of software coordinate assignments.

## Power and grounding

Each panel has its own external 5 V supply, and the Pi has a separate supply. HUB75 signaling requires a common ground reference between the controller and panels. The actual return connections and continuity have not been verified for this documentation. Do not parallel the positive outputs of independent supplies or assume a signal ribbon can carry panel load current. Supply ratings, protection, wire sizes, connector polarity and signal-level compatibility must be checked against the actual equipment before making wiring changes. Disconnect power before changing connections.

## Relationship to the software

The tracked [`led_pi.py`](../led_pi.py) driver uses a chain length of two in the controller, producing a logical 128 x 32 canvas. Its `draw_dual_frame()` method places the logical left frame at x=0–63 and the logical right frame at x=64–127. Logical coordinates and physical chain order are separate descriptions: the physical mapping depends on orientation and driver configuration. This diagram does not assert a new mapping or propose a driver change.

See [Architecture and data flow](architecture.md) for scheduling, data validation, rendering, and the distinction between the November deployment and December RC1 source.

## Documentation boundaries

The exact GPIO pinout, ribbon orientation, signal level conversion, power-supply models and ratings, grounding topology, protective devices and enclosure are intentionally not specified. Consult the actual hardware documentation for these details. This public overview does not certify the wiring or indicate that RC1 has been deployed to the Pi.
