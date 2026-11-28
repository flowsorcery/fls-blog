+++
title = "Embassy waits, statig decides"
date = 2027-01-19
description = "An Embassy task waits well and a state machine decides well. Four layers keep the two apart, so device behavior can be read in one place and tested on a laptop."
[extra]
source_chapter = "book-1/kdp-project/manuscript/chapters/chapter-04.md"
source_lines = "80-251"
card = "posts/embassy-waits-statig-decides/card.png"
+++

Every firmware project grows to the point where you have to say who does
what. One question sorts out most of it: when something takes time,
which part of the code waits for it, and when a choice comes up, which
part makes the call?

This post gives the two jobs to two different tools. Embassy takes the
waiting, and a statechart written with the `statig` crate takes the
deciding. What follows is the split as a table, one button press
followed through the four layers, and the smallest machine that compiles
on your laptop.

## The division of labor

| | Embassy | statig |
|---|---|---|
| Its job | to wait: on I/O, on timers, in sleep | to decide: which mode, which step, whether to try again |
| Its vocabulary | futures and the peripherals they come from | events and the states that receive them |
| The mess it heads off | polling loops, tangled interrupt handlers | a knot of boolean flags, with policy spread across the code |
| Memory use | tasks whose storage is static | states fixed in ROM, with nothing on the heap |

An Embassy task makes a good servant to a state machine: it keeps an eye
on one small part of the world, whether a pin, a socket or a timer, and
reports each change as an event. The state machine is the brain on the
receiving end. It takes the reports in order, keeps the mode the device
is in at one place with a name, and says what comes next.

A modem that has to connect shows the difference. It sends `AT` and
waits for `OK`, then sends `AT+CPIN?` and waits again. If a reply is too
long in coming, the step is tried again, up to three times. And at any
step the user can cancel.

Put all of that in one `async` function and you get a staircase of
`.await` calls, with retry loops woven into every step and a cancel
check to remember on each stair. Give the same job to a state machine
and every step becomes a state and every reply an event. The retry count
is kept in one place, and canceling is a single transition in a parent
state, one that works whichever child is active.

The `async` version is not wrong. It is fine until the requirement is
cancel from anywhere, and at that point it cannot be written safely.

## Walk one button press through the layers

The figure below stacks the four layers, with layer 1 at the bottom.

- Layer 1 is the Embassy HAL on the board's peripherals: registers, DMA,
  interrupts, and the sleep in between.
- Layer 2 holds the producer tasks. A button, a timer, a sensor or a
  socket each gets one, and each waits and reports.
- Layer 3 is one typed channel for the events, and the task that
  consumes it.
- Layer 4 is the state machine, where the policy lives.

A press starts at the bottom: the pin changes level at layer 1. The
change wakes the task that was waiting on the edge, and the task sends
`Event::ButtonPressed` at layer 2. Layer 3 is the channel, which passes
the event to its consumer task. That task hands the event to the
machine, which looks at its own state and decides, perhaps with a
transition such as `Transition(State::Alert)`. That is layer 4.

If the decision calls for something to happen, a blink, a transmission,
a spell of sleep, the machine does not go and do it. It puts out a
command, and a task farther down at layer 2 or 3 performs the action.
That is the two arrows in the figure: events on the way up, actions on
the way down.

![Four layers: events go up from the HAL to the state machine, and actions go back down]({{ get_url(path="posts/embassy-waits-statig-decides/figure.svg") }})

## What each boundary buys

Each boundary buys one plain advantage.

The boundary between the HAL and the producers is what makes boards
interchangeable. Each peripheral is named in one place, a `boards/`
folder, and nothing above that folder names a pin. The compiler enforces
it: the build stops unless one board, and only one, is selected, so a
project that has forgotten its own target cannot compile.

The boundary between the producers and the channel turns everything the
outside world does into a value, and a value can go in a log. Print each
event as it reaches the channel and you have a complete trace of how the
device behaved.

The boundary between the channel and the machine leaves the machine
pure. It has no `async` in it, no pins and no clock. That is what lets
you write unit tests for device policy and run them on a PC, with the
board still in a drawer.

