# QNX 8.0 codelab · Detect a silent sensor with timer pulses

Build a small local subscriber and verify that a QNX service notices stale data while its clients are asleep. Allow 15 minutes with the [SDP and isolated guest already configured](RUN.md). You need two shell contexts, Windows for building and QNX for execution.

## 1 · Identify who owns time

Open [src/server.c](../src/server.c). Find `name_attach`, then trace `name->chid` to `ConnectAttach` and `serve`. The daemon gives itself a side-channel connection. A monotonic timer delivers a pulse through that connection every 20 ms.

```c
struct sigevent event;
SIGEV_PULSE_INIT(&event,coid,SIGEV_PULSE_PRIO_INHERIT,TICK,0);
timer_t timer;
struct itimerspec period = {{0,20000000},{0,20000000}};
```

`timer_create` binds the event to CLOCK_MONOTONIC. `timer_settime` arms it. Inspect the three branches after `MsgReceive`. A negative result is an error. Zero is a pulse, which needs no reply. A positive receive ID is a client request requiring a reply or an error. A disconnect pulse releases its server connection via `ConnectDetach`. Time comes from the clock on each pass. Counting pulses as elapsed time would underestimate age during a scheduling stall.

## 2 · Extend a polling reader

Open [examples/watch.c](../examples/watch.c). The connection ID belongs to the calling process. `bc_call(fd,NULL,&reply)` issues a BC_READ through the wrapper in [src/client.c](../src/client.c). It blocks until the reply arrives or the call fails. The daemon recomputes the snapshot at dispatch.

Try extending the display. Inside the `if (s->count)` block, after the existing print, add this snippet.

```c
for (unsigned j=0; j<BC_SOURCES; ++j) {
    const bc_disk *d = &v->disks[j];
    if (d->sequence)
        printf(" | slot %u left=%" PRId64 " ms",j,d->remaining_ms);
}
```

Run the Windows command in [the guide](RUN.md) again after editing the reader. It rebuilds and deploys the complete suite. Open the QNX guest shell from the same Windows prompt, substituting your guest address.

```bat
ssh -i "%USERPROFILE%\.ssh\bc-vmware" -o UserKnownHostsFile=build/known -o StrictHostKeyChecking=yes -c aes128-ctr -o MACs=hmac-sha2-256 root@192.168.249.71
```

The destination directory must already exist from deployment. In the guest run the following on an empty service name.

```sh
cd /tmp/blindclock
./blindclockd & server=$!
sleep 1
./bc-watch & reader=$!
sleep 1
./bc-demo > /tmp/lesson.jsonl
wait "$reader"
kill "$server"
```

Look for decreasing lifetimes, a fully expired track, fresh agreement and eventual degradation. `usable=0x0` indicates no individually valid source for the first object. It says nothing about whether the road is free.

## 3 · Eliminate the observer effect

The monitor reads every 100 ms. A read itself can cause expiry. Prove that the server notices without any polls by using a separate, fresh daemon in the same guest.

```sh
./blindclockd & server=$!
sleep 1
./bc-ipc-test
kill "$server"
```

Read [tests/ipc.c](../tests/ipc.c). The test records the counters, sends no messages for 1.1 s and then checks both pulse count and `idle_expiries`. The second read can recompute the expired state but cannot increment the pulse-only counter. A failure means the experiment did not establish autonomous expiry. Check the daemon stderr, VM scheduling, service ownership and timer setup.

[QNX timer example](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/t/timer_create.html) · [QNX named channel example](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/n/name_attach.html)

## 4 · Implement one registered wake

Generate a starter that leaves out the subscription. It refuses to overwrite an existing exercise. In an SDP prompt run

```bat
python tools/lesson.py
qcc -Vgcc_ntox86_64 -std=c11 -D_QNX_SOURCE -O2 -Wall -Wextra -Iinclude build/wake-lesson.c src/client.c -o build/bc-lesson
```

Use the copy command below with build/bc-lesson added and make it executable on QNX. Run it against a fresh daemon before editing. Expect exit 2 after a timeout. Fill the TODO in build/wake-lesson.c, rebuild the exercise and retry against a new daemon. [Recorded target transcript](../submission/evidence/lesson.log) and [worked solution](../examples/wake.c). Trace these three steps.

1. Initialize a pulse carrying 77, using the side connection, inherited priority and _PULSE_CODE_MINAVAIL.
2. Register the event with the service connection, then call `bc_subscribe` with the registered event. Check both results. Registering with the kernel alone cannot tell the daemon to notify you.
3. After `MsgReceivePulse`, call `bc_call(fd,NULL,&b)` before inspecting object 42. The pulse can be periodic. It carries no snapshot.

Build only the exercise and daemon in an SDP command prompt. Copy them to the dedicated guest with the pinned key, substituting your address. Close the live bridge first.

```bat
make build/bc-wake build/blindclockd
scp -O -i "%USERPROFILE%\.ssh\bc-vmware" -o UserKnownHostsFile=build/known -o StrictHostKeyChecking=yes -c aes128-ctr -o MACs=hmac-sha2-256 build/bc-wake build/blindclockd root@192.168.249.71:/tmp/
```

In the guest, try both branches with fresh daemons. The second deliberately skips subscription. No installed service or timer settings change.

```sh
cd /tmp
chmod +x blindclockd bc-wake
for arg in "" skip; do
    ./blindclockd & pid=$!
    sleep 1
    ./bc-wake $arg
    kill "$pid"
    wait "$pid"
done
```

Expect `wake=77 object=42 usable=1` on a responsive VM and `timeout without subscription` after 500 ms in the second run. A delayed fresh read can legitimately show zero usability. Omit the argument to restore notification. Compare your code with the worked solution, including event unregistration and detach order.

## 5 · Observe repeated wakes

Close any earlier daemon and run the Windows bridge with `--serve-only`. Open the [testbed](http://127.0.0.1:8787/live) and stop Roadside. Record its PID, check that object 17 loses precision while 23 keeps tracking, then restart Roadside. Compare the new PID and the unchanged daemon PID.

Find `MsgRegisterEvent` in [live.c](../src/live.c). The observer registers a private pulse with the service connection. `bc_subscribe` sends the registration to the daemon. `MsgDeliverEvent` wakes the observer, which calls READ. The wake-up carries no snapshot, so a queued signal cannot pass off an old position as a fresh one.

**Exercise.** Switch the corridor between 9 m and 20 m. The crossing is at x = 12 m. With fresh reports and the narrow motion envelope, shortening the corridor can remove the crossing from the two-second sweep. Watch the entry label change while reports stay current. Inspect `refresh` in [server.c](../src/server.c) for the configuration wake-up and [ipc.c](../tests/ipc.c) for the assertion that verifies delivery. Close the bridge with Ctrl+C.
