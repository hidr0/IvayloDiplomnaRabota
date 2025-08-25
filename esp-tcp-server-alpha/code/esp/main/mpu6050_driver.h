#ifndef MPU6050_DRIVER_H
#define MPU6050_DRIVER_H

#include "esp_err.h"

typedef struct {
    int16_t accel_x;
    int16_t accel_y;
    int16_t accel_z;
    int16_t gyro_x;
    int16_t gyro_y;
    int16_t gyro_z;
} mpu6050_data_t;

esp_err_t mpu6050_init(void);
esp_err_t mpu6050_read_data(mpu6050_data_t *sensor_data);

#endif // MPU6050_DRIVER_H