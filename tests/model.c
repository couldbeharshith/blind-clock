#include "blindclock.h"
#include <assert.h>
#include <math.h>
#include <stdio.h>

static bc_snapshot state;

static bc_report base(void)
{
    return (bc_report){.object = 1,
                       .source = ROADSIDE,
                       .expected = 8,
                       .sequence = 1,
                       .capture_ms = 1000,
                       .x = 10,
                       .y = 4,
                       .vy = -4,
                       .position_error = .25,
                       .velocity_error = .5,
                       .acceleration = 4,
                       .confidence = 1};
}

static bc_view view(bc_engine *e, int64_t now)
{
    assert(bc_evaluate(e, now, &state) == ACCEPTED && state.count);
    return state.views[0];
}

static void ordering(void)
{
    bc_engine e = {0};
    bc_report r = base();
    assert(bc_evaluate(&e, 0, &state) == ACCEPTED && state.degraded);

    for (int i = 0; i < 16; ++i)
        assert(!state.possible[i] && state.unknown[i] == UINT32_MAX);
    assert(bc_ingest(&e, &r, 999) == INVALID);
    assert(bc_ingest(&e, &r, 1000) == ACCEPTED);
    assert(bc_ingest(&e, &r, 1050) == DUPLICATE);
    assert(view(&e, 1050).disks[3].latency_max == 0);
    r.sequence = 4;
    assert(bc_ingest(&e, &r, 1050) == GAP && e.skipped == 2);
    r.sequence = 3;
    assert(bc_ingest(&e, &r, 1060) == REORDERED);
    r.sequence = 5;
    r.capture_ms = 999;
    assert(bc_ingest(&e, &r, 1060) == REORDERED);
    assert(view(&e, 1060).reasons & SEQUENCE_GAP);
    r.capture_ms = 1060;
    assert(bc_ingest(&e, &r, 1060) == ACCEPTED);
    assert(!(view(&e, 1060).reasons & SEQUENCE_GAP));
    assert(bc_evaluate(&e, 1000, &state) == INVALID);
    r.x = NAN;
    assert(bc_ingest(&e, &r, 1061) == INVALID);
    r = base();
    r.source = 32;
    assert(bc_ingest(&e, &r, 1061) == INVALID);
    r = base();
    r.capture_ms = INT64_MAX;
    assert(bc_ingest(&e, &r, 1061) == INVALID);
    assert(state.count == 1);
}

static void uncertainty(void)
{
    bc_engine e = {0};
    bc_report r = base();
    r.offset_ms = 30;
    r.error_ms = 20;
    assert(bc_ingest(&e, &r, 1080) == ACCEPTED);
    bc_disk d = view(&e, 1100).disks[3];
    assert(d.latency_min == 30 && d.latency_max == 70 && d.age_min == 50 && d.age_max == 90);
    assert(fabs(d.y - 3.72) < 1e-10 && fabs(d.radius - (.25 + .08 + .045 + .0162)) < 1e-10);
    assert(d.remaining_ms > 0 && d.remaining_ms <= 730 && !state.degraded);
    int64_t deadline = 1100 + d.remaining_ms;
    assert(view(&e, deadline).reasons & EXPIRED);
    assert(!view(&e, 1830).usable && state.degraded);
    assert(state.views[0].reasons & SILENT);

    for (int i = 0; i < 16; ++i)
        assert(state.unknown[i] == UINT32_MAX);
    r.sequence++;
    r.capture_ms = 1900;
    r.error_ms = 500;
    assert(bc_ingest(&e, &r, 2400) == ACCEPTED);
    assert(view(&e, 2400).reasons & CLOCK_LIMIT);
    assert(state.views[0].disks[3].sync_gain_ms > 0);
    r.sequence++;
    r.confidence = .1;
    r.error_ms = 0;
    r.capture_ms = 2400;
    assert(bc_ingest(&e, &r, 2430) == ACCEPTED);
    assert(view(&e, 2430).reasons & LOW_CONFIDENCE);
    r.sequence++;
    r.acceleration = r.velocity_error = 0;
    r.confidence = 1;
    assert(bc_ingest(&e, &r, 5000) == ACCEPTED);
    assert(!view(&e, 5000).usable);
}

