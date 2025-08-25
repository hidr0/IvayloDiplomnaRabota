#ifndef SECURITY_H
#define SECURITY_H

#include <sys/socket.h>
#include "server_types.h"

#define CONNECTION_TIMEOUT 5
#define KEEPALIVE_IDLE 2
#define KEEPALIVE_INTERVAL 1
#define KEEPALIVE_PROBES 3
#define SO_LINGER_TIMEOUT 5

int configure_socket_options(int socket_fd);
int validate_client_ip(const char* ip_address);
int validate_sensor_data(const char* buffer, size_t length);
void drop_privileges(void);

#endif