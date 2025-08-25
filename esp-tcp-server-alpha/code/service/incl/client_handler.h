#ifndef CLIENT_HANDLER_H
#define CLIENT_HANDLER_H

#include "server_types.h"

void* handle_connection(void* arg);
void cleanup_client(Client* client);
Client* init_client(int client_socket, struct sockaddr_in address, int slot);

#endif