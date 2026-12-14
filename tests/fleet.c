/* One ten-second window per vehicle. Evaluate all methods on the same packet stream. */
#include "blindclock.h"
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define TRACKS 400
/* Isolate validity policy with identical centers and clock information. */
#define CUTS 41

typedef struct {
    unsigned n, issued, misses, escapes;
} audit_score;

static audit_score audit[TRACKS][CUTS + 1];
static int auditing, bound_ms = -1;

typedef struct {
    unsigned n, issued, miss, both, paired_miss, paired_bc;
    double distance;
} score;

enum { HOLD, CV, ACCEL, ORACLE, BOUNDED, METHODS };

static const char *methods[] = {"hold", "velocity", "acceleration", "exact_clock",
                                "blindclock"};
#include "trajectories.h"

static void run(int delay, int skew, int outage)
{
    score results[METHODS] = {0};
    unsigned outside = 0, live_outside = 0, comparable = 0, better = 0, worse = 0;

    for (int k = 0; k < TRACKS; k++) {
        bc_engine engine = {0};
        bc_snapshot s;
        const point *p = data[k];
        int last = 0, shared = 0, diff = 0;
        point v = {0}, a = {0};
        for (int i = 6 + delay / 100; i < FRAMES; i++) {
            int j = i - delay / 100, t = i * 100, now = 10000 + t;
            if (t % 5000 < 1600 || t % 5000 >= 1600 + outage) {
                last = j;
                v = (point){(p[j].x - p[j - 3].x) / .3, (p[j].y - p[j - 3].y) / .3};
                a = (point){(p[j].x - 2 * p[j - 3].x + p[j - 6].x) / .09,
                            (p[j].y - 2 * p[j - 3].y + p[j - 6].y) / .09};
                double scale = fmax(1, hypot(a.x, a.y) / 4);
                a.x /= scale;
                a.y /= scale;
                bc_report r = {.object = ids[k],
                               .source = ROADSIDE,
                               .expected = 8,
                               .sequence = j,
                               .capture_ms = now - delay + skew,
                               .error_ms = bound_ms < 0 ? abs(skew) : bound_ms,
                               .x = p[j].x,
                               .y = p[j].y,
                               .vx = v.x,
                               .vy = v.y,
                               .confidence = 1,
                               .position_error = .25,
                               .velocity_error = 1,
                               .acceleration = 4};
                enum bc_result result = bc_ingest(&engine, &r, now);
                if (result != ACCEPTED && result != GAP)
                    exit(3);
            }
            if (!last || bc_evaluate(&engine, now, &s) != ACCEPTED)
                exit(4);
            const bc_disk *d = &s.views[0].disks[ROADSIDE];
            double truth = (i - last) * .1, age = fmax(0, ((i - last) * 100 - skew) / 1000.);
            point q = p[last], cv = {q.x + v.x * age, q.y + v.y * age};
            point est[] = {q,
                           cv,
                           {cv.x + .5 * a.x * age * age, cv.y + .5 * a.y * age * age},
                           {q.x + v.x * truth, q.y + v.y * truth},
                           {d->x, d->y}};
            int active[] = {1, age <= .5, age <= .5, 1, d->remaining_ms > 0};
            double err[METHODS];
            for (int m = 0; m < METHODS; m++)
                err[m] = hypot(est[m].x - p[i].x, est[m].y - p[i].y);
            int escaped = err[BOUNDED] > d->radius + 1e-8;
            if (auditing) {
                int mid = (int)((d->age_min + d->age_max) / 2);
                for (int cut = 0; cut <= CUTS; cut++) {
                    audit_score *stat = &audit[k][cut];
                    ++stat->n;
                    if (cut == CUTS ? !active[BOUNDED] : mid > cut * 50)
                        continue;
                    ++stat->issued;
                    stat->misses += err[BOUNDED] > 2;
                    stat->escapes += escaped;
                }
                continue;
            }
            outside += escaped;
            live_outside += escaped && active[BOUNDED];
            for (int m = 0; m < METHODS; m++) {
                score *r = &results[m];
                ++r->n;
                if (!active[m])
                    continue;
                ++r->issued;
                r->distance += err[m];
                r->miss += err[m] > 2;
                if (active[BOUNDED]) {
                    ++r->both;
                    r->paired_miss += err[m] > 2;
                    r->paired_bc += err[BOUNDED] > 2;
                    if (m == CV) {
                        ++shared;
                        diff += (err[m] > 2) - (err[BOUNDED] > 2);
                    }
                }
            }
        }
        comparable += shared > 0;
        better += diff > 0;
        worse += diff < 0;
    }

    if (auditing)
        return;

    for (int m = 0; m < METHODS; m++) {
        const score *r = &results[m];
        printf("%d,%d,%d,%s,%u,%u,%u,%.4f,%u,%u,%u,%u,%u,%u,%u,%u\n", delay, skew, outage,
               methods[m], r->n, r->issued, r->miss, r->distance, r->both, r->paired_miss,
               r->paired_bc, outside, live_outside, comparable, better, worse);
    }
}

int main(int argc, char **argv)
{
    if (!read_data())
        return 2;
    if (argc == 2 && !strcmp(argv[1], "--audit"))
        auditing = 1;
    else if (argc != 1)
        return 1;
    if (auditing)
        puts("bound,vehicle,cutoff_ms,n,issued,miss,escapes");
    else
        puts(
            "delay,skew,outage,method,n,issued,miss,sum_m,paired,baseline_miss,bc_miss,outside,live_outside,comparable,bc_wins,bc_losses");
    int lag[] = {100, 400, 800}, skew[] = {-400, -100, 0, 100, 400};

    /* A constant bound covers all biases without knowing the injected magnitude. */
    for (int pass = 0; pass <= auditing; pass++) {
        bound_ms = pass ? 400 : -1;
        memset(audit, 0, sizeof audit);
        for (int i = 0; i < 3; i++)
            for (int j = 0; j < 5; j++)
                for (int k = 0; k < 3; k++)
                    run(lag[i], skew[j], 800 * k);
        if (auditing)
            for (int vehicle = 0; vehicle < TRACKS; vehicle++) {
                for (int cut = 0; cut <= CUTS; cut++) {
                    const audit_score *r = &audit[vehicle][cut];
                    printf("%d,%d,%d,%u,%u,%u,%u\n", bound_ms, ids[vehicle],
                           cut == CUTS ? -1 : cut * 50, r->n, r->issued, r->misses, r->escapes);
                }
            }
    }

    return 0;
}
