/* Independent registered subscriber for a custom trace. One terminal observation per sequence. */
#include "service.h"
#include <assert.h>
#include <errno.h>
#include <inttypes.h>
#include <stdio.h>
#include <sys/neutrino.h>
#include <unistd.h>

int main(void)
{
    int fd = bc_connect(), chid = ChannelCreate(_NTO_CHF_PRIVATE);
    int coid = ConnectAttach(0, 0, chid, _NTO_SIDE_CHANNEL, 0);
    assert(fd >= 0 && chid >= 0 && coid >= 0);
    struct sigevent ev;
    SIGEV_PULSE_INIT(&ev, coid, SIGEV_PULSE_PRIO_INHERIT, _PULSE_CODE_MINAVAIL, 77);
    bc_reply b;
    assert(!MsgRegisterEvent(&ev, fd) && !bc_subscribe(fd, &ev, &b) && !b.state.count);
    uint32_t ids[BC_TRACKS] = {0}, expired[BC_TRACKS][BC_SOURCES] = {{0}};
    puts("id,source,seq,receipt,wake,read,done,reasons,observed,usable,degraded,radius");
    FILE *ready = fopen("ready", "w");
    assert(ready && !fclose(ready));
    int64_t stop = 0;

    while (!stop || bc_now() < stop) {
        uint64_t timeout = 500000000;
        struct _pulse pulse;
        assert(!TimerTimeout(CLOCK_MONOTONIC, _NTO_TIMEOUT_RECEIVE, NULL, &timeout, NULL));
        assert(!MsgReceivePulse(chid, &pulse, sizeof pulse, NULL) &&
               pulse.value.sival_int == 77);
        int64_t wake = bc_now();
        assert(!bc_call(fd, NULL, &b) && !b.failures);
        int64_t done = bc_now();
        for (unsigned i = 0; i < b.state.count; i++) {
            const bc_view *v = &b.state.views[i];
            unsigned k = 0;
            while (k < BC_TRACKS && ids[k] && ids[k] != v->object)
                k++;
            assert(k < BC_TRACKS);
            ids[k] = v->object;
            for (unsigned j = 0; j < BC_SOURCES; j++) {
                const bc_disk *d = &v->disks[j];
                if (!d->sequence || !(d->reasons & EXPIRED) || expired[k][j] == d->sequence)
                    continue;
                expired[k][j] = d->sequence;
                printf("%u,%u,%u,%" PRId64 ",%" PRId64 ",%" PRId64 ",%" PRId64
                       ",%u,%u,%u,%u,%.9f\n",
                       v->object, j, d->sequence, b.state.now_ms - d->age_min + d->latency_min,
                       wake, b.state.now_ms, done, d->reasons, v->observed, v->usable,
                       b.state.degraded, d->radius);
            }
        }
        if (!stop && access("complete", F_OK) == 0)
            stop = done + 1100;
    }

    assert(!bc_disconnect(fd) && !MsgUnregisterEvent(&ev));
    assert(!ConnectDetach(coid) && !ChannelDestroy(chid));
    return 0;
}
