#include <string.h>
#include <stdio.h>
#include <dirent.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "freertos/event_groups.h"
#include "esp_system.h"
#include "esp_wifi.h"
#include "esp_event.h"
#include "esp_log.h"
#include "nvs_flash.h"
#include "esp_tls.h"
#include "esp_spiffs.h"

#include "lwip/err.h"
#include "lwip/sockets.h"
#include "lwip/sys.h"
#include "lwip/netdb.h"
#include "lwip/dns.h"
#include "mbedtls/x509_crt.h"
#include "mbedtls/pk.h"
#include "mbedtls/ssl.h"
#include "mbedtls/debug.h"

#include "hall_sensor.h"
#include "mpu6050_driver.h"
#include "config.h"  

#define WIFI_CONNECTED_BIT  BIT0
#define WIFI_FAIL_BIT       BIT1
#define MAX_WIFI_RETRIES    3
#define WIFI_CONNECT_TIMEOUT_MS 10000  

#define CERT_PATH           "/spiffs/client.crt"
#define KEY_PATH            "/spiffs/client.key"
#define CA_PATH             "/spiffs/ca.crt"

#define SSL_MAX_RETRIES     5
#define SSL_RETRY_DELAY_MS  5000       // 5 s
#define SSL_BACKOFF_DELAY_MS 30000     // 30 s
#define SSL_TIMEOUT_MS      5000       // 5s

#define SEND_INTERVAL_MS    100       
#define MAX_FAILED_SENDS    3

#define SSL_TASK_STACK_SIZE 8192

#define CMD_BUFFER_SIZE     256


static EventGroupHandle_t s_wifi_event_group;
static int s_retry_count = 0;
static const char *TAG = "ESP_CLIENT";
static char cmd_buffer[CMD_BUFFER_SIZE];
static int cmd_index = 0;


static void event_handler(void* arg, esp_event_base_t event_base, int32_t event_id, void* event_data);
static esp_err_t wifi_init(void);
static esp_err_t init_spiffs(void);
static char* load_file(const char* path, size_t* len);
static void ssl_client_task(void *pvParameters);
static void log_ssl_details(mbedtls_ssl_context *ssl_ctx);
static void console_task(void *pvParameters);
static void process_console_input(uint8_t input);


static void event_handler(void* arg, esp_event_base_t event_base, int32_t event_id, void* event_data) {
    if (event_base == WIFI_EVENT) {
        if (event_id == WIFI_EVENT_STA_START) {
            ESP_LOGI(TAG, "Connecting to WiFi: %s", app_config.wifi_ssid);
            esp_wifi_connect();
        } else if (event_id == WIFI_EVENT_STA_DISCONNECTED) {
            if (s_retry_count < MAX_WIFI_RETRIES) {
                esp_wifi_connect();
                s_retry_count++;
                ESP_LOGI(TAG, "Attempting to reconnect to AP (Attempt %d/%d)", 
                        s_retry_count, MAX_WIFI_RETRIES);
            } else {
                xEventGroupSetBits(s_wifi_event_group, WIFI_FAIL_BIT);
            }
        }
    } else if (event_base == IP_EVENT && event_id == IP_EVENT_STA_GOT_IP) {
        ip_event_got_ip_t* event = (ip_event_got_ip_t*) event_data;
        ESP_LOGI(TAG, "Connected with IP: " IPSTR, IP2STR(&event->ip_info.ip));
        s_retry_count = 0;
        xEventGroupSetBits(s_wifi_event_group, WIFI_CONNECTED_BIT);
    }
}

