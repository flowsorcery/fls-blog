+++
title = "States are durations, events are moments"
date = 2026-12-15
description = "A state handler that waits breaks three guarantees at once. The fix is one producer task and one event."
[extra]
source_chapter = "book-1/kdp-project/manuscript/chapters/chapter-07.md"
source_lines = "27-121"
card = "posts/states-are-durations/card.png"
+++

A state lasts: for the whole length of a wait, the machine is somewhere you
can name. An event does not: one arrives, the machine handles it, and it
settles again before the next one is processed. That difference decides
where every wait in your firmware belongs.

> **Rule: states are durations, events are moments.** A wait you can observe
> belongs to one of two places. It is a state of your machine, or it is a
> producer task's job: 500 ms on a timer, the wait for a modem to answer, a
> transfer running to its end. A producer task is an async task that does the
> waiting on the machine's behalf. When the wait ends, the machine finds out
> through an event. Waiting inside a handler is a design error, even
> when the type system raises no objection.

This post shows one charging handler that waits 500 ms, the three
guarantees that break while it does, and what you get back when a producer
task owns the wait instead.

## Three guarantees break at once

Statig descends from the statechart tradition, and that tradition rests on
a single assumption: **event handling is atomic**. In concept, a transition
takes no time at all: the event is evaluated, the exit actions run, the
entry actions run, and the machine is at rest in a stable state by the time
the next event is looked at. Nothing observes a machine halfway through a
transition, and the transition itself observes nothing else. That is
run-to-completion.

Leaving a long `.await` in a handler breaks that assumption, because it
suspends your machine mid-handler. Three guarantees go down with it:

1. **Queued events stall.** The consumer task takes events off the channel
   and calls `handle()` for each. While a handler awaits, that task is
   parked inside `handle()`, and nothing drains the channel, so it backs
   up. A `Cancel` or an `EmergencyStop` that arrives then has to wait its
   turn, at exactly the moment you need it most.
2. **States go into hiding.** The compiler turns an `async fn` into a state
   machine of its own. When you `.await` inside a statig state, a real
   condition of your device's operation — the task is still waiting on the
   modem — gets buried in the state machine the compiler builds for an
   `async fn`, where no statechart can draw it, no log line can record it,
   and `cargo expand` cannot show it to you. Your architecture cannot see
   the state your device is in.
3. **Hierarchy is suspended.** A superstate is a parent state that catches
   events on behalf of a whole family of children. A child that is frozen
   mid-handler answers nothing, so the catch-all you took care to place in
   that parent is never reached until the future resolves.

The compiler accepts all three. All three are failures you meet in the
field.

## The temptation, in code

Each handler below sits inside its own `#[state_machine]` block, with the
machine and its event enum left out; the broken one needs Embassy's
`Timer`, so it belongs on a target and not in a host test.

```rust,name=charging.rs
use embassy_time::{Duration, Timer};
use statig::prelude::*;

// BROKEN ON PURPOSE: compiles, runs, and parks the machine for 500 ms.
#[state]
async fn charging(event: &Event) -> Outcome<State> {
    match event {
        Event::PluggedIn => {
            // machine asleep to the world:
            Timer::after(Duration::from_millis(500)).await;
            Transition(State::trickle())
        }
        _ => Super,
    }
}

// CORRECT: the wait is a state; its completion is an event.
#[state(superstate = "power")]
fn fast_charge(event: &Event) -> Outcome<State> {
    match event {
        // a producer timed it:
        Event::ChargeTimerElapsed => Transition(State::trickle()),
        _ => Super,
    }
}
```

The first handler, `charging`, is broken on purpose. It is `async`, so on
`Event::PluggedIn` it can await 500 ms right there in the handler before it
transitions to `trickle` — the one thing a handler must not do. It compiles
and runs, and for those 500 ms the machine is asleep to the world.

The second handler, `fast_charge`, is the correction. It is not `async`
and it holds no timer. On `Event::ChargeTimerElapsed` it transitions to
`trickle`, because a producer task did the timing. The 500 ms has not gone
away. It is now the `FastCharge` state's duration, and the moment it ends
is an event like any other.

