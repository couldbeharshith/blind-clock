/* Counterexample to strict earliest-entry order and a bounded capacity drill. */
#include "selection.h"
#include <assert.h>
#include <stdio.h>

int main(void)
{
    bc_engine order = {0}, e = {0};
    bc_snapshot s;
    bc_report r = {
        .object = 1, .sequence = 1, .source = LIDAR, .expected = 1, .x = 9, .confidence = 1};
    assert(bc_ingest(&order, &r, 0) == ACCEPTED);
    r.object = 2;
    r.source = ROADSIDE;
    r.expected = 8;
    r.y = 2.28;
    r.vy = -1;
    assert(bc_ingest(&order, &r, 0) == ACCEPTED && bc_evaluate(&order, 0, &s) == ACCEPTED);
    assert(s.views[0].object == 2 && s.views[0].entry_ms == 500 && s.views[0].priority == 4250);
    assert(s.views[1].object == 1 && !s.views[1].entry_ms && s.views[1].priority == 4150);
    assert(bc_earliest(&s)->object == 1);
    s.views[0].entry_ms = 0;
    assert(bc_earliest(&s)->object == 1);
    s.views[0].entry_ms = s.views[1].entry_ms = -1;
    assert(!bc_earliest(&s));
    r.y = r.vy = 0;
    unsigned unknown = 0;

    for (int t = 0; t < 1000; t += 10) {
        if (!t || t == 500)
            for (unsigned id = 1; id <= 32; id++) {
                if (id == 1 && t)
                    continue;
                r.object = id;
                r.sequence = t ? 2 : 1;
                r.capture_ms = t;
                assert(bc_ingest(&e, &r, t) == ACCEPTED);
            }
        if (t == 600 || t == 850) {
            r.object = 33;
            r.sequence = 1;
            r.capture_ms = 600;
            assert(bc_ingest(&e, &r, t) == (t == 600 ? FULL : ACCEPTED));
        }
        if (t == 700 || t == 760) {
            r.object = 1;
            r.capture_ms = 0;
            assert(bc_ingest(&e, &r, t) == DUPLICATE);
        }
        if (t == 800)
            assert(bc_retire(&e, 1, t) == ACCEPTED);
        assert(bc_evaluate(&e, t, &s) == ACCEPTED);
        assert(s.degraded == (t >= 600 && t < 850));
        assert(s.impaired == (t >= 750 && t < 800));
        unsigned healthy = 0;
        for (unsigned i = 0; i < s.count; i++)
            healthy += s.views[i].object == 2 && s.views[i].usable == 8;
        assert(healthy == 1);
        if (s.degraded) {
            unknown += 10;
            for (int j = 0; j < 16; j++)
                assert(s.unknown[j] == UINT32_MAX);
        }
    }

    assert(unknown == 250);
    puts("PASS attention order, 250/1000 ms globally degraded, independent track current");
}
