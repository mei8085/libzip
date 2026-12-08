/* inspect.c -- open an archive, report error detail or total uncompressed size
   (demonstrates amplification when entries share data). */
#include <stdio.h>
#include <stdlib.h>
#include "zip.h"

int main(int argc, char **argv) {
    if (argc < 2) {
        fprintf(stderr, "usage: %s file.zip [checkcons:0|1]\n", argv[0]);
        return 2;
    }
    const char *path = argv[1];
    int check = argc > 2 ? atoi(argv[2]) : 0;
    int flags = check ? ZIP_CHECKCONS : 0;

    int ze = 0;
    zip_t *z = zip_open(path, flags, &ze);
    if (z == NULL) {
        zip_error_t err;
        zip_error_init_with_code(&err, ze);
        int sys = zip_error_code_system(&err);
        printf("REJECTED zip_err=%d sys_detail=%d (detail=%d index=%d)\n",
               ze, sys, sys & 0xff, (sys >> 8) & 0x7fffff);
        printf("  %s\n", zip_error_strerror(&err));
        zip_error_fini(&err);
        return 1;
    }

    zip_int64_t n = zip_get_num_entries(z, 0);
    zip_uint64_t total = 0;
    zip_uint64_t max_size = 0;
    for (zip_int64_t i = 0; i < n; i++) {
        struct zip_stat st;
        zip_stat_init(&st);
        if (zip_stat_index(z, i, 0, &st) == 0 && (st.valid & ZIP_STAT_SIZE)) {
            total += st.size;
            if (st.size > max_size) max_size = st.size;
        }
    }
    printf("OPENED entries=%lld total_uncompressed=%llu bytes (%.2f MiB), max_entry=%llu\n",
           (long long)n, (unsigned long long)total, total / 1048576.0,
           (unsigned long long)max_size);
    zip_close(z);
    return 0;
}
