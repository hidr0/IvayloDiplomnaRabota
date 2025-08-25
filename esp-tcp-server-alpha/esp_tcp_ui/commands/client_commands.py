"""
Improved client commands for ESP-TCP-Server UI
Executes client commands without disrupting the curses interface
"""

import os
import sys
import re
import glob
import subprocess
import threading
import logging
from typing import Callable, List, Tuple, Optional, Dict, Any

from ..core.executor import (
    CommandResult, execute_command, MakefileRunner, is_root
)
from ..core.paths import CLIENT_SRC, CLIENT_CONFIG, CONFIG_DIR

logger = logging.getLogger(__name__)

client_make = MakefileRunner(CLIENT_SRC)

def client_generate_certs(
    update_callback: Callable[[str], None],
    completion_callback: Callable[[CommandResult], None]
) -> threading.Thread:
    """
    Generate client certificates with progress updates.
    
    Args:
        update_callback: Function to call with progress updates
        completion_callback: Function to call when certificate generation completes
        
    Returns:
        Thread running the certificate generation
    """
    if not is_root():
        result = CommandResult(
            "make regenerate-certs", 
            1, 
            "", 
            "Client certificate generation requires root privileges."
        )
        completion_callback(result)
        return threading.Thread(target=lambda: None)

    update_callback("Starting client certificate generation...")
    
    return client_make.run(
        target="regenerate-certs",
        update_callback=update_callback,
        completion_callback=completion_callback,
        elevated=True
    )

def client_build_flash(
    port: str,
    update_callback: Callable[[str], None],
    completion_callback: Callable[[CommandResult], None]
) -> threading.Thread:
    """
    Build and flash client with progress updates.
    
    Args:
        port: Serial port to flash to
        update_callback: Function to call with progress updates
        completion_callback: Function to call when build/flash completes
        
    Returns:
        Thread running the build and flash operation
    """
    def build_flash_thread():
        update_callback("Building client firmware...")
        
        build_result = None
        build_complete = threading.Event()
        
        def on_build_complete(result):
            nonlocal build_result
            build_result = result
            build_complete.set()
        
        build_thread = client_make.run(
            target="all",
            update_callback=update_callback,
            completion_callback=on_build_complete
        )
        
        build_complete.wait()
        
        if not build_result or not build_result.success:
            update_callback("Build failed, cannot proceed with flashing.")
            completion_callback(build_result)
            return
        
        update_callback("Build successful, flashing to device...")
        
        flash_thread = client_make.run(
            target=f"flash PORT={port}",
            update_callback=update_callback,
            completion_callback=completion_callback
        )
    
    thread = threading.Thread(target=build_flash_thread)
    thread.daemon = True
    thread.start()
    
    return thread

def client_monitor(port: str) -> CommandResult:
    """
    Monitor client output (blocking function, will exit curses).
    
    Args:
        port: Serial port to monitor
        
    Returns:
        CommandResult from command execution
    """
    script_path = os.path.join(os.path.dirname(os.path.dirname(CLIENT_SRC)), "temp_monitor.sh")
    with open(script_path, "w") as f:
        f.write(f"""#!/bin/bash
                    # Temporary script to monitor ESP32 device
                    # Reset terminal
                    reset
                    # Run monitor command
                    cd "{CLIENT_SRC}" && make monitor PORT={port}
                    # Pause after completion
                    echo
                    echo "Monitor session ended. Press Enter to return to the UI..."
                    read
                    """)
    
    # Make it executable
    os.chmod(script_path, 0o755)
    
    try:
        # Exit curses mode to run the script
        if 'curses' in sys.modules and sys.modules['curses'].initscr:
            sys.modules['curses'].endwin()
        
        result = subprocess.run([script_path], shell=True)
        
        # Return a result object
        return CommandResult(
            command=f"make -C {CLIENT_SRC} monitor PORT={port}",
            exit_code=result.returncode,
            stdout="Monitor session completed.",
            stderr=""
        )
    except Exception as e:
        logger.exception(f"Error in monitor session: {e}")
        return CommandResult(
            command=f"make -C {CLIENT_SRC} monitor PORT={port}",
            exit_code=1,
            stdout="",
            stderr=f"Error in monitor session: {str(e)}"
        )
    finally:
        # Clean up the temporary script
        try:
            os.unlink(script_path)
        except:
            pass

