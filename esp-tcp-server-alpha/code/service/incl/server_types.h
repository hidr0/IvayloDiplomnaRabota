#ifndef SERVER_TYPES_H
#define SERVER_TYPES_H

#include <netinet/in.h>
#include <pthread.h>
#include <time.h>
#include <signal.h>

#include "ssl_manager.h"

#define MAX_CLIENTS 2
#define BUFFER_SIZE 128
#define DEFAULT_PORT 2000
#define IP_ADDR_LEN INET_ADDRSTRLEN

typedef enum {
    DEVICE_DISCONNECTED,
    DEVICE_CONNECTED,
    DEVICE_ERROR
} ConnectionState;


typedef struct {
    int socket_fd;
    struct sockaddr_in addr;
    pthread_t thread_id;
    int id;
    time_t last_activity;
    ConnectionState state;
    uint8_t sensor_data[18];
    pthread_mutex_t mutex;
    char ip_address[IP_ADDR_LEN];
    SSL* ssl;
} Client;

typedef struct {
    int server_socket;
    unsigned short port;
    volatile sig_atomic_t is_running;
    Client clients[MAX_CLIENTS];
    pthread_mutex_t server_mutex;
    SSLConfig ssl_config;
} ServerContext;

extern ServerContext server;

#endif