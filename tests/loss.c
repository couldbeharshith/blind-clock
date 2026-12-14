/* End-to-end loss drill against the unmodified blindclock.v2 service. */
#include "service.h"
#include <assert.h>
#include <inttypes.h>
#include <process.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/neutrino.h>
#include <sys/wait.h>
#include <unistd.h>

static atomic_int stop, ready;
static unsigned tracks;
static int64_t completions[10000];
static unsigned writes;

static const bc_view *find(const bc_snapshot *s, unsigned id)
{
    for (unsigned i = 0; i < s->count; i++)
        if (s->views[i].object == id)
            return &s->views[i];

    return NULL;
}

static void *traffic(void *unused)
{
    (void)unused;
    int fd = bc_connect();
    assert(fd >= 0);
    unsigned seq[BC_TRACKS + 1] = {0}, next = 3;
    bc_reply b;

    while (!atomic_load(&stop)) {
        for (int i = 0; i < (tracks == 2 ? 1 : 2); i++) {
            unsigned id = i ? next : 2;
            bc_report r = {.object = id,
                           .sequence = ++seq[id],
                           .source = ROADSIDE,
                           .expected = 8,
                           .x = id % 20,
                           .y = 6,
                           .confidence = 1,
                           .capture_ms = bc_now()};
            assert(!bc_call(fd, &r, &b) && b.result == ACCEPTED);
            if (!i) {
                assert(writes < sizeof completions / sizeof *completions);
                completions[writes++] = bc_now();
            } else if (++next > tracks)
                next = 3;
        }
        if (b.state.count >= tracks - 1)
            atomic_store(&ready, 1);
        assert(!nanosleep(&(struct timespec){0, 5000000}, NULL));
    }

    assert(!bc_disconnect(fd));
    return NULL;
}

int main(int argc, char **argv)
{
    int fd = bc_connect();
    bc_reply b;
    assert(fd >= 0 && argc == 3);
    if (!strcmp(argv[1], "publish")) {
        bc_report r = {.object = 1,
                       .sequence = atoi(argv[2]),
                       .source = LIDAR,
                       .expected = 1,
                       .x = 9.5,
                       .y = .5,
                       .confidence = 1,
                       .capture_ms = bc_now()};
        assert(!bc_call(fd, &r, &b) && b.result == ACCEPTED);
        const bc_view *v = find(&b.state, 1);
        assert(v && v->usable == 1 && v->disks[0].remaining_ms == 150);
        _exit(0); /* Drop the connection without cleanup. */
    }

    tracks = atoi(argv[1]);
    int rounds = atoi(argv[2]);
    assert((tracks == 2 || tracks == 32) && rounds > 0 && rounds <= 100);
    assert(!bc_call(fd, NULL, &b) && !b.state.count);
    pthread_t writer;
    assert(!pthread_create(&writer, NULL, traffic, NULL));
    int64_t start = bc_now();

    while (!atomic_load(&ready)) {
        assert(bc_now() - start < 3000);
        assert(!nanosleep(&(struct timespec){0, 1000000}, NULL));
    }

    int chid = ChannelCreate(_NTO_CHF_PRIVATE);
    int coid = ConnectAttach(0, 0, chid, _NTO_SIDE_CHANNEL, 0);
    assert(chid >= 0 && coid >= 0);
    struct sigevent event;
    SIGEV_PULSE_INIT(&event, coid, SIGEV_PULSE_PRIO_INHERIT, _PULSE_CODE_MINAVAIL, 77);
    assert(!MsgRegisterEvent(&event, fd) && !bc_subscribe(fd, &event, &b));
    puts(
        "seq,pid,tracks,reaped,deadline,wake,read,done,peer_seq,peer_mask,possible8,unknown8,impaired,failures");

    for (int i = 1; i <= rounds; i++) {
        char seq[16];
        snprintf(seq, sizeof seq, "%d", i);
        pid_t pid = spawnl(P_NOWAIT, argv[0], argv[0], "publish", seq, (char *)NULL);
        int status;
        assert(pid > 0 && waitpid(pid, &status, 0) == pid && WIFEXITED(status) &&
               !WEXITSTATUS(status));
        int64_t reaped = bc_now();
        for (;;) {
            struct _pulse pulse;
            uint64_t timeout = 500000000;
            assert(!TimerTimeout(CLOCK_MONOTONIC, _NTO_TIMEOUT_RECEIVE, NULL, &timeout, NULL));
            assert(!MsgReceivePulse(chid, &pulse, sizeof pulse, NULL));
            int64_t wake = bc_now();
            assert(pulse.value.sival_int == 77 && !bc_call(fd, NULL, &b));
            int64_t done = bc_now();
            const bc_snapshot *s = &b.state;
            const bc_view *v = find(s, 1), *peer = find(s, 2);
            assert(done - reaped < 1000 && v && peer && s->count == tracks);
            const bc_disk *d = &v->disks[LIDAR];
            assert(d->sequence == (unsigned)i);
            if (v->usable)
                continue;
            /* Age and receipt latency use the same feasible capture endpoint. */
            int64_t due = s->now_ms - d->age_min + d->latency_min + 150;
            assert((d->reasons & SILENT) && reaped < due && s->now_ms >= due);
            printf("%d,%d,%u,%" PRId64 ",%" PRId64 ",%" PRId64 ",%" PRId64 ",%" PRId64
                   ",%u,%u,%u,%u,%u,%" PRIu64 "\n",
                   i, (int)pid, tracks, reaped, due, wake, s->now_ms, done,
                   peer->disks[ROADSIDE].sequence, peer->usable, s->possible[8], s->unknown[8],
                   s->impaired, b.failures);
            break;
        }
    }

    atomic_store(&stop, 1);
    assert(!pthread_join(writer, NULL));
    static char buffer[65536];
    assert(!setvbuf(stderr, buffer, _IOFBF, sizeof buffer));
    fprintf(stderr, "seq,completed\n");

    for (unsigned i = 0; i < writes; i++)
        fprintf(stderr, "%u,%" PRId64 "\n", i + 1, completions[i]);
    assert(!MsgUnregisterEvent(&event) && !bc_disconnect(fd));
    assert(!ConnectDetach(coid) && !ChannelDestroy(chid));
    return 0;
}