static esp_err_t wifi_init(void) {
    ESP_ERROR_CHECK(esp_event_loop_create_default());
    ESP_ERROR_CHECK(esp_netif_init());
    
    esp_netif_t *sta_netif = esp_netif_create_default_wifi_sta();
    assert(sta_netif);

    wifi_init_config_t cfg = WIFI_INIT_CONFIG_DEFAULT();
    ESP_ERROR_CHECK(esp_wifi_init(&cfg));

    s_wifi_event_group = xEventGroupCreate();
    if (s_wifi_event_group == NULL) {
        ESP_LOGE(TAG, "Failed to create event group");
        return ESP_FAIL;
    }

    ESP_ERROR_CHECK(esp_event_handler_instance_register(WIFI_EVENT,
                                                       ESP_EVENT_ANY_ID,
                                                       &event_handler,
                                                       NULL,
                                                       NULL));
    ESP_ERROR_CHECK(esp_event_handler_instance_register(IP_EVENT,
                                                       IP_EVENT_STA_GOT_IP,
                                                       &event_handler,
                                                       NULL,
                                                       NULL));

    if (strlen(app_config.wifi_ssid) == 0) {
        ESP_LOGE(TAG, "WiFi not configured. Please configure using serial commands.");
        ESP_LOGI(TAG, "Example: CMD:WIFI_SSID=mywifi");
        ESP_LOGI(TAG, "Example: CMD:WIFI_PASS=mypassword");
        ESP_LOGI(TAG, "Example: CMD:SAVE");
        ESP_LOGI(TAG, "Example: CMD:RESTART");
        return ESP_FAIL;
    }

    wifi_config_t wifi_config = {0};
    
    strlcpy((char*)wifi_config.sta.ssid, app_config.wifi_ssid, sizeof(wifi_config.sta.ssid));
    strlcpy((char*)wifi_config.sta.password, app_config.wifi_pass, sizeof(wifi_config.sta.password));
    
    wifi_config.sta.threshold.authmode = WIFI_AUTH_WPA2_PSK;
    wifi_config.sta.pmf_cfg.capable = true;
    wifi_config.sta.pmf_cfg.required = false;

    ESP_ERROR_CHECK(esp_wifi_set_mode(WIFI_MODE_STA));
    ESP_ERROR_CHECK(esp_wifi_set_config(WIFI_IF_STA, &wifi_config));
    ESP_ERROR_CHECK(esp_wifi_start());

    ESP_LOGI(TAG, "Waiting for WiFi connection...");

    // Wait for connection
    EventBits_t bits = xEventGroupWaitBits(s_wifi_event_group,
            WIFI_CONNECTED_BIT | WIFI_FAIL_BIT,
            pdFALSE,
            pdFALSE,
            pdMS_TO_TICKS(WIFI_CONNECT_TIMEOUT_MS));

    if (bits & WIFI_CONNECTED_BIT) {
        // Short delay after connection to ensure network is ready
        vTaskDelay(pdMS_TO_TICKS(1000));
        return ESP_OK;
    } else if (bits & WIFI_FAIL_BIT) {
        ESP_LOGE(TAG, "Failed to connect to AP");
        return ESP_FAIL;
    } else {
        ESP_LOGE(TAG, "Connection timeout");
        return ESP_ERR_TIMEOUT;
    }
}

static esp_err_t init_spiffs(void) {
    ESP_LOGI(TAG, "Initializing SPIFFS");
    
    esp_vfs_spiffs_conf_t conf = {
        .base_path = "/spiffs",
        .partition_label = NULL,
        .max_files = 5,
        .format_if_mount_failed = true
    };

    esp_err_t ret = esp_vfs_spiffs_register(&conf);
    if (ret != ESP_OK) {
        ESP_LOGE(TAG, "Failed to initialize SPIFFS (%s)", esp_err_to_name(ret));
        return ret;
    }

    size_t total = 0, used = 0;
    ret = esp_spiffs_info(NULL, &total, &used);
    if (ret != ESP_OK) {
        ESP_LOGE(TAG, "Failed to get SPIFFS partition info (%s)", esp_err_to_name(ret));
    } else {
        ESP_LOGI(TAG, "Partition size: total: %d, used: %d", total, used);
    }
    
    // List files in SPIFFS to verify
    ESP_LOGI(TAG, "Listing files in SPIFFS:");
    DIR *dir = opendir("/spiffs");
    if (dir == NULL) {
        ESP_LOGE(TAG, "Failed to open SPIFFS directory");
        return ESP_FAIL;
    }
    
    struct dirent *entry;
    while ((entry = readdir(dir)) != NULL) {
        ESP_LOGI(TAG, "  %s", entry->d_name);
    }
    closedir(dir);

    return ESP_OK;
}