The `_ => Super` arm hands up to the `power` superstate every event
`fast_charge` does not handle. A frozen child hands up nothing.

The correction adds code around the machine and removes cleverness from the
handler. The added code is not in the listing: a `ChargeTimerElapsed`
variant on the event enum, and, outside the machine, a producer task that
times the wait and posts it. The listing shows the other half, the timer
leaving the handler.

That trade pays you back four ways. It cancels instantly, because a
`Cancel` that arrives during the 500 ms no longer sits behind a wait. It
appears on the statechart, because a state that lasts 500 ms is a state a
chart can draw. It logs its transition, because the transition now happens
where a log line can name it. And it replays in a test, because nothing in
the handler suspends.

The temptation has exactly one thing to recommend it: it is short. And
shortness is the one thing embedded software must never buy with
responsiveness.

## Where to draw the line

Here is the tension, stated honestly: statig does have an `async` feature,
a handler *can* be an `async fn`, and some documentation shows a
`Timer::after(...).await` written directly in a state handler. Nothing in
that example is false. It builds and runs, and it blinks well enough for a
demo. The trouble is what it teaches without meaning to: that the machine
is allowed to nap.

So the line falls where the waiting starts. An `.await` in a machine is
fine when the operation finishes before anything could notice:
`channel.send(event).await` when the sibling actor has room for the event,
a mutex that nobody else holds at the moment, a quick HAL call. Each is
async only because its type says so. None of them keeps the machine
suspended for a length of time anything could observe.

As soon as a wait has *length*, the rule applies, and a wait like that has
no business in a handler. A wait has length when it lasts milliseconds a
user could feel, or milliseconds a watchdog could measure. So put a
question to each `.await` in your handlers: could a user feel this one, or
could a watchdog measure it? If so, it has length, and a producer task owns
the waiting.

The table puts the common cases on one side of that line or the other. Its
first two rows give what the rule asks for: a place where the duration
lives, and the event that says it is over. Its third changes the task
layout instead of the statechart: the contended resource gets a task of its
own. Its last row breaks no rule, because that send resolves at once. None
of the right column is a workaround. Each cell is the four layers doing
their jobs. Layer 1 is the Embassy HAL and the board. Layer 2 is the
producer tasks, and that is where the durations live. The completions come
back as events through layer 3, the channel that feeds the machine. At
layer 4 the machine stays atomic.

| Temptation in the handler | What to do instead |
|---|---|
| `Timer::after(Duration::from_millis(500)).await` | Make the 500 ms a state, and let a producer post `ChargeTimerElapsed` |
| Await a UART or DMA transfer | A `Transmitting` state, with the I/O task reporting `TxComplete` or `TxError` |
| Await a slow mutex or a full channel | Give the contended resource a task of its own |
| `channel.send(...).await` with space available | **Fine**: instant, and what async in a machine is for |

## What you get back

Run-to-completion pays you back once more, and positively: **a machine you
can replay**. Nothing goes on between one event and the next, because each
event is handled to completion. So the events are the whole story. An
ordered log of events, such as the one you get from callbacks that report
each dispatched event, is a complete and deterministic record of everything
the machine did.

Take that log to a host test, feed the machine the same events in the same
order, and it will move through the same states, run the same actions, and
finish where it finished before, every time. That is the same atomic
handling that keeps `Cancel` from stalling, seen from the other side.

Let arbitrary `.await`s into your handlers, though, and the replay stops
proving anything. The log still shows what happened before and after each
suspension, but the suspension itself leaves no trace and cannot be
reproduced.

The figure shows the split for the charger. A producer task in layer 2
owns the waiting: it awaits the 500 ms timer, then posts
`ChargeTimerElapsed`. The machine in layer 4 has no async and no clock,
and it moves from `FastCharge` to `Trickle` when the event arrives.

![A producer task owns the wait and posts ChargeTimerElapsed, and that event moves the machine from FastCharge to Trickle]({{ get_url(path="posts/states-are-durations/figure.svg") }})

## One next step

See the four layers explained step by step: [The 4-Layer Architecture tutorial](https://flowsorcery.com/tutorials/4-layer-architecture).
