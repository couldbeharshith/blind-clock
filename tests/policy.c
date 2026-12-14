/* Same predictor, same information. Select cutoffs only on even-index windows. */
#include "blindclock.h"
#include "trajectories.h"
#include <assert.h>
#include <stdlib.h>
#include <string.h>

typedef struct {
    int n, issued, errors, escapes;
} counts;

enum { FIXED, SPEED, BOUNDED };

static counts curve[3][201][2];

static void trial(int k, int delay, int bias, int outage)
{
    bc_engine e = {0};
    bc_snapshot s;
    point *p = data[k];
    double speed = 0;

    for (int i = 6 + delay; i < FRAMES; i++) {
        int j = i - delay, now = 10000 + i * 100;
        if (i % 50 < 16 || i % 50 >= 16 + outage) {
            bc_report r = {.object = 1,
                           .sequence = j,
                           .source = ROADSIDE,
                           .expected = 8,
                           .capture_ms = now - delay * 100 + bias,
                           .error_ms = 400,
                           .confidence = 1,
                           .position_error = .25,
                           .velocity_error = 1,
                           .acceleration = 4,
                           .x = p[j].x,
                           .y = p[j].y,
                           .vx = (p[j].x - p[j - 3].x) / .3,
                           .vy = (p[j].y - p[j - 3].y) / .3};
            speed = hypot(r.vx, r.vy);
            int result = bc_ingest(&e, &r, now);
            assert(result == ACCEPTED || result == GAP);
        }
        assert(bc_evaluate(&e, now, &s) == ACCEPTED);
        bc_disk d = s.views[0].disks[ROADSIDE];
        double error = hypot(p[i].x - d.x, p[i].y - d.y);
        double age = (d.age_min + d.age_max) / 2.;
        for (int rule = 0; rule <= BOUNDED; rule++) {
            for (int cut = 0; cut <= (rule == BOUNDED ? 0 : 200); cut++) {
                counts *c = &curve[rule][cut][k % 2];
                c->n++;
                /* Maximum projected travel in 5 cm increments, or age in 10 ms. */
                if (rule == FIXED   ? age > cut * 10
                    : rule == SPEED ? speed * age > cut * 50
                                    : !d.remaining_ms)
                    continue;
                c->issued++;
                c->errors += error > 2;
                c->escapes += error > d.radius + 1e-8;
            }
        }
    }
}

int main(int argc, char **argv)
{
    assert(argc == 1 || (argc == 2 && !strcmp(argv[1], "--transfer")));
    assert(read_data());
    int delays[] = {1, 4, 8}, biases[] = {-400, -100, 0, 100, 400};

    for (int k = 0; k < TRACKS; k++)
        for (int i = 0; i < 3; i++)
            for (int j = 0; j < 5; j++)
                for (int out = 0; out <= 16; out += 8)
                    trial(k, delays[i], biases[j], out);
    int target = curve[BOUNDED][0][0].issued;
    puts("rule,cut,train_issued,test_n,test_issued,errors,escapes");

    for (int rule = 0; rule <= BOUNDED; rule++) {
        int best = 0;
        for (int i = 1; i <= (rule == BOUNDED ? 0 : 200); i++)
            if (abs(curve[rule][i][0].issued - target) <
                abs(curve[rule][best][0].issued - target))
                best = i;
        if (argc == 2)
            best = rule == FIXED ? 20 : rule == SPEED ? 1 : 0;
        counts *c = curve[rule][best];
        assert(c[1].n == 807000);
        printf("%s,%d,%d,%d,%d,%d,%d\n",
               rule == FIXED   ? "ms"
               : rule == SPEED ? "cm"
                               : "blindclock",
               best * (rule == FIXED ? 10 : 5), c[0].issued, c[1].n, c[1].issued, c[1].errors,
               c[1].escapes);
    }
}