static char* load_file(const char* path, size_t* len) {
    FILE* f = fopen(path, "rb");
    if (!f) {
        ESP_LOGE(TAG, "Failed to open %s", path);
        return NULL;
    }

    fseek(f, 0, SEEK_END);
    size_t file_size = ftell(f);
    fseek(f, 0, SEEK_SET);

    if (file_size == 0) {
        ESP_LOGE(TAG, "File %s is empty", path);
        fclose(f);
        return NULL;
    }

    size_t buffer_size = file_size + 1;
    char* buffer = malloc(buffer_size);
    if (!buffer) {
        ESP_LOGE(TAG, "Failed to allocate memory");
        fclose(f);
        return NULL;
    }

    size_t read_len = fread(buffer, 1, file_size, f);
    fclose(f);

    if (read_len != file_size) {
        ESP_LOGE(TAG, "Failed to read complete file");
        free(buffer);
        return NULL;
    }

    buffer[read_len] = '\0';
    *len = read_len + 1;

    ESP_LOGI(TAG, "File %s loaded (%d bytes)", path, read_len);
    return buffer;
}

static void log_ssl_details(mbedtls_ssl_context *ssl_ctx) {
    if (!ssl_ctx) {
        ESP_LOGE(TAG, "SSL context is NULL");
        return;
    }
    
    const char *tls_version = mbedtls_ssl_get_version(ssl_ctx);
    ESP_LOGI(TAG, "TLS connection established using %s", tls_version);
    
    const char *cipher = mbedtls_ssl_get_ciphersuite(ssl_ctx);
    ESP_LOGI(TAG, "Cipher suite: %s", cipher);
}

