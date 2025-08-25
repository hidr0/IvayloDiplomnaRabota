#include "driver/i2c_master.h"
#include "driver/gpio.h"
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

#include "mpu6050_driver.h"

#define I2C_MASTER_SCL_IO           22      // GPIO number for I2C SCL
#define I2C_MASTER_SDA_IO           21      // GPIO number for I2C SDA
#define I2C_PORT_NUM                0       // I2C port number
#define I2C_MASTER_FREQ_HZ          100000  

#define MPU6050_ADDR                0x68    // Default I2C address
#define MPU6050_PWR_MGMT_1          0x6B
#define MPU6050_CONFIG              0x1A
#define MPU6050_GYRO_CONFIG         0x1B
#define MPU6050_ACCEL_CONFIG        0x1C
#define MPU6050_WHO_AM_I            0x75
#define MPU6050_ACCEL_XOUT_H        0x3B

static const char* TAG = "MPU6050_DRIVER";

// Global handles
static i2c_master_bus_handle_t bus_handle = NULL;
static i2c_master_dev_handle_t mpu6050_handle = NULL;

static esp_err_t mpu6050_write_reg(uint8_t reg_addr, uint8_t data) {
    uint8_t write_buffer[2] = {reg_addr, data};
    
    for (int attempts = 0; attempts < 5; attempts++) {
        esp_err_t ret = i2c_master_transmit(mpu6050_handle, write_buffer, 2, pdMS_TO_TICKS(100));
        if (ret == ESP_OK) return ESP_OK;
        
        ESP_LOGW(TAG, "Write attempt %d failed: %s", attempts + 1, esp_err_to_name(ret));
        vTaskDelay(pdMS_TO_TICKS(10));
    }
    
    ESP_LOGE(TAG, "Failed to write register after multiple attempts");
    return ESP_FAIL;
}

static esp_err_t mpu6050_read_reg(uint8_t reg_addr, uint8_t *data, size_t len) {
    for (int attempts = 0; attempts < 5; attempts++) {
        esp_err_t ret = i2c_master_transmit_receive(
            mpu6050_handle, 
            &reg_addr, 1,     // Send register address
            data, len,        // Receive buffer
            pdMS_TO_TICKS(100)
        );
        
        if (ret == ESP_OK) return ESP_OK;
        
        ESP_LOGW(TAG, "Read attempt %d failed: %s", attempts + 1, esp_err_to_name(ret));
        vTaskDelay(pdMS_TO_TICKS(10));
    }
    
    ESP_LOGE(TAG, "Failed to read register after multiple attempts");
    return ESP_FAIL;
}

static esp_err_t mpu6050_verify_connection() {
    uint8_t who_am_i;
    esp_err_t ret = mpu6050_read_reg(MPU6050_WHO_AM_I, &who_am_i, 1);
    if (ret != ESP_OK) {
        ESP_LOGE(TAG, "Failed to read WHO_AM_I register");
        return ret;
    }

    if (who_am_i != MPU6050_ADDR) {
        ESP_LOGE(TAG, "Invalid WHO_AM_I value: 0x%02X (expected 0x%02X)", who_am_i, MPU6050_ADDR);
        return ESP_FAIL;
    }

    return ESP_OK;
}

esp_err_t mpu6050_init() {
    // I2C Bus Configuration
    i2c_master_bus_config_t i2c_mst_config = {
        .clk_source = I2C_CLK_SRC_DEFAULT,
        .i2c_port = I2C_PORT_NUM,
        .scl_io_num = I2C_MASTER_SCL_IO,
        .sda_io_num = I2C_MASTER_SDA_IO,
        .flags.enable_internal_pullup = false,
    };

    // Initialize I2C bus
    esp_err_t ret = i2c_new_master_bus(&i2c_mst_config, &bus_handle);
    if (ret != ESP_OK) {
        ESP_LOGE(TAG, "Failed to initialize I2C master bus: %s", esp_err_to_name(ret));
        return ret;
    }

    // MPU6050 Device Configuration
    i2c_device_config_t dev_cfg = {
        .dev_addr_length = I2C_ADDR_BIT_LEN_7,
        .device_address = MPU6050_ADDR,
        .scl_speed_hz = I2C_MASTER_FREQ_HZ,
    };

    // Add MPU6050 to I2C bus
    ret = i2c_master_bus_add_device(bus_handle, &dev_cfg, &mpu6050_handle);
    if (ret != ESP_OK) {
        ESP_LOGE(TAG, "Failed to add MPU6050 device: %s", esp_err_to_name(ret));
        return ret;
    }

    // Verify connection
    ret = mpu6050_verify_connection();
    if (ret != ESP_OK) {
        ESP_LOGE(TAG, "MPU6050 connection verification failed");
        return ret;
    }

    // Reset device
    ret = mpu6050_write_reg(MPU6050_PWR_MGMT_1, 0x80);
    vTaskDelay(pdMS_TO_TICKS(100));

    // Wake up, disable sleep, use internal clock
    ret |= mpu6050_write_reg(MPU6050_PWR_MGMT_1, 0x00);
    
    // Configure low-pass filter and sample rate
    ret |= mpu6050_write_reg(MPU6050_CONFIG, 0x03);
    
    // Configure gyro and accel ranges
    ret |= mpu6050_write_reg(MPU6050_GYRO_CONFIG, 0x00);   
    ret |= mpu6050_write_reg(MPU6050_ACCEL_CONFIG, 0x00);  

    if (ret != ESP_OK) {
        ESP_LOGE(TAG, "Failed to configure MPU6050");
        return ret;
    }

    ESP_LOGI(TAG, "MPU6050 Initialized Successfully");
    return ESP_OK;
}

esp_err_t mpu6050_read_data(mpu6050_data_t *sensor_data) {
    uint8_t raw_data[14];
    
    esp_err_t ret = mpu6050_read_reg(MPU6050_ACCEL_XOUT_H, raw_data, sizeof(raw_data));
    if (ret != ESP_OK) {
        ESP_LOGE(TAG, "Failed to read sensor data");
        return ret;
    }

    sensor_data->accel_x = (raw_data[0] << 8) | raw_data[1];
    sensor_data->accel_y = (raw_data[2] << 8) | raw_data[3];
    sensor_data->accel_z = (raw_data[4] << 8) | raw_data[5];
    
    sensor_data->temp = (raw_data[6] << 8) | raw_data[7];
    
    sensor_data->gyro_x = (raw_data[8] << 8) | raw_data[9];
    sensor_data->gyro_y = (raw_data[10] << 8) | raw_data[11];
    sensor_data->gyro_z = (raw_data[12] << 8) | raw_data[13];

    return ESP_OK;
}