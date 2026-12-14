/* Exercise all 8 registered connections twice against the normal v2 ABI. */
#include "service.h"
#include <assert.h>
#include <errno.h>
#include <inttypes.h>
#include <process.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/neutrino.h>
#include <sys/wait.h>
#include <unistd.h>

static void pause_ms(int ms)
{
    struct timespec t = {ms / 1000, (ms % 1000) * 1000000L};
    assert(!nanosleep(&t, NULL));
}

static void observe(int fd, int ready, int index)
{
    int chid = ChannelCreate(_NTO_CHF_PRIVATE);
    int coid = ConnectAttach(0, 0, chid, _NTO_SIDE_CHANNEL, 0);
    assert(chid >= 0 && coid >= 0);
    struct sigevent event;
    SIGEV_PULSE_INIT(&event, coid, SIGEV_PULSE_PRIO_INHERIT, _PULSE_CODE_MINAVAIL, 77);
    bc_reply b;
    assert(!MsgRegisterEvent(&event, fd) && !bc_subscribe(fd, &event, &b));
    assert(b.state.count == 32 && b.state.length == 20);
    int64_t start = bc_now();
    assert(write(ready, "x", 1) == 1);
    if (index == 7)
        pause_ms(350);

    for (;;) {
        struct _pulse pulse;
        uint64_t timeout = 2000000000;
        assert(!TimerTimeout(CLOCK_MONOTONIC, _NTO_TIMEOUT_RECEIVE, NULL, &timeout, NULL));
        assert(!MsgReceivePulse(chid, &pulse, sizeof pulse, NULL) &&
               pulse.value.sival_int == 77);
        assert(!bc_call(fd, NULL, &b) && b.state.count == 32 && bc_now() - start < 5000);
        if (b.state.length != 9)
            continue;
        unsigned min = UINT32_MAX;
        for (unsigned i = 0; i < 32; i++) {
            bc_view *v = &b.state.views[i];
            assert(v->observed == 15);
            for (unsigned j = 0; j < 4; j++) {
                unsigned seq = v->disks[j].sequence;
                if (seq < min)
                    min = seq;
            }
        }
        printf("reader=%d pid=%d elapsed_ms=%" PRId64 " oldest_seq=%u length=9\n", index,
               (int)getpid(), bc_now() - start, min);
        fflush(stdout);
        break;

    }

    assert(!bc_disconnect(fd));
    assert(!MsgUnregisterEvent(&event));
    assert(!ConnectDetach(coid) && !ChannelDestroy(chid));
}

static void fill(int fd, unsigned seq)
{
    bc_reply b;

    for (unsigned id = 1; id <= 32; id++)
        for (unsigned src = 0; src < 4; src++) {
            bc_report r = {.object = id,
                           .sequence = seq,
                           .source = src,
                           .expected = 15,
                           .x = 12,
                           .y = 5,
                           .confidence = 1,
                           .capture_ms = bc_now()};
            assert(!bc_call(fd, &r, &b) && b.result == ACCEPTED);
        }
}

int main(int argc, char **argv)
{
    int fd = bc_connect();
    assert(fd >= 0);
    if (argc == 3) {
        observe(fd, atoi(argv[1]), atoi(argv[2]));
        return 0;

    }

    bc_reply b;
    assert(!bc_call(fd, NULL, &b) && !b.state.count);
    unsigned seq = 1;
    fill(fd, seq);

    for (int round = 0; round < 2; round++) {
        assert(!bc_set_corridor(fd, 20, 1.75, &b));
        uint64_t before = b.notifications, failures = b.failures;
        int pipefd[2];
        assert(!pipe(pipefd));
        pid_t child[8];
        char arg[16];
        snprintf(arg, sizeof arg, "%d", pipefd[1]);
        for (int i = 0; i < 8; i++) {
            char slot[2] = {(char)('0' + i), 0};
            child[i] = spawnl(P_NOWAIT, argv[0], argv[0], arg, slot, (char *)NULL);
            assert(child[i] > 0);
        }
        close(pipefd[1]);
        for (int i = 0; i < 8; i++) {
            char token;
            assert(read(pipefd[0], &token, 1) == 1 && token == 'x');
        }
        close(pipefd[0]);
        int chid = ChannelCreate(_NTO_CHF_PRIVATE);
        int coid = ConnectAttach(0, 0, chid, _NTO_SIDE_CHANNEL, 0);
        struct sigevent event;
        assert(chid >= 0 && coid >= 0);
        SIGEV_PULSE_INIT(&event, coid, SIGEV_PULSE_PRIO_INHERIT, _PULSE_CODE_MINAVAIL, 77);
        assert(!MsgRegisterEvent(&event, fd));
        assert(bc_subscribe(fd, &event, &b) < 0 && errno == ENOSPC);
        assert(!MsgUnregisterEvent(&event));
        assert(!ConnectDetach(coid) && !ChannelDestroy(chid));
        fill(fd, ++seq);
        assert(!bc_set_corridor(fd, 9, 1.75, &b));
        int64_t end = bc_now() + 400;
        do {
            fill(fd, ++seq);
            pause_ms(5);
        } while (bc_now() < end);
        for (int i = 0; i < 8; i++) {
            int status;
            assert(waitpid(child[i], &status, 0) == child[i] && WIFEXITED(status) &&
                   !WEXITSTATUS(status));
        }
        assert(!bc_call(fd, NULL, &b) && b.notifications >= before + 8);
        printf("round=%d notifications=%" PRIu64 " failures=%" PRIu64
               " final_seq=%u ninth=ENOSPC\n",
               round + 1, b.notifications - before, b.failures - failures, seq);
        fflush(stdout);
    }

    return bc_disconnect(fd) < 0;
}
