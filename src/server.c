#include "service.h"
#include <errno.h>
#include <signal.h>
#include <stdio.h>
#include <sys/dispatch.h>
#include <sys/neutrino.h>
#include <sys/iomsg.h>

#define TICK _PULSE_CODE_MINAVAIL
static bc_engine engine;
static bc_reply reply = {.version = VERSION};

/* Each registered event is bound to a kernel connection, never to a PID alone. */
typedef struct {
    rcvid_t id;
    int scoid;
    struct sigevent event;
} subscriber;

static subscriber listeners[8];

static int subscribe(rcvid_t id, int scoid, struct sigevent event)
{
    subscriber *free_slot = NULL;

    for (unsigned i = 0; i < 8; i++) {
        subscriber *p = &listeners[i];
        if (p->id && p->scoid == scoid) {
            free_slot = p;
            break;
        }
        if (!p->id)
            free_slot = p;
    }

    if (!free_slot)
        return -1;

    *free_slot = (subscriber){id, scoid, event};
    return 0;
}

static void notify(void)
{
    for (unsigned i = 0; i < 8; i++) {
        subscriber *p = &listeners[i];
        if (!p->id)
            continue;
        if (MsgDeliverEvent(p->id, &p->event) == 0)
            ++reply.notifications;
        else {
            ++reply.failures;
            if (errno != EAGAIN)
                p->id = 0;
        }
    }
}

/* Compare by identity, never rank. A replacement sample is not an expiry. */
static int refresh(int64_t now, int tick)
{
    static bc_snapshot next;
    const bc_snapshot *prev = &reply.state;
    if (bc_evaluate(&engine, now, &next) != ACCEPTED)
        return -1;

    int changed = prev->degraded != next.degraded || prev->count != next.count ||
                  prev->length != next.length || prev->half_width != next.half_width;

    for (unsigned i = 0; i < next.count; i++) {
        const bc_view *v = &next.views[i];
        for (unsigned j = 0; j < prev->count; j++) {
            const bc_view *old = &prev->views[j];
            if (old->object != v->object)
                continue;
            changed |= old->usable != v->usable || old->reasons != v->reasons;
            unsigned lost = old->usable & ~v->usable;
            for (unsigned k = 0; k < BC_SOURCES; k++) {
                if (!(lost & (1u << k)))
                    continue;
                const bc_disk *d = &old->disks[k];
                if (d->sequence != v->disks[k].sequence)
                    continue;
                int64_t delta = now - prev->now_ms - d->remaining_ms;
#ifdef BC_REACTION
                if (v->object == 1 && k == LIDAR) {
                    reply.detected_ms = now;
                    reply.detected_sequence = d->sequence;
                    reply.detected_on_tick = tick;
                }
#endif
                ++reply.expirations;
                if (tick)
                    ++reply.idle_expiries;
                if (delta > 20)
                    ++reply.late;
                if (delta > 0 && (uint64_t)delta > reply.worst_ms)
                    reply.worst_ms = delta;
            }
            break;
        }
    }

    reply.state = next;
    if (changed || (tick && reply.pulses % 5 == 0))
        notify();
    return 0;
}

static int serve(int chid)
{
    int64_t previous = bc_now();
    if (previous < 0)
        return -1;

    for (;;) {
        union {
            struct _pulse pulse;
            bc_request req;
        } msg = {0};
        struct _msg_info info;
        rcvid_t id = MsgReceive(chid, &msg, sizeof msg, &info);
        if (id == -1) {
            if (errno == EINTR)
                continue;
            return -1;
        }
        int64_t now = bc_now();
        if (now < 0)
            return -1;
        if (!id) {
            if (msg.pulse.code == _PULSE_CODE_DISCONNECT) {
                for (unsigned i = 0; i < 8; i++)
                    if (listeners[i].scoid == msg.pulse.scoid)
                        listeners[i].id = 0;
                ConnectDetach(msg.pulse.scoid);
            }
            if (msg.pulse.code == TICK) {
                uint64_t gap = (uint64_t)(now - previous);
                if (gap > reply.longest_gap_ms)
                    reply.longest_gap_ms = gap;
                previous = now;
                ++reply.pulses;
                if (refresh(now, 1) < 0)
                    return -1;
            }
            continue;
        }
        if (msg.req.type == _IO_CONNECT) {
            MsgReply(id, EOK, NULL, 0);
            continue;
        }
        if (msg.req.type < BC_PUT || msg.req.type > BC_CONFIG) {
            MsgError(id, ENOSYS);
            continue;
        }
        if (info.srcmsglen != sizeof(bc_request) || info.msglen != sizeof(bc_request) ||
            info.dstmsglen != sizeof reply || msg.req.version != VERSION) {
            MsgError(id, EINVAL);
            continue;
        }
        bc_report *r = &msg.req.report;
        reply.result = ACCEPTED;
        switch (msg.req.type) {
        case BC_PUT:
            reply.result = bc_ingest(&engine, r, now);
            break;
        case BC_RETIRE:
            reply.result = bc_retire(&engine, r->object, now);
            break;
        case BC_CONFIG:
            reply.result = bc_configure(&engine, r->x, r->y);
            break;
        case BC_SUBSCRIBE:
            if (subscribe(id, info.scoid, msg.req.event) < 0) {
                MsgError(id, ENOSPC);
                continue;
            }
            break;
        }
        if (refresh(now, 0) < 0)
            return -1;
        MsgReply(id, EOK, &reply, sizeof reply);
    }
}

int main(void)
{
    name_attach_t *name = name_attach(NULL, SERVICE, 0);
    if (!name) {
        perror("name_attach");
        return 1;

    }

    int coid = ConnectAttach(0, 0, name->chid, _NTO_SIDE_CHANNEL, 0);
    if (coid == -1) {
        perror("ConnectAttach");
        return 1;

    }

    struct sigevent event;
    SIGEV_PULSE_INIT(&event, coid, SIGEV_PULSE_PRIO_INHERIT, TICK, 0);
    timer_t timer;
    struct itimerspec period = {{0, 20000000}, {0, 20000000}};
    if (timer_create(CLOCK_MONOTONIC, &event, &timer) == -1 ||
        timer_settime(timer, 0, &period, NULL) == -1) {
        perror("monotonic timer");
        return 1;

    }

    fprintf(stderr, "%s ready, 20 ms pulse interval\n", SERVICE);
    serve(name->chid);
    perror("service stopped");
    timer_delete(timer);
    ConnectDetach(coid);
    name_detach(name, 0);
    return 1;
}
