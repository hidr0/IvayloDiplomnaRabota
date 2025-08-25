#include <stdlib.h>
#include <string.h>
#include <stdio.h>

#include "../incl/logging.h"

static int current_log_level = LOG_LEVEL_INFO;  
static int using_systemd = 0;

void log_init(const char* program_name, int use_systemd) {
    using_systemd = use_systemd;
    
    if (use_systemd) {
        openlog(program_name, LOG_PID | LOG_NDELAY, LOG_DAEMON);
    }
    
    const char* log_env = getenv("LOG_LEVEL");
    if (log_env) {
        if (strcasecmp(log_env, "DEBUG") == 0) current_log_level = LOG_LEVEL_DEBUG;
        else if (strcasecmp(log_env, "INFO") == 0) current_log_level = LOG_LEVEL_INFO;
        else if (strcasecmp(log_env, "WARN") == 0) current_log_level = LOG_LEVEL_WARN;
        else if (strcasecmp(log_env, "ERROR") == 0) current_log_level = LOG_LEVEL_ERROR;
    }
}

void log_cleanup(void) {
    if (using_systemd) {
        closelog();
    }
}

int get_log_level(void) {
    return current_log_level;
}