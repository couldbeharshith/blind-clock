#include "blindclock.h"
#include <math.h>
#include <string.h>

static int valid(const bc_report *r, int64_t now)
{
    return r->object && r->sequence && r->source < BC_SOURCES &&
           r->expected < (1u << BC_SOURCES) && (r->expected & (1u << r->source)) &&
           r->capture_ms >= 0 && r->capture_ms <= BC_LIMIT_MS &&
           r->offset_ms >= -BC_LIMIT_MS && r->offset_ms <= BC_LIMIT_MS &&
           r->error_ms >= 0 && r->error_ms <= 60000 &&
           r->capture_ms + r->offset_ms - r->error_ms <= now &&
           fabs(r->x) <= 10000 && fabs(r->y) <= 10000 &&
           hypot(r->vx, r->vy) <= 100 &&
           r->position_error >= 0 && r->position_error <= 100 &&
           r->velocity_error >= 0 && r->velocity_error <= 50 &&
           r->acceleration >= 0 && r->acceleration <= 30 &&
           r->confidence >= 0 && r->confidence <= 1;
}

static enum bc_result record(bc_engine *e, enum bc_result result)
{
    if (result == INVALID)
        e->invalid_until = e->now_ms + 750;
    e->counts[result]++;
    return result;
}

enum bc_result bc_ingest(bc_engine *e, const bc_report *r, int64_t now)
{
    if (now < e->now_ms || now > BC_LIMIT_MS)
        return record(e, INVALID);

    e->now_ms = now;
    if (!valid(r, now))
        return record(e, INVALID);

    bc_track *t = NULL;

    for (unsigned i = 0; i < BC_TRACKS; ++i) {
        if (e->tracks[i].object == r->object) {
            t = &e->tracks[i];
            break;
        }
        if (!e->tracks[i].object && !t)
            t = &e->tracks[i];
    }

    if (!t) {
        /* Remember distinct dropped IDs. Exhausting even this ledger requires restart. */
        unsigned free_slot = BC_TRACKS;
        for (unsigned i = 0; i < BC_TRACKS; i++) {
            if (e->pending[i] == r->object)
                return record(e, FULL);
            if (!e->pending[i])
                free_slot = i;
        }
        if (free_slot == BC_TRACKS)
            e->overflow_latched = 1;
        else
            e->pending[free_slot] = r->object;
        return record(e, FULL);

    }

    if (t->object && t->expected != r->expected)
        return record(e, INVALID);

    bc_sample *s = &t->samples[r->source];
    uint32_t last = s->report.sequence;
    if (last && r->sequence == last)
        return record(e, DUPLICATE);
    if (last && (r->sequence < last || r->capture_ms < s->report.capture_ms))
        return record(e, REORDERED);

    for (unsigned i = 0; i < BC_TRACKS; i++)
        if (e->pending[i] == r->object)
            e->pending[i] = 0;
    t->object = r->object;
    t->expected = r->expected;
    s->gap = last && r->sequence - last > 1;
    if (s->gap)
        e->skipped += r->sequence - last - 1;
    s->report = *r;
    s->received_ms = now;
    return record(e, s->gap ? GAP : ACCEPTED);
}

static double growth(const bc_report *r, double seconds)
{
    return r->velocity_error * seconds + 0.5 * r->acceleration * seconds * seconds;
}

/* Solve the upper envelope for its first budget crossing. A separate
   liveness deadline applies even to a perfectly stationary hypothesis. */
static int64_t horizon(const bc_report *r, double room, double age_ms, int64_t silence)
{
    if (silence <= 0 || age_ms >= 2000 || r->confidence < 0.4 ||
        room <= growth(r, age_ms / 1000.0))
        return 0;

    double left = fmin((double)silence, 2000 - age_ms);
    if (r->velocity_error || r->acceleration) {
        double v = r->velocity_error;
        double root = 2 * room / (v + sqrt(v * v + 2 * r->acceleration * room));
        left = fmin(left, 1000 * root - age_ms);
    }

    return left > 0 ? (int64_t)left : 0;
}