static void fusion(void)
{
    bc_engine e = {0};
    bc_report r = base();
    r.expected = 12;
    assert(bc_ingest(&e, &r, 1000) == ACCEPTED);
    assert(view(&e, 1000).reasons & MISSING);
    r.source = PEER;
    r.y = -4;
    assert(bc_ingest(&e, &r, 1000) == ACCEPTED);
    bc_view v = view(&e, 1000);
    assert((v.reasons & CONFLICT) && v.bottom <= -4.25 && v.top >= 4.25);
    assert(v.entry_ms >= 0 && v.entry_ms < 600);
    assert(state.possible[12] & (1u << 14));
    assert(state.possible[4] & (1u << 14));
    assert(!(state.possible[8] & (1u << 14)));
    r.sequence++;
    r.y = 4;
    assert(bc_ingest(&e, &r, 1000) == ACCEPTED);
    assert(view(&e, 1000).usable == 12 && !state.degraded);
    assert(!(state.unknown[12] & (1u << 14)));
    r.expected = 4;
    r.y = 0;

    for (unsigned i = 2; i <= BC_TRACKS; ++i) {
        r.object = i;
        assert(bc_ingest(&e, &r, 1000) == ACCEPTED);
    }

    assert(view(&e, 1000).object == 2 && state.count == BC_TRACKS);
    r.object++;
    assert(bc_ingest(&e, &r, 1000) == FULL);
    assert(view(&e, 1000).object == 2 && state.degraded);
    r.object++;
    assert(bc_ingest(&e, &r, 1000) == FULL);

    for (unsigned id = 1; id <= BC_TRACKS; id++)
        assert(bc_retire(&e, id, 2000) == ACCEPTED);
    r.capture_ms = 2000;
    assert(bc_ingest(&e, &r, 2000) == ACCEPTED);
    view(&e, 2000);
    assert(state.degraded);
    r.object--;
    assert(bc_ingest(&e, &r, 2000) == ACCEPTED);
    view(&e, 2000);
    assert(!state.degraded);
}

/* Sample the extremes of capture time, initial error, speed error and
   acceleration. A concrete trajectory must never escape its reported disk. */
static void containment(void)
{
    for (int error = 0; error <= 300; error += 15) {
        bc_engine e = {0};
        bc_report r = base();
        r.error_ms = error;
        assert(bc_ingest(&e, &r, 1100) == ACCEPTED);
        double last = 0;
        for (int now = 1100; now <= 3100; now += 25) {
            bc_disk d = view(&e, now).disks[3];
            assert(d.radius >= last && d.sync_gain_ms >= 0);
            last = d.radius;
            for (int sign = -1; sign <= 1; sign += 2) {
                double t = (sign > 0 ? d.age_max : d.age_min) / 1000.0;
                double extreme = r.y + r.vy * t - sign * (.25 + .5 * t + 2 * t * t);
                assert(fabs(extreme - d.y) <= d.radius + 1e-9);
            }
        }
    }
}

static void joint(void)
{
    bc_engine e = {0};
    bc_report r = base();
    r.expected = 7;
    r.position_error = 1;
    r.vy = 0;

    for (int i = 0; i < 3; ++i) {
        r.source = i;
        r.x = i == 1 ? 1.9 : i == 2 ? .95 : 0;
        r.y = i == 2 ? 1.645448267 : 0;
        assert(bc_ingest(&e, &r, 1000) == ACCEPTED);
    }

    assert(view(&e, 1000).reasons & CONFLICT);
    r.sequence++;
    r.y = 1;
    assert(!(view(&e, 1000).usable & 8));
    assert(bc_ingest(&e, &r, 1000) == ACCEPTED);
    assert(!(view(&e, 1000).reasons & CONFLICT));
    assert(bc_retire(&e, 1, 1000) == INVALID);
    assert(bc_retire(&e, 1, 1800) == ACCEPTED);
    r = base();
    r.object = 0;
    assert(bc_ingest(&e, &r, 1800) == INVALID);
    r.object = 2;
    r.capture_ms = 2500;
    assert(bc_ingest(&e, &r, 2500) == ACCEPTED);
    view(&e, 2500);
    assert(state.degraded);
    view(&e, 2550);
    assert(!state.degraded);
    puts("PASS joint intersection, retirement, recovery");
}

int main(void)
{
    bc_engine e = {0};
    bc_report r = base();
    r.y = 2;
    r.x = 12;
    r.vy = 0;
    r.velocity_error = r.acceleration = 0;
    assert(bc_ingest(&e, &r, 1000) == ACCEPTED);
    assert(view(&e, 1000).entry_ms == 0);
    assert(bc_configure(&e, 8, 1) == ACCEPTED && view(&e, 1000).entry_ms == -1);
    assert(bc_configure(&e, NAN, 2) == INVALID && view(&e, 1000).entry_ms == -1);
    r.object = 2;
    r.expected = 12;
    assert(bc_ingest(&e, &r, 1000) == ACCEPTED);
    assert(bc_evaluate(&e, 1000, &state) == ACCEPTED && state.impaired == 1);
    assert(state.views[0].degraded && !state.views[1].degraded);
    joint();
    ordering();
    uncertainty();
    fusion();
    containment();
    puts("PASS model: ordering, uncertainty, fusion, containment");
    return 0;
}
