/* One registered wake, then a fresh snapshot. Run against an empty daemon. */
#include "service.h"
#include <assert.h>
#include <errno.h>
#include <stdio.h>
#include <sys/neutrino.h>

int main(int argc, char **argv)
{
    (void)argv;
    int fd = bc_connect(), chid = ChannelCreate(_NTO_CHF_PRIVATE);
    int coid = ConnectAttach(0, 0, chid, _NTO_SIDE_CHANNEL, 0);
    assert(fd >= 0 && chid >= 0 && coid >= 0);
    struct sigevent event;
    SIGEV_PULSE_INIT(&event, coid, SIGEV_PULSE_PRIO_INHERIT, _PULSE_CODE_MINAVAIL, 77);
    bc_reply b;
    assert(!MsgRegisterEvent(&event, fd));
    if (argc == 1)
        assert(!bc_subscribe(fd, &event, &b));
    bc_report r = {.object = 42,
                   .expected = 1,
                   .source = LIDAR,
                   .sequence = 1,
                   .capture_ms = bc_now(),
                   .confidence = 1,
                   .x = 9};
    assert(!bc_call(fd, &r, &b) && b.result == ACCEPTED && b.state.count == 1);
    struct _pulse pulse;
    uint64_t timeout = 500000000;
    assert(!TimerTimeout(CLOCK_MONOTONIC, _NTO_TIMEOUT_RECEIVE, NULL, &timeout, NULL));
    int result = MsgReceivePulse(chid, &pulse, sizeof pulse, NULL);
    if (argc == 1) {
        assert(!result && pulse.value.sival_int == 77);
        assert(!bc_call(fd, NULL, &b) && b.state.count == 1 && b.state.views[0].object == 42);
        printf("wake=77 object=42 usable=%u\n", b.state.views[0].usable);
    } else {
        assert(result == -1 && errno == ETIMEDOUT);
        puts("timeout without subscription");
    }

    assert(!MsgUnregisterEvent(&event) && !bc_disconnect(fd));
    assert(!ConnectDetach(coid) && !ChannelDestroy(chid));
    return 0;
}
