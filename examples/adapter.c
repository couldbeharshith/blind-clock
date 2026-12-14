/* Replay trusted adapter data through the production QNX client or the host engine. */
#include "selection.h"
#include <inttypes.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#ifdef __QNXNTO__
#include "service.h"
#endif

static const char header[] =
    "at,id,source,expected,seq,age,bound,x,y,vx,vy,pos_err,vel_err,accel,confidence";

static int parse(char *line, double fields[15])
{
    char *end;

    for (int i = 0; i < 15; i++) {
        double v = strtod(line, &end);
        if (line == end || !isfinite(v) || fabs(v) > UINT32_MAX ||
            (i < 7 && (v != trunc(v) || (i != 5 && v < 0))))
            return 0;
        if (*end != (i == 14 ? '\0' : ','))
            return 0;
        fields[i] = v;
        line = end + 1;
    }

    return 1;
}

int main(int argc, char **argv)
{
    uint32_t watch = 0;
    int seen = 0;
    int64_t tail = 0;
    if (argc > 1) {
        char *end;
        unsigned long long id = strtoull(argv[1], &end, 10);
        if (argc > 3 || *end || !id || id > UINT32_MAX)
            return 2;
        if (argc == 3) {
            tail = strtoll(argv[2], &end, 10);
            if (*end || tail <= 0 || tail > 60000)
                return 2;
        }
        watch = (uint32_t)id;
    }

    char line[512];
    if (!fgets(line, sizeof line, stdin))
        return 2;

    line[strcspn(line, "\r\n")] = 0;
    if (strcmp(line, header)) {
        fprintf(stderr, "Expected %s\n", header);
        return 2;

    }
#ifdef __QNXNTO__
    int fd = bc_connect();
    if (fd < 0) {
        perror("bc_connect");
        return 1;

    }

    int64_t start = bc_now();
    if (start < 0)
        return 1;
    if (getenv("BC_TRACE_ORIGIN"))
        fprintf(stderr, "origin=%" PRId64 "\n", start);
#else
    bc_engine e = {0};
    int64_t start = 60000;
#endif
    int64_t previous = 0;
    unsigned rows = 0;
    if (watch)
        puts(
            "at,dispatch,id,source,seq,remaining,gain,usable,reasons,entry,possible8,unknown8,view_reasons,degraded");
    else
        puts("at,dispatch,id,source,seq,remaining,gain,usable,degraded,attention,earliest");

    for (;;) {
        int read_only = !fgets(line, sizeof line, stdin);
        if (read_only && (!tail || !rows || ferror(stdin)))
            break;
        double f[15];
        if (read_only) {
            previous += tail;
            tail = 0;
        } else {
            line[strcspn(line, "\r\n")] = 0;
            if (!parse(line, f) || f[0] < previous || f[0] > 3600000 || fabs(f[5]) > 60000 ||
                f[2] >= BC_SOURCES)
                goto invalid;
            previous = (int64_t)f[0];
        }
        int64_t at = start + previous;
        bc_report r = {0};
        if (!read_only)
            r = (bc_report){.object = f[1],
                            .source = f[2],
                            .expected = f[3],
                            .sequence = f[4],
                            .capture_ms = at - (int64_t)f[5],
                            .error_ms = f[6],
                            .x = f[7],
                            .y = f[8],
                            .vx = f[9],
                            .vy = f[10],
                            .position_error = f[11],
                            .velocity_error = f[12],
                            .acceleration = f[13],
                            .confidence = f[14]};
#ifdef __QNXNTO__
        struct timespec due = {at / 1000, (at % 1000) * 1000000};
        if (clock_nanosleep(CLOCK_MONOTONIC, TIMER_ABSTIME, &due, NULL))
            return 1;
        bc_reply b;
        if (bc_call(fd, read_only ? NULL : &r, &b) < 0) {
            perror("bc_call");
            return 1;
        }
        unsigned status = b.result;
        const bc_snapshot *s = &b.state;
#else
        unsigned status = read_only ? ACCEPTED : bc_ingest(&e, &r, at);
        bc_snapshot snapshot;
        if (bc_evaluate(&e, at, &snapshot) != ACCEPTED)
            return 1;
        const bc_snapshot *s = &snapshot;
#endif
        if (status != ACCEPTED && status != GAP)
            goto invalid;
        if (watch) {
            for (unsigned i = 0; i < s->count; i++) {
                const bc_view *v = &s->views[i];
                if (v->object != watch)
                    continue;
                seen = 1;
                for (unsigned j = 0; j < BC_SOURCES; j++) {
                    const bc_disk *d = &v->disks[j];
                    if (!d->sequence)
                        continue;
                    printf("%" PRId64 ",%" PRId64 ",%u,%u,%u,%" PRId64 ",%" PRId64
                           ",%u,%u,%d,%u,%u,%u,%u\n",
                           previous, s->now_ms - start, watch, j, d->sequence, d->remaining_ms,
                           d->sync_gain_ms, v->usable, d->reasons, v->entry_ms, s->possible[8],
                           s->unknown[8], v->reasons, s->degraded);
                }
            }
            ++rows;
            continue;
        }
        const bc_view *first = bc_earliest(s);
        for (unsigned i = 0; i < s->count; i++)
            if (s->views[i].object == r.object) {
                const bc_view *v = &s->views[i];
                const bc_disk *d = &v->disks[r.source];
                printf("%" PRId64 ",%" PRId64 ",%u,%u,%u,%" PRId64 ",%" PRId64 ",%u,%u,%u,%u\n",
                       previous, s->now_ms - start, r.object, r.source, r.sequence,
                       d->remaining_ms, d->sync_gain_ms, v->usable, s->degraded,
                       s->views[0].object, first ? first->object : 0);
            }
        ++rows;
    }
#ifdef __QNXNTO__
    if (bc_disconnect(fd) < 0)
        return 1;
#endif
    if (watch && !seen) {
        fprintf(stderr, "Object %u was never observed\n", watch);
        return 2;

    }

    return !rows || ferror(stdin) || fflush(stdout) == EOF;
invalid:
    fprintf(stderr, "Invalid or rejected input on line %u\n", rows + 2);
    return 2;
}
