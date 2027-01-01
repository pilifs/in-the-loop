/* Write down every change that a program makes to files below a folder.
 *
 * Preload it with LD_PRELOAD. POWERCUT_ROOT names the folder and POWERCUT_LOG
 * the file to write to. One record is "WHAT INODE REST SIZE", a line break,
 * SIZE bytes of data and a line break. The sync of a folder is a "folder".
 * With POWERCUT_KILL=N the program is
 * killed right after its change number N. With POWERCUT_FAIL=N its sync number
 * N of a file fails, with POWERCUT_FAIL_DIR=N that of a folder, and with
 * POWERCUT_FULL=N its write number N finds the disk full.
 *
 * Threads take turns, each with an operation and its record. So a kill never
 * hits another one in between, and the log has the true order.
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

static int out = -1, kills = 0, fails = 0, fails_folder = 0, full = 0;
static const char *root;
static pthread_mutex_t turn = PTHREAD_MUTEX_INITIALIZER;
static void enter(void) { if (out >= 0) pthread_mutex_lock(&turn); }
static void leave(void) { if (out >= 0) pthread_mutex_unlock(&turn); }

static int number(const char *name) { const char *text = getenv(name); return text ? atoi(text) : 0; }

__attribute__((constructor)) static void begin(void) {
    const char *log = getenv("POWERCUT_LOG");
    root = getenv("POWERCUT_ROOT");
    kills = number("POWERCUT_KILL");
    fails = number("POWERCUT_FAIL");
    fails_folder = number("POWERCUT_FAIL_DIR");
    full = number("POWERCUT_FULL");
    if (root && log) out = syscall(SYS_openat, AT_FDCWD, log, O_WRONLY | O_APPEND | O_CREAT | O_CLOEXEC, 0600);
}

static void put(const char *head, const void *data, size_t size) {
    char line[3 * PATH];
    int length = snprintf(line, sizeof line, "%s %zu\n", head, size);
    if (out < 0) return;
    syscall(SYS_write, out, line, length);
    if (size) syscall(SYS_write, out, data, size);
    syscall(SYS_write, out, "\n", 1);
    if (kills && !--kills) raise(SIGKILL);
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

static void whole(int dir, const char *path, char *to) {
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
    if (!result && (whole(dir, name, path), within(path))) {
        snprintf(head, sizeof head, "%s %lu %s", what, lstat(path, &s) ? 0 : (unsigned long)s.st_ino, path);
        put(head, 0, 0);
    }
    errno = error;
}

static void by_paths(const char *what, int d1, const char *from, int d2, const char *to, int result) {
    char a[PATH], b[PATH], head[3 * PATH];
    int error = errno;
    if (!result && (whole(d1, from, a), whole(d2, to, b), within(a) || within(b))) {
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
    enter(); \
    int existed = exists(dir, path), fd = opened(real(__VA_ARGS__, flags, mode), dir, path, flags, existed); \
    leave(); return fd; }
OPEN(open, (const char *path, int flags, ...), AT_FDCWD, path)
OPEN(open64, (const char *path, int flags, ...), AT_FDCWD, path)
OPEN(openat, (int d, const char *path, int flags, ...), d, d, path)
OPEN(openat64, (int d, const char *path, int flags, ...), d, d, path)

static int no_space(int fd, long at) {
    char path[PATH];
    if (!full || fd < 3 || fd == out || !name_of(fd, path) || --full) return 0;
    by_file("full", fd, at, 0, 0);
    errno = ENOSPC;
    return 1;
}

ssize_t write(int fd, const void *data, size_t size) {
    REAL(write);
    if (out < 0 || fd < 3 || fd == out) return real(fd, data, size);
    struct stat s;
    enter();
    long at = (fcntl(fd, F_GETFL) & O_APPEND) && !fstat(fd, &s) ? s.st_size : lseek(fd, 0, SEEK_CUR);
    ssize_t written = no_space(fd, at) ? -1 : real(fd, data, size);
    if (written > 0) by_file("write", fd, at, data, written);
    leave();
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
    enter();
    ssize_t written = no_space(fd, at) ? -1 : real(fd, data, size, at);
    if (written > 0) by_file("write", fd, at, data, written);
    leave();
    return written;
}

static int saved(int fd, int (*real)(int)) {
    char path[PATH];
    struct stat s;
    enter();
    int *left = out < 0 || !name_of(fd, path) || fstat(fd, &s) ? 0 : S_ISDIR(s.st_mode) ? &fails_folder : &fails;
    int now = left && *left && !--*left;
    int result = now ? -1 : real(fd);
    if (now || !result) by_file(now ? "fail" : left == &fails_folder ? "folder" : "sync", fd, 0, 0, 0);
    leave();
    if (now) errno = EIO;
    return result;
}
int fsync(int fd) { REAL(fsync); return saved(fd, real); }
int fdatasync(int fd) { REAL(fdatasync); return saved(fd, real); }
#define DO(call, record) enter(); int result = call; record; leave(); return result
int ftruncate(int fd, off_t size) { REAL(ftruncate); DO(real(fd, size), if (!result) by_file("cut", fd, size, 0, 0)); }
int ftruncate64(int fd, off64_t size) { REAL(ftruncate64); DO(real(fd, size), if (!result) by_file("cut", fd, size, 0, 0)); }

int mkdir(const char *path, mode_t mode) { REAL(mkdir); DO(real(path, mode), by_path("mkdir", AT_FDCWD, path, result)); }
int unlink(const char *path) { REAL(unlink); DO(real(path), by_path("unlink", AT_FDCWD, path, result)); }
int rmdir(const char *path) { REAL(rmdir); DO(real(path), by_path("unlink", AT_FDCWD, path, result)); }
int unlinkat(int d, const char *path, int flags) { REAL(unlinkat); DO(real(d, path, flags), by_path("unlink", d, path, result)); }

int rename(const char *a, const char *b) { REAL(rename); DO(real(a, b), by_paths("rename", AT_FDCWD, a, AT_FDCWD, b, result)); }
int renameat2(int d1, const char *a, int d2, const char *b, unsigned flags) { REAL(renameat2); DO(real(d1, a, d2, b, flags), by_paths("rename", d1, a, d2, b, result)); }
int link(const char *a, const char *b) { REAL(link); DO(real(a, b), by_paths("link", AT_FDCWD, a, AT_FDCWD, b, result)); }
int linkat(int d1, const char *a, int d2, const char *b, int flags) { REAL(linkat); DO(real(d1, a, d2, b, flags), by_paths("link", d1, a, d2, b, result)); }
