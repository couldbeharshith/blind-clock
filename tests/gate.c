/* BC-GATE-1. The engine sees only past observations. Python labels raw future points. */
#include "blindclock.h"
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <string.h>

typedef struct {
    double x, y;
} point;

typedef struct {
    unsigned id;
    point p[50];
} track;

static track group[BC_TRACKS];

/* Parametric intersection of a moving point with the two closed coordinate slabs. */
static int clip(double x, double v, double min, double max, double *enter, double *leave)
{
    if (!v)
        return x >= min && x <= max;

    double a = (min - x) / v, b = (max - x) / v;
    *enter = fmax(*enter, fmin(a, b));
    *leave = fmin(*leave, fmax(a, b));
    return *enter <= *leave;
}

static int velocity(const bc_report *r, int now)
{
#ifndef BC_PERSISTENT
    if (now - r->capture_ms - 100 >= 750)
        return -1;
#endif
    double age = (now - r->capture_ms) / 1000., enter = 0, leave = 2;
    if (!clip(r->x + age * r->vx, r->vx, 0, 20, &enter, &leave) ||
        !clip(r->y + age * r->vy, r->vy, -1.75, 1.75, &enter, &leave))
        return -1;

    return enter >= 2 ? 1950 : 50 * (int)(enter * 20);
}

static void run(int block, unsigned n)
{
    bc_engine e = {0};
    bc_report reports[BC_TRACKS] = {0};

    for (int t = 4; t < 30; t++) {
        int now = 10000 + t * 100;
        if (t <= 12)
            for (unsigned i = 0; i < n; i++) {
                const point a = group[i].p[t - 1], b = group[i].p[t - 4];
                reports[i] = (bc_report){.object = group[i].id,
                                         .expected = 8,
                                         .source = ROADSIDE,
                                         .sequence = t - 3,
                                         .capture_ms = now - 100,
                                         .error_ms = 50,
                                         .confidence = 1,
                                         .x = a.x,
                                         .y = a.y,
                                         .vx = (a.x - b.x) / .3,
                                         .vy = (a.y - b.y) / .3,
                                         .position_error = .25,
                                         .velocity_error = 1,
                                         .acceleration = 4};
                assert(bc_ingest(&e, &reports[i], now) == ACCEPTED);
            }
        if (t < 10)
            continue;
        bc_snapshot s;
        assert(bc_evaluate(&e, now, &s) == ACCEPTED && s.count == n);
        for (unsigned j = 0; j < n; j++) {
            const bc_view *v = &s.views[j];
            unsigned i = 0;
            while (i < n && reports[i].object != v->object)
                i++;
            assert(i < n);
            printf("%d,%u,%d,%d,%d,%d\n", block, v->object, t, v->entry_ms,
                   v->usable ? v->entry_ms : -1, velocity(&reports[i], now));
        }
    }
}

int main(void)
{
    int block = -1, b;
    unsigned id, n = 0;
    FILE *f = fopen("gate.csv", "r");
    assert(f);
    puts("block,id,t,retain,drop,velocity");

    while (fscanf(f, "%d,%u", &b, &id) == 2) {
        if (n && (b != block || n == BC_TRACKS)) {
            run(block, n);
            n = 0;
        }
        block = b;
        group[n].id = id;
        for (int j = 0; j < 50; j++)
            assert(fscanf(f, ",%lf,%lf", &group[n].p[j].x, &group[n].p[j].y) == 2);
        n++;
    }

    assert(feof(f) && n);
    run(block, n);
    return fclose(f) != 0;
}
