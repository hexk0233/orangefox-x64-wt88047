// Tiny anonymous/static FTP server for wt86621 OFox rec kit (arm32 static build)
// usage: ftpd-arm [-p port] [-r root] [-u user] [-P pass]
#define _GNU_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <stdarg.h>
#include <string.h>
#include <unistd.h>
#include <errno.h>
#include <signal.h>
#include <ctype.h>
#include <dirent.h>
#include <fcntl.h>
#include <time.h>
#include <sys/types.h>
#include <sys/stat.h>
#include <sys/socket.h>
#include <sys/time.h>
#include <sys/wait.h>
#include <netinet/in.h>
#include <arpa/inet.h>

static char rootdir[1024] = "/data/media/0";
static int opt_port = 2121;
static char auth_user[64] = "";
static char auth_pass[64] = "";
static int require_auth = 0;

struct session {
    int ctrl;
    int pasv_fd;
    int active_set;
    struct sockaddr_in active;
    char cwd[1024];
    int logged;
    int rest;
    char rnfr[1024];
    int rnfr_set;
};

static void wr_all(int fd, const void *buf, size_t n) {
    const char *p = (const char *)buf;
    while (n > 0) {
        ssize_t r = write(fd, p, n);
        if (r < 0) { if (errno == EINTR) continue; break; }
        p += r; n -= r;
    }
}

static void replyf(int fd, const char *fmt, ...) {
    char buf[1100];
    va_list ap;
    va_start(ap, fmt);
    int n = vsnprintf(buf, sizeof(buf) - 2, fmt, ap);
    va_end(ap);
    if (n < 0) return;
    if (n > (int)sizeof(buf) - 3) n = sizeof(buf) - 3;
    buf[n++] = '\r'; buf[n++] = '\n'; buf[n] = 0;
    wr_all(fd, buf, n);
}

static void trim(char *s) {
    char *p = s;
    while (*p == ' ' || *p == '\t') p++;
    if (p != s) memmove(s, p, strlen(p) + 1);
    size_t l = strlen(s);
    while (l > 0 && (s[l-1] == ' ' || s[l-1] == '\t' || s[l-1] == '\r' || s[l-1] == '\n')) s[--l] = 0;
}

static int resolve(struct session *s, const char *arg, char *fspath, size_t fssz, char *clipath, size_t clsz) {
    char virt[2048];
    if (arg && arg[0] == '/') {
        snprintf(virt, sizeof(virt), "%s", arg);
    } else {
        const char *a = arg ? arg : "";
        while (*a == '/') a++;
        snprintf(virt, sizeof(virt), "%s/%s", s->cwd, a);
    }
    char *comps[256];
    int n = 0;
    char tmp[2048];
    snprintf(tmp, sizeof(tmp), "%s", virt);
    char *save = NULL;
    char *tok = strtok_r(tmp, "/", &save);
    while (tok) {
        if (!strcmp(tok, ".") || !*tok) {
        } else if (!strcmp(tok, "..")) {
            if (n > 0) n--;
        } else {
            if (n < 255) comps[n++] = tok;
        }
        tok = strtok_r(NULL, "/", &save);
    }
    char cp[1024];
    cp[0] = '/'; cp[1] = 0;
    size_t cl = 1;
    for (int i = 0; i < n; i++) {
        if (i) { if (cl + 1 < sizeof(cp)) cp[cl++] = '/'; }
        size_t l = strlen(comps[i]);
        if (cl + l + 1 >= sizeof(cp)) l = sizeof(cp) - cl - 2;
        memcpy(cp + cl, comps[i], l); cl += l; cp[cl] = 0;
    }
    if (clipath) snprintf(clipath, clsz, "%s", cp);
    snprintf(fspath, fssz, "%s%s", rootdir, (strcmp(cp, "/") == 0) ? "" : cp);
    return 0;
}