def get_wifi_networks() -> List[Tuple[str, str, str]]:
    """
    Scan for WiFi networks.
    
    Returns:
        List of (ssid, signal_strength, security) tuples
    """
    networks = []
    
    def run_scan(command, parser_func):
        try:
            result = subprocess.run(
                command,
                shell=True,
                capture_output=True,
                text=True,
                timeout=10
            )
            
            if result.returncode == 0:
                return parser_func(result.stdout)
            return []
        except:
            return []
    
    # Try using nmcli
    def parse_nmcli(output):
        result = []
        for line in output.strip().split('\n'):
            if line and ':' in line:
                parts = line.split(':')
                if len(parts) >= 3 and parts[0]:
                    result.append((parts[0], parts[1], ':'.join(parts[2:])))
        return result
    
    networks = run_scan(
        "nmcli -t -f SSID,SIGNAL,SECURITY device wifi list",
        parse_nmcli
    )
    
    # If nmcli failed, try iwlist
    if not networks:
        def parse_iwlist(output):
            result = []
            ssid = None
            signal = None
            
            for line in output.strip().split('\n'):
                if 'ESSID' in line:
                    match = re.search(r'ESSID:"([^"]*)"', line)
                    if match:
                        if ssid and signal:
                            result.append((ssid, signal, ""))
                        ssid = match.group(1)
                        signal = None
                elif 'Quality' in line:
                    match = re.search(r'Quality=(\d+)/(\d+)', line)
                    if match:
                        quality = int(match.group(1)) * 100 // int(match.group(2))
                        signal = str(quality)
            
            if ssid and signal:
                result.append((ssid, signal, ""))
            
            return result
        
        networks = run_scan(
            "sudo iwlist wlan0 scan | grep -E 'ESSID|Quality'",
            parse_iwlist
        )
    
    # Sort by signal strength
    return sorted(networks, key=lambda x: int(x[1]) if x[1].isdigit() else 0, reverse=True)

def get_esp32_ports() -> List[Tuple[str, str]]:
    """
    Find ESP32 serial ports.
    
    Returns:
        List of (port, description) tuples
    """
    ports = []
    
    if sys.platform.startswith('linux'):
        for port in glob.glob('/dev/ttyUSB*') + glob.glob('/dev/ttyACM*'):
            # Try to get more detailed information
            try:
                result = subprocess.run(
                    f"udevadm info -a -p $(udevadm info -q path -n {port}) | grep -E '(manufacturer|product)'",
                    shell=True,
                    capture_output=True,
                    text=True,
                    timeout=1
                )
                
                if result.returncode == 0 and result.stdout:
                    desc = result.stdout.strip().replace('\n', ', ')
                    ports.append((port, desc[:30] if len(desc) > 30 else desc))
                else:
                    ports.append((port, "Serial Device"))
            except:
                ports.append((port, "Serial Device"))
    elif sys.platform.startswith('darwin'):  # macOS
        for port in glob.glob('/dev/cu.usbserial*') + glob.glob('/dev/cu.SLAB*'):
            ports.append((port, "Serial Device"))
    elif sys.platform.startswith('win'):  # Windows
        try:
            import serial.tools.list_ports
            for port in serial.tools.list_ports.comports():
                ports.append((port.device, port.description))
        except ImportError:
            # Fall back to listing COM ports
            ports = [(f"COM{i}", "Serial Port") for i in range(1, 20)]
    
    return ports

def get_client_config_value(key: str, default: str = "") -> str:
    """
    Get a client configuration value.
    
    Args:
        key: Configuration key
        default: Default value if key not found
        
    Returns:
        Configuration value or default
    """
    # First try to read from the main.c file directly
    main_c = os.path.join(CLIENT_SRC, "main", "main.c")
    if os.path.exists(main_c):
        try:
            with open(main_c, 'r') as f:
                content = f.read()
            
            # Search for key in defines
            if key == "WIFI_SSID":
                match = re.search(r'#define\s+WIFI_SSID\s+"([^"]*)"', content)
                if match:
                    return match.group(1)
            elif key == "WIFI_PASS":
                match = re.search(r'#define\s+WIFI_PASS\s+"([^"]*)"', content)
                if match:
                    return match.group(1)
            elif key == "SERVER_IP":
                match = re.search(r'#define\s+SERVER_IP\s+"([^"]*)"', content)
                if match:
                    return match.group(1)
            elif key == "SERVER_PORT":
                match = re.search(r'#define\s+SERVER_PORT\s+(\d+)', content)
                if match:
                    return match.group(1)
        except Exception as e:
            logger.error(f"Error reading main.c: {e}")
    
    # If not found in main.c or error occurred, fall back to config file
    if not os.path.exists(CLIENT_CONFIG):
        return default
    
    try:
        with open(CLIENT_CONFIG, 'r') as f:
            for line in f:
                if line.strip() and not line.strip().startswith('#') and '=' in line:
                    k, v = line.split('=', 1)
                    if k.strip() == key:
                        return v.strip()
    except Exception as e:
        logger.error(f"Error reading config: {e}")
    
    return default

