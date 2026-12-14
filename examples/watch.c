/* Read-only integration example. Run in the same QNX guest as blindclockd. */
#include "service.h"
#include <inttypes.h>
#include <stdio.h>

int main(void)
{
    int fd = bc_connect();
    if (fd < 0) {
        perror("name_open");
        return 1;

    }

    struct timespec delay = {0, 100000000};

    for (int i = 0; i < 100; ++i) {
        bc_reply reply;
        if (bc_call(fd, NULL, &reply) < 0) {
            perror("snapshot unavailable, unknown");
            bc_disconnect(fd);
            return 1;
        }
        const bc_snapshot *s = &reply.state;
        printf("%" PRId64 " ms | ticks=%" PRIu64 " | %s | %u tracks", s->now_ms, reply.pulses,
               s->degraded ? "DEGRADED" : "CURRENT", s->count);
        if (s->count) {
            const bc_view *v = &s->views[0];
            printf(" | #%u priority=%u entry=%d ms usable=0x%x flags=0x%x", v->object,
                   v->priority, v->entry_ms, v->usable, v->reasons);
        }
        puts("");
        fflush(stdout);
        if (nanosleep(&delay, NULL) < 0) {
            perror("sleep");
            return 1;
        }
    }

    return bc_disconnect(fd) < 0;
}
