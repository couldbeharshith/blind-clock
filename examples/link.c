/* Trusted host stream on stdin. Only a fresh READ can confirm end-of-stream expiry. */
#include "service.h"
#include <assert.h>
#include <inttypes.h>
#include <stdio.h>
#include <string.h>
#include <sys/neutrino.h>

int main(void)
{
    int fd = bc_connect(), chid = ChannelCreate(_NTO_CHF_PRIVATE);
    int coid = ConnectAttach(0, 0, chid, _NTO_SIDE_CHANNEL, 0);
    assert(fd >= 0 && chid >= 0 && coid >= 0);
    struct sigevent ev;
    SIGEV_PULSE_INIT(&ev, coid, SIGEV_PULSE_PRIO_INHERIT, _PULSE_CODE_MINAVAIL, 77);
    bc_reply b;
    assert(!MsgRegisterEvent(&ev, fd) && !bc_subscribe(fd, &ev, &b) && !b.state.count);
    setvbuf(stdout, NULL, _IOLBF, 0);
    puts("ready");
    unsigned seq = 0;
    int64_t deadline = 0;
    char line[512];

    while (fgets(line, sizeof line, stdin)) {
        if (!strcmp(line, "clock\n")) {
            printf("clock %" PRId64 "\n", bc_now());
            continue;
        }
        if (!strcmp(line, "end\n"))
            break;
        bc_report r = {.object = 352,
                       .source = ROADSIDE,
                       .expected = 8,
                       .sequence = ++seq,
                       .position_error = .25,
                       .velocity_error = 1,
                       .acceleration = 4,
                       .confidence = 1};
        assert(sscanf(line, "put %" SCNd64 " %" SCNd64 " %lf %lf %lf %lf", &r.capture_ms,
                      &r.error_ms, &r.x, &r.y, &r.vx, &r.vy) == 6);
        assert(!bc_call(fd, &r, &b) && b.result == ACCEPTED);
        const bc_disk *d = &b.state.views[0].disks[ROADSIDE];
        deadline = b.state.now_ms + d->remaining_ms;
        printf("put %u %" PRId64 " %" PRId64 " %" PRId64 " %" PRId64 " %" PRId64 " %u\n", seq,
               b.state.now_ms, d->age_min, d->age_max, d->remaining_ms, d->sync_gain_ms,
               d->reasons);
    }

    assert(seq && !strcmp(line, "end\n"));

    for (;;) {
        uint64_t timeout = 1200000000;
        struct _pulse pulse;
        assert(!TimerTimeout(CLOCK_MONOTONIC, _NTO_TIMEOUT_RECEIVE, NULL, &timeout, NULL));
        assert(!MsgReceivePulse(chid, &pulse, sizeof pulse, NULL) &&
               pulse.value.sival_int == 77);
        assert(!bc_call(fd, NULL, &b));
        int64_t done = bc_now();
        const bc_view *v = &b.state.views[0];
        const bc_disk *d = &v->disks[ROADSIDE];
        assert(v->object == 352 && v->observed == 8 && d->sequence == seq && !b.failures);
        if (v->usable)
            continue;
        assert(b.state.degraded && (d->reasons & EXPIRED) && d->radius > 0);
        printf("end %" PRId64 " %" PRId64 " %" PRId64 " %u %u %.6f %.6f %.6f\n", deadline,
               b.state.now_ms, done, v->observed, d->reasons, d->x, d->y, d->radius);
        break;

    }

    assert(!bc_disconnect(fd) && !MsgUnregisterEvent(&ev));
    assert(!ConnectDetach(coid) && !ChannelDestroy(chid));
}
