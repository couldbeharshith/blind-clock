/* Fixed-rate writer, periodic producer silence, registered observer and counted load. */
#include "service.h"
#include <assert.h>
#include <inttypes.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/neutrino.h>

#ifdef BC_COMBINED
#include <process.h>
#include <sys/wait.h>
#include <unistd.h>
static pid_t children[10];
static int64_t reaped[10], woke[10];
static unsigned peer_seq[10];
#endif
static int64_t start, finished[150], due[10], seen[10];
static int wp, op;
static atomic_int listening;
static uint64_t work;
static int64_t elapsed;

static int priority(int requested)
{
    int policy;
    struct sched_param p;
    assert(!pthread_setschedprio(pthread_self(), requested));
    assert(!pthread_getschedparam(pthread_self(), &policy, &p));
    assert(p.sched_priority == requested);
    return p.sched_priority;
}

static void release(int offset)
{
    int64_t t = start + offset;
    struct timespec ts = {t / 1000, t % 1000 * 1000000};
    assert(!clock_nanosleep(CLOCK_MONOTONIC, TIMER_ABSTIME, &ts, NULL));
}

static void *load(void *unused)
{
    (void)unused;
    priority(10);
    release(0);
    volatile uint32_t v = 1;
    int64_t now;

    while ((now = bc_now()) < start + 3000) {
        for (int i = 0; i < 10000; i++)
            v = v * 1664525u + 1013904223u;
        ++work;
    }

    elapsed = now - start;
    return NULL;
}

static void *writer(void *unused)
{
    (void)unused;
    priority(wp);
    int fd = bc_connect();
    assert(fd >= 0);
    bc_reply b;

    for (int i = 0; i < 150; i++) {
        release(20 * i);
        bc_report r = {.object = 2,
                       .source = PEER,
                       .expected = 4,
                       .sequence = i + 1,
                       .capture_ms = bc_now(),
                       .confidence = 1,
                       .x = 15,
                       .y = 6};
        assert(!bc_call(fd, &r, &b) && b.result == ACCEPTED);
        finished[i] = bc_now() - start;
    }

    assert(!bc_disconnect(fd));
    return NULL;
}

static void *observer(void *unused)
{
    (void)unused;
    priority(op);
    int fd = bc_connect(), chid = ChannelCreate(_NTO_CHF_PRIVATE);
    int coid = ConnectAttach(0, 0, chid, _NTO_SIDE_CHANNEL, 0);
    assert(fd >= 0 && chid >= 0 && coid >= 0);
    struct sigevent ev;
    SIGEV_PULSE_INIT(&ev, coid, SIGEV_PULSE_PRIO_INHERIT, _PULSE_CODE_MINAVAIL, 77);
    bc_reply b;
    assert(!MsgRegisterEvent(&ev, fd) && !bc_subscribe(fd, &ev, &b));
    atomic_store(&listening, 1);
    unsigned n = 0;

    while (n < 10) {
#ifdef BC_COMBINED
        release(300 * n + 215);
#endif
        struct _pulse pulse;
        uint64_t timeout = 1000000000;
        assert(!TimerTimeout(CLOCK_MONOTONIC, _NTO_TIMEOUT_RECEIVE, NULL, &timeout, NULL));
        assert(!MsgReceivePulse(chid, &pulse, sizeof pulse, NULL) &&
               pulse.value.sival_int == 77);
#ifdef BC_COMBINED
        int64_t wake = bc_now() - start;
#endif
        assert(!bc_call(fd, NULL, &b) && !b.failures);
        int64_t done = bc_now() - start;
        assert(done < 4000);
        for (unsigned i = 0; i < b.state.count; i++) {
            const bc_view *v = &b.state.views[i];
            if (v->object != 1 || v->usable || v->disks[0].sequence <= n)
                continue;
            assert(v->disks[0].sequence == n + 1 && (v->reasons & SILENT));
            assert(b.state.possible[8] & (1u << 13));
#ifdef BC_COMBINED
            assert(b.state.count == 2);
            const bc_view *peer = &b.state.views[1 - i];
            assert(peer->object == 2 && peer->usable == 4);
            peer_seq[n] = peer->disks[PEER].sequence;
            woke[n] = wake;
            due[n] =
                b.state.now_ms - start - v->disks[0].age_min + v->disks[0].latency_min + 150;
#endif
            seen[n++] = done;
        }
    }

    assert(!bc_disconnect(fd) && !MsgUnregisterEvent(&ev));
    assert(!ConnectDetach(coid) && !ChannelDestroy(chid));
    return NULL;
}

