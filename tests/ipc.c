#include "service.h"
#include <assert.h>
#include <errno.h>
#include <stdio.h>
#include <sys/neutrino.h>

int main(void)
{
    int fd = bc_connect();
    assert(fd >= 0);
    bc_reply a, b;
    bc_request req = {.type = BC_READ, .version = VERSION + 1};
    assert(MsgSend(fd, &req, sizeof req, &a, sizeof a) == -1 && errno == EINVAL);
    req.version = VERSION;
    assert(MsgSend(fd, &req, sizeof req - 1, &a, sizeof a) == -1 && errno == EINVAL);
    assert(MsgSend(fd, &req, sizeof req, &a, sizeof a - 1) == -1 && errno == EINVAL);
    assert(bc_call(fd, NULL, &a) == 0 && !a.state.count && a.state.degraded);
    bc_report r = {.object = 7,
                   .expected = 8,
                   .source = ROADSIDE,
                   .sequence = 1,
                   .capture_ms = bc_now(),
                   .x = 5,
                   .confidence = 1};
    assert(bc_call(fd, &r, &a) == 0 && a.result == ACCEPTED && !a.state.degraded);
    struct timespec wait = {1, 100000000};
    assert(nanosleep(&wait, NULL) == 0);
    assert(bc_call(fd, NULL, &b) == 0 && b.state.degraded);
    assert(b.pulses > a.pulses && b.idle_expiries > a.idle_expiries);
    assert(b.state.views[0].reasons & SILENT);
    assert(bc_call(fd, &r, &b) == 0 && b.result == DUPLICATE && !b.state.views[0].usable);
    assert(bc_release(fd, 7, &b) == 0 && b.result == ACCEPTED && !b.state.count &&
           b.state.degraded);
    assert(bc_set_corridor(fd, 0, 0, &b) == 0 && b.result == INVALID && b.state.length == 20);
    int chid = ChannelCreate(_NTO_CHF_PRIVATE);
    int coid = ConnectAttach(0, 0, chid, _NTO_SIDE_CHANNEL, 0);
    struct sigevent event;
    assert(chid >= 0 && coid >= 0);
    SIGEV_PULSE_INIT(&event, coid, SIGEV_PULSE_PRIO_INHERIT, _PULSE_CODE_MINAVAIL, 77);
    assert(MsgRegisterEvent(&event, fd) == 0);
    assert(bc_subscribe(fd, &event, &a) == 0);
    assert(bc_set_corridor(fd, 9, 1.75, &b) == 0 && b.result == ACCEPTED);
    assert(b.state.length == 9 && b.notifications > a.notifications && !b.failures);
    struct _pulse pulse;
    uint64_t timeout = 500000000;
    assert(TimerTimeout(CLOCK_MONOTONIC, _NTO_TIMEOUT_RECEIVE, NULL, &timeout, NULL) == 0);
    assert(MsgReceivePulse(chid, &pulse, sizeof pulse, NULL) == 0 &&
           pulse.value.sival_int == 77);
    assert(MsgUnregisterEvent(&event) == 0);
    assert(bc_disconnect(fd) == 0);
    assert(ConnectDetach(coid) == 0 && ChannelDestroy(chid) == 0);
    puts("PASS IPC: registered notification and corridor change");
    puts("PASS IPC: framing, pulses, autonomous expiry, duplicate rejection");
    return 0;
}
