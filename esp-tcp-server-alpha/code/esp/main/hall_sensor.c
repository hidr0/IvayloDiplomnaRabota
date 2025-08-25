#include <stdio.h>
#include <string.h>
#include <math.h>
#include "freertos/FreeRTOS.h"
#include "esp_system.h"
#include "esp_log.h"
#include "esp_adc/adc_oneshot.h"
#include "esp_adc/adc_cali.h"
#include "esp_adc/adc_cali_scheme.h"
#include "esp_mac.h"

#include "hall_sensor.h"

static const char *TAG = "HALL_SENSOR";

static const adc_channel_t HALL_SENSOR_PINS[NUM_SENSORS] = {
    ADC_CHANNEL_0,
    ADC_CHANNEL_3,
    ADC_CHANNEL_6,
    ADC_CHANNEL_7,
    ADC_CHANNEL_4
};

static adc_oneshot_unit_handle_t adc_handle = NULL;

typedef struct {
    int min;
    int mid;
    int max;
} SensorCalibration;

static const SensorCalibration SENSOR_CALIBRATION = {800, 1800, 3000};

typedef struct {
    int buffer[MOVING_AVG_WINDOW];
    int index;
    int sum;
    int count;
} MovingAverage;


static void init_moving_average(MovingAverage *ma) {
    memset(ma->buffer, 0, sizeof(ma->buffer));
    ma->index = 0;
    ma->sum = 0;
    ma->count = 0;
}

static int update_moving_average(MovingAverage *ma, int new_value) {
    if (ma->count >= MOVING_AVG_WINDOW) {
        ma->sum -= ma->buffer[ma->index];
    }
    
    ma->buffer[ma->index] = new_value;
    ma->sum += new_value;
    
    ma->index = (ma->index + 1) % MOVING_AVG_WINDOW;
    if (ma->count < MOVING_AVG_WINDOW) {
        ma->count++;
    }
    
    return ma->sum / ma->count;
}


static int rescale(int input, int min, int mid, int max) {
    int scaled_val;

    if (input <= mid)
        scaled_val = 1 + ((input - min) * 4) / (mid - min);
    else
        scaled_val = 5 + ((input - mid) * 5) / (max - mid);
    
    return (scaled_val < 1) ? 1 : (scaled_val > 10) ? 10 : scaled_val;
    
    
}


esp_err_t init_hall_sensors(void) {
    adc_oneshot_unit_init_cfg_t init_config = {
        .unit_id = ADC_UNIT_1,
    };
    ESP_ERROR_CHECK(adc_oneshot_new_unit(&init_config, &adc_handle));
    
    for (int i = 0; i < NUM_SENSORS; i++) {
        adc_oneshot_chan_cfg_t channel_config = {
            .bitwidth = ADC_BITWIDTH_DEFAULT,
            .atten = ADC_ATTEN_DB_12,
        };
        ESP_ERROR_CHECK(adc_oneshot_config_channel(adc_handle, HALL_SENSOR_PINS[i], &channel_config));
    }
    
    adc_cali_handle_t handle = NULL;
    adc_cali_line_fitting_config_t cali_config = {
        .unit_id = ADC_UNIT_1,
        .atten = ADC_ATTEN_DB_12,
        .bitwidth = ADC_BITWIDTH_DEFAULT,
    };
    ESP_ERROR_CHECK(adc_cali_create_scheme_line_fitting(&cali_config, &handle));
    
    ESP_LOGI(TAG, "Hall Sensors Initialized");
    return ESP_OK;
}

void get_hall_sensor_readings(SensorReadings *readings) {
    static MovingAverage ma[NUM_SENSORS] = {0};
    
    for (int i = 0; i < NUM_SENSORS; i++) {
        if (ma[i].count == 0) {
            init_moving_average(&ma[i]);
        }
    }
    
    for (int i = 0; i < NUM_SENSORS; i++) {
        int raw_value;
        ESP_ERROR_CHECK(adc_oneshot_read(adc_handle, HALL_SENSOR_PINS[i], &raw_value));
        
        int ma_value = update_moving_average(&ma[i], raw_value);
        readings->filtered_readings[i] = ma_value;
        
        readings->scaled_values[i] = rescale(
            ma_value, 
            SENSOR_CALIBRATION.min,
            SENSOR_CALIBRATION.mid,
            SENSOR_CALIBRATION.max
        );
    }
}

// #define SENSOR_TASK_DELAY_MS 50  // Read sensors every 100ms

// [Rest of the existing structs and function declarations remain the same]

// static void hall_sensor_task(void *pvParameters) {
//     // Initialize sensors with error checking
//     if (init_hall_sensors() != ESP_OK) {
//         ESP_LOGE(TAG, "Failed to initialize Hall Sensors");
//         return;
//     }
    
//     // Continuous reading loop
//     while (1) {
//         SensorReadings hall_readings;
//         uint8_t sensor_state[NUM_SENSORS];

//         // Get Hall sensor readings
//         get_hall_sensor_readings(&hall_readings);
        
//         for (int i = 0; i < NUM_SENSORS; i++) {
//             sensor_state[i] = (uint8_t)hall_readings.scaled_values[i];
//         }

//         ESP_LOGI(TAG, "Sensor state: %02X %02X %02X %02X %02X", 
//                  sensor_state[0], sensor_state[1], sensor_state[2], 
//                  sensor_state[3], sensor_state[4]);
        
//         // Add a delay to prevent task from consuming too much CPU
//         vTaskDelay(pdMS_TO_TICKS(SENSOR_TASK_DELAY_MS));
//     }
// }

// void app_main(void) {
//     xTaskCreate(hall_sensor_task, "hall_sensor_task", 4096, NULL, 5, NULL);
// }