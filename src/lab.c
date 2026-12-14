/* Deterministic event-time replay. Input coordinates are never supplied to
   the predictor before the simulated transport delivers them. */
#include "blindclock.h"
#include <stdio.h>
#include <stdlib.h>
#include <math.h>
#include <inttypes.h>

#define N 4096

typedef struct {
    double x, y;
} point;

static point data[N];

static double distance(point a, point b)
{
    return hypot(a.x - b.x, a.y - b.y);
}

static void compare(int count, int lag, int clock, int outage, int city)
{
    bc_engine engine = {0};
    bc_snapshot s;
    int misses[3] = {0}, used[3] = {0}, outside = 0, n = 0;
    int paired = 0, fixed_miss = 0, bounded_miss = 0;
    double radii = 0;
    int step = city ? 100 : 50, delay = lag / step;
    int last = 0;
    point v = {0};
    printf("{\"lag\":%d,\"clock\":%d,\"outage\":%d,\"frames\":[", lag, clock, outage);

    for (int i = delay + 3; i < count; i++) {
        int t = i * step, j = i - delay;
        int64_t now = 10000 + t;
        int lost = city ? (t % 5000 >= 1600 && t % 5000 < 1600 + outage)
                        : (t >= 1600 && t < 1600 + outage);
        if (!lost || !last) {
            last = j;
            double dt = 3 * step * .001;
            v = (point){(data[j].x - data[j - 3].x) / dt, (data[j].y - data[j - 3].y) / dt};
            bc_report r = {.object = 17,
                           .source = ROADSIDE,
                           .expected = 8,
                           .sequence = j,
                           .capture_ms = now - lag + clock,
                           .error_ms = clock,
                           .x = data[j].x,
                           .y = data[j].y,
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
        if (bc_evaluate(&engine, now, &s) != ACCEPTED)
            exit(4);
        bc_disk d = s.views[0].disks[ROADSIDE];
        double age = fmax(0, ((i - last) * step - clock) * .001);
        point cv = {data[last].x + age * v.x, data[last].y + age * v.y};
        double err[] = {distance(data[i], data[last]), distance(data[i], cv),
                        distance(data[i], (point){d.x, d.y})};
        int active[] = {1, age <= .5, d.remaining_ms > 0};
        for (int k = 0; k < 3; k++) {
            used[k] += active[k];
            misses[k] += active[k] && err[k] > 2;
        }
        if (active[1] && active[2]) {
            paired++;
            fixed_miss += err[1] > 2;
            bounded_miss += err[2] > 2;
        }
        outside += err[2] > d.radius + 1e-8;
        radii += d.radius;
        if (!city) {
            if (n)
                putchar(',');
            printf("[%d,%.3f,%.3f,%.3f,%.3f,%.3f,%" PRId64 ",%" PRId64 ",%d,%u,%d]", t,
                   data[i].y, data[last].y, cv.y, d.y, d.radius, d.remaining_ms, d.sync_gain_ms,
                   s.views[0].entry_ms, s.views[0].reasons, (i - last) * step);
        }
        n++;
    }

    printf("],\"n\":%d,\"outside\":%d,\"meanRadius\":%.4f,\"used\":[%d,%d,%d],"
           "\"paired\":[%d,%d,%d],\"miss\":[%d,%d,%d]}\n",
           n, outside, radii / n, used[0], used[1], used[2], paired, fixed_miss, bounded_miss,
           misses[0], misses[1], misses[2]);
}

int main(int argc, char **argv)
{
    int count = 0;
    if (argc == 2) {
        FILE *in = fopen(argv[1], "r");
        if (!in)
            return 2;
        int frame;
        while (count < N &&
               fscanf(in, "%d,%lf,%lf", &frame, &data[count].x, &data[count].y) == 3) {
            if (frame != 2225 + count)
                return 2;
            data[count].x = (data[count].x - 2230779.064) * .3048;
            data[count].y = (data[count].y - 1376670.977) * .3048;
            count++;
        }
        fclose(in);
        if (count != 1156)
            return 2;

    } else {
        for (int i = 0; i <= 100; i++) {
            double t = i * .05, brake = fmin(1, fmax(0, t - 1.6));
            data[count++] =
                (point){12, 10 - 5 * t + 1.5 * brake * brake + 3 * fmax(0, t - 2.6)};
        }
    }

    int lag, clock, outage;

    while (scanf("%d %d %d", &lag, &clock, &outage) == 3) {
        if (lag < 0 || lag > 1000 || lag % 100 || clock < 0 || clock > 500 || outage < 0 ||
            outage > 2500)
            return 2;
        compare(count, lag, clock, outage, argc == 2);
        fflush(stdout);
    }

    return 0;
}