def set_client_config_value(key: str, value: str) -> bool:
    """
    Set a client configuration value.
    
    Args:
        key: Configuration key
        value: Value to set
        
    Returns:
        True if successful, False otherwise
    """
    success = True
    
    # Update the config file
    try:
        # Create config directory if needed
        os.makedirs(os.path.dirname(CLIENT_CONFIG), exist_ok=True)
        
        # Read existing config
        lines = []
        if os.path.exists(CLIENT_CONFIG):
            with open(CLIENT_CONFIG, 'r') as f:
                lines = f.readlines()
        
        # Update or add key
        found = False
        for i, line in enumerate(lines):
            if line.strip() and not line.strip().startswith('#') and '=' in line:
                k = line.split('=')[0].strip()
                if k == key:
                    lines[i] = f"{key}={value}\n"
                    found = True
                    break
        
        if not found:
            lines.append(f"{key}={value}\n")
        
        # Write back
        with open(CLIENT_CONFIG, 'w') as f:
            f.writelines(lines)
            
    except Exception as e:
        logger.error(f"Error updating config file: {e}")
        success = False
    
    # Also update main.c if it exists
    main_c = os.path.join(CLIENT_SRC, "main", "main.c")
    if os.path.exists(main_c):
        try:
            with open(main_c, 'r') as f:
                content = f.read()
            
            # Update the appropriate define
            if key == "WIFI_SSID":
                content = re.sub(r'#define\s+WIFI_SSID\s+"[^"]*"', f'#define WIFI_SSID           "{value}"', content)
            elif key == "WIFI_PASS":
                content = re.sub(r'#define\s+WIFI_PASS\s+"[^"]*"', f'#define WIFI_PASS           "{value}"', content)
            elif key == "SERVER_IP":
                content = re.sub(r'#define\s+SERVER_IP\s+"[^"]*"', f'#define SERVER_IP           "{value}"', content)
            elif key == "SERVER_PORT":
                content = re.sub(r'#define\s+SERVER_PORT\s+\d+', f'#define SERVER_PORT         {value}', content)
            
            # Write back
            with open(main_c, 'w') as f:
                f.write(content)
                
        except Exception as e:
            logger.error(f"Error updating main.c: {e}")
            success = False
    
    return success

def configure_wifi(ssid: str, password: str) -> bool:
    """
    Configure WiFi settings for client.
    
    Args:
        ssid: WiFi SSID
        password: WiFi password
        
    Returns:
        True if successful, False otherwise
    """
    # Update config file and main.c
    success1 = set_client_config_value("WIFI_SSID", ssid)
    success2 = set_client_config_value("WIFI_PASS", password)
    
    return success1 and success2

def configure_server_ip(ip: str) -> bool:
    """
    Configure server IP for client.
    
    Args:
        ip: Server IP address
        
    Returns:
        True if successful, False otherwise
    """
    # Update config file and main.c
    return set_client_config_value("SERVER_IP", ip)

def get_client_status() -> dict:
    """
    Get client status information.
    
    Returns:
        Dictionary with status information
    """
    # Get ESP-IDF path from environment
    esp_idf_path = os.environ.get("IDF_PATH", "Not configured")
    
    # Check for client certificates
    cert_path = os.path.join(CLIENT_SRC, "certs", "client.crt")
    certs_status = "Generated" if os.path.exists(cert_path) else "Not generated"
    
    # Get configuration values
    wifi_ssid = get_client_config_value("WIFI_SSID", "Not configured")
    wifi_pass = get_client_config_value("WIFI_PASS", "")
    wifi_pass_status = "Configured" if wifi_pass else "Not configured"
    server_ip = get_client_config_value("SERVER_IP", "Not configured")
    
    return {
        "wifi_ssid": wifi_ssid,
        "wifi_password": wifi_pass_status,
        "server_ip": server_ip,
        "certificates": certs_status,
        "esp_idf": esp_idf_path
    }