+++
title = "Embedded Rust with Embassy — Book Companion Hub"
description = "Companion repositories, quick reference card, errata, and interactive browser tools for Embedded Rust with Embassy Volumes 1 and 2."
path = "book"
+++

Welcome from the printed or Kindle edition of **Embedded Rust with Embassy**. Every repository, statechart, and browser tool referenced in both volumes is collected here so you never have to retype a long URL.

## Volume 1 — Event-Driven Firmware & State Machines

*Embedded Rust with Embassy: A Practical Cookbook for Event-Driven Firmware and State Machines* (19 chapters, 3 boards: Raspberry Pi Pico 2 W, ESP32-S3-DevKitC-1, ST Nucleo-U545RE-Q).

- **Starter template:** [github.com/flowsorcery/fls-starter](https://github.com/flowsorcery/fls-starter) — clone, run `cargo test -p fls-actors`, and flash all three boards
- **All 19 chapter recipes:** [github.com/flowsorcery/fls-cookbook-1](https://github.com/flowsorcery/fls-cookbook-1) — runnable crates (`00-blinky` .. `19-full-system`) plus all 10 `.smc` / `.smct` statecharts
- **Quick reference card:** [Four-Layer & SMC Quick Reference](/card/)

## Volume 2 — Distributed Nodes, Bytecode OTA & Real-Time Telemetry

*Embedded Rust with Embassy, Volume 2: A Practical Cookbook for Distributed Nodes, Bytecode OTA, and Real-Time Telemetry* (16 chapters: `.smct` bytecode VM, Core 1 isolation, Ed25519-signed `ELPK` OTA over MQTT, QSPY WebSerial telemetry, and canary fleet rollouts).

- **All 16 chapter crates & hardware binaries:** [github.com/flowsorcery/fls-cookbook-2](https://github.com/flowsorcery/fls-cookbook-2)
- **CLI tool (`flowctl`):** [github.com/flowsorcery/flowctl](https://github.com/flowsorcery/flowctl) · [Prebuilt Downloads](https://flowsorcery.com/downloads)

## Free Browser Tools & Tutorials

- **Interactive Tutorials:** [flowsorcery.com/tutorials](https://flowsorcery.com/tutorials) — five free walkthroughs covering the four-layer architecture
- **Visual Statechart Editor:** [flowsorcery.com/studio](https://flowsorcery.com/studio)
- **Free Online `.smc` → `.smct` Compiler:** [flowsorcery.com/compiler](https://flowsorcery.com/compiler)
- **Live Breadboard & Emulator Workbench:** [flowsorcery.com/workbench](https://flowsorcery.com/workbench)
- **Guides & Reference:** [flowsorcery.com/guides](https://flowsorcery.com/guides)

## Errata & Community

Found a typo, a board revision difference, or a HAL change? Open an issue on [fls-cookbook-1](https://github.com/flowsorcery/fls-cookbook-1/issues) or [fls-cookbook-2](https://github.com/flowsorcery/fls-cookbook-2/issues), or post in `#bugs-and-errata` on the FlowSorcery Discord.
