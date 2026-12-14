#include "service.h"
#include <sys/dispatch.h>
#include <sys/neutrino.h>
#include <errno.h>
#include <string.h>

int bc_connect(void)
{
    return name_open(SERVICE, 0);
}

int bc_disconnect(int coid)
{
    return name_close(coid);
}

static int exchange(int coid, uint16_t op, const bc_report *report,
                    const struct sigevent *event, bc_reply *reply)
{
    bc_request request = {.type = op, .version = VERSION};
    if (report)
        request.report = *report;
    if (event)
        request.event = *event;
    memset(reply, 0, sizeof *reply);
    reply->state.degraded = 1;
    uint64_t timeout = 500000000;
    if (TimerTimeout(CLOCK_MONOTONIC, _NTO_TIMEOUT_SEND | _NTO_TIMEOUT_REPLY, NULL, &timeout,
                     NULL) == -1)
        return -1;
    if (MsgSend(coid, &request, sizeof request, reply, sizeof *reply) == -1)
        return -1;
    if (reply->version != VERSION || reply->result > GAP || reply->state.count > BC_TRACKS) {
        errno = EPROTO;
        return -1;

    }

    return 0;
}

int bc_call(int coid, const bc_report *report, bc_reply *reply)
{
    return exchange(coid, report ? BC_PUT : BC_READ, report, NULL, reply);
}

int bc_subscribe(int fd, struct sigevent *event, bc_reply *reply)
{
    return exchange(fd, BC_SUBSCRIBE, NULL, event, reply);
}

int bc_set_corridor(int fd, double length, double half_width, bc_reply *reply)
{
    bc_report r = {.x = length, .y = half_width};
    return exchange(fd, BC_CONFIG, &r, NULL, reply);
}

int bc_release(int coid, uint32_t object, bc_reply *reply)
{
    bc_report r = {.object = object};
    return exchange(coid, BC_RETIRE, &r, NULL, reply);
}
