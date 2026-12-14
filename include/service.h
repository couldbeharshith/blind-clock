#ifndef BLINDCLOCK_SERVICE_H
#define BLINDCLOCK_SERVICE_H
#include "blindclock.h"
#include <time.h>
#include <signal.h>
#ifdef BC_REACTION
/* Isolated measurement ABI. Never mix with deployed clients. */
#define SERVICE "blindclock.reaction.v1"
#define VERSION 101
#else
#define SERVICE "blindclock.v2"
#define VERSION 2
#endif
enum bc_operation { BC_PUT = 0x5101, BC_READ, BC_RETIRE, BC_SUBSCRIBE, BC_CONFIG };

typedef struct {
    uint16_t type, version;
    bc_report report;
    struct sigevent event;
} bc_request;

typedef struct {
    uint32_t result, version;
    uint64_t pulses, longest_gap_ms, idle_expiries;
    uint64_t notifications, failures, expirations, late, worst_ms;
#ifdef BC_REACTION
    int64_t detected_ms;
    uint32_t detected_sequence, detected_on_tick;
#endif
    bc_snapshot state;
} bc_reply;

static inline int64_t bc_now(void)
{
    struct timespec t;
    if (clock_gettime(CLOCK_MONOTONIC, &t) == -1)
        return -1;

    return (int64_t)t.tv_sec * 1000 + t.tv_nsec / 1000000;
}

/* Local QNX channel only. One connection per client thread. */
int bc_connect(void);
int bc_call(int coid, const bc_report *put_or_null, bc_reply *reply);
int bc_release(int coid, uint32_t object, bc_reply *reply);
int bc_subscribe(int coid, struct sigevent *registered_event, bc_reply *reply);
int bc_set_corridor(int coid, double length, double half_width, bc_reply *reply);
int bc_disconnect(int coid);
#endif
