/* Supervisor and three independent simulated sensor processes. All decisions
   come back over blindclock.v2. stdout is a line-delimited telemetry stream. */
#include "service.h"
#include <errno.h>
#include <inttypes.h>
#include <math.h>
#include <poll.h>
#include <process.h>
#include <sched.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/neutrino.h>
#include <sys/wait.h>
#include <unistd.h>

enum { ROAD, CAR, LOCAL, LOAD, CHILDREN };

static const char *names[] = {"road", "peer", "lidar", "load"};
static const unsigned sources[] = {ROADSIDE, PEER, LIDAR};
static pid_t child[CHILDREN], daemon_pid;
static int mode[CHILDREN];
static volatile sig_atomic_t quitting;

static void stop(int sig)
{
    (void)sig;
    quitting = 1;
}

static bc_reply reply;

static void terminate(int i)
{
    if (child[i] > 0) {
        kill(child[i], SIGTERM);
        while (waitpid(child[i], NULL, 0) < 0 && errno == EINTR) {
        }
        child[i] = 0;
    }
}

static void cleanup(void)
{
    for (int i = 0; i < CHILDREN; i++)
        terminate(i);
    if (daemon_pid > 0) {
        kill(daemon_pid, SIGTERM);
        waitpid(daemon_pid, NULL, 0);
    }
}

static int produce(unsigned i, int fault)
{
    int fd = bc_connect();
    if (fd < 0 || i >= LOAD || bc_call(fd, NULL, &reply) < 0)
        return 2;

    unsigned seq = 0, object = i == LOCAL ? 23 : 17, src = sources[i];

    for (unsigned j = 0; j < reply.state.count; j++)
        if (reply.state.views[j].object == object)
            seq = reply.state.views[j].disks[src].sequence;

    while (1) {
        int64_t now = bc_now(), capture = now - (i == ROAD ? 110 : i == CAR ? 45 : 8);
        double t = capture * .001, omega = .72;
        bc_report r = {.object = object,
                       .source = src,
                       .expected = i == LOCAL ? 1 : 12,
                       .sequence = ++seq,
                       .capture_ms = capture,
                       .error_ms = 6,
                       .x = 12,
                       .y = 5 * sin(omega * t),
                       .vy = 5 * omega * cos(omega * t),
                       .position_error = .20,
                       .velocity_error = .45,
                       .acceleration = 3,
                       .confidence = .95};
        if (i == LOCAL) {
            r.x = 7 + 2 * sin(.4 * t);
            r.vx = .8 * cos(.4 * t);
            r.y = -5.3;
            r.vy = 0;
            r.acceleration = .4;
        }
        if (fault == 2) {
            r.capture_ms += 600;
            r.error_ms = 1800;
        }
        if (fault == 3)
            r.x += 6;
        if (bc_call(fd, &r, &reply) < 0)
            return 3;
        if (reply.result == INVALID || reply.result == FULL)
            return 4;
        struct timespec delay = {0, i == LOCAL ? 40000000 : 80000000};
        nanosleep(&delay, NULL);
    }
}

static int launch(int i, int state)
{
    terminate(i);
    mode[i] = state;
    if (!state)
        return 0;

    char slot[8], fault[8];
    snprintf(slot, sizeof slot, "%d", i);
    snprintf(fault, sizeof fault, "%d", state);
    child[i] = i == LOAD
                   ? spawnl(P_NOWAIT, "./bc-latency", "bc-latency", "--worker", (char *)NULL)
                   : spawnl(P_NOWAIT, "./bc-live", "bc-live", slot, fault, (char *)NULL);
    return child[i] < 0 ? -1 : 0;
}

static int command(int fd, const char *line)
{
    if (!strcmp(line, "quit")) {
        quitting = 1;
        return 0;

    }

    if (!strcmp(line, "short") || !strcmp(line, "wide") || !strcmp(line, "normal")) {
        double length = !strcmp(line, "short") ? 9 : 20;
        double width = !strcmp(line, "wide") ? 3.5 : 1.75;
        return bc_set_corridor(fd, length, width, &reply) < 0 || reply.result != ACCEPTED ? -1
                                                                                          : 0;
    }

    if (!strcmp(line, "skew"))
        return launch(ROAD, 2);
    if (!strcmp(line, "conflict"))
        return launch(CAR, 3);

    for (int i = 0; i < CHILDREN; i++) {
        if (!strcmp(line, names[i]))
            return launch(i, 1);
        if (line[0] == '-' && !strcmp(line + 1, names[i]))
            return launch(i, 0);

    }

    return -1;
}