int main(int argc, char **argv)
{
#ifdef BC_COMBINED
    if (argc == 4) {
        start = strtoll(argv[1], NULL, 10);
        int index = atoi(argv[2]);
        priority(10);
        int publisher = bc_connect();
        assert(publisher >= 0 && index >= 0 && index < 10);
        release(300 * index + 40);
        bc_reply b;
        bc_report r = {.object = 1,
                       .source = LIDAR,
                       .expected = 1,
                       .sequence = index + 1,
                       .confidence = 1,
                       .x = 9.5,
                       .y = .5,
                       .capture_ms = bc_now()};
        assert(!bc_call(publisher, &r, &b) && b.result == ACCEPTED);
        _exit(0);
    }
#endif
    assert(argc == 3);
    wp = atoi(argv[1]);
    op = atoi(argv[2]);
    assert((wp == 10 || wp == 11) && (op == 10 || op == 11));
    priority(10);
    int fd = bc_connect();
    bc_reply b;
    assert(fd >= 0 && !bc_call(fd, NULL, &b) && !b.state.count);
    pthread_t w, o, l;
#ifdef BC_COMBINED
    start = bc_now() + 500;
    char origin[32];
    snprintf(origin, sizeof origin, "%" PRId64, start);

    for (int i = 0; i < 10; i++) {
        char index[2] = {(char)('0' + i), 0};
        children[i] = spawnl(P_NOWAIT, argv[0], argv[0], origin, index, "child", (char *)NULL);
        assert(children[i] > 0);
    }

    assert(bc_now() < start);
#else
    start = bc_now() + 150;
#endif
    assert(!pthread_create(&o, NULL, observer, NULL));
    assert(!pthread_create(&w, NULL, writer, NULL));
    assert(!pthread_create(&l, NULL, load, NULL));

    for (int i = 0; i < 10; i++) {
#ifdef BC_COMBINED
        int status;
        assert(waitpid(children[i], &status, 0) == children[i] && WIFEXITED(status) &&
               !WEXITSTATUS(status));
        reaped[i] = bc_now() - start;
#else
        release(300 * i + 40);
        assert(atomic_load(&listening));
        bc_report r = {.object = 1,
                       .source = LIDAR,
                       .expected = 1,
                       .sequence = i + 1,
                       .confidence = 1,
                       .x = 9.5,
                       .y = .5,
                       .capture_ms = bc_now()};
        assert(!bc_call(fd, &r, &b) && b.result == ACCEPTED);
        due[i] = b.state.now_ms - start + 150;
#endif
    }

    assert(!pthread_join(w, NULL) && !pthread_join(o, NULL) && !pthread_join(l, NULL));
    printf("%d,%d,%" PRId64 ",%" PRIu64, wp, op, elapsed, work);

    for (int i = 0; i < 150; i++)
        printf(",%" PRId64, finished[i]);

    for (int i = 0; i < 10; i++)
        printf(",%" PRId64 ",%" PRId64, due[i], seen[i]);
#ifdef BC_COMBINED
    for (int i = 0; i < 10; i++)
        printf(",%d,%" PRId64 ",%" PRId64 ",%u", (int)children[i], reaped[i], woke[i],
               peer_seq[i]);
#endif
    puts("");
    return bc_disconnect(fd) < 0;
}