static void ssl_client_task(void *pvParameters) {
    if (init_spiffs() != ESP_OK) {
        ESP_LOGE(TAG, "Failed to initialize SPIFFS");
        vTaskDelete(NULL);
        return;
    }

    if (init_hall_sensors() != ESP_OK) {
        ESP_LOGE(TAG, "Failed to initialize Hall Sensors");
        vTaskDelete(NULL);
        return;
    }

    if (mpu6050_init() != ESP_OK) {
        ESP_LOGE(TAG, "Failed to initialize MPU6050");
        vTaskDelete(NULL);
        return; 
    }

    int retry_count = 0;
    int backoff_delay_ms = SSL_RETRY_DELAY_MS;

    size_t cert_len = 0, key_len = 0, ca_len = 0;
    char *client_cert = load_file(CERT_PATH, &cert_len);
    char *client_key = load_file(KEY_PATH, &key_len);
    char *ca_cert = load_file(CA_PATH, &ca_len);
    
    if (!client_cert || !client_key || !ca_cert) {
        ESP_LOGE(TAG, "Failed to load certificates: cert:%p, key:%p, ca:%p", 
                client_cert, client_key, ca_cert);
        
        if (client_cert) free(client_cert);
        if (client_key) free(client_key);
        if (ca_cert) free(ca_cert);
        
        vTaskDelete(NULL);
        return;
    }
    
    esp_tls_cfg_t cfg = {
        .clientcert_pem_buf = (const unsigned char*)client_cert,
        .clientcert_pem_bytes = cert_len,
        .clientkey_pem_buf = (const unsigned char*)client_key,
        .clientkey_pem_bytes = key_len,
        .cacert_pem_buf = (const unsigned char*)ca_cert,
        .cacert_pem_bytes = ca_len,
        .skip_common_name = true,
        .timeout_ms = SSL_TIMEOUT_MS,
    };
    
    while (1) {
        if (retry_count >= SSL_MAX_RETRIES) {
            ESP_LOGE(TAG, "Max connection retries reached, waiting %d ms before retry", 
                    backoff_delay_ms);
            vTaskDelay(pdMS_TO_TICKS(backoff_delay_ms));
            
            retry_count = 0;
            backoff_delay_ms = (backoff_delay_ms * 2 > SSL_BACKOFF_DELAY_MS) ? 
                               SSL_BACKOFF_DELAY_MS : backoff_delay_ms * 2;
        } else {
            backoff_delay_ms = SSL_RETRY_DELAY_MS;
        }

        esp_tls_t *tls = NULL;
        bool success = false;
        
        ESP_LOGI(TAG, "Attempting SSL connection to %s:%d", app_config.server_ip, app_config.server_port);
        
        // Initialize TLS connection
        tls = esp_tls_init();
        if (!tls) {
            ESP_LOGE(TAG, "Failed to initialize TLS");
            retry_count++;
            vTaskDelay(pdMS_TO_TICKS(SSL_RETRY_DELAY_MS));
            continue;
        }

        int ret = esp_tls_conn_new_sync(app_config.server_ip, strlen(app_config.server_ip), 
                                         app_config.server_port, &cfg, tls);
        
        if (ret != 1) {
            ESP_LOGE(TAG, "SSL connection failed (ret=%d)", ret);
            esp_tls_conn_destroy(tls);
            retry_count++;
            vTaskDelay(pdMS_TO_TICKS(SSL_RETRY_DELAY_MS));
            continue;
        }
        
        mbedtls_ssl_context *ssl_ctx = esp_tls_get_ssl_context(tls);
        if (ssl_ctx) {
            log_ssl_details(ssl_ctx);
        }
        
        ESP_LOGI(TAG, "SSL connection established successfully");
        retry_count = 0;
        success = true;
        
        // Data transmission loop
        int failed_sends = 0;
        while (failed_sends < MAX_FAILED_SENDS) {
            uint8_t sensor_state[17];  

            // Get Hall sensor readings
            SensorReadings hall_readings;
            get_hall_sensor_readings(&hall_readings);
            for (int i = 0; i < NUM_SENSORS; i++) {
                sensor_state[i] = (uint8_t)hall_readings.scaled_values[i];
            }

            // Get MPU6050 readings
            mpu6050_data_t mpu_readings;
            esp_err_t ret = mpu6050_read_data(&mpu_readings);
            if (ret == ESP_OK) {
                sensor_state[5] = (uint8_t)(mpu_readings.accel_x >> 8);   // Accel X High
                sensor_state[6] = (uint8_t)(mpu_readings.accel_x & 0xFF); // Accel X Low
                sensor_state[7] = (uint8_t)(mpu_readings.accel_y >> 8);   // Accel Y High
                sensor_state[8] = (uint8_t)(mpu_readings.accel_y & 0xFF); // Accel Y Low
                sensor_state[9] = (uint8_t)(mpu_readings.accel_z >> 8);   // Accel Z High
                sensor_state[10] = (uint8_t)(mpu_readings.accel_z & 0xFF);// Accel Z Low

                sensor_state[11] = (uint8_t)(mpu_readings.gyro_x >> 8);   // Gyro X High
                sensor_state[12] = (uint8_t)(mpu_readings.gyro_x & 0xFF); // Gyro X Low
                sensor_state[13] = (uint8_t)(mpu_readings.gyro_y >> 8);   // Gyro Y High
                sensor_state[14] = (uint8_t)(mpu_readings.gyro_y & 0xFF); // Gyro Y Low
                sensor_state[15] = (uint8_t)(mpu_readings.gyro_z >> 8);   // Gyro Z High
                sensor_state[16] = (uint8_t)(mpu_readings.gyro_z & 0xFF); // Gyro Z Low
            } else {
                memset(sensor_state + 5, 0, 12);
            }

            // Send 17 bytes
            int written = esp_tls_conn_write(tls, sensor_state, 17);
            
            if (written != 17) {  
                failed_sends++;
                ESP_LOGW(TAG, "SSL write failed (%d/%d): %d bytes sent of 17", 
                        failed_sends, MAX_FAILED_SENDS, written > 0 ? written : 0);
                vTaskDelay(pdMS_TO_TICKS(1000));
                continue;
            }

            failed_sends = 0;
            ESP_LOGI(TAG, "Sent 17-byte sensor state: %02X %02X %02X %02X %02X %02X %02X %02X %02X %02X %02X %02X %02X %02X %02X %02X %02X", 
                    sensor_state[0], sensor_state[1], sensor_state[2], sensor_state[3], sensor_state[4],
                    sensor_state[5], sensor_state[6], sensor_state[7], sensor_state[8], sensor_state[9], 
                    sensor_state[10], sensor_state[11], sensor_state[12], sensor_state[13], sensor_state[14], 
                    sensor_state[15], sensor_state[16]);

            vTaskDelay(pdMS_TO_TICKS(SEND_INTERVAL_MS));
        }

        
        ESP_LOGI(TAG, "Too many failed sends, closing connection");
        esp_tls_conn_destroy(tls);
        
        if (success) {
            vTaskDelay(pdMS_TO_TICKS(1000));
        } else {
            vTaskDelay(pdMS_TO_TICKS(SSL_RETRY_DELAY_MS));
            retry_count++;
        }
    }

    if (client_cert) free(client_cert);
    if (client_key) free(client_key);
    if (ca_cert) free(ca_cert);
    vTaskDelete(NULL);
}


