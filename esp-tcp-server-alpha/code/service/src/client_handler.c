#include <sys/socket.h>
#include <stdio.h>
#include <unistd.h>
#include <string.h>
#include <arpa/inet.h>
#include <sys/time.h>
#include <errno.h>

#include "../incl/logging.h"
#include "../incl/client_handler.h"
#include "../incl/security.h"

Client* init_client(int client_socket, struct sockaddr_in address, int slot) {
    Client* client = &server.clients[slot];
    client->socket_fd = client_socket;
    client->addr = address;
    client->last_activity = time(NULL);
    client->state = DEVICE_CONNECTED;
    inet_ntop(AF_INET, &address.sin_addr, client->ip_address, INET_ADDRSTRLEN);

    if (accept_ssl_connection(client_socket, &server.ssl_config, &client->ssl) < 0) {
        LOG(LOG_LEVEL_ERROR, "SSL connection failed for client %d\n", client->id);
        cleanup_client(client);
        return NULL;
    }
    
    return client;
}

void cleanup_client(Client* client) {
    pthread_mutex_lock(&client->mutex);
    if (client->ssl) {
        SSL_shutdown(client->ssl);
        SSL_free(client->ssl);
        client->ssl = NULL;
    }
    if (client->socket_fd != -1) {
        close(client->socket_fd);
        client->socket_fd = -1;
    }
    client->state = DEVICE_DISCONNECTED;
    client->last_activity = 0;
    memset(client->ip_address, 0, INET_ADDRSTRLEN);
    pthread_mutex_unlock(&client->mutex);
}

static void handle_ssl_error(Client* client, int ssl_error);
static void update_client_data(Client* client, const char* sensor_data);

void* handle_connection(void* arg) {
    Client* client = (Client*)arg;
    char buffer[BUFFER_SIZE];
    struct timeval tv = {.tv_sec = 1, .tv_usec = 0};
    
    if (setsockopt(client->socket_fd, SOL_SOCKET, SO_RCVTIMEO, &tv, sizeof(tv)) < 0) {
        LOG(LOG_LEVEL_ERROR, "Failed to set socket timeout for device %d: %s", 
            client->id, strerror(errno));
    }
    
    LOG(LOG_LEVEL_INFO, "ESP32 Device %d connected from %s using %s", 
        client->id, client->ip_address, SSL_get_version(client->ssl));
    
    while (server.is_running) {
        fd_set read_fds;
        FD_ZERO(&read_fds);
        FD_SET(client->socket_fd, &read_fds);
        
        struct timeval select_timeout = {.tv_sec = 0, .tv_usec = 100000};
        int ready = select(client->socket_fd + 1, &read_fds, NULL, NULL, &select_timeout);
        
        if (ready < 0) {
            if (errno == EINTR) continue;
            LOG(LOG_LEVEL_ERROR, "Select error for device %d: %s", 
                client->id, strerror(errno));
            break;
        }
        
        if (ready == 0) {
            // Send SSL heartbeat instead of empty message
            if (SSL_write(client->ssl, "", 0) < 0) {
                LOG(LOG_LEVEL_WARN, "Device %d connection lost", client->id);
                break;
            }
            
            pthread_mutex_lock(&client->mutex);
            time_t current_time = time(NULL);
            if (current_time - client->last_activity > CONNECTION_TIMEOUT) {
                pthread_mutex_unlock(&client->mutex);
                LOG(LOG_LEVEL_WARN, "Device %d connection timed out", client->id);
                break;
            }
            pthread_mutex_unlock(&client->mutex);
            continue;
        }
        
        int bytes_received = SSL_read(client->ssl, buffer, BUFFER_SIZE - 1);
        
        if (bytes_received <= 0) {
            int ssl_error = SSL_get_error(client->ssl, bytes_received);
            handle_ssl_error(client, ssl_error);
            break;
        }
        
        buffer[bytes_received] = '\0';
        if (validate_sensor_data(buffer, bytes_received) != 0) {
            LOG(LOG_LEVEL_WARN, "Invalid sensor data from device %d, received %d bytes", 
                client->id, bytes_received);
            continue;
        }
        
        update_client_data(client, buffer);
    }
    
    cleanup_client(client);
    return NULL;
}

static void handle_ssl_error(Client* client, int ssl_error) {
    switch (ssl_error) {
        case SSL_ERROR_ZERO_RETURN:
            LOG(LOG_LEVEL_INFO, "Device %d disconnected gracefully", client->id);
            break;
        case SSL_ERROR_SYSCALL:
            if (errno == ECONNRESET) {
                LOG(LOG_LEVEL_INFO, "Device %d connection reset by peer", client->id);
            } else if (errno == ETIMEDOUT) {
                LOG(LOG_LEVEL_INFO, "Device %d connection timed out", client->id);
            } else if (errno != EAGAIN && errno != EWOULDBLOCK) {
                LOG(LOG_LEVEL_ERROR, "SSL recv error for device %d: %s",
                    client->id, strerror(errno));
            }
            break;
        case SSL_ERROR_WANT_READ:
        case SSL_ERROR_WANT_WRITE:
            // Non-fatal errors
            break;
        default:
            LOG(LOG_LEVEL_ERROR, "Unexpected SSL error for device %d: %d",
                client->id, ssl_error);
            break;
    }
}


static void update_client_data(Client* client, const char* sensor_data) {
    pthread_mutex_lock(&client->mutex);
    memcpy(client->sensor_data, sensor_data, 17);
    client->last_activity = time(NULL);
    LOG(LOG_LEVEL_DEBUG, "Device %d sensor state: 0x%02X 0x%02X 0x%02X 0x%02X 0x%02X", 
        client->id, 
        client->sensor_data[0], client->sensor_data[1], 
        client->sensor_data[2], client->sensor_data[3], 
        client->sensor_data[4]);
    pthread_mutex_unlock(&client->mutex);
}