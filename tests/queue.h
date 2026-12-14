#include "selection.h"

/* Additional queue diagnostics over exactly the same snapshots and truth. */
typedef struct {
    unsigned run[4], episodes, longest, previous[2], switches[2], right[2], different;
} queue_stats;

static queue_stats stats[RULES];

static void measure_queue(const bc_snapshot *s, int rule, int frame, const int next[4],
                          int earliest)
{
    queue_stats *q = &stats[rule];
    unsigned top[2] = {0};
    const bc_view *first = bc_earliest(s);
    if (first)
        top[1] = first->object;

    for (unsigned i = 0; i < 4; i++) {
        const bc_view *v = &s->views[i];
        unsigned k = v->object - 1;
        if (frame == 6)
            q->run[k] = 0;
        if (v->entry_ms >= 0 && next[k] == FRAMES) {
            if (!q->run[k])
                q->episodes++;
            q->run[k] += 100;
            if (q->run[k] > q->longest)
                q->longest = q->run[k];
        } else
            q->run[k] = 0;
        if (v->entry_ms < 0)
            continue;
        if (!i)
            top[0] = v->object;
    }

    for (int j = 0; j < 2; j++) {
        if (frame > 6 && top[j] && q->previous[j] && q->previous[j] != top[j])
            q->switches[j]++;
        if (top[j] && earliest < FRAMES && next[top[j] - 1] == earliest)
            q->right[j]++;
        q->previous[j] = top[j];
    }

    q->different += top[0] != top[1];
}

static void print_queue(int loss, int rule)
{
    queue_stats q = stats[rule];
    assert(q.right[0] == (unsigned)results[rule].correct);
    printf("%d,%s,%u,%u,%u,%u,%u,%u,%u\n", loss,
           rule == HOLD   ? "hold"
           : rule == DROP ? "drop"
                          : "retain",
           q.episodes, q.longest, q.switches[0], q.switches[1], q.right[0], q.right[1],
           q.different);
    stats[rule] = (queue_stats){0};
}
