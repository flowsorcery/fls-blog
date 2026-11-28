+++
title = "Four-Layer Architecture & SMC Quick Reference Card"
description = "One-page desk reference for the Embassy + statig four-layer architecture, raw-mutex ladder, and SMC DSL v3."
path = "card"
+++

> **Embassy waits, statig decides.**

## 1. The Four-Layer Architecture

```text
Layer 4 · State machines (statig HSMs)  — policy, decisions, pure logic (host-testable)
Layer 3 · Event channel + consumer task — one per machine, typed events
Layer 2 · Producer tasks                — buttons, timers, sensors, sockets
Layer 1 · Embassy HAL + BSP (boards/)   — pins, clocks, DMA, sleep
```

## 2. Six Core Rules

1. **States are durations; events are moments.** Never put a long `.await` inside a state handler.
2. **Producers report; machines decide.** Events describe facts (`ButtonPressed`, `TimerElapsed`), never commands.
3. **Handlers decide; actions do.** Side effects live in `on_enter_<state>` / `on_exit_<state>` actions or outbound commands.
4. **BSP boundary.** No code outside `boards/` names a pin; `Board::init()` is the sole hardware entry point.
5. **Pure Layer 4.** State machines have zero async, zero pins, and zero clocks — they pass `cargo test` on your laptop in milliseconds.
6. **Watchdog on progress.** Feed the hardware watchdog at the supervisor level only when the state machine makes forward progress.

## 3. Raw-Mutex Ladder (Pick the Lowest Rung)

| Rung | Raw Mutex | When to Use |
| :--- | :--- | :--- |
| 1 | `NoopRawMutex` | Single executor, single core |
| 2 | `ThreadModeRawMutex` | Cooperative tasks on one core, no ISRs |
| 3 | `CriticalSectionRawMutex` | Shared with interrupt executors or ISRs |
| 4 | `CriticalSectionRawMutex` + multicore impl | Shared across Core 0 and Core 1 (RP2350 / ESP32-S3) |

## 4. Essential Commands

```bash
# Clone starter & run host tests (no hardware required)
git clone https://github.com/flowsorcery/fls-starter my-project
cd my-project
cargo test -p fls-actors -p edgelink-w61

# Flash a board
cargo run-pico        # Raspberry Pi Pico 2 W (RP2350)
cargo run-u5          # ST Nucleo-U545RE-Q (STM32U545)
cargo +esp run-esp    # ESP32-S3-DevKitC-1

# Compile an .smc statechart to an offline .smct module
flowctl compile smc/supervisor.smc --out smc/supervisor.smct
```

Back to the [Book Companion Hub](/book/) or [Start Here](/start-here/).
