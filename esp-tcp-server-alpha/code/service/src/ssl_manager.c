#include <string.h>
#include <openssl/ssl.h>
#include <openssl/err.h>
#include <openssl/x509.h>

#include "../incl/logging.h"
#include "../incl/ssl_manager.h"


static void format_cert_fingerprint(X509 *cert, char *buffer, size_t buffer_size) {
    unsigned char md[EVP_MAX_MD_SIZE];
    unsigned int n;
    
    if (X509_digest(cert, EVP_sha256(), md, &n)) {
        char *p = buffer;
        for (unsigned int i = 0; i < n && (size_t)(p - buffer) < buffer_size - 4; i++) {
            p += snprintf(p, buffer_size - (p - buffer), "%02X:", md[i]);
        }
        if (p > buffer) {
            *(p-1) = '\0'; 
        }
    } else {
        strncpy(buffer, "Fingerprint unavailable", buffer_size);
        buffer[buffer_size - 1] = '\0'; 
    }
}


static int verify_callback(int preverify_ok, X509_STORE_CTX* ctx) {
    X509* cert = X509_STORE_CTX_get_current_cert(ctx);
    char subject[256] = {0};
    
    if (cert) {
        X509_NAME_oneline(X509_get_subject_name(cert), subject, sizeof(subject));
    }
    
    if (!preverify_ok) {
        int depth = X509_STORE_CTX_get_error_depth(ctx);
        int err = X509_STORE_CTX_get_error(ctx);
        char issuer[256] = {0};
        char fingerprint[EVP_MAX_MD_SIZE * 3] = {0};
        
        if (cert) {
            X509_NAME_oneline(X509_get_issuer_name(cert), issuer, sizeof(issuer));
            format_cert_fingerprint(cert, fingerprint, sizeof(fingerprint));
        }
        
        LOG(LOG_LEVEL_ERROR, "Certificate verification failed:");
        LOG(LOG_LEVEL_ERROR, "  Depth: %d", depth);
        LOG(LOG_LEVEL_ERROR, "  Error: %d (%s)", err, X509_verify_cert_error_string(err));
        LOG(LOG_LEVEL_ERROR, "  Subject: %s", subject);
        LOG(LOG_LEVEL_ERROR, "  Issuer: %s", issuer);
        LOG(LOG_LEVEL_ERROR, "  Fingerprint: %s", fingerprint);
    } else {
        LOG(LOG_LEVEL_DEBUG, "Certificate accepted: %s", subject);
    }
    
    return preverify_ok;
}


static void log_openssl_errors(const char* prefix) {
    unsigned long err;
    char err_str[256];
    
    while ((err = ERR_get_error())) {
        ERR_error_string_n(err, err_str, sizeof(err_str));
        LOG(LOG_LEVEL_ERROR, "%s: %s", prefix, err_str);
    }
}


int initialize_ssl(SSLConfig* config) {
    if (!config || !config->cert_file || !config->key_file || !config->ca_file) {
        LOG(LOG_LEVEL_ERROR, "Invalid SSL configuration");
        return -1;
    }
    
    if (OPENSSL_init_ssl(OPENSSL_INIT_LOAD_SSL_STRINGS | 
                         OPENSSL_INIT_LOAD_CRYPTO_STRINGS, NULL) == 0) {
        LOG(LOG_LEVEL_ERROR, "Failed to initialize OpenSSL");
        log_openssl_errors("OpenSSL initialization failed");
        return -1;
    }
    
    const SSL_METHOD* method = TLS_server_method();
    config->ctx = SSL_CTX_new(method);
    
    if (!config->ctx) {
        LOG(LOG_LEVEL_ERROR, "Failed to create SSL context");
        log_openssl_errors("SSL context creation failed");
        return -1;
    }
    
    SSL_CTX_set_min_proto_version(config->ctx, TLS1_2_VERSION);
    SSL_CTX_set_max_proto_version(config->ctx, TLS1_2_VERSION);
    
    SSL_CTX_set_verify(config->ctx, SSL_VERIFY_PEER | SSL_VERIFY_FAIL_IF_NO_PEER_CERT, verify_callback);
    SSL_CTX_set_verify_depth(config->ctx, 4);
    
    if (!SSL_CTX_set_cipher_list(config->ctx, 
            "ECDHE-RSA-AES256-GCM-SHA384:ECDHE-ECDSA-AES256-GCM-SHA384:"
            "ECDHE-RSA-AES128-GCM-SHA256:ECDHE-ECDSA-AES128-GCM-SHA256")) {
        LOG(LOG_LEVEL_ERROR, "Failed to set cipher list");
        log_openssl_errors("Cipher configuration failed");
        return -1;
    }
    
    if (SSL_CTX_use_certificate_file(config->ctx, config->cert_file, SSL_FILETYPE_PEM) <= 0) {
        LOG(LOG_LEVEL_ERROR, "Failed to load certificate file: %s", config->cert_file);
        log_openssl_errors("Certificate loading failed");
        return -1;
    }
    
    if (SSL_CTX_use_PrivateKey_file(config->ctx, config->key_file, SSL_FILETYPE_PEM) <= 0) {
        LOG(LOG_LEVEL_ERROR, "Failed to load private key file: %s", config->key_file);
        log_openssl_errors("Private key loading failed");
        return -1;
    }
    
    if (!SSL_CTX_check_private_key(config->ctx)) {
        LOG(LOG_LEVEL_ERROR, "Private key does not match the certificate");
        log_openssl_errors("Private key verification failed");
        return -1;
    }
    
    if (!SSL_CTX_load_verify_locations(config->ctx, config->ca_file, NULL)) {
        LOG(LOG_LEVEL_ERROR, "Failed to load CA certificate file: %s", config->ca_file);
        log_openssl_errors("CA certificate loading failed");
        return -1;
    }
    
    #if OPENSSL_VERSION_NUMBER >= 0x10100000L
    SSL_CTX_set_tlsext_status_cb(config->ctx, NULL);
    #endif
    
    SSL_CTX_set_session_cache_mode(config->ctx, SSL_SESS_CACHE_SERVER);
    SSL_CTX_set_session_id_context(config->ctx, (const unsigned char*)"server", 6);
    
    LOG(LOG_LEVEL_INFO, "SSL initialization completed successfully");
    return 0;
}