static int open_data(struct session *s) {
    int fd = -1;
    if (s->pasv_fd >= 0) {
        struct sockaddr_in cli;
        socklen_t cl = sizeof(cli);
        fd = accept(s->pasv_fd, (struct sockaddr *)&cli, &cl);
        close(s->pasv_fd); s->pasv_fd = -1;
    } else if (s->active_set) {
        fd = socket(AF_INET, SOCK_STREAM, 0);
        if (fd >= 0) {
            if (connect(fd, (struct sockaddr *)&s->active, sizeof(s->active)) < 0) {
                close(fd); fd = -1;
            }
        }
        s->active_set = 0;
    }
    if (fd >= 0) {
        struct timeval tv; tv.tv_sec = 120; tv.tv_usec = 0;
        setsockopt(fd, SOL_SOCKET, SO_RCVTIMEO, &tv, sizeof(tv));
        setsockopt(fd, SOL_SOCKET, SO_SNDTIMEO, &tv, sizeof(tv));
    }
    return fd;
}

static int setup_pasv(struct session *s) {
    if (s->pasv_fd >= 0) { close(s->pasv_fd); s->pasv_fd = -1; }
    s->active_set = 0;
    int lfd = socket(AF_INET, SOCK_STREAM, 0);
    if (lfd < 0) return -1;
    int one = 1;
    setsockopt(lfd, SOL_SOCKET, SO_REUSEADDR, &one, sizeof(one));
    struct sockaddr_in a;
    memset(&a, 0, sizeof(a));
    a.sin_family = AF_INET;
    a.sin_addr.s_addr = INADDR_ANY;
    a.sin_port = 0;
    if (bind(lfd, (struct sockaddr *)&a, sizeof(a)) < 0 || listen(lfd, 1) < 0) {
        close(lfd); return -1;
    }
    socklen_t al = sizeof(a);
    getsockname(lfd, (struct sockaddr *)&a, &al);
    s->pasv_fd = lfd;
    int port = ntohs(a.sin_port);
    struct sockaddr_in loc; socklen_t ll = sizeof(loc);
    memset(&loc, 0, sizeof(loc));
    getsockname(s->ctrl, (struct sockaddr *)&loc, &ll);
    unsigned char *ip = (unsigned char *)&loc.sin_addr;
    replyf(s->ctrl, "227 Entering Passive Mode (%u,%u,%u,%u,%u,%u).", ip[0], ip[1], ip[2], ip[3], port >> 8, port & 255);
    return 0;
}

static void ftype(mode_t m, char *o) {
    if (S_ISDIR(m)) o[0] = 'd';
    else if (S_ISLNK(m)) o[0] = 'l';
    else if (S_ISCHR(m)) o[0] = 'c';
    else if (S_ISBLK(m)) o[0] = 'b';
    else if (S_ISFIFO(m)) o[0] = 'p';
    else if (S_ISSOCK(m)) o[0] = 's';
    else o[0] = '-';
    o[1] = (m & S_IRUSR) ? 'r' : '-';
    o[2] = (m & S_IWUSR) ? 'w' : '-';
    o[3] = (m & S_IXUSR) ? 'x' : '-';
    o[4] = (m & S_IRGRP) ? 'r' : '-';
    o[5] = (m & S_IWGRP) ? 'w' : '-';
    o[6] = (m & S_IXGRP) ? 'x' : '-';
    o[7] = (m & S_IROTH) ? 'r' : '-';
    o[8] = (m & S_IWOTH) ? 'w' : '-';
    o[9] = (m & S_IXOTH) ? 'x' : '-';
    o[10] = 0;
}

