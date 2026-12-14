#ifndef BLINDCLOCK_H
#define BLINDCLOCK_H
#include <stdint.h>

#define BC_TRACKS 32
#define BC_SOURCES 4
#define BC_LIMIT_MS INT64_C(1000000000000)

enum bc_source { LIDAR, CAMERA, PEER, ROADSIDE };

enum bc_result { ACCEPTED, DUPLICATE, REORDERED, INVALID, FULL, GAP };

enum bc_reason {
    MISSING = 1,
    EXPIRED = 2,
    CONFLICT = 4,
    SEQUENCE_GAP = 8,
    SILENT = 16,
    CLOCK_LIMIT = 32,
    LOW_CONFIDENCE = 64,
    OVERLAP = 128,
    APPROACH = 256
};

typedef struct {
    uint32_t object, source, expected, sequence;
    int64_t capture_ms, offset_ms, error_ms; /* local = capture + offset +/- error */
    double x, y, vx, vy, position_error, velocity_error, acceleration, confidence;
} bc_report;

typedef struct {
    bc_report report;
    int64_t received_ms;
    uint32_t gap;
} bc_sample;

typedef struct {
    uint32_t object, expected;
    bc_sample samples[BC_SOURCES];
} bc_track;

typedef struct {
    double length, half_width; /* zero selects 20 m by 3.5 m */
    bc_track tracks[BC_TRACKS];
    int64_t now_ms;
    uint64_t counts[GAP + 1];
    uint64_t skipped;
    int64_t invalid_until;
    uint32_t pending[BC_TRACKS], overflow_latched;
} bc_engine;

typedef struct {
    double x, y, radius, budget;
    int64_t age_min, age_max, latency_min, latency_max, remaining_ms;
    int64_t sync_gain_ms; /* hypothetical exact midpoint capture, diagnostic only */
    uint32_t reasons, sequence;
    double confidence;
} bc_disk;

typedef struct {
    uint32_t object, expected, observed, usable, reasons, priority, degraded;
    int32_t entry_ms; /* earliest possible corridor intersection bin, -1 if none */
    double left, right, bottom, top; /* enclosing box, observed hypotheses only */
    bc_disk disks[BC_SOURCES];
} bc_view;

typedef struct {
    int64_t now_ms;
    uint64_t counts[GAP + 1], skipped;
    uint32_t count, degraded, impaired;
    double length, half_width;
    uint32_t possible[16], unknown[16]; /* 32 x 16 cells, 1 m each */
    bc_view views[BC_TRACKS];
} bc_snapshot;

/* Zero initialize the engine. Serialize all calls. Time is local monotonic ms. */
enum bc_result bc_ingest(bc_engine *, const bc_report *, int64_t now);
enum bc_result bc_configure(bc_engine *, double length, double half_width);
enum bc_result bc_retire(bc_engine *, uint32_t object, int64_t now);
enum bc_result bc_evaluate(bc_engine *, int64_t now, bc_snapshot *);
#endif
