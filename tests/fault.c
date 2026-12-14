/* Separate producer exits without disconnect. No reads during the outage. */
#include "service.h"
#include <assert.h>
#include <inttypes.h>
#include <process.h>
#include <stdio.h>
#include <sys/wait.h>
#include <unistd.h>

static bc_report sample(unsigned seq)
{
    return (bc_report){.object = 42,
                       .expected = 1,
                       .source = LIDAR,
                       .sequence = seq,
                       .confidence = 1,
                       .capture_ms = bc_now(),
                       .x = 9};
}

int main(int argc, char **argv)
{
    bc_reply a, b;
    int fd = bc_connect();
    assert(fd >= 0);
    if (argc > 1) {
        bc_report r = sample(1);
        assert(!bc_call(fd, &r, &a) && !a.state.degraded);
        _exit(0);
    }

    assert(!bc_call(fd, NULL, &a) && !a.state.count);
    pid_t child = spawnl(P_NOWAIT, argv[0], argv[0], "producer", (char *)NULL);
    int status;
    assert(child > 0 && waitpid(child, &status, 0) == child);
    assert(WIFEXITED(status) && !WEXITSTATUS(status));
    struct timespec nap = {0, 400000000};
    assert(!nanosleep(&nap, NULL));
    assert(!bc_call(fd, NULL, &b) && b.state.degraded && b.state.count == 1);
    assert(b.idle_expiries == a.idle_expiries + 1 && !b.state.views[0].usable);
    assert(b.state.possible[8] && b.state.unknown[8] == UINT32_MAX);
    bc_report r = sample(2);
    assert(!bc_call(fd, &r, &a) && !a.state.degraded);
    printf("PASS producer exit, idle expiry, retained occupancy, recovery. pulses=%" PRIu64
           " longest_gap_ms=%" PRIu64 "\n",
           b.pulses, b.longest_gap_ms);
    return bc_disconnect(fd) < 0;
}
