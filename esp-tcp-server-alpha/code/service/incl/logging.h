#ifndef LOGGING_H
#define LOGGING_H

#include <syslog.h>

typedef enum {
    LOG_LEVEL_ERROR = 0,
    LOG_LEVEL_WARN  = 1,
    LOG_LEVEL_INFO  = 2,
    LOG_LEVEL_DEBUG = 3
} LogLevel;

void log_init(const char* program_name, int use_systemd);
void log_cleanup(void);
int get_log_level(void);

#ifdef USE_SYSTEMD
    #define LOG(level, fmt, ...) \
        do { \
            if (level <= get_log_level()) { \
                syslog(level == LOG_LEVEL_ERROR ? LOG_ERR : \
                       level == LOG_LEVEL_WARN  ? LOG_WARNING : \
                       level == LOG_LEVEL_INFO  ? LOG_INFO : \
                       LOG_DEBUG, \
                       "(%s:%d) " fmt, __FILE__, __LINE__, ##__VA_ARGS__); \
            } \
        } while(0)
#else
    #define LOG(level, fmt, ...) \
        do { \
            if (level <= get_log_level()) { \
                time_t now = time(NULL); \
                char timestamp[26]; \
                ctime_r(&now, timestamp); \
                timestamp[24] = '\0'; \
                fprintf(stderr, "[%s] [%s] (%s:%d) " fmt, \
                        timestamp, \
                        level == LOG_LEVEL_ERROR ? "ERROR" : \
                        level == LOG_LEVEL_WARN  ? "WARN"  : \
                        level == LOG_LEVEL_INFO  ? "INFO"  : \
                        "DEBUG", \
                        __FILE__, __LINE__, ##__VA_ARGS__); \
            } \
        } while(0)
#endif

#endif