static void emit(uint64_t wakes, uint64_t read_us)
{
    const bc_snapshot *s = &reply.state;
    printf("{\"time\":%" PRId64 ",\"ticks\":%" PRIu64 ",\"gap\":%" PRIu64
           ",\"notices\":%" PRIu64 ",\"failures\":%" PRIu64 ",\"wakes\":%" PRIu64
           ",\"expires\":%" PRIu64 ",\"idle\":%" PRIu64 ",\"late\":%" PRIu64
           ",\"worst\":%" PRIu64 ",\"us\":%" PRIu64
           ",\"length\":%.2f,\"width\":%.2f,\"impaired\":%u,\"degraded\":%u,"
           "\"daemon\":%d,\"observer\":%d,\"processes\":[",
           s->now_ms, reply.pulses, reply.longest_gap_ms, reply.notifications, reply.failures,
           wakes, reply.expirations, reply.idle_expiries, reply.late, reply.worst_ms, read_us,
           s->length, 2 * s->half_width, s->impaired, s->degraded, daemon_pid, getpid());

    for (int i = 0; i < CHILDREN; i++)
        printf("%s[%d,%d]", i ? "," : "", child[i], mode[i]);
    printf("],\"objects\":[");

    for (unsigned i = 0; i < s->count; i++) {
        const bc_view *v = &s->views[i];
        printf(
            "%s{\"id\":%u,\"degraded\":%u,\"flags\":%u,\"entry\":%d,\"usable\":%u,\"disks\":[",
            i ? "," : "", v->object, v->degraded, v->reasons, v->entry_ms, v->usable);
        int first = 1;
        for (int j = 0; j < LOAD; j++) {
            const bc_disk *d = &v->disks[sources[j]];
            if (!d->sequence)
                continue;
            printf("%s{\"source\":%d,\"seq\":%u,\"x\":%.3f,\"y\":%.3f,\"r\":%.3f,"
                   "\"left\":%" PRId64 ",\"age\":%" PRId64 ",\"gain\":%" PRId64
                   ",\"flags\":%u}",
                   first ? "" : ",", j, d->sequence, d->x, d->y, d->radius, d->remaining_ms,
                   d->age_max, d->sync_gain_ms, d->reasons);
            first = 0;
        }
        printf("]}");
    }

    puts("]}");
    fflush(stdout);
}

static uint64_t micros(void)
{
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (uint64_t)ts.tv_sec * 1000000 + ts.tv_nsec / 1000;
}

int main(int argc, char **argv)
{
    if (argc == 3)
        return produce(atoi(argv[1]), atoi(argv[2]));
    if (access("/dev/name/local/" SERVICE, F_OK) == 0)
        return 2;

    signal(SIGTERM, stop);
    signal(SIGINT, stop);
    signal(SIGHUP, stop);
    signal(SIGPIPE, SIG_IGN);
    atexit(cleanup);
    daemon_pid = spawnl(P_NOWAIT, "./blindclockd", "blindclockd", (char *)NULL);
    if (daemon_pid < 0) {
        perror("spawn daemon");
        return 3;

    }

    int fd = -1;

    for (int i = 0; i < 100 && fd < 0; i++) {
        usleep(20000);
        fd = bc_connect();
    }

    if (fd < 0) {
        perror("connect");
        return 4;

    }

    int chid = ChannelCreate(_NTO_CHF_PRIVATE);
    int coid = ConnectAttach(0, 0, chid, _NTO_SIDE_CHANNEL, 0);
    struct sigevent event;
    SIGEV_PULSE_INIT(&event, coid, SIGEV_PULSE_PRIO_INHERIT, _PULSE_CODE_MINAVAIL, 0);
    if (chid < 0 || coid < 0 || MsgRegisterEvent(&event, fd) < 0 ||
        bc_subscribe(fd, &event, &reply) < 0) {
        perror("subscribe");
        return 5;

    }

    for (int i = 0; i < LOAD; i++)
        if (launch(i, 1) < 0)
            return 6;

    uint64_t wakes = 0;
    setvbuf(stdin, NULL, _IONBF, 0);

    while (!quitting) {
        struct _pulse p;
        uint64_t ns = 1500000000;
        if (TimerTimeout(CLOCK_MONOTONIC, _NTO_TIMEOUT_RECEIVE, NULL, &ns, NULL) < 0)
            return 7;
        if (MsgReceivePulse(chid, &p, sizeof p, NULL) < 0) {
            if (errno == EINTR)
                continue;
            perror("subscriber timeout");
            return 8;
        }
        ++wakes;
        for (int i = 0; i < CHILDREN; i++) {
            if (child[i] > 0 && waitpid(child[i], NULL, WNOHANG) > 0)
                child[i] = mode[i] = 0;
        }
        struct pollfd in = {.fd = STDIN_FILENO, .events = POLLIN};
        if (poll(&in, 1, 0) > 0) {
            char buf[64];
            if (!fgets(buf, sizeof buf, stdin))
                break;
            buf[strcspn(buf, "\r\n")] = 0;
            if (command(fd, buf) < 0)
                return 9;
        }
        uint64_t start = micros();
        if (bc_call(fd, NULL, &reply) < 0)
            return 10;
        emit(wakes, micros() - start);
        if (ferror(stdout))
            break;

    }

    MsgUnregisterEvent(&event);
    bc_disconnect(fd);
    ConnectDetach(coid);
    ChannelDestroy(chid);
    return 0;
}
