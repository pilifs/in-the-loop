/* Write down every change that a program makes to files below a folder.
 *
 * Preload it with LD_PRELOAD. POWERCUT_ROOT names the folder and POWERCUT_LOG
 * the file to write to. One record is "WHAT INODE REST SIZE", a line break,
 * SIZE bytes of data and a line break. With POWERCUT_KILL=N the program is
 * killed right after its change number N. With POWERCUT_FAIL=N that change
 * fails if it is the sync of a file. POWERCUT_FAIL_DIR=N instead targets a
 * directory sync. POWERCUT_FULL=N returns ENOSPC on the selected write.
 * See power_cut.py, which reads these records. */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <errno.h>
#include <fcntl.h>
#include <pthread.h>
#include <signal.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <sys/uio.h>
#include <unistd.h>

#define PATH 4096
#define REAL(name) static __typeof__(name) *real; if (!real) real = dlsym(RTLD_NEXT, #name)

static int out = -1, left = 0, fails = 0, directory = 0, full_disk = 0;
static const char *root;
static pthread_mutex_t one = PTHREAD_MUTEX_INITIALIZER;

__attribute__((constructor)) static void begin(void) {
    const char *log = getenv("POWERCUT_LOG");
    const char *kill = getenv("POWERCUT_KILL"), *fail = getenv("POWERCUT_FAIL");
    root = getenv("POWERCUT_ROOT");
    if (kill) left = atoi(kill);
    if (fail) left = fails = atoi(fail);
    if (getenv("POWERCUT_FAIL_DIR")) left = fails = directory = atoi(getenv("POWERCUT_FAIL_DIR"));
    if (getenv("POWERCUT_FULL")) left = fails = full_disk = atoi(getenv("POWERCUT_FULL"));
    if (root && log) out = syscall(SYS_openat, AT_FDCWD, log, O_WRONLY | O_APPEND | O_CREAT | O_CLOEXEC, 0600);
}

static void put(const char *head, const void *data, size_t size) {
    char line[3 * PATH];
    int length = snprintf(line, sizeof line, "%s %zu\n", head, size);
    if (out < 0) return;
    pthread_mutex_lock(&one);
    syscall(SYS_write, out, line, length);
    if (size) syscall(SYS_write, out, data, size);
    syscall(SYS_write, out, "\n", 1);
    if (left && !--left && !fails) raise(SIGKILL);
    pthread_mutex_unlock(&one);
}

static int within(const char *path) {
    if (out < 0) return 0;
    size_t n = strlen(root);
    return n && !strncmp(path, root, n) && (root[n-1] == '/' || !path[n] || path[n] == '/');
}

static int name_of(int fd, char *path) {
    char link[64];
    snprintf(link, sizeof link, "/proc/self/fd/%d", fd);
    ssize_t size = readlink(link, path, PATH - 1);
    if (size < 0) return 0;
    path[size] = 0;
    return within(path);
}

static void full(int dir, const char *path, char *to) {
    char base[PATH] = "";
    if (path[0] == '/') { snprintf(to, PATH, "%s", path); return; }
    if (dir != AT_FDCWD) name_of(dir, base); else if (!getcwd(base, sizeof base)) base[0] = 0;
    snprintf(to, PATH, "%.2000s/%.2000s", base, path);
}

static unsigned long inode(int fd) { struct stat s; return fstat(fd, &s) ? 0 : s.st_ino; }

/* The kinds of changes, by the open file, one path or two. */
static void by_file(const char *what, int fd, long number, const void *data, size_t size) {
    char path[PATH], head[128];
    int error = errno;
    if (out >= 0 && name_of(fd, path)) {
        snprintf(head, sizeof head, "%s %lu %ld", what, inode(fd), number);
        put(head, data, size);
    }
    errno = error;
}

static void by_path(const char *what, int dir, const char *name, int result) {
    char path[PATH], head[2 * PATH];
    struct stat s;
    int error = errno;
    if (!result && (full(dir, name, path), within(path))) {
        snprintf(head, sizeof head, "%s %lu %s", what, lstat(path, &s) ? 0 : (unsigned long)s.st_ino, path);
        put(head, 0, 0);
    }
    errno = error;
}

static void by_paths(const char *what, int d1, const char *from, int d2, const char *to, int result) {
    char a[PATH], b[PATH], head[3 * PATH];
    int error = errno;
    if (!result && (full(d1, from, a), full(d2, to, b), within(a) || within(b))) {
        snprintf(head, sizeof head, "%s %s\t%s", what, a, b);
        put(head, 0, 0);
    }
    errno = error;
}

static int opened(int fd, int dir, const char *path, int flags, int existed) {
    if (fd >= 0 && (flags & O_CREAT) && !existed) by_path("create", dir, path, 0);
    else if (fd >= 0 && (flags & O_TRUNC)) by_file("cut", fd, 0, 0, 0);
    return fd;
}

