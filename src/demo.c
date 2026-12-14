#include "service.h"
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <errno.h>

static int channel;
static bc_reply reply;
static const char *results[] = {"accepted", "duplicate", "reordered", "invalid", "full", "gap"};
static const char *sources[] = {"LiDAR", "Camera", "Peer", "Roadside"};

static void emit(const char *event, bc_report *r)
{
    if (bc_call(channel, r, &reply) == -1) {
        perror("bc_call");
        exit(1);
    }

    bc_snapshot *s = &reply.state;
    printf("{\"event\":\"%s\",\"result\":\"%s\",\"time\":%" PRId64 ",\"pulses\":%" PRIu64
           ",\"gap\":%" PRIu64 ",\"expiredIdle\":%" PRIu64 ",\"skipped\":%" PRIu64
           ",\"degraded\":%u,\"tracks\":[",
           event, r ? results[reply.result] : "read", s->now_ms, reply.pulses,
           reply.longest_gap_ms, reply.idle_expiries, s->skipped, s->degraded);

    for (unsigned i = 0; i < s->count; ++i) {
        bc_view *v = &s->views[i];
        printf("%s{\"id\":%u,\"priority\":%u,\"entry\":%d,\"flags\":%u,"
               "\"expected\":%u,\"usable\":%u,\"disks\":[",
               i ? "," : "", v->object, v->priority, v->entry_ms, v->reasons, v->expected,
               v->usable);
        unsigned n = 0;
        for (unsigned j = 0; j < BC_SOURCES; ++j) {
            bc_disk *d = &v->disks[j];
            if (!d->sequence)
                continue;
            printf("%s{\"source\":\"%s\",\"seq\":%u,\"x\":%.6f,\"y\":%.6f,"
                   "\"r\":%.6f,\"budget\":%.3f,\"confidence\":%.2f,"
                   "\"age\":[%" PRId64 ",%" PRId64 "],\"latency\":[%" PRId64 ",%" PRId64
                   "],\"syncGain\":%" PRId64 ",\"left\":%" PRId64 ",\"flags\":%u}",
                   n++ ? "," : "", sources[j], d->sequence, d->x, d->y, d->radius, d->budget,
                   d->confidence, d->age_min, d->age_max, d->latency_min, d->latency_max,
                   d->sync_gain_ms, d->remaining_ms, d->reasons);
        }
        printf("]}");
    }

    printf("],\"possible\":[");

    for (int i = 0; i < 16; ++i)
        printf("%s%u", i ? "," : "", s->possible[i]);
    printf("],\"unknown\":[");

    for (int i = 0; i < 16; ++i)
        printf("%s%u", i ? "," : "", s->unknown[i]);
    puts("]}");
    fflush(stdout);
}

static void pause_ms(long ms)
{
    struct timespec delay = {ms / 1000, ms % 1000 * 1000000};

    while (nanosleep(&delay, &delay) == -1)
        if (errno != EINTR) {
            perror("nanosleep");
            exit(1);
        }
}

int main(void)
{
    channel = bc_connect();
    if (channel < 0) {
        perror("name_open");
        return 1;

    }

    emit("Blind junction", NULL);
    if (reply.state.count || reply.state.now_ms < 3000) {
        fprintf(stderr, "Use an empty daemon at least 3 s after boot\n");
        return 1;

    }

    bc_report road = {.object = 17,
                      .source = ROADSIDE,
                      .expected = 12,
                      .sequence = 1,
                      .capture_ms = bc_now() - 50,
                      .error_ms = 10,
                      .x = 12,
                      .y = 5,
                      .vy = -5,
                      .position_error = .25,
                      .velocity_error = .6,
                      .acceleration = 4,
                      .confidence = .9};
    emit("Roadside detects crossing", &road);
    pause_ms(60);
    emit("Repeated packet", &road);
    bc_report peer = road;
    peer.source = PEER;
    peer.sequence = 8;
    peer.capture_ms = bc_now() - 100;
    peer.y = 4.9;
    emit("Peer corroborates", &peer);
    pause_ms(80);
    peer.sequence = 7;
    emit("Late sequence", &peer);
    peer.sequence = 10;
    peer.y = -5;
    peer.capture_ms = bc_now() - 50;
    emit("Conflicting location", &peer);
    pause_ms(150);
    peer.sequence++;
    peer.y = 4;
    peer.capture_ms = bc_now() - 150;
    peer.error_ms = 550;
    emit("Clock uncertainty spikes", &peer);

    for (int i = 0; i < 6; ++i) {
        pause_ms(75);
        emit("Link fading", NULL);
    }

    pause_ms(850);
    emit("Radio silence", NULL);
    road.sequence++;
    road.capture_ms = bc_now() - 1100;
    road.y = 2.5;
    emit("Stale on arrival", &road);
    pause_ms(50);
    road.sequence++;
    road.capture_ms = bc_now() - 40;
    road.y = .9;
    emit("Roadside recovers", &road);
    peer = road;
    peer.source = PEER;
    peer.sequence = 12;
    emit("Fresh agreement", &peer);
    bc_report local = {.object = 23,
                       .expected = 1,
                       .source = LIDAR,
                       .sequence = 1,
                       .capture_ms = bc_now() - 5,
                       .x = 22,
                       .y = 6,
                       .position_error = .2,
                       .confidence = .98};
    emit("Local track enters queue", &local);
    pause_ms(950);
    emit("All streams silent", NULL);
    return bc_disconnect(channel) < 0;
}
