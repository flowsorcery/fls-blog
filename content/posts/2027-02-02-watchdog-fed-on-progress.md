+++
title = "A watchdog fed on forward progress"
date = 2027-02-02
description = "A timer task keeps petting the watchdog after the machine has stalled. Pet it from the loop that can see the machine making progress."
[extra]
source_chapter = "book-1/kdp-project/manuscript/chapters/chapter-14.md"
source_lines = "30-160"
card = "posts/watchdog-fed-on-progress/card.png"
+++

Your microcontroller carries a countdown timer that your firmware
cannot stop. It runs on its own oscillator, so it keeps counting whether
your code is running or stuck, and when it reaches zero it resets the
chip. That is the hardware watchdog. All your firmware owes it is a pet,
also called a feed, before the count runs out.

A pet is a claim that the firmware is alive, and you choose which part of
the firmware gets to make it. That choice is the whole design. This post
puts the claim where it is honest, in the loop that runs your state
machine. It then sizes the window from numbers, and makes the reset say
why it happened.

## The blind timer

The tempting place to pet is a timer task. It wakes on its own schedule,
and each time it wakes it pets the watchdog. It looks at nothing else, so
call it blind. It pets because an interval elapsed, not because anything
in the firmware worked.

Now let the state machine deadlock, hours ago. Nothing decides anything,
and the device is dead to its user. The timer task never notices. It
keeps petting, so the watchdog never fires. That watchdog proves one
thing: the timers still fire. About the brain, the part that decides, it
says nothing.

That deadlock is what a watchdog is for. A node in the field is left
frozen until someone cycles its power by hand, and a blind pet is what
stands in the way of the reset.

So a watchdog you would ship is fed by what the brain does, not by a
clock. Its forward progress is an event handled or a state changed. Both
happen in one place, the loop that runs the machine. Call it the
supervisor loop: it sits above the tasks that feed it. That is where the
pet belongs.

## Two honest places to pet

The loop below is the body of the consumer task, with the channel it reads, the machine it steps, and the action dispatcher it calls left out.

```rust,name=machine_task.rs
loop {
    let ev = events.receive().await;
    if let Some(step_ev) = translate(ev) {
        rt.context.last_action = None;
        let snap = rt.step(step_ev);
        dispatch_action(snap.last_action);
    }
    wdt.pet(); // forward progress: the consumer loop stayed alive
}
```

Read the loop from the top. `events.receive().await` waits for the next
event, and nothing else in the loop runs until one arrives. `translate`
then looks at the event. One the machine has a use for comes back as a
step event. Any other comes back as `None`, and for that trip the
`if let` skips the machine.

When there is a step event, `rt.step` hands it to the machine and returns
a snapshot of the result, and `dispatch_action` carries out what the
machine asked for. The machine's runtime, `rt`, holds the last action it
ran until something clears it, so the line before the step clears it: the
action in the snapshot belongs to this step alone.
Then, on every trip, `wdt.pet()` runs.

Note two things about that last line. It is in no timer task and in no
task that produces events. And it sits outside the `if let`, so the loop
pets after every event it takes off the channel, the ones the machine
ignored included. The claim it makes is modest and exact: this loop
received an event and came around again. That is the forward progress the
comment names.

That is the claim you want, because of what happens when it stops being
true. If the loop stalls, no trip finishes and no pet goes out. One
window later the watchdog resets the chip. A blind timer would have kept
petting through all of it.

The second honest place to pet is on a transition. The loop remembers the
state the machine was in and pets only when that state changes. A stream
of events that leaves the machine where it was earns no pet at all.

Each place suits a different machine. Pet after each event when the
machine may sit still for a long time and be healthy. A sensor node does
that. It can spend minutes in a `Sensing` state, reading after reading,
and every reading is a good result that leaves the machine exactly where
it was. Feeding on transitions alone would call that healthy stretch a
hang and reset the device in the middle of it.

Pet on a transition when the whole job of the machine is to keep moving. A
trial-boot sequence is like that. It steps through bring-up one step at a
time, and standing still in any one step is the failure. There a machine
that keeps receiving events and never leaves its step should stop being
fed, because that reset is what has to trigger the rollback.

Whichever you choose, prove it. A watchdog you have never seen fire is a
guess. Put a deliberate fault in the build you run on the bench: hold
the user button down for 1.5 seconds, and the loop withholds its pet. It
goes on receiving events, and it withholds only the pet. The
chip resets inside 8 seconds, and the cause is in the log at the next
boot. That is the chain you depend on, seen working.

## Size the window with numbers

The window is how long the watchdog waits without a pet before it resets
the chip. Pick it by arithmetic. Too short, and the watchdog resets a
device that is working. Too long, and a broken one stays down longer than
it needs to.

To find the longest stall your device can run into while there is nothing
wrong with it, add up three numbers: the longest burst of handler work,
the longest backoff between retries, and the slowest timeout a driver
will ever hit. Then add margin. As a worked example, take a chain whose
worst case comes to about 6.2 seconds. Give it an 8-second window. That
clears the worst case with close to two seconds to spare.

The hardware puts a ceiling on the window, and it differs from one chip
to the next. The watchdog on an STM32U545 takes up to about 131 seconds.
On a Pico 2 W it takes about 16.7 seconds, and on the RP2040, the chip
before it, half that, about 8.4 seconds. On an
ESP32-S3 it takes more than 60. Eight seconds fits under all of them, on
the RP2040 by a whisker, so look up the ceiling of your own chip.

Keep one boundary in mind. A supply rail that sags is the job of brown-out
detection, which is hardware and resets the chip on its own. A shutdown to
save the battery is decided by the state machine, which enters a
low-power state on purpose. Neither is a stall, and neither is watchdog
policy.

> **Rule: feed the watchdog from the one place that can see all the progress that matters.** Pet it from the loop that runs the machine, or when the machine changes state. Never from inside one driver task.

The figure below shows the arrangement the rule describes. Three driver
tasks, for a button, a timer and a sensor, sit in layer 2, where the
producers belong. They send their events to the supervisor loop, which
consumes the channel in layer 3.

![Three driver tasks feed events to the supervisor loop, and only the supervisor loop pets the watchdog]({{ get_url(path="posts/watchdog-fed-on-progress/figure.svg") }})

That loop takes each event in turn, steps the machine, carries out the
action, and at the end of each pass it pets the watchdog. It is the only
task that does: none of the three drivers has a path to the watchdog, the
timer task included. A timer task is a good source of events and a blind
source of pets.

So the watchdog follows the loop. When the loop stops, the petting stops
with it.

The reset is half the story. The other half is one more thing at boot.
The chip keeps a set of reset flags that say what caused the last reset,
and they are still there when your firmware starts. Read them first,
before anything clears them, and log what they say. Then clear them,
once, so the next reset is reported as itself and not as a leftover of
the one before. A reboot that nobody saw now has a cause attached.

You can make the message say more. Have the loop write a code for the
machine's current state into a word of memory that a warm reset leaves
alone, and have boot read the word back. The log line then names the
state the device was in when it stopped. It reads
`watchdog reset after state Publishing`. That is a place to start
looking, which a silent reboot never is.

## One next step

See how a machine is drawn in the visual editor: [Visual Statecharts with smc-studio and smc-diagram](https://flowsorcery.com/tutorials/visual-statecharts).