The lines are not ceremony. With them you can reason about one piece at
a time. Without them you work the whole program out again each time it
misbehaves.

## Why not typestate?

A fair objection: Rust can put a state into the type system already, so
why bring in a statechart? That pattern is typestate. A driver's value
starts out as `Driver<Idle>` and later is `Driver<Active>`. For a driver
API that is hard to beat: the order of the calls is fixed when you write
it, so a call made out of turn does not compile.

A device is not a driver API. Its events come in from outside the
program, in an order the compiler cannot predict. Driving a typestate
design from an event queue means gathering every state into a single
enum and writing a `match` for every event, and the compiler pays you
nothing back, because there was never an order fixed at compile time to
check.

`statig` starts from that enum and adds a hierarchy: a state can take
behavior from a parent state, and that sharing is where the real savings
in complexity come from.

So: typestate for the API of a driver, a statechart for what a device
does.

## The smallest machine

The listing below is the whole machine: with the `statig` crate added to a host crate, it compiles and its tests run on a laptop.

```rust,name=blinky.rs
use statig::prelude::*;

pub enum Event {          // every moment the outside world can announce
    TimerElapsed,
}

#[derive(Default)]
pub struct Blinky;        // shared storage: fields would live here

#[state_machine(initial = "State::led_on()")]
impl Blinky {
    #[state]
    fn led_on(event: &Event) -> Outcome<State> {
        match event {
            Event::TimerElapsed => Transition(State::led_off()),
            _ => Super,      // "not my event": hand it upward
        }
    }

    #[state]
    fn led_off(event: &Event) -> Outcome<State> {
        match event {
            Event::TimerElapsed => Transition(State::led_on()),
            _ => Super,
        }
    }
}
```

`Blinky`, the context struct, is empty here; fields that every state
would share go inside it. Each method in the `impl Blinky` block tagged
`#[state]` is one state: a plain method with a single `match` in it,
returning one of three things. `Transition` moves to another state.
`Super` passes the event up to a parent state. `Handled` keeps the event
to itself, and nothing changes. The macro generates the `State` enum. The
crate's `handle` then calls whichever variant is current.

`Blinky::default().state_machine()` creates the machine in its starting
state, then `sm.handle(&Event::TimerElapsed)` hands it one event.

The old way to write a blinker keeps a boolean flag, which says what is
true at some moment, and any function can write to it from anywhere. The
machine instead answers where the device is, and it answers with a name:
`sm.state()` returns the `State` enum: `State::LedOn` or `State::LedOff`.
Nothing changes that answer but a transition from one to the other.

Nothing blinks yet: the machine has no pin to write and no timer to
read. The timer task sending `TimerElapsed` is layer 2 in the figure,
the channel and its consumer task layer 3, and this machine layer 4.
With no hardware in it, it builds on your PC.

The `Event` enum is the vocabulary of your device, and getting its names
right is architecture. Name each variant after the thing that happened.

> **Rule: Embassy waits, statig decides.** Name an event after the
> moment, never after the response. `ButtonPressed` tells the machine
> what happened. `toggleLed` has decided what should happen next.

The meaning of a press is settled by the machine, in whatever state it
is in, and not by the producer that reported it. Policy has one home,
and it is layer 4.

An event that no state matches does no harm either. It takes the `Super`
route, rises to the root of the chart, and is dropped there, not treated
as an error. In this listing that route has no traffic yet, because the
enum holds one event and each state matches it. With a single event in
the enum, the compiler warns that the two `_ => Super` arms cannot be
reached; they earn their place as soon as a second event arrives. Whether
you turn that warning off is your call to make on purpose.

## One next step

Watch the idea in 87 seconds, then read it step by step: [The 4-Layer Architecture tutorial](https://flowsorcery.com/tutorials/4-layer-architecture).

<iframe width="560" height="315" src="https://www.youtube-nocookie.com/embed/VIDEO_ID_OF_EXPLAINER_1" title="Embassy waits, statig decides" allow="accelerometer; encrypted-media; picture-in-picture" allowfullscreen></iframe>
