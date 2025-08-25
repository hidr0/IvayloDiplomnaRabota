# ESP-TCP-Server

A secure IoT system for transmitting motion sensor data from ESP32 devices to a central secure server with mutual TLS authentication.

## Project Overview

This project consists of three major components:

1. **Server Component** - A C-based TCP server that runs on Linux systems, listens for connections from ESP32 clients, and processes motion sensor data.
2. **ESP32 Client** - Firmware for ESP32 devices that reads motion sensor data (Hall sensors and MPU6050) and securely transmits it to the server.
3. **Management UI** - A terminal-based user interface for configuring, installing, and managing both server and client components.

## Security Features

- Mutual TLS/SSL authentication with client certificates
- Secure TLS 1.2 with strong cipher suites
- Certificate fingerprint verification
- OCSP stapling support
- IP validation and access control
- Data validation and sanitation
- Proper privilege dropping

## Prerequisites

### Server Requirements
- Linux system (tested on Debian/Ubuntu)
- OpenSSL development libraries (`libssl-dev`)
- GCC compiler and make
- Systemd (for service management)

### ESP32 Requirements
- ESP-IDF framework (ESP32 C development framework)
- ESP32 development board
- Hall sensors and/or MPU6050 sensor
- USB cable for flashing

### UI Requirements
- Python 3.6+
- Curses library
- Root privileges for some operations

## Installation

### Quick Install

The easiest way to install and configure the system is by using the management UI:

```bash
# Clone the repository
git clone https://github.com/username/esp-tcp-server.git
cd esp-tcp-server

# Run the UI installer
sudo python3 run_ui.py
```

### Manual Installation

#### Server Component

```bash
cd esp-tcp-server/code/service
sudo make install
```

This will:
1. Compile the server
2. Generate SSL certificates
3. Install configuration files
4. Set up the systemd service

#### ESP32 Client

1. Configure WiFi and server settings:
   ```bash
   cd esp-tcp-server/code/esp
   # Edit main/main.c to set WiFi credentials and server IP
   ```

2. Generate client certificates (requires server to be installed first):
   ```bash
   make regenerate-certs
   ```

3. Build and flash to your ESP32:
   ```bash
   make all flash
   ```

## Configuration

### Server Configuration

The server configuration file is located at `/etc/esp-tcp-server/server.conf`. Configure:

- `PORT`: Server listening port (default: 2000)
- `LOG_LEVEL`: Logging verbosity (DEBUG, INFO, WARN, ERROR)

SSL certificates are stored in `/etc/esp-tcp-server/certs/`.

### ESP32 Configuration

The ESP32 client can be configured by:

1. Using the management UI
2. Editing `code/esp/main/main.c` before building
3. Creating a config file at `~/.esp-tcp-server/client.conf`

Required settings:
- WiFi SSID and password
- Server IP address
- Server port (default: 2000)

## Usage

### Using the Management UI

The terminal-based UI provides a simple interface for:

1. Server installation and configuration
2. Client certificate generation
3. ESP32 firmware building and flashing
4. WiFi configuration
5. Server monitoring and control

Run the UI with:
```bash
sudo python3 run_ui.py
```

### Manual Server Control

```bash
# Start the server
sudo systemctl start esp-tcp-server

# Check server status
sudo systemctl status esp-tcp-server

# Stop the server
sudo systemctl stop esp-tcp-server

# View logs
sudo journalctl -u esp-tcp-server
```

### Monitoring ESP32 Devices

Monitor ESP32 output:
```bash
cd esp-tcp-server/code/esp
make monitor PORT=/dev/ttyUSB0
```

## Development

### Project Structure

```
esp-tcp-server/
├── code/
│   ├── service/       # Server component (C)
│   │   ├── incl/      # Header files
│   │   ├── src/       # Source files
│   │   ├── systemd/   # Systemd service files
│   │   └── Makefile   # Build system
│   └── esp/           # ESP32 client (C/ESP-IDF)
│       ├── main/      # Main application code
│       └── certs/     # Client certificates
├── esp_tcp_ui/        # Management UI (Python)
│   ├── commands/      # Command execution modules
│   ├── core/          # Core functionality
│   └── ui/            # User interface components
└── run_scripts.sh     # Utility script
```

### Adding New Sensors

To add support for new sensors on the ESP32:

1. Create a new driver file in `code/esp/main/`
2. Add the sensor data to the packet format in `main.c`
3. Update the server's `validate_sensor_data` function in `security.c`

## Troubleshooting

### Common Issues

1. **Certificate Problems**:
   - Regenerate certificates using `make regenerate-certs`
   - Ensure system time is correct on both server and ESP32

2. **Connection Failures**:
   - Check firewall settings (port 2000 must be open)
   - Verify the ESP32 is connecting to the correct server IP
   - Ensure WiFi credentials are correct

3. **Build Errors**:
   - Ensure ESP-IDF is properly installed and sourced
   - Check for missing dependencies (`libssl-dev`, etc.)

4. **Permission Issues**:
   - Run the UI and certificate operations with sudo
   - Check file permissions in `/etc/esp-tcp-server/`

## License

[Insert appropriate license information here]

## Contributing

Contributions are welcome! Please feel free to submit a Pull Request.