#ifndef SSL_MANAGER_H
#define SSL_MANAGER_H

#include <openssl/ssl.h>
#include <openssl/err.h>

typedef struct {
    SSL_CTX* ctx;
    const char* cert_file;
    const char* key_file;
    const char* ca_file;
} SSLConfig;


int initialize_ssl(SSLConfig* config);
void cleanup_ssl(SSLConfig* config);
int accept_ssl_connection(int client_socket, SSLConfig* config, SSL** ssl);
int verify_client_certificate(SSL* ssl);

#endif