#ifndef HALL_SENSOR_H
#define HALL_SENSOR_H

#include "esp_err.h"

#define NUM_SENSORS 5
#define MOVING_AVG_WINDOW 5

typedef struct {
    int filtered_readings[NUM_SENSORS];
    int scaled_values[NUM_SENSORS];
} SensorReadings;

esp_err_t init_hall_sensors(void);
void get_hall_sensor_readings(SensorReadings *readings);

#endif //HALL_SENSOR_H