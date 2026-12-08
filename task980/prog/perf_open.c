/* perf_open.c -- time zip_open with/without ZIP_CHECKCONS and report RSS. */
#define _POSIX_C_SOURCE 199309L
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <sys/resource.h>
#include "zip.h"

static double now_ms(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return ts.tv_sec * 1000.0 + ts.tv_nsec / 1e6;
}

static int cmp_double(const void *a, const void *b) {
    double x = *(const double *)a, y = *(const double *)b;
    return (x > y) - (x < y);
}

int main(int argc, char **argv) {
    if (argc < 2) {
        fprintf(stderr, "usage: %s file.zip [checkcons:0|1] [iters]\n", argv[0]);
        return 2;
    }
    const char *path = argv[1];
    int check = argc > 2 ? atoi(argv[2]) : 1;
    int iters = argc > 3 ? atoi(argv[3]) : 5;
    int flags = check ? ZIP_CHECKCONS : 0;

    /* Warm-up / first open (also faults in pages). */
    int ze = 0;
    double t0 = now_ms();
    zip_t *z = zip_open(path, flags, &ze);
    double first = now_ms() - t0;
    if (z == NULL) {
        zip_error_t err;
        zip_error_init_with_code(&err, ze);
        fprintf(stderr, "open failed: ze=%d sys=%d: %s\n", ze,
                zip_error_code_system(&err), zip_error_strerror(&err));
        zip_error_fini(&err);
        return 1;
    }
    zip_int64_t n = zip_get_num_entries(z, 0);
    zip_close(z);

    double *times = calloc((size_t)iters, sizeof(double));
    double sum = 0, mn = 1e100, mx = 0;
    for (int i = 0; i < iters; i++) {
        ze = 0;
        t0 = now_ms();
        z = zip_open(path, flags, &ze);
        double dt = now_ms() - t0;
        times[i] = dt;
        sum += dt;
        if (dt < mn) mn = dt;
        if (dt > mx) mx = dt;
        if (z == NULL) {
            zip_error_t err;
            zip_error_init_with_code(&err, ze);
            fprintf(stderr, "iter %d open failed: %s\n", i, zip_error_strerror(&err));
            return 1;
        }
        zip_close(z);
    }
    qsort(times, (size_t)iters, sizeof(double), cmp_double);
    struct rusage ru;
    getrusage(RUSAGE_SELF, &ru);
    printf("file=%s checkcons=%d entries=%lld iters=%d\n", path, check,
           (long long)n, iters);
    printf("  first=%.3f ms  min=%.3f ms  median=%.3f ms  mean=%.3f ms  max=%.3f ms\n",
           first, mn, times[iters / 2], sum / iters, mx);
    printf("  peak_rss=%ld KB (%.2f MB)\n", ru.ru_maxrss, ru.ru_maxrss / 1024.0);
    free(times);
    return 0;
}