static void send_list(struct session *s, int fd, const char *arg, int names_only) {
    char path[2048];
    char clean[1024];
    snprintf(clean, sizeof(clean), "%s", arg ? arg : "");
    trim(clean);
    char *p = clean;
    while (*p == '-') {
        while (*p && *p != ' ') p++;
        while (*p == ' ') p++;
    }
    if (!*p) strcpy(p, ".");
    resolve(s, p, path, sizeof(path), NULL, 0);
    DIR *d = opendir(path);
    if (!d) {
        struct stat st;
        if (stat(path, &st) == 0) {
            const char *base = strrchr(path, '/');
            base = base ? base + 1 : path;
            if (names_only) dprintf(fd, "%s\r\n", base);
            else {
                char t[16], tb[64]; ftype(st.st_mode, t); struct tm *tm = localtime(&st.st_mtime);
                strftime(tb, sizeof(tb), "%b %e %H:%M", tm);
                dprintf(fd, "%s 1 ftp ftp %11lld %s %s\r\n", t, (long long)st.st_size, tb, base);
            }
        }
        return;
    }
    struct dirent *de;
    while ((de = readdir(d)) != NULL) {
        if (!strcmp(de->d_name, ".") || !strcmp(de->d_name, "..")) continue;
        if (names_only) { dprintf(fd, "%s\r\n", de->d_name); continue; }
        char fp[2048];
        snprintf(fp, sizeof(fp), "%s/%s", path, de->d_name);
        struct stat st; memset(&st, 0, sizeof(st));
        if (lstat(fp, &st) != 0) continue;
        char t[16], tb[64];
        ftype(st.st_mode, t);
        struct tm *tm = localtime(&st.st_mtime);
        strftime(tb, sizeof(tb), "%b %e %H:%M", tm);
        dprintf(fd, "%s 1 ftp ftp %11lld %s %s\r\n", t, (long long)st.st_size, tb, de->d_name);
    }
    closedir(d);
}