void cleanup_ssl(SSLConfig* config) {
    if (config) {
        if (config->ctx) {
            SSL_CTX_free(config->ctx);
            config->ctx = NULL;
        }
    }
    
    OPENSSL_cleanup();
}


int accept_ssl_connection(int client_socket, SSLConfig* config, SSL** ssl) {
    if (!config || !config->ctx || !ssl) {
        LOG(LOG_LEVEL_ERROR, "Invalid SSL configuration for connection");
        return -1;
    }
    
    *ssl = SSL_new(config->ctx);
    if (!*ssl) {
        LOG(LOG_LEVEL_ERROR, "Failed to create SSL structure");
        log_openssl_errors("SSL object creation failed");
        return -1;
    }
    
    if (SSL_set_fd(*ssl, client_socket) != 1) {
        LOG(LOG_LEVEL_ERROR, "Failed to set SSL file descriptor");
        log_openssl_errors("SSL FD setup failed");
        SSL_free(*ssl);
        *ssl = NULL;
        return -1;
    }
    
    int ret = SSL_accept(*ssl);
    if (ret <= 0) {
        int err = SSL_get_error(*ssl, ret);
        LOG(LOG_LEVEL_ERROR, "SSL handshake failed with error code: %d", err);
        log_openssl_errors("SSL handshake failed");
        
        X509* client_cert = SSL_get_peer_certificate(*ssl);
        if (!client_cert) {
            LOG(LOG_LEVEL_ERROR, "Client did not provide a certificate");
        } else {
            char subject[256] = {0};
            X509_NAME_oneline(X509_get_subject_name(client_cert), subject, sizeof(subject));
            LOG(LOG_LEVEL_ERROR, "Client certificate was provided but verification failed: %s", subject);
            X509_free(client_cert);
        }
        
        SSL_free(*ssl);
        *ssl = NULL;
        return -1;
    }

    LOG(LOG_LEVEL_INFO, "SSL handshake successful");
    LOG(LOG_LEVEL_INFO, "TLS version: %s", SSL_get_version(*ssl));
    LOG(LOG_LEVEL_INFO, "Using cipher suite: %s", SSL_get_cipher(*ssl));
    
    X509* client_cert = SSL_get_peer_certificate(*ssl);
    if (client_cert) {
        char subject[256] = {0};
        char fingerprint[EVP_MAX_MD_SIZE * 3] = {0};
        
        X509_NAME_oneline(X509_get_subject_name(client_cert), subject, sizeof(subject));
        format_cert_fingerprint(client_cert, fingerprint, sizeof(fingerprint));
        
        LOG(LOG_LEVEL_INFO, "Client certificate subject: %s", subject);
        LOG(LOG_LEVEL_INFO, "Client certificate fingerprint: %s", fingerprint);
        X509_free(client_cert);
    } else {
        LOG(LOG_LEVEL_WARN, "No client certificate, but verification passed");
    }

    return 0;
}