/* oneopen.c -- time the first (and only) zip_open in a fresh process. */
#define _POSIX_C_SOURCE 199309L
#include <stdio.h>
#include <time.h>
#include "zip.h"

static double now_ms(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return ts.tv_sec * 1000.0 + ts.tv_nsec / 1e6;
}

int main(int argc, char **argv) {
    if (argc < 2) return 2;
    int check = argc > 2 ? atoi(argv[2]) : 1;
    int ze = 0;
    double t0 = now_ms();
    zip_t *z = zip_open(argv[1], check ? ZIP_CHECKCONS : 0, &ze);
    double dt = now_ms() - t0;
    if (z == NULL) {
        zip_error_t err;
        zip_error_init_with_code(&err, ze);
        printf("open FAILED after %.3f ms: %s\n", dt, zip_error_strerror(&err));
        return 1;
    }
    printf("open OK in %.3f ms, %" PRIu64 " entries\n", dt, zip_get_num_entries(z, 0));
    zip_close(z);
    return 0;
}
