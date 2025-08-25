#include <errno.h>
#include <sys/select.h>
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include <unistd.h>
#include <sys/socket.h>
#include <arpa/inet.h>
#include <sys/time.h>
#include <asm-generic/socket.h>

#include "../incl/server_types.h"
#include "../incl/logging.h"
#include "../incl/client_handler.h"
#include "../incl/security.h"
#include "../incl/ssl_manager.h"

ServerContext server = {
    .server_socket = -1,
    .port = DEFAULT_PORT,
    .is_running = 1
};


int setup_server_socket(void);
void init_server(void);
void setup_server(void);


unsigned short get_configured_port() {
    FILE *file = fopen("/etc/esp-tcp-server/server.conf", "r");
    if (!file) {
        return DEFAULT_PORT;
    }

    char line[256];
    unsigned short port = DEFAULT_PORT;

    while (fgets(line, sizeof(line), file)) {
        if (sscanf(line, "PORT=%hu", &port) == 1) {
            break;
        }
    }

    fclose(file);
    return port;
}



void shutdown_server(int signum) {
    LOG(LOG_LEVEL_INFO, "Shutting down server (Signal %d received)\n", signum);
    
    server.is_running = 0;
    
    pthread_mutex_lock(&server.server_mutex);
    
    for (int i = 0; i < MAX_CLIENTS; i++) {
        if (server.clients[i].socket_fd != -1) {
            pthread_join(server.clients[i].thread_id, NULL);
            cleanup_client(&server.clients[i]);
            pthread_mutex_destroy(&server.clients[i].mutex);
        }
    }
    
    if (server.server_socket != -1) {
        close(server.server_socket);
        server.server_socket = -1;
    }
    
    pthread_mutex_destroy(&server.server_mutex);
    
    exit(EXIT_SUCCESS);
}




void setup_server(){
    
    signal(SIGINT, shutdown_server);
    signal(SIGTERM, shutdown_server);

    #ifdef USE_SYSTEMD
        log_init("esp-tcp-server", 1);
    #else
        log_init("esp-tcp-server", 0);
    #endif

    server.ssl_config.cert_file = "/etc/esp-tcp-server/certs/server.crt";
    server.ssl_config.key_file = "/etc/esp-tcp-server/certs/server.key";
    server.ssl_config.ca_file = "/etc/esp-tcp-server/certs/ca.crt";

    if (initialize_ssl(&server.ssl_config) < 0) {
        LOG(LOG_LEVEL_ERROR, "SSL initialization failed\n");
        exit(EXIT_FAILURE);
    }

    init_server();
    
    drop_privileges();
    if (setup_server_socket() < 0) {
        LOG(LOG_LEVEL_ERROR, "Server initialization failed\n");
        log_cleanup();
        exit(EXIT_FAILURE);
    }


    LOG(LOG_LEVEL_INFO, "Server started on port %d\n", server.port);
}

void init_server(void) {
    pthread_mutex_init(&server.server_mutex, NULL);
    
    for (int i = 0; i < MAX_CLIENTS; i++) {
        server.clients[i].socket_fd = -1;
        server.port = get_configured_port();
        server.clients[i].state = DEVICE_DISCONNECTED;
        server.clients[i].id = i + 1;
        pthread_mutex_init(&server.clients[i].mutex, NULL);
        memset(server.clients[i].ip_address, 0, INET_ADDRSTRLEN);
    }
}


int setup_server_socket(void) {
    server.server_socket = socket(AF_INET, SOCK_STREAM, 0);

    if (server.server_socket < 0) {
        LOG(LOG_LEVEL_ERROR, "Failed to create server socket: %s\n", strerror(errno));
        return -1;
    }

    if (configure_socket_options(server.server_socket) < 0) {
        close(server.server_socket);
        return -1;
    }

    struct sockaddr_in server_addr = {
        .sin_family = AF_INET,
        .sin_addr.s_addr = INADDR_ANY,
        .sin_port = htons(server.port)
    };

    if (bind(server.server_socket, (struct sockaddr*)&server_addr, sizeof(server_addr)) < 0) {
        LOG(LOG_LEVEL_ERROR, "Bind failed: %s\n", strerror(errno));
        close(server.server_socket);
        return -1;
    }

    if (listen(server.server_socket, MAX_CLIENTS) < 0) {
        LOG(LOG_LEVEL_ERROR, "Listen failed: %s\n", strerror(errno));
        close(server.server_socket);
        return -1;
    }

    return 0;
}

int main(void) {
    
    setup_server();
    
   
    while (server.is_running) {
        struct sockaddr_in client_addr;
        socklen_t addr_len = sizeof(client_addr);
        
        int client_socket = accept(server.server_socket, (struct sockaddr*)&client_addr, &addr_len);
        
        if (client_socket < 0) {
            if (errno == EINTR) continue;
            LOG(LOG_LEVEL_ERROR, "Accept failed: %s\n", strerror(errno));
            continue;
        }
        
        pthread_mutex_lock(&server.server_mutex);
        
        int slot = -1;
        for (int i = 0; i < MAX_CLIENTS; i++) {
            if (server.clients[i].state == DEVICE_DISCONNECTED) {
                slot = i;
                break;
            }
        }
        
        if (slot == -1) {
            LOG(LOG_LEVEL_WARN, "Connection rejected - maximum devices connected\n");
            close(client_socket);
            pthread_mutex_unlock(&server.server_mutex);
            continue;
        }
        
       Client* client = init_client(client_socket,client_addr,slot);
        
        if (pthread_create(&client->thread_id, NULL, handle_connection, client) != 0) {
            LOG(LOG_LEVEL_ERROR, "Failed to create thread for device %d\n", slot + 1);
            cleanup_client(client);
            pthread_mutex_unlock(&server.server_mutex);
            continue;
        }
        
        pthread_mutex_unlock(&server.server_mutex);
    }
    
    log_cleanup();
    return 0;
}