static bc_disk project(const bc_sample *s, int64_t now)
{
    const bc_report *r = &s->report;
    const int64_t cadence[] = {150, 250, 500, 750};
    const int64_t nominal = r->capture_ms + r->offset_ms;
    const int64_t latest =
        nominal + r->error_ms < s->received_ms ? nominal + r->error_ms : s->received_ms;
    const int64_t earliest = nominal - r->error_ms;
    bc_disk d = {0};
    d.sequence = r->sequence;
    d.confidence = r->confidence;
    d.latency_min = s->received_ms - latest;
    d.latency_max = s->received_ms - earliest;
    d.age_min = now - latest;
    d.age_max = now - earliest;
    double mid = (d.age_min + d.age_max) / 2000.0;
    double clock = hypot(r->vx, r->vy) * (d.age_max - d.age_min) / 2000.0;
    d.x = r->x + r->vx * mid;
    d.y = r->y + r->vy * mid;
    d.radius = r->position_error + clock + growth(r, d.age_max / 1000.0);
    d.budget = 0.5 + 1.5 * r->confidence;
    double room = d.budget - r->position_error - clock;
    int64_t silence = cadence[r->source] - (now - s->received_ms);
    d.remaining_ms = horizon(r, room, d.age_max, silence);
    int64_t precise =
        horizon(r, d.budget - r->position_error, (d.age_min + d.age_max) / 2.0, silence);
    d.sync_gain_ms = precise - d.remaining_ms;
    if (s->gap)
        d.reasons |= SEQUENCE_GAP;
    if (silence <= 0)
        d.reasons |= SILENT;
    if (clock > 0 && room <= 0 && r->position_error < d.budget)
        d.reasons |= CLOCK_LIMIT;
    if (r->confidence < 0.4)
        d.reasons |= LOW_CONFIDENCE;
    if (!d.remaining_ms)
        d.reasons |= EXPIRED;
    return d;
}

/* The center can move at most speed*25ms from each bin midpoint.
   Bound acceleration and velocity error at the far end of the bin. */
static int corridor(const bc_disk *d, const bc_report *r, double length, double width)
{
    double t = d->age_max / 1000.0;
    double speed = hypot(r->vx, r->vy);

    for (int ms = 0; ms <= 1950; ms += 50) {
        double dt = (ms + 25) / 1000.0;
        double x = d->x + r->vx * dt, y = d->y + r->vy * dt;
        double distance =
            hypot(fmax(0, fabs(x - length / 2) - length / 2), fmax(0, fabs(y) - width));
        double radius = d->radius + growth(r, t + dt + 0.025) - growth(r, t) + speed * 0.025;
        if (distance <= radius + 1e-8)
            return ms;

    }

    return -1;
}

/* Trusted adapter confirms permanent departure. Silence alone never frees a slot. */
enum bc_result bc_retire(bc_engine *e, uint32_t object, int64_t now)
{
    if (!object || now < e->now_ms || now > BC_LIMIT_MS)
        return INVALID;

    e->now_ms = now;

    for (unsigned i = 0; i < BC_TRACKS; ++i) {
        bc_track *t = &e->tracks[i];
        if (t->object != object)
            continue;
        for (unsigned j = 0; j < BC_SOURCES; ++j) {
            bc_sample *s = &t->samples[j];
            if (s->report.sequence && project(s, now).remaining_ms)
                return INVALID;
        }
        memset(t, 0, sizeof *t);
        return ACCEPTED;

    }

    return INVALID;
}

static int covered(const bc_view *v, double x, double y)
{
    for (unsigned i = 0; i < BC_SOURCES; ++i) {
        const bc_disk *d = &v->disks[i];
        if (d->sequence && hypot(x - d->x, y - d->y) > d->radius + 1e-8)
            return 0;

    }

    return 1;
}

/* A nonempty intersection either contains a disk center or a vertex
   formed where two circle boundaries meet. Test both, including tangency. */
static int common_point(const bc_view *v)
{
    for (unsigned i = 0; i < BC_SOURCES; ++i) {
        const bc_disk *a = &v->disks[i];
        if (!a->sequence)
            continue;
        if (covered(v, a->x, a->y))
            return 1;
        for (unsigned j = 0; j < i; ++j) {
            const bc_disk *b = &v->disks[j];
            if (!b->sequence)
                continue;
            double dx = b->x - a->x, dy = b->y - a->y, dist = hypot(dx, dy);
            if (!dist || dist < fabs(a->radius - b->radius))
                continue;
            double u = (dist + (a->radius - b->radius) * (a->radius + b->radius) / dist) / 2;
            double h = sqrt(fmax(0, (a->radius - u) * (a->radius + u)));
            dx /= dist;
            dy /= dist;
            double x = a->x + u * dx, y = a->y + u * dy;
            if (covered(v, x - h * dy, y + h * dx) || covered(v, x + h * dy, y - h * dx))
                return 1;
        }
    }

    return 0;
}

enum bc_result bc_configure(bc_engine *e, double length, double half_width)
{
    if (!(length >= 1 && length <= 28 && half_width >= .25 && half_width <= 8))
        return INVALID;

    e->length = length;
    e->half_width = half_width;
    return ACCEPTED;
}

static bc_view fuse(const bc_track *t, int64_t now, double length, double width)
{
    bc_view v = {.object = t->object, .expected = t->expected, .entry_ms = -1};
    unsigned freshness = 0;

    for (unsigned i = 0; i < BC_SOURCES; ++i) {
        const bc_sample *s = &t->samples[i];
        if (!s->report.sequence)
            continue;
        bc_disk d = project(s, now);
        v.disks[i] = d;
        v.reasons |= d.reasons;
        if (!(d.reasons & EXPIRED))
            v.usable |= 1u << i;
        if (!v.observed) {
            v.left = v.right = d.x;
            v.bottom = v.top = d.y;
        }
        v.left = fmin(v.left, d.x - d.radius);
        v.right = fmax(v.right, d.x + d.radius);
        v.bottom = fmin(v.bottom, d.y - d.radius);
        v.top = fmax(v.top, d.y + d.radius);
        for (unsigned j = 0; j < i; ++j) {
            bc_disk p = v.disks[j];
            if (p.sequence && hypot(d.x - p.x, d.y - p.y) > d.radius + p.radius)
                v.reasons |= CONFLICT;
        }
        v.observed |= 1u << i;
        int entry = corridor(&d, &s->report, length, width);
        if (entry >= 0 && (v.entry_ms < 0 || entry < v.entry_ms))
            v.entry_ms = entry;
        if (d.remaining_ms > freshness)
            freshness = (unsigned)d.remaining_ms;
    }

    if (!(v.reasons & CONFLICT) && !common_point(&v))
        v.reasons |= CONFLICT;
    if (v.expected != v.observed)
        v.reasons |= MISSING;
    if (v.entry_ms >= 0)
        v.reasons |= v.entry_ms ? APPROACH : OVERLAP;
    unsigned hazard = v.entry_ms < 0 ? 0 : 4000 - v.entry_ms;
    v.degraded = !!(v.reasons & ~(OVERLAP | APPROACH));
    v.priority = hazard + (v.degraded ? 1000 : 0) + freshness;
    return v;
}

/* Unknown is the default everywhere. Fresh evidence places a possible object
   in a cell. Global degradation makes all cells unknown again. */
static void rasterize(const bc_view *v, bc_snapshot *out)
{
    for (unsigned i = 0; i < BC_SOURCES; ++i) {
        const bc_disk *d = &v->disks[i];
        if (!d->sequence)
            continue;
        for (int y = 0; y < 16; ++y) {
            double dy = fmax(0, fabs(d->y - (y - 7.5)) - 0.5);
            if (dy > d->radius)
                continue;
            for (int x = 0; x < 32; ++x) {
                double dx = fmax(0, fabs(d->x - (x - 3.5)) - 0.5);
                if (dx * dx + dy * dy <= d->radius * d->radius)
                    out->possible[y] |= UINT32_C(1) << x;
            }
        }
    }
}

enum bc_result bc_evaluate(bc_engine *e, int64_t now, bc_snapshot *out)
{
    if (now < e->now_ms || now > BC_LIMIT_MS)
        return INVALID;

    e->now_ms = now;
    memset(out, 0, sizeof *out);
    out->now_ms = now;
    out->length = e->length ? e->length : 20;
    out->half_width = e->half_width ? e->half_width : 1.75;
    out->skipped = e->skipped;
    memcpy(out->counts, e->counts, sizeof out->counts);

    for (unsigned i = 0; i < BC_TRACKS; ++i) {
        if (!e->tracks[i].object)
            continue;
        bc_view v = fuse(&e->tracks[i], now, out->length, out->half_width);
        if (v.degraded) {
            out->degraded = 1;
            ++out->impaired;
        }
        rasterize(&v, out);
        unsigned j = out->count++;
        while (j && out->views[j - 1].priority < v.priority) {
            out->views[j] = out->views[j - 1];
            --j;
        }
        out->views[j] = v;
    }

    for (unsigned i = 0; i < BC_TRACKS; i++)
        if (e->pending[i])
            out->degraded = 1;
    if (!out->count || e->overflow_latched || now < e->invalid_until)
        out->degraded = 1;

    for (int y = 0; y < 16; ++y)
        out->unknown[y] = out->degraded ? UINT32_MAX : ~out->possible[y];
    return ACCEPTED;
}