static void process_console_input(uint8_t input) {
    // Process each character
    if (input == '\n' || input == '\r') {
        // End of command, process it
        if (cmd_index > 0) {
            cmd_buffer[cmd_index] = '\0';
            
            // Process the command
            if (handle_config_command(cmd_buffer)) {
                printf("OK\n");
            } else {
                printf("Unknown command: %s\n", cmd_buffer);
            }
            
            // Reset buffer for next command
            cmd_index = 0;
        }
    } else if (input == 0x08 || input == 0x7F) {
        // Backspace/Delete - remove last character
        if (cmd_index > 0) {
            cmd_index--;
            printf("\b \b");  // Erase the character from terminal
        }
    } else if (cmd_index < CMD_BUFFER_SIZE - 1) {
        // Add character to buffer
        cmd_buffer[cmd_index++] = input;
        printf("%c", input);  // Echo the character
    }
}

static void console_task(void *pvParameters) {
    uint8_t c;
    
    printf("\n\n====== ESP32 Motion Sensor Client ======\n");
    printf("Enter commands to configure the device.\n");
    printf("Available commands:\n");
    printf("  CMD:WIFI_SSID=<ssid>     - Set WiFi SSID\n");
    printf("  CMD:WIFI_PASS=<password> - Set WiFi password\n");
    printf("  CMD:SERVER_IP=<ip>       - Set server IP address\n");
    printf("  CMD:SERVER_PORT=<port>   - Set server port\n");
    printf("  CMD:SAVE                 - Save configuration\n");
    printf("  CMD:RESTART              - Restart device\n");
    printf("Current configuration:\n");
    printf("  WiFi SSID: %s\n", app_config.wifi_ssid);
    printf("  Server IP: %s\n", app_config.server_ip);
    printf("  Server Port: %d\n", app_config.server_port);
    printf("========================================\n\n");
    
    while (1) {
        if (fread(&c, 1, 1, stdin) == 1) {
            process_console_input(c);
        }
        vTaskDelay(pdMS_TO_TICKS(10));
    }
}


void app_main(void) {
    // Initialize NVS
    esp_err_t ret = nvs_flash_init();
    if (ret == ESP_ERR_NVS_NO_FREE_PAGES || ret == ESP_ERR_NVS_NEW_VERSION_FOUND) {
        ESP_ERROR_CHECK(nvs_flash_erase());
        ret = nvs_flash_init();
    }
    ESP_ERROR_CHECK(ret);

    // Load configuration
    ESP_ERROR_CHECK(load_config());
    
    // Create console task for configuration
    xTaskCreate(console_task, "console_task", 4096, NULL, 5, NULL);
    
    // Connect to WiFi with retry mechanism
    int wifi_retry = 0;
    esp_err_t wifi_status = ESP_FAIL;
    
    while (wifi_retry < MAX_WIFI_RETRIES) {
        wifi_status = wifi_init();
        if (wifi_status == ESP_OK) {
            ESP_LOGI(TAG, "WiFi connected successfully");
            break;
        }
        wifi_retry++;
        ESP_LOGW(TAG, "WiFi connection attempt %d/%d failed, retrying...", 
                wifi_retry, MAX_WIFI_RETRIES);
        vTaskDelay(pdMS_TO_TICKS(5000));
    }

    if (wifi_status != ESP_OK) {
        ESP_LOGE(TAG, "Failed to connect to WiFi after %d attempts", MAX_WIFI_RETRIES);
        ESP_LOGI(TAG, "Please check WiFi configuration. Waiting for commands...");
        return;
    }

    if (xTaskCreate(ssl_client_task, "ssl_client", SSL_TASK_STACK_SIZE, NULL, 5, NULL) != pdPASS) {
        ESP_LOGE(TAG, "Failed to create SSL client task");
        vTaskDelay(pdMS_TO_TICKS(3000));
        esp_restart();
    }
}