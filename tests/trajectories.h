/* Shared NGSIM fixture reader. Input in feet, output in local metres. */
#include <math.h>
#include <stdio.h>
#ifndef TRACKS
#define TRACKS 400
#endif
#define FRAMES 100

typedef struct {
    double x, y;
} point;

static point data[TRACKS][FRAMES];
static int ids[TRACKS];

static int read_data(void)
{
    FILE *fp = fopen("fleet.csv", "r");
    if (!fp)
        return 0;

    for (int k = 0; k < TRACKS; k++) {
        int first = 0;
        point origin = {0};
        for (int j = 0; j < FRAMES; j++) {
            int id, frame;
            double x, y;
            if (fscanf(fp, "%d,%d,%lf,%lf", &id, &frame, &x, &y) != 4 || !isfinite(x) ||
                !isfinite(y))
                return 0;
            if (!j) {
                if (k && id <= ids[k - 1])
                    return 0;
                ids[k] = id;
                first = frame;
                origin = (point){x, y};
            }
            if (ids[k] != id || frame != first + j)
                return 0;
            data[k][j] = (point){(x - origin.x) * .3048, (y - origin.y) * .3048};
        }
    }

    int extra;
    int ok = fscanf(fp, "%d", &extra) == EOF && !ferror(fp);
    fclose(fp);
    return ok;
}
