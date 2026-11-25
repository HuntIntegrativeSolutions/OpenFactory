# OpenFactory

**An open-source 3D factory and process simulator for PLC training, prototyping, and demos.**

Write a plant as a YAML file. Run it. Connect a real PLC, a soft PLC, or an emulator over Modbus TCP,
EtherNet/IP, or OPC UA. Watch it move in your browser.

> Status: **Milestone 1, walking skeleton.** One scene (`scenes/sorting-by-height.yaml`) runs headless
> or in the browser, and sorts boxes under a free soft PLC: see the
> [OpenPLC quickstart](docs/guides/openplc-quickstart.md). [`docs/PLAN.md`](docs/PLAN.md) has the roadmap.

**Documentation:** <https://huntintegrativesolutions.github.io/OpenFactory/> (scene guides, the scene
format, a page per component type, decisions, and the roadmap; built from `docs/` by
`mkdocs.yml`).

[![OpenPLC sorting tall boxes onto the divert lane](docs/media/sorting-by-height-openplc.png)](docs/media/sorting-by-height-openplc.webm)

*OpenPLC v3 in control over Modbus TCP: tall boxes trip the photo eye and are pushed onto the
divert lane; short boxes pass under it (30 s video, click the picture).*

## Why

Commercial 3D simulators are excellent but closed, and their scenes are built by hand in an editor. We wanted
a simulator where:

- **Scenes are text.** Version them, diff them, generate them with scripts or with an AI assistant.
- **Anyone can run it.** Browser viewer, Python core, no license server. Free soft PLCs like OpenPLC work
  out of the box.
- **Process matters.** Tanks, valves, pumps, and PID loops are first-class, not an afterthought.
- **It plugs into real tooling.** A scene exports an I/O list that becomes Studio 5000 tags and Ignition
  UDTs with the same engineering workflow used on real projects.

## Planned Features

| Area | Milestone 1 | Later |
|------|-------------|-------|
| Components | Belt conveyor, photo eye, pusher cylinder, box emitter/remover, pushbutton, pilot light | Roller conveyor, turntable, pick-and-place, tank, valve, pump, PID, VFD |
| Protocols | Modbus TCP server | EtherNet/IP (ControlLogix / Logix Emulate), OPC UA, MQTT Sparkplug B |
| Viewer | Three.js + Rapier, orbit camera, state overlay | In-browser scene editor, multi-user view |
| Export | I/O list CSV | Ignition tag JSON, L5X tag stubs, GRAFCET sequence doc |
| PLC examples | OpenPLC Structured Text | Studio 5000 L5X, CODESYS |

## Frame rate

To measure the viewer on your own GPU, run
`uv run python tools/flight.py tests/scenes/load-200.yaml --gpu --out flight-gpu.json`: it opens
a browser window, flies a fixed camera path through the 200-part scene for 60 s at each quality
level, and writes the frame times, draw calls and triangles to the JSON file (PLAN 5.12a).

## Original work

OpenFactory is an original work. It contains no code, models, textures, scene files, documentation
text, names, layouts or other assets from any commercial product. Interoperability with controllers
and vendor software is built from public documentation and vendor SDK documentation. Vendor SDKs,
vendor binaries and vendor-specific code are not part of this repository. Nothing derived from the
internals of any commercial 3D simulator is accepted into this project. The terms every contributor
confirms are in [`CONTRIBUTING.md`](CONTRIBUTING.md), "Original Work Policy".

## License

Code is Apache-2.0. Models, textures, and documentation are CC-BY-4.0. See [`LICENSE`](LICENSE) and
[`CONTRIBUTING.md`](CONTRIBUTING.md), including the original-work policy. Participation follows the
[`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md); report security problems privately as
[`SECURITY.md`](SECURITY.md) describes. Changes are listed in [`CHANGELOG.md`](CHANGELOG.md).

## Safety

OpenFactory is a training and demonstration tool. It is not a safety-rated simulator.

---

Built by [HIS Controls](mailto:Timothy.hunt.his@outlook.com), a Rockwell Automation and Inductive Automation
systems integrator serving Central California, Northern Nevada, and Kansas.
