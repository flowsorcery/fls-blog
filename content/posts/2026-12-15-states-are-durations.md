+++
title = "States are durations, events are moments"
date = 2026-12-15
description = "A state handler that waits breaks three guarantees at once. The fix is one producer task and one event."
[extra]
source_chapter = "book-1/kdp-project/manuscript/chapters/chapter-07.md"
source_lines = "27-121"
+++

A state lasts: for the whole length of a wait, the machine is somewhere you
can name. An event does not: one arrives, the machine handles it, and it
settles again before the next one is processed. That difference decides
where every wait in your firmware belongs.

> **Rule: states are durations, events are moments.** Whatever takes time
> you can observe — 500 ms on a timer, the wait for a modem to answer, a
> transfer running to its end — is a state of your machine, or it belongs
> in a producer task, an async task that does the waiting on the machine's
> behalf. Its completion arrives as an event. A handler that waits is a
> design error, even when the type system raises no objection.

This post shows one charging handler that waits 500 ms, the three
guarantees that break while it does, and what you get back when a producer
task owns the wait instead.

## Three guarantees break at once

Statechart theory, the tradition statig descends from, rests on one
assumption: **event handling is atomic**. A transition — evaluate, exit
actions, entry actions — is conceptually instantaneous. The machine
settles into a stable state before the next event is processed. Nothing
observes a machine mid-transition, and a transition observes nothing else.
That is run-to-completion.

A long `.await` inside a handler breaks that assumption, because it
suspends your machine mid-handler. Three guarantees break at once:

1. **Queued events stall.** Your consumer task takes events off the channel
   and calls `handle()` for each. While a handler awaits, that task is
   parked inside `handle()`, so nothing drains the channel and it backs up.
   `Cancel` and `EmergencyStop` sit behind the wait, precisely when you
   need them most.
2. **States go into hiding.** An `async fn` is a compiler-generated state
   machine. When you `.await` inside a statig state, a real operational
   condition — "the task is waiting for the modem" — ends up inside the
   compiler's machine, buried in future glue that no statechart, log line,
   or `cargo expand` can name. Your device has a state your architecture
   cannot see.
3. **Hierarchy is suspended.** A superstate is a parent state that
   intercepts events for a whole family of children. A frozen child answers
   nothing, so the catch-all you carefully placed in that parent goes
   unheard until the future resolves.

None of these are type errors. All of them are field failures.

## The temptation, in code

```rust,name=charging.rs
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

The correction is more code in the machine and less cleverness in the
handler: `fast_charge` gains an event to handle, and the timer moves out to
a producer task. It pays you back four ways. It cancels instantly, because
a `Cancel` that arrives during the 500 ms no longer sits behind a wait. It
appears on the statechart, because a state that lasts 500 ms is a state a
chart can draw. It logs its transition, because the transition now happens
where a log line can name it. And it replays in a test, because nothing in
the handler suspends.

The temptation's only virtue is brevity, and brevity is the one virtue
embedded software cannot afford to buy with responsiveness.

## Where to draw the line

Here is the tension, stated honestly: statig *has* an `async` feature,
handlers *can* be `async fn`, and you will find documentation that shows a
`Timer::after(...).await` right inside a state handler. That example is not
wrong. It compiles, it runs, and for a demo it blinks. The problem is what
it teaches by accident: that the machine may nap.

So draw the line where the waiting ends. Async inside a machine is
legitimate for operations that resolve virtually instantly:
`channel.send(event).await` to a sibling actor with space, taking a mutex
nobody holds, a fast HAL call. These are "async" only because the type
system says so. They never suspend the machine for an observable duration.

The moment a wait has *length*, the rule applies, and the waiting belongs
somewhere else. A wait has length when it lasts milliseconds a user could
feel, or milliseconds a watchdog could measure. So put a question to each
`.await` in your handlers: could a user feel this one, or could a watchdog
measure it? If so, it has length, and a producer task owns the waiting.

The table puts the common cases on one side of that line or the other. Its
first two rows give what the rule asks for: a place where the duration
lives, and the event that says it is over. Its third changes the task
layout instead of the statechart: the contended resource gets a task of its
own. Its last row breaks no rule, because that send resolves at once. None
of the right column is a workaround. It is the architecture doing its job:
durations live in layer 2, the producer tasks; completions arrive as
events at layer 3, the channel that feeds the machine; and the machine at
layer 4 stays atomic.

| Temptation in the handler | Correct design |
|---|---|
| `Timer::after(500.ms).await` | The 500 ms *is* the state; a producer posts `TimerElapsed` |
| Await a UART or DMA transfer | A `Transmitting` state; the I/O task posts `TxComplete` or `TxError` |
| Await a slow mutex or a full channel | Give the contended resource a task of its own |
| `channel.send(...).await` with space available | **Fine**: instant, and what async in a machine is for |

## What you get back

Run-to-completion also pays a positive dividend worth naming: **a machine
you can replay**. Because each event's handling is atomic, nothing happens
between one event and the next. The events are the whole story, so a log of
events in order — the kind introspection callbacks produce — is a complete,
deterministic script of everything the machine did.

Feed the same event sequence to the machine in a host test, and it walks
the same states, fires the same actions, and ends in the same place, every
time. That is the same atomic handling that keeps `Cancel` from stalling,
seen from the other side.

The moment your handlers contain arbitrary `.await`s, replay stops being
proof and becomes poetry. The log shows what happened *around* the
suspensions, but the suspensions themselves are invisible and
unreproducible. So a test that replays the log proves nothing about them.

The figure shows the split for the charging handler. A producer task in
layer 2 owns the waiting: it awaits the 500 ms timer, then posts
`ChargeTimerElapsed`. The machine in layer 4 has no async and no clock,
and it moves from `FastCharge` to `Trickle` when the event arrives.

![The wait lives in a producer task, and its completion arrives as an event]({{ get_url(path="posts/states-are-durations/figure.svg") }})

## One next step

See the four layers in the browser, with no hardware: [The 4-Layer Architecture tutorial](https://flowsorcery.com/tutorials/4-layer-architecture).