static int exists(int dir, const char *path) {
    int error = errno, found = !faccessat(dir, path, F_OK, AT_SYMLINK_NOFOLLOW);
    errno = error;
    return found;
}

#define OPEN(name, parameters, dir, ...) int name parameters { \
    REAL(name); mode_t mode = 0; \
    if ((flags & O_CREAT) || (flags & O_TMPFILE) == O_TMPFILE) { \
        va_list rest; va_start(rest, flags); mode = va_arg(rest, mode_t); va_end(rest); \
    } \
    int existed = exists(dir, path); return opened(real(__VA_ARGS__, flags, mode), dir, path, flags, existed); }
OPEN(open, (const char *path, int flags, ...), AT_FDCWD, path)
OPEN(open64, (const char *path, int flags, ...), AT_FDCWD, path)
OPEN(openat, (int d, const char *path, int flags, ...), d, d, path)
OPEN(openat64, (int d, const char *path, int flags, ...), d, d, path)

static int no_space(int fd, long at) {
    char path[PATH];
    if (!full_disk || left != 1 || fd < 3 || fd == out || !name_of(fd, path)) return 0;
    by_file("full", fd, at, 0, 0);
    errno = ENOSPC;
    return 1;
}

ssize_t write(int fd, const void *data, size_t size) {
    REAL(write);
    struct stat s;
    long at = out < 0 || fd < 3 ? 0 : (fcntl(fd, F_GETFL) & O_APPEND) && !fstat(fd, &s) ? s.st_size : lseek(fd, 0, SEEK_CUR);
    if (no_space(fd, at)) return -1;
    ssize_t written = real(fd, data, size);
    if (written > 0 && fd > 2 && fd != out) by_file("write", fd, at, data, written);
    return written;
}

ssize_t writev(int fd, const struct iovec *parts, int count) {
    ssize_t total = 0;
    for (int i = 0; i < count; i++) {
        ssize_t written = write(fd, parts[i].iov_base, parts[i].iov_len);
        if (written < 0) return total ? total : written;
        total += written;
        if ((size_t)written < parts[i].iov_len) break;
    }
    return total;
}

ssize_t pwrite64(int fd, const void *data, size_t size, off64_t at) {
    REAL(pwrite64);
    if (no_space(fd, at)) return -1;
    ssize_t written = real(fd, data, size, at);
    if (written > 0) by_file("write", fd, at, data, written);
    return written;
}

/* Two threads can sync at the same time. One after the other, so that the
 * numbers of the changes say which of them fails. */
static int saved(int fd, int (*real)(int)) {
    static pthread_mutex_t turn = PTHREAD_MUTEX_INITIALIZER;
    char path[PATH];
    struct stat s;
    pthread_mutex_lock(&turn);
    int now = fails && !full_disk && left == 1 && out >= 0 && name_of(fd, path) && !fstat(fd, &s)
              && (directory ? S_ISDIR(s.st_mode) : S_ISREG(s.st_mode));
    int result = now ? -1 : real(fd);
    if (now || !result) by_file(now ? "fail" : "sync", fd, 0, 0, 0);
    pthread_mutex_unlock(&turn);
    if (now) errno = EIO;
    return result;
}
int fsync(int fd) { REAL(fsync); return saved(fd, real); }
int fdatasync(int fd) { REAL(fdatasync); return saved(fd, real); }
int ftruncate(int fd, off_t size) { REAL(ftruncate); int result = real(fd, size); if (!result) by_file("cut", fd, size, 0, 0); return result; }
int ftruncate64(int fd, off64_t size) { REAL(ftruncate64); int result = real(fd, size); if (!result) by_file("cut", fd, size, 0, 0); return result; }

int mkdir(const char *path, mode_t mode) { REAL(mkdir); int result = real(path, mode); by_path("mkdir", AT_FDCWD, path, result); return result; }
int unlink(const char *path) { REAL(unlink); int result = real(path); by_path("unlink", AT_FDCWD, path, result); return result; }
int rmdir(const char *path) { REAL(rmdir); int result = real(path); by_path("unlink", AT_FDCWD, path, result); return result; }
int unlinkat(int d, const char *path, int flags) { REAL(unlinkat); int result = real(d, path, flags); by_path("unlink", d, path, result); return result; }

int rename(const char *a, const char *b) { REAL(rename); int result = real(a, b); by_paths("rename", AT_FDCWD, a, AT_FDCWD, b, result); return result; }
int renameat2(int d1, const char *a, int d2, const char *b, unsigned flags) {
    REAL(renameat2);
    int result = real(d1, a, d2, b, flags);
    by_paths("rename", d1, a, d2, b, result);
    return result;
}
int link(const char *a, const char *b) { REAL(link); int result = real(a, b); by_paths("link", AT_FDCWD, a, AT_FDCWD, b, result); return result; }
int linkat(int d1, const char *a, int d2, const char *b, int flags) {
    REAL(linkat);
    int result = real(d1, a, d2, b, flags);
    by_paths("link", d1, a, d2, b, result);
    return result;
}
