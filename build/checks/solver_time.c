// Linked only into checker_timing.py's private build. GNU ld redirects the
// Rust binding's calls here and resolves __real_ to the bundled solver.
#include <fcntl.h>
#include <stdint.h>
#include <stdlib.h>
#include <time.h>
#include <unistd.h>

struct CCaDiCaL;
extern int __real_ccadical_solve(struct CCaDiCaL *);

static uint64_t ns(clockid_t clock) {
    struct timespec t;
    if (clock_gettime(clock, &t)) abort();
    return (uint64_t)t.tv_sec * 1000000000 + t.tv_nsec;
}

int __wrap_ccadical_solve(struct CCaDiCaL *solver) {
    uint64_t start = ns(CLOCK_MONOTONIC);
    uint64_t cpu = ns(CLOCK_THREAD_CPUTIME_ID);
    int result = __real_ccadical_solve(solver);
    uint64_t used = ns(CLOCK_THREAD_CPUTIME_ID) - cpu;
    uint64_t record[] = {start, ns(CLOCK_MONOTONIC), used};

    // One append per call, even when several executables solve in parallel.
    int fd = open(TIMINGS, O_WRONLY | O_APPEND | O_CLOEXEC);
    if (fd < 0 || write(fd, record, sizeof record) != sizeof record || close(fd)) abort();
    return result;
}