static void handle_cmd(struct session *s, char *line) {
    trim(line);
    if (!*line) return;
    char *sp = strchr(line, ' ');
    char cmd[32];
    char *arg = "";
    if (sp) {
        size_t l = sp - line; if (l >= sizeof(cmd)) l = sizeof(cmd) - 1;
        memcpy(cmd, line, l); cmd[l] = 0;
        arg = sp + 1;
        while (*arg == ' ') arg++;
    } else {
        snprintf(cmd, sizeof(cmd), "%s", line);
    }
    for (char *p = cmd; *p; p++) *p = toupper((unsigned char)*p);
    fprintf(stderr, "CMD %s\n", cmd);

    if (!strcmp(cmd, "USER")) {
        if (require_auth && strcmp(arg, auth_user) != 0) { replyf(s->ctrl, "530 Login incorrect."); return; }
        s->logged = require_auth ? 2 : 1;
        replyf(s->ctrl, "331 Password required.");
        return;
    }
    if (!strcmp(cmd, "PASS")) {
        if (require_auth) {
            if (s->logged != 2 || strcmp(arg, auth_pass) != 0) { replyf(s->ctrl, "530 Login incorrect."); s->logged = 0; return; }
        }
        s->logged = 1;
        replyf(s->ctrl, "230 Login successful.");
        return;
    }
    if (!strcmp(cmd, "QUIT")) { replyf(s->ctrl, "221 Goodbye."); return; }
    if (!strcmp(cmd, "SYST")) { replyf(s->ctrl, "215 UNIX Type: L8"); return; }
    if (!strcmp(cmd, "NOOP")) { replyf(s->ctrl, "200 NOOP ok."); return; }
    if (!strcmp(cmd, "FEAT")) { replyf(s->ctrl, "211-Features:\r\n PASV\r\n EPSV\r\n SIZE\r\n MDTM\r\n UTF8\r\n211 End"); return; }
    if (!strcmp(cmd, "OPTS")) { replyf(s->ctrl, "200 OK"); return; }
    if (!strcmp(cmd, "CLNT")) { replyf(s->ctrl, "200 OK"); return; }
    if (!s->logged) { replyf(s->ctrl, "530 Please login with USER and PASS."); return; }

    if (!strcmp(cmd, "PWD") || !strcmp(cmd, "XPWD")) {
        replyf(s->ctrl, "257 \"%s\" is current directory.", s->cwd); return;
    }
    if (!strcmp(cmd, "CWD") || !strcmp(cmd, "XCWD")) {
        char path[2048], cp[1024];
        resolve(s, arg, path, sizeof(path), cp, sizeof(cp));
        struct stat st;
        if (stat(path, &st) == 0 && S_ISDIR(st.st_mode)) {
            snprintf(s->cwd, sizeof(s->cwd), "%s", cp);
            replyf(s->ctrl, "250 Directory successfully changed.");
        } else replyf(s->ctrl, "550 Failed to change directory.");
        return;
    }
    if (!strcmp(cmd, "CDUP") || !strcmp(cmd, "XCUP")) {
        char path[2048], cp[1024];
        resolve(s, "..", path, sizeof(path), cp, sizeof(cp));
        snprintf(s->cwd, sizeof(s->cwd), "%s", cp);
        replyf(s->ctrl, "250 Directory successfully changed."); return;
    }
    if (!strcmp(cmd, "TYPE")) { replyf(s->ctrl, "200 Switching to Binary mode."); return; }
    if (!strcmp(cmd, "MODE")) { replyf(s->ctrl, "200 Mode set."); return; }
    if (!strcmp(cmd, "STRU")) { replyf(s->ctrl, "200 Structure set."); return; }
    if (!strcmp(cmd, "TYPE")) { replyf(s->ctrl, "200 Type set."); return; }
    if (!strcmp(cmd, "PASV")) {
        if (setup_pasv(s) < 0) replyf(s->ctrl, "425 Can't open passive connection.");
        return;
    }
    if (!strcmp(cmd, "EPSV")) {
        if (s->pasv_fd >= 0) { close(s->pasv_fd); s->pasv_fd = -1; }
        s->active_set = 0;
        int lfd = socket(AF_INET, SOCK_STREAM, 0);
        if (lfd < 0) { replyf(s->ctrl, "425 Can't open passive connection."); return; }
        int one = 1; setsockopt(lfd, SOL_SOCKET, SO_REUSEADDR, &one, sizeof(one));
        struct sockaddr_in a; memset(&a, 0, sizeof(a));
        a.sin_family = AF_INET; a.sin_addr.s_addr = INADDR_ANY; a.sin_port = 0;
        if (bind(lfd, (struct sockaddr *)&a, sizeof(a)) < 0 || listen(lfd, 1) < 0) { close(lfd); replyf(s->ctrl, "425 Can't open passive connection."); return; }
        socklen_t al = sizeof(a); getsockname(lfd, (struct sockaddr *)&a, &al);
        s->pasv_fd = lfd;
        replyf(s->ctrl, "229 Entering Extended Passive Mode (|||%d|).", ntohs(a.sin_port));
        return;
    }
    if (!strcmp(cmd, "PORT")) {
        int h1,h2,h3,h4,p1,p2;
        if (sscanf(arg, "%d,%d,%d,%d,%d,%d", &h1,&h2,&h3,&h4,&p1,&p2) == 6) {
            if (s->pasv_fd >= 0) { close(s->pasv_fd); s->pasv_fd = -1; }
            memset(&s->active, 0, sizeof(s->active));
            s->active.sin_family = AF_INET;
            unsigned long ip = ((unsigned long)h1<<24)|((unsigned long)h2<<16)|((unsigned long)h3<<8)|(unsigned long)h4;
            s->active.sin_addr.s_addr = htonl(ip);
            s->active.sin_port = htons((p1<<8)|p2);
            s->active_set = 1;
            replyf(s->ctrl, "200 PORT command successful.");
        } else replyf(s->ctrl, "501 Could not parse PORT.");
        return;
    }
    if (!strcmp(cmd, "LIST") || !strcmp(cmd, "NLST")) {
        int names = !strcmp(cmd, "NLST");
        int d = open_data(s);
        if (d < 0) { replyf(s->ctrl, "425 Use PASV first."); return; }
        replyf(s->ctrl, "150 Here comes the directory listing.");
        send_list(s, d, arg, names);
        close(d);
        replyf(s->ctrl, "226 Directory send OK.");
        return;
    }
    if (!strcmp(cmd, "RETR")) {
        char path[2048];
        resolve(s, arg, path, sizeof(path), NULL, 0);
        int fd = open(path, O_RDONLY);
        if (fd < 0) { replyf(s->ctrl, "550 Failed to open file."); return; }
        struct stat st; fstat(fd, &st);
        int d = open_data(s);
        if (d < 0) { close(fd); replyf(s->ctrl, "425 Use PASV first."); return; }
        if (s->rest > 0) { lseek(fd, s->rest, SEEK_SET); s->rest = 0; }
        replyf(s->ctrl, "150 Opening BINARY mode data connection for %s (%lld bytes).", strrchr(path,'/') ? strrchr(path,'/')+1 : path, (long long)st.st_size);
        char buf[65536];
        ssize_t r;
        while ((r = read(fd, buf, sizeof(buf))) > 0) wr_all(d, buf, r);
        close(fd); close(d);
        replyf(s->ctrl, "226 Transfer complete.");
        return;
    }
    if (!strcmp(cmd, "STOR") || !strcmp(cmd, "APPE")) {
        char path[2048];
        resolve(s, arg, path, sizeof(path), NULL, 0);
        int flags = O_WRONLY | O_CREAT | (!strcmp(cmd, "APPE") ? O_APPEND : O_TRUNC);
        int fd = open(path, flags, 0644);
        if (fd < 0) { replyf(s->ctrl, "550 Cannot create file."); return; }
        int d = open_data(s);
        if (d < 0) { close(fd); replyf(s->ctrl, "425 Use PASV first."); return; }
        if (s->rest > 0) { lseek(fd, s->rest, SEEK_SET); s->rest = 0; }
        replyf(s->ctrl, "150 Ok to send data.");
        char buf[65536];
        ssize_t r;
        while ((r = read(d, buf, sizeof(buf))) > 0) {
            ssize_t off = 0;
            while (off < r) { ssize_t w = write(fd, buf + off, r - off); if (w <= 0) break; off += w; }
        }
        close(fd); close(d);
        replyf(s->ctrl, "226 Transfer complete.");
        return;
    }
    if (!strcmp(cmd, "REST")) {
        s->rest = atoi(arg);
        replyf(s->ctrl, "350 Restarting at %d.", s->rest); return;
    }
    if (!strcmp(cmd, "SIZE")) {
        char path[2048]; resolve(s, arg, path, sizeof(path), NULL, 0);
        struct stat st;
        if (stat(path, &st) == 0 && S_ISREG(st.st_mode)) replyf(s->ctrl, "213 %lld", (long long)st.st_size);
        else replyf(s->ctrl, "550 Could not get file size.");
        return;
    }
    if (!strcmp(cmd, "MDTM")) {
        char path[2048]; resolve(s, arg, path, sizeof(path), NULL, 0);
        struct stat st;
        if (stat(path, &st) == 0) {
            struct tm *tm = gmtime(&st.st_mtime);
            char tb[32]; strftime(tb, sizeof(tb), "%Y%m%d%H%M%S", tm);
            replyf(s->ctrl, "213 %s", tb);
        } else replyf(s->ctrl, "550 No such file.");
        return;
    }
    if (!strcmp(cmd, "DELE")) {
        char path[2048]; resolve(s, arg, path, sizeof(path), NULL, 0);
        if (unlink(path) == 0) replyf(s->ctrl, "250 Delete operation successful.");
        else replyf(s->ctrl, "550 Delete operation failed.");
        return;
    }
    if (!strcmp(cmd, "MKD") || !strcmp(cmd, "XMKD")) {
        char path[2048], cp[1024]; resolve(s, arg, path, sizeof(path), cp, sizeof(cp));
        if (mkdir(path, 0755) == 0) replyf(s->ctrl, "257 \"%s\" created.", cp);
        else replyf(s->ctrl, "550 Create directory operation failed.");
        return;
    }
    if (!strcmp(cmd, "RMD") || !strcmp(cmd, "XRMD")) {
        char path[2048]; resolve(s, arg, path, sizeof(path), NULL, 0);
        if (rmdir(path) == 0) replyf(s->ctrl, "250 Remove directory operation successful.");
        else replyf(s->ctrl, "550 Remove directory operation failed.");
        return;
    }
    if (!strcmp(cmd, "RNFR")) {
        resolve(s, arg, s->rnfr, sizeof(s->rnfr), NULL, 0);
        s->rnfr_set = 1;
        replyf(s->ctrl, "350 Ready for RNTO."); return;
    }
    if (!strcmp(cmd, "RNTO")) {
        char path[2048]; resolve(s, arg, path, sizeof(path), NULL, 0);
        if (s->rnfr_set && rename(s->rnfr, path) == 0) replyf(s->ctrl, "250 Rename successful.");
        else replyf(s->ctrl, "550 Rename failed.");
        s->rnfr_set = 0; return;
    }
    if (!strcmp(cmd, "ABOR")) { replyf(s->ctrl, "226 ABOR ok."); return; }
    if (!strcmp(cmd, "HELP")) { replyf(s->ctrl, "214 Help OK"); return; }
    replyf(s->ctrl, "502 Command not implemented.");
}

