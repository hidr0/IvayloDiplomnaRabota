#include <stdio.h>
#include <string.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "nvs_flash.h"
#include "nvs.h"
#include "esp_log.h"

#ifndef CONFIG_H
#define CONFIG_H

#define CONFIG_VERSION 1
#define MAX_SSID_LEN 32
#define MAX_PASS_LEN 64
#define MAX_IP_LEN 16
#define NVS_NAMESPACE "esp_config"

typedef struct {
    char wifi_ssid[MAX_SSID_LEN];
    char wifi_pass[MAX_PASS_LEN];
    char server_ip[MAX_IP_LEN];
    uint16_t server_port;
    uint8_t config_version;  /
} esp_app_config_t;

static const esp_app_config_t default_config = {
    .wifi_ssid = "",
    .wifi_pass = "",
    .server_ip = "192.168.1.1",
    .server_port = 2000,
    .config_version = CONFIG_VERSION
};

esp_app_config_t app_config;

static const char *TAG = "CONFIG";

esp_err_t load_config(void) {
    nvs_handle_t nvs_handle;
    esp_err_t err;
    
   
    memcpy(&app_config, &default_config, sizeof(esp_app_config_t));
    
    err = nvs_open(NVS_NAMESPACE, NVS_READONLY, &nvs_handle);
    if (err != ESP_OK) {
        if (err == ESP_ERR_NVS_NOT_FOUND) {
            ESP_LOGI(TAG, "Namespace not found, using default configuration");
            return ESP_OK;
        }
        ESP_LOGE(TAG, "Error opening NVS namespace: %s", esp_err_to_name(err));
        return err;
    }
    
    size_t required_size = sizeof(esp_app_config_t);
    err = nvs_get_blob(nvs_handle, "config", &app_config, &required_size);
    
    if (err != ESP_OK && err != ESP_ERR_NVS_NOT_FOUND) {
        ESP_LOGE(TAG, "Error reading configuration: %s", esp_err_to_name(err));
    } else if (err == ESP_ERR_NVS_NOT_FOUND) {
        ESP_LOGI(TAG, "Configuration not found, using default values");
        err = ESP_OK;
    } else {
        ESP_LOGI(TAG, "Configuration loaded successfully");
    }
    
    nvs_close(nvs_handle);
    
    ESP_LOGI(TAG, "WiFi SSID: %s", app_config.wifi_ssid);
    ESP_LOGI(TAG, "Server IP: %s", app_config.server_ip);
    ESP_LOGI(TAG, "Server Port: %d", app_config.server_port);
    
    return err;
}

esp_err_t save_config(void) {
    nvs_handle_t nvs_handle;
    esp_err_t err;
    
    app_config.config_version = CONFIG_VERSION;
    
  
    err = nvs_open(NVS_NAMESPACE, NVS_READWRITE, &nvs_handle);
    if (err != ESP_OK) {
        ESP_LOGE(TAG, "Error opening NVS namespace: %s", esp_err_to_name(err));
        return err;
    }
    
    err = nvs_set_blob(nvs_handle, "config", &app_config, sizeof(esp_app_config_t));
    if (err != ESP_OK) {
        ESP_LOGE(TAG, "Error writing configuration: %s", esp_err_to_name(err));
    }
    
    err = nvs_commit(nvs_handle);
    if (err != ESP_OK) {
        ESP_LOGE(TAG, "Error committing NVS changes: %s", esp_err_to_name(err));
    }
    
    nvs_close(nvs_handle);
    
    if (err == ESP_OK) {
        ESP_LOGI(TAG, "Configuration saved successfully");
    }
    
    return err;
}

esp_err_t update_wifi_config(const char* ssid, const char* pass) {
    if (!ssid || strlen(ssid) >= MAX_SSID_LEN || strlen(pass) >= MAX_PASS_LEN) {
        ESP_LOGE(TAG, "Invalid WiFi credentials");
        return ESP_ERR_INVALID_ARG;
    }
    
    strcpy(app_config.wifi_ssid, ssid);
    strcpy(app_config.wifi_pass, pass);
    
    return save_config();
}

esp_err_t update_server_config(const char* ip, uint16_t port) {
    if (!ip || strlen(ip) >= MAX_IP_LEN || port <= 0) {
        ESP_LOGE(TAG, "Invalid server configuration");
        return ESP_ERR_INVALID_ARG;
    }
    
    strcpy(app_config.server_ip, ip);
    app_config.server_port = port;
    
    return save_config();
}


bool handle_config_command(const char* cmd) {
    if (strncmp(cmd, "CMD:", 4) != 0) {
        return false;
    }
    
    cmd += 4;
    
    if (strncmp(cmd, "WIFI_SSID=", 10) == 0) {
        cmd += 10;
        if (strlen(cmd) < MAX_SSID_LEN) {
            strcpy(app_config.wifi_ssid, cmd);
            ESP_LOGI(TAG, "WiFi SSID set to: %s", app_config.wifi_ssid);
            return true;
        }
    } else if (strncmp(cmd, "WIFI_PASS=", 10) == 0) {
        cmd += 10;
        if (strlen(cmd) < MAX_PASS_LEN) {
            strcpy(app_config.wifi_pass, cmd);
            ESP_LOGI(TAG, "WiFi password updated");
            return true;
        }
    } else if (strncmp(cmd, "SERVER_IP=", 10) == 0) {
        cmd += 10;
        if (strlen(cmd) < MAX_IP_LEN) {
            strcpy(app_config.server_ip, cmd);
            ESP_LOGI(TAG, "Server IP set to: %s", app_config.server_ip);
            return true;
        }
    } else if (strncmp(cmd, "SERVER_PORT=", 12) == 0) {
        cmd += 12;
        int port = atoi(cmd);
        if (port > 0 && port <= 65535) {
            app_config.server_port = (uint16_t)port;
            ESP_LOGI(TAG, "Server port set to: %d", app_config.server_port);
            return true;
        }
    } else if (strcmp(cmd, "SAVE") == 0) {
        esp_err_t err = save_config();
        if (err == ESP_OK) {
            ESP_LOGI(TAG, "Configuration saved");
        } else {
            ESP_LOGE(TAG, "Failed to save configuration: %s", esp_err_to_name(err));
        }
        return true;
    } else if (strcmp(cmd, "RESTART") == 0) {
        ESP_LOGI(TAG, "Restarting system...");
        vTaskDelay(pdMS_TO_TICKS(1000));
        esp_restart();
        return true;
    }
    
    return false;
}

#endif 