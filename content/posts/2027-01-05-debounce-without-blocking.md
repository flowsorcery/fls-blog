+++
title = "Debouncing a button in Embassy without blocking a timer"
date = 2027-01-05
description = "Mechanical contacts rattle. Filter the bounce where the physics is, in the producer, and the state machine receives one honest event per press."
[extra]
source_chapter = "book-1/kdp-project/manuscript/chapters/chapter-07.md"
source_lines = "123-183"
card = "posts/debounce-without-blocking/card.png"
+++

You press a button once. The pin says so several times. For several
milliseconds the contact has not settled yet: the pin reads high, then
low, then high again, and it comes to rest only when the contact does.
Forward each of those transitions as an event, and your one tap reaches
your state machine as a burst of duplicates: several events where you
meant to send one.

The fix is to debounce the input, and the first question is where that
work lives. This post keeps the timing out of the state machine and puts
it in the producer task that watches the pin. It then shows two ways to
write that producer. One waits a fixed settling time after an edge. The
other restarts the wait at every fresh edge, so that the pin has to be
quiet, not merely timed. You will see what each version promises, and how
to measure your way to the right one.

## Why the machine is the wrong place

The bounce belongs to the switch. Every press produces it, and its length
is decided by the switch, not by anything in your firmware. That makes it
a fact about the input, and a fact about the input belongs with the code
that reads the input.

A state machine is where you write policy: what the device does when the
button goes down, and what it does next. Put the debounce there and the
policy gets company. The machine now holds a timer, the timer brings a
count of milliseconds, and the states that should be deciding things end
up keeping track of that count instead. The bookkeeping is about the
hardware. The states are about the product.

So make the settling time part of how you read the input, and it moves to
the producer on its own. That leaves a clean division of labor. **How to
observe is the producer's job. What it means is the machine's.** The
producer's side holds everything about reading the pin: how long to let
the contact settle, the threshold, and the direction of the edge it waits
for. The machine's side holds the meaning of what was read.

Keep to that division and the machine never hears the rattle. Each press
you make reaches it as one honest `ButtonPressed`, and no rattle does.

## The settling timer

The task below is written for an Embassy HAL's `ExtiInput` pin type in asynchronous mode (`Async`), and a channel named `EVENTS`; the event enum, the imports, and the channel's declaration are left out.

```rust,name=button_task.rs
#[embassy_executor::task]
async fn button_task(mut button: ExtiInput<'static, Async>) {
    loop {
        button.wait_for_any_edge().await;
        // let the contact settle
        Timer::after(Duration::from_millis(20)).await;
        if button.is_low() {
            // drop the press if the machine is busy
            let _ = EVENTS.try_send(Event::ButtonPressed);
        }
    }
}
```

Read the task from the top. `button.wait_for_any_edge()` puts the task to
sleep until the pin changes, in either direction. A press begins here, and
so does a release.

The next two lines are the debounce. The comment gives the reason, and
`Timer::after(Duration::from_millis(20))` gives the time. While the task
sleeps, the contact settles by itself. An edge that arrives during the
wait is not forwarded, because the task is not waiting on the pin at that
moment. No event leaves for the machine until the wait is over.

After the wait, `button.is_low()` reads the pin. Low is the pressed level
here, so once a press has settled the task sends `Event::ButtonPressed`
on the `EVENTS` channel. A release settles high, so the same loop sends
nothing for a release.

Then `loop` takes the task back to the first line. That is the whole
filter: four statements beside the pin.
The 20 ms sits with the hardware it describes, and one event per press
comes out the other side.

One statement in the task is a decision, and you should make it on
purpose. `try_send` does not wait. If the `EVENTS` channel is full at that
moment, the send fails at once, and the `let _` throws the failure away.
The press is dropped. The comment above the send says why: the machine is
busy, so this press is lost. The other choice is `send`, which waits for
room, and waiting there parks the button task. Dropping the press instead
is a deliberate policy choice, and it sits in the producer, in one line.

The single wait is not the whole story, though. It makes a promise about
time, and the next listing tightens it.

## The stable variant

The listing below is the second way to write the producer. Its first line
waits for an edge, as before, and it then loops until 20 ms pass with no
edge:

```rust,name=stable_debounce.rs
use embassy_futures::select::{select, Either};

// stable debounce: replaces the fixed 20 ms wait above
button.wait_for_any_edge().await;
loop {
    let quiet = Timer::after(Duration::from_millis(20));
    match select(quiet, button.wait_for_any_edge()).await {
        Either::First(_) => break,     // 20 ms with no edge: stable
        Either::Second(_) => continue, // bounced: restart the window
    }
}
```

![Each bounce restarts the quiet window, and one completed window produces one event]({{ get_url(path="posts/debounce-without-blocking/figure.svg") }})

The promise the first task makes is smaller than it looks. It says that
20 ms have passed since the task caught an edge. It does not say that the
pin has stopped moving. Those are different claims as soon as the rattle
lasts longer than the wait, and for some switches it does.

The second listing closes the gap. It replaces the fixed `Timer::after`
line of the first task, and nothing else: the task still begins by
waiting for an edge, and the `is_low()` check and the send still follow
the loop.

Each trip through the loop runs the same race. The `let quiet` line
starts a fresh 20 ms timer. `select(quiet, button.wait_for_any_edge())`
then waits on two futures at once, the timer and the next edge, and the
`match` reads the result:

- `Either::First(_)` means the timer ran out first. No edge arrived while
  it ran, so the pin has now been quiet for a full 20 ms, and `break`
  ends the loop.
- `Either::Second(_)` means an edge arrived first. The contact is still
  bouncing, and `continue` starts the next trip, with its new timer.

The new timer is what restarts the window, and `select`, from the
`embassy_futures` crate, is what makes the restart possible. It polls
both futures together, hands back whichever completes first inside an
`Either`, and drops the one that lost. When an edge wins, the loser is
the old `quiet`, and nothing of that window carries into the next one.

The figure above follows one press through the loop. The trace starts
high. The press pulls it low, and it then flips high and low several more
times before it stays low. Every flip begins a new quiet window. The
dashed boxes are windows that a later edge cut short, and the green box is
the one that ran its full 20 ms. The arrow at its right end is the event:
`Event::ButtonPressed` goes on the channel at that moment, once, after a
20 ms in which the pin did not move.

So the two listings differ by one phrase. In the first, the task waited
20 ms. In the second, the pin was stable for 20 ms. When a bounce is
short, the two come out the same. When a bounce is long, they do not.

## Which one to use

Use the single settling wait for most buttons. It is the shorter of the
two, and for a contact that settles quickly it is all you need.

Use the stable debouncer for the switches that bounce long. A relay can
keep its contacts bouncing for a long time, and a membrane switch of
indifferent quality is no better. For those, a wait of 20 ms is not
enough, and 20 ms of quiet is what you need.

You will not know which kind you have until you measure. Do not guess at
the bounce. Put a logic analyzer on the pin, and compare both versions on
it. The trace settles the choice: a bounce that is over well inside the
20 ms calls for the first version, and one that runs past it calls for
the second.

Either way, the machine hears the same thing: one `Event::ButtonPressed`
on the `EVENTS` channel, whichever version sent it. A measurement that
moves you from one version to the other, or changes the 20 ms, changes
the producer and nothing else.

That is the case for keeping the timer out of the machine. What crosses
the channel is one event for one press, and the machine is left with the
one question it should be asked: what a press means.

## One next step

Walk a button press through all four layers, step by step: [4-Layer Blinky Statechart & Button Toggle Walkthrough](https://flowsorcery.com/tutorials/blinky-walkthrough).
