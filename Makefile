CC = qcc -Vgcc_ntox86_64
CFLAGS = -std=c11 -D_QNX_SOURCE -O2 -Wall -Wextra -Iinclude
BIN = build/blindclockd build/bc-demo build/bc-test build/bc-ipc-test build/bc-latency build/bc-watch build/bc-lab build/bc-fault build/bc-live build/bc-fleet
HEADERS = include/blindclock.h include/service.h
.PHONY: all clean verify-sdk
all: $(BIN)
verify-sdk:
	@test -n "$(QNX_TARGET)" && test -n "$(QNX_HOST)" || { echo 'Load QNX SDP 8.0 with qnxsdp-env.bat first'; exit 1; }
	@mkdir -p build
$(BIN): $(HEADERS) Makefile | verify-sdk
build/blindclockd: src/server.c src/engine.c
build/bc-demo: src/demo.c src/client.c
build/bc-test: tests/model.c src/engine.c
build/bc-ipc-test: tests/ipc.c src/client.c
build/bc-latency: tests/latency.c src/client.c
build/bc-live: src/live.c src/client.c
build/bc-fleet: tests/fleet.c src/engine.c
build/bc-fault: tests/fault.c src/client.c
build/bc-lab: src/lab.c src/engine.c
build/bc-watch: examples/watch.c src/client.c
$(BIN):
	$(CC) $(CFLAGS) $(filter %.c,$^) -o $@ -lm
# Additional native experiments are opt-in. Only the probe pair uses a private ABI.
STUDIES = build/bc-witness build/bc-persistent build/bc-combined build/bc-gate build/bc-cadence build/bc-link build/bc-fanout build/bc-adapter build/bc-queue build/bc-churn build/bc-probe-server \
          build/bc-reaction build/bc-crossings build/bc-policy build/bc-wake build/bc-loss
.PHONY: studies
studies: $(STUDIES) build/bc-latency build/blindclockd
build/bc-adapter: examples/adapter.c src/client.c include/selection.h
build/bc-witness: examples/witness.c src/client.c
build/bc-persistent: CFLAGS += -DBC_PERSISTENT
build/bc-persistent build/bc-gate: tests/gate.c src/engine.c
build/bc-combined: CFLAGS += -DBC_COMBINED
build/bc-combined build/bc-cadence: tests/cadence.c src/client.c
build/bc-link: examples/link.c src/client.c
build/bc-fanout: tests/fanout.c src/client.c
build/bc-loss: tests/loss.c src/client.c
build/bc-wake: examples/wake.c src/client.c
build/bc-probe-server: src/server.c src/engine.c
build/bc-reaction: tests/reaction.c src/client.c
build/bc-churn: tests/churn.c src/engine.c include/selection.h
build/bc-crossings: tests/crossings.c src/engine.c
build/bc-queue: tests/crossings.c src/engine.c tests/queue.h include/selection.h
build/bc-policy: tests/policy.c src/engine.c
build/bc-fleet build/bc-policy build/bc-crossings build/bc-queue: tests/trajectories.h
build/bc-probe-server build/bc-reaction: CFLAGS += -DBC_REACTION
build/bc-queue: CFLAGS += -DBC_QUEUE
$(STUDIES): $(HEADERS) Makefile | verify-sdk
	$(CC) $(CFLAGS) $(filter %.c,$^) -o $@ -lm
clean:
	rm -f $(BIN) $(STUDIES)
