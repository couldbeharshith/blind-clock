/* Registered observer and a second connection writing an unrelated track. */
#include "service.h"
#include <assert.h>
#include <inttypes.h>
#include <pthread.h>
#include <sched.h>
#include <stdatomic.h>
#include <stdio.h>
#include <string.h>
#include <sys/neutrino.h>

static atomic_int stop, ready;
static unsigned writes, over40;
static int64_t worst;

static void *writer(void *unused)
{
    (void)unused;
    int fd = bc_connect();
    assert(fd >= 0);
    bc_reply b;
    int64_t last = bc_now();

    while (!atomic_load(&stop)) {
        bc_report r = {.object = 2,
                       .source = PEER,
                       .expected = 4,
                       .confidence = 1,
                       .capture_ms = bc_now(),
                       .sequence = ++writes,
                       .x = 10,
                       .y = 5};
        assert(!bc_call(fd, &r, &b) && b.result == ACCEPTED);
        int64_t now = bc_now(), gap = now - last;
        if (writes > 1) {
            over40 += gap > 40;
            if (gap > worst)
                worst = gap;
        }
        last = now;
        atomic_store(&ready, 1);
        assert(!nanosleep(&(struct timespec){0, 20000000}, NULL));
    }

    assert(!bc_disconnect(fd));
    return NULL;
}

int main(int argc, char **argv)
{
    pthread_t peer;
    assert(!pthread_create(&peer, NULL, writer, NULL));

    while (!atomic_load(&ready))
        sched_yield();
    struct sched_param p;
    assert(!pthread_getschedparam(pthread_self(), &(int){0}, &p));
    if (argc == 2 && !strcmp(argv[1], "raised")) {
        ++p.sched_priority;
        assert(!pthread_setschedprio(pthread_self(), p.sched_priority));
    } else
        assert(argc == 1);
    int fd = bc_connect(), chid = ChannelCreate(_NTO_CHF_PRIVATE);
    int coid = ConnectAttach(0, 0, chid, _NTO_SIDE_CHANNEL, 0);
    assert(fd >= 0 && chid >= 0 && coid >= 0);
    struct sigevent event;
    SIGEV_PULSE_INIT(&event, coid, SIGEV_PULSE_PRIO_INHERIT, _PULSE_CODE_MINAVAIL, 77);
    bc_reply b;
    assert(!MsgRegisterEvent(&event, fd) && !bc_subscribe(fd, &event, &b));
    assert(b.state.count == 1 && !b.expirations);
    puts("seq,priority,deadline,dispatch,wake,read,done,tick,failures");

    for (unsigned i = 1; i <= 120; i++) {
        bc_report r = {.object = 1,
                       .source = LIDAR,
                       .expected = 1,
                       .confidence = 1,
                       .sequence = i,
                       .capture_ms = bc_now(),
                       .x = 9};
        assert(!bc_call(fd, &r, &b) && b.result == ACCEPTED && !b.state.degraded);
        int64_t due = b.state.now_ms + 150;
        for (;;) {
            struct _pulse pulse;
            uint64_t timeout = 500000000;
            assert(!TimerTimeout(CLOCK_MONOTONIC, _NTO_TIMEOUT_RECEIVE, NULL, &timeout, NULL));
            assert(!MsgReceivePulse(chid, &pulse, sizeof pulse, NULL));
            int64_t wake = bc_now();
            assert(pulse.value.sival_int == 77 && !bc_call(fd, NULL, &b));
            int64_t done = bc_now();
            assert(done < due + 500);
            if (b.detected_sequence != i)
                continue;
            const bc_view *v = b.state.views;
            if (v->object != 1)
                ++v;
            assert(b.state.count == 2 && v->object == 1 && !v->usable && b.state.impaired == 1);
            assert(b.expirations == i && b.detected_ms >= due && b.state.possible[8]);
            printf("%u,%d,%" PRId64 ",%" PRId64 ",%" PRId64 ",%" PRId64 ",%" PRId64
                   ",%u,%" PRIu64 "\n",
                   i, p.sched_priority, due, b.detected_ms, wake, b.state.now_ms, done,
                   b.detected_on_tick, b.failures);
            break;
        }
    }

    atomic_store(&stop, 1);
    assert(!pthread_join(peer, NULL));
    fprintf(stderr, "writes=%u gaps_over_40ms=%u max_gap_ms=%" PRId64 "\n", writes, over40,
            worst);
    assert(!MsgUnregisterEvent(&event) && !bc_disconnect(fd));
    assert(!ConnectDetach(coid) && !ChannelDestroy(chid));
    return 0;
}