static void handle_session(int fd) {
    struct session s;
    memset(&s, 0, sizeof(s));
    s.ctrl = fd; s.pasv_fd = -1;
    strcpy(s.cwd, "/");
    struct timeval tv; tv.tv_sec = 300; tv.tv_usec = 0;
    setsockopt(fd, SOL_SOCKET, SO_RCVTIMEO, &tv, sizeof(tv));
    setsockopt(fd, SOL_SOCKET, SO_SNDTIMEO, &tv, sizeof(tv));
    replyf(fd, "220 wt86621 tiny ftpd ready.");
    char line[1500];
    size_t pos = 0;
    for (;;) {
        char c;
        ssize_t r = read(fd, &c, 1);
        if (r <= 0) break;
        if (c == '\n') {
            line[pos] = 0; pos = 0;
            handle_cmd(&s, line);
            if (!strncmp(line, "QUIT", 4) && (line[4] == 0 || line[4] == ' ' || line[4] == '\r')) break;
        } else if (pos < sizeof(line) - 1) {
            line[pos++] = c;
        }
    }
    if (s.pasv_fd >= 0) close(s.pasv_fd);
    close(fd);
}

int main(int argc, char **argv) {
    for (int i = 1; i < argc; i++) {
        if (!strcmp(argv[i], "-p") && i + 1 < argc) opt_port = atoi(argv[++i]);
        else if (!strcmp(argv[i], "-r") && i + 1 < argc) snprintf(rootdir, sizeof(rootdir), "%s", argv[++i]);
        else if (!strcmp(argv[i], "-u") && i + 1 < argc) { snprintf(auth_user, sizeof(auth_user), "%s", argv[++i]); require_auth = 1; }
        else if (!strcmp(argv[i], "-P") && i + 1 < argc) { snprintf(auth_pass, sizeof(auth_pass), "%s", argv[++i]); require_auth = 1; }
    }
    size_t rl = strlen(rootdir);
    while (rl > 1 && rootdir[rl-1] == '/') rootdir[--rl] = 0;
    signal(SIGCHLD, SIG_IGN);
    signal(SIGPIPE, SIG_IGN);
    setvbuf(stdout, NULL, _IOLBF, 0);
    fprintf(stderr, "ftpd root=%s port=%d auth=%d\n", rootdir, opt_port, require_auth);
    int lfd = socket(AF_INET, SOCK_STREAM, 0);
    if (lfd < 0) { perror("socket"); return 1; }
    int one = 1;
    setsockopt(lfd, SOL_SOCKET, SO_REUSEADDR, &one, sizeof(one));
    struct sockaddr_in a; memset(&a, 0, sizeof(a));
    a.sin_family = AF_INET; a.sin_addr.s_addr = INADDR_ANY; a.sin_port = htons(opt_port);
    if (bind(lfd, (struct sockaddr *)&a, sizeof(a)) < 0) { perror("bind"); return 1; }
    if (listen(lfd, 5) < 0) { perror("listen"); return 1; }
    fprintf(stderr, "ftpd listening on port %d\n", opt_port);
    for (;;) {
        struct sockaddr_in cli; socklen_t cl = sizeof(cli);
        int cfd = accept(lfd, (struct sockaddr *)&cli, &cl);
        if (cfd < 0) { if (errno == EINTR) continue; perror("accept"); sleep(1); continue; }
        fprintf(stderr, "conn from %s:%d\n", inet_ntoa(cli.sin_addr), ntohs(cli.sin_port));
        pid_t p = fork();
        if (p == 0) {
            close(lfd);
            handle_session(cfd);
            _exit(0);
        }
        close(cfd);
    }
}
