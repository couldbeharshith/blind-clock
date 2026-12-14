/* A repeatable full-table READ workload. Includes client, IPC and service. */
#include "service.h"
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <sched.h>
#include <string.h>

#define SAMPLES 2000
#define WARMUP 100
static uint64_t samples[SAMPLES];

static uint64_t nano(void)
{
    struct timespec ts;
    if (clock_gettime(CLOCK_MONOTONIC, &ts) < 0) {
        perror("clock");
        exit(1);
    }

    return (uint64_t)ts.tv_sec * 1000000000 + ts.tv_nsec;
}

static int compare(const void *a, const void *b)
{
    uint64_t x = *(const uint64_t *)a, y = *(const uint64_t *)b;
    return (x > y) - (x < y);
}

int main(int argc, char **argv)
{
    struct sched_param param = {0};
    if (sched_getparam(0, &param) < 0)
        return 1;
    if (argc > 1 && !strcmp(argv[1], "--worker")) {
        /* Bounded, same-priority CPU competitor on the one-vCPU guest. */
        uint64_t end = nano() + UINT64_C(30000000000);
        volatile uint32_t value = 42;
        while (nano() < end)
            for (int i = 0; i < 10000; i++)
                value = value * 1664525u + 1013904223u;
        return 0;

    }

    if (argc > 1) {
        if (strcmp(argv[1], "--priority"))
            return 2;
        param.sched_priority++;
        if (sched_setparam(0, &param) < 0) {
            perror("sched_setparam");
            return 1;
        }
    }

    if (sched_getparam(0, &param) < 0)
        return 1;

    printf("client priority=%d policy=%d\n", param.sched_priority, sched_getscheduler(0));
    int fd = bc_connect();
    bc_reply reply;
    if (fd < 0 || bc_call(fd, NULL, &reply) < 0 || reply.state.count) {
        fprintf(stderr, "Start an empty daemon for the latency test\n");
        return 1;

    }

    for (unsigned i = 1; i <= BC_TRACKS; i++) {
        for (unsigned j = 0; j < BC_SOURCES; j++) {
            bc_report r = {.object = i,
                           .source = j,
                           .sequence = 1,
                           .expected = 15,
                           .capture_ms = bc_now(),
                           .x = 3 * (i % 8),
                           .y = 6,
                           .position_error = .5,
                           .confidence = .95};
            if (bc_call(fd, &r, &reply) < 0 || reply.result != ACCEPTED)
                return 1;
        }
    }

    unsigned over = 0;

    for (int i = -WARMUP; i < SAMPLES; i++) {
        uint64_t start = nano();
        int status = bc_call(fd, NULL, &reply);
        uint64_t span = nano() - start;
        if (status < 0 || reply.state.count != BC_TRACKS)
            return 1;
        if (i >= 0) {
            samples[i] = span;
            over += span >= 20000000;
        }
    }

    qsort(samples, SAMPLES, sizeof samples[0], compare);
    printf("READ n=%d tracks=%d sources=%d ns p50=%" PRIu64 " p99=%" PRIu64 " max=%" PRIu64
           " at_least_20ms=%u\n",
           SAMPLES, BC_TRACKS, BC_SOURCES, samples[SAMPLES / 2 - 1],
           samples[SAMPLES * 99 / 100 - 1], samples[SAMPLES - 1], over);
    printf("Daemon counters: pulses=%" PRIu64 " max_gap_ms=%" PRIu64 "\n", reply.pulses,
           reply.longest_gap_ms);
    return bc_disconnect(fd) < 0;
}
