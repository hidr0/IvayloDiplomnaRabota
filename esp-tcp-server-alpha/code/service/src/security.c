#include <string.h>
#include <errno.h>
#include <unistd.h>
#include <pwd.h>
#include <grp.h>

#include <stdio.h>
#include <stdlib.h>
#include <asm-generic/socket.h>

#include "../incl/logging.h"
#include "../incl/security.h"

int configure_socket_options(int socket_fd) {
    int optval = 1;

    struct linger so_linger = {1, SO_LINGER_TIMEOUT};

    if (setsockopt(socket_fd, SOL_SOCKET, SO_REUSEADDR | SO_REUSEPORT, &optval, sizeof(optval)) < 0 ||
        setsockopt(socket_fd, SOL_SOCKET, SO_LINGER, &so_linger, sizeof(so_linger)) < 0 ||
        setsockopt(socket_fd, SOL_SOCKET, SO_KEEPALIVE, &optval, sizeof(optval)) < 0) {
        LOG(LOG_LEVEL_ERROR, "Failed to set socket options: %s\n", strerror(errno));
        return -1;
    }

    #ifdef TCP_KEEPIDLE
    optval = KEEPALIVE_IDLE;
    setsockopt(socket_fd, IPPROTO_TCP, TCP_KEEPIDLE, &optval, sizeof(optval));
    #endif

    #ifdef TCP_KEEPINTVL
    optval = KEEPALIVE_INTERVAL;
    setsockopt(socket_fd, IPPROTO_TCP, TCP_KEEPINTVL, &optval, sizeof(optval));
    #endif

    #ifdef TCP_KEEPCNT
    optval = KEEPALIVE_PROBES;
    setsockopt(socket_fd, IPPROTO_TCP, TCP_KEEPCNT, &optval, sizeof(optval));
    #endif

    return 0;
}

int validate_client_ip(const char* ip_address) {
    // Add IP whitelist/blacklist logic here
    // For now, just basic validation
    if (!ip_address || strlen(ip_address) < 7) {
        return -1;
    }
    return 0;
}

int validate_sensor_data(const char* buffer, size_t length) {
    if (!buffer || length == 0) {
        return -1;
    }
    
    if (length != 17) {
        return -1;
    }
    
    
    return 0;  
}


void drop_privileges(void) {
    const char* nobody_user = "nobody";
    struct passwd* pwd = getpwnam(nobody_user);
    
    if (pwd) {
        if (setgid(pwd->pw_gid) != 0 || setuid(pwd->pw_uid) != 0) {
            LOG(LOG_LEVEL_ERROR, "Failed to drop privileges: %s", strerror(errno));
            exit(EXIT_FAILURE);
        }
    }
}