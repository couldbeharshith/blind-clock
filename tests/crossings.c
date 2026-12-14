/* Virtual junctions built from measured displacements. Labels use raw points only. */
#include "blindclock.h"
#include "trajectories.h"
#include <assert.h>

enum { HOLD, DROP, RETAIN, RULES };

typedef struct {
    int events, missed, lead, negatives, false_ticks, ranked, correct, degraded, ticks;
} score;

static score results[RULES];
#ifdef BC_QUEUE
#include "queue.h"
#endif

static int inside(point p)
{
    return p.x >= 0 && p.x <= 20 && fabs(p.y) <= 1.75;
}

static void scene(int start, int loss)
{
    bc_engine e = {0};
    unsigned seq[4][BC_SOURCES] = {{0}};
    point truth[4][FRAMES];
    int first[4], warned[RULES][4] = {{0}};

    for (int k = 0; k < 4; k++) {
        first[k] = FRAMES;
        for (int i = 0; i < FRAMES; i++) {
            point p = data[start + k][i];
            p.x += k == 3 ? 23 : 5 + k * 5;
            p.y -= 25 + 10 * (k % 3);
            truth[k][i] = p;
            if (inside(p) && first[k] == FRAMES)
                first[k] = i;
        }
    }

    for (int i = 6; i < 80; i++) {
        int now = 10000 + 100 * i, next[4], earliest = FRAMES;
        for (int k = 0; k < 4; k++) {
            next[k] = FRAMES;
            for (int j = i; j <= i + 20; j++)
                if (inside(truth[k][j])) {
                    next[k] = j;
                    if (j < earliest)
                        earliest = j;
                    break;
                }
            for (int src = PEER; src <= ROADSIDE; src++) {
                if (loss && i >= 16 && i < (src == PEER ? 39 : 46))
                    continue;
                int j = i - (src == PEER ? 3 : 1);
                point p = truth[k][j], prev = truth[k][j - 3];
                bc_report r = {.object = k + 1,
                               .expected = 12,
                               .source = src,
                               .sequence = ++seq[k][src],
                               .capture_ms = 10000 + 100 * j,
                               .error_ms = 50,
                               .confidence = 1,
                               .position_error = .25,
                               .velocity_error = 1,
                               .acceleration = 4,
                               .x = p.x,
                               .y = p.y,
                               .vx = (p.x - prev.x) / .3,
                               .vy = (p.y - prev.y) / .3};
                assert(bc_ingest(&e, &r, now) == ACCEPTED);
            }
        }
        bc_snapshot original;
        assert(bc_evaluate(&e, now, &original) == ACCEPTED);
        for (int rule = 0; rule < RULES; rule++) {
            /* Counterfactual copies only. Preserve the original receiver history. */
            bc_engine copy = e;
            for (int n = 0; n < 4; n++) {
                bc_view v = original.views[n];
                for (int src = PEER; src <= ROADSIDE; src++) {
                    bc_report *r = &copy.tracks[v.object - 1].samples[src].report;
                    assert(r->object == v.object);
                    if (rule == DROP && !(v.usable & (1u << src)))
                        *r = (bc_report){0};
                    if (rule == HOLD)
                        r->vx = r->vy = r->velocity_error = r->acceleration = 0;
                }
            }
            bc_snapshot s;
            assert(bc_evaluate(&copy, now, &s) == ACCEPTED && s.count == 4);
            score *a = &results[rule];
#ifdef BC_QUEUE
            measure_queue(&s, rule, i, next, earliest);
#endif
            a->ticks++;
            a->degraded += s.degraded;
            if (earliest < FRAMES) {
                a->ranked++;
                a->correct +=
                    s.views[0].entry_ms >= 0 && next[s.views[0].object - 1] == earliest;
            }
            for (int n = 0; n < 4; n++) {
                bc_view v = s.views[n];
                int k = v.object - 1, alarm = v.entry_ms >= 0;
                if (next[k] == FRAMES) {
                    a->negatives++;
                    a->false_ticks += alarm;
                }
                if (first[k] < 26 || first[k] >= 80)
                    continue;
                if (i == first[k]) {
                    a->events++;
                    a->missed += !warned[rule][k];
                    a->lead += warned[rule][k];
                }
                if (alarm && i < first[k] && first[k] <= i + 20 && !warned[rule][k])
                    warned[rule][k] = (first[k] - i) * 100;
            }
        }
    }
}

int main(void)
{
    assert(read_data());
#ifdef BC_QUEUE
    puts(
        "loss,rule,episodes,longest_ms,attention_changes,earliest_changes,attention_correct,earliest_correct,different");
#else
    puts(
        "loss,rule,events,missed,lead_sum_ms,negative_ticks,false_ticks,ranked,correct,degraded,ticks");
#endif
    for (int loss = 0; loss < 2; loss++) {
        for (int j = 0; j < TRACKS; j += 4)
            scene(j, loss);
        for (int rule = 0; rule < RULES; rule++) {
            score a = results[rule];
            assert(a.ticks == 7400 && a.events > 0 && a.missed <= a.events);
#ifdef BC_QUEUE
            print_queue(loss, rule);
#else
            printf("%d,%s,%d,%d,%d,%d,%d,%d,%d,%d,%d\n", loss,
                   rule == HOLD   ? "hold"
                   : rule == DROP ? "drop"
                                  : "retain",
                   a.events, a.missed, a.lead, a.negatives, a.false_ticks, a.ranked, a.correct,
                   a.degraded, a.ticks);
#endif
            results[rule] = (score){0};
        }
    }
}
