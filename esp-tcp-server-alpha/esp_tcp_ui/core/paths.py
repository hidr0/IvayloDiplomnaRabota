"""
Path management for ESP-TCP-Server UI
Centralizes path definitions and discovery logic with robust fallback mechanisms
"""

import os
import sys
import platform
import logging
import glob
from typing import Optional, List

# Configure logging
logger = logging.getLogger("paths")

def find_project_root() -> str:
    """
    Find the ESP-TCP-Server project root directory using multiple strategies.
    
    Returns:
        The absolute path to the project root
    """
    # Strategy 1: Check if we're already in the project root
    cwd = os.getcwd()
    if is_project_root(cwd):
        logger.info(f"Found project root at current directory: {cwd}")
        return cwd
    
    # Strategy 2: Check the directory of this file
    file_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    if is_project_root(file_dir):
        logger.info(f"Found project root relative to script: {file_dir}")
        return file_dir
    
    # Strategy 3: Check parent directories
    parent_dir = os.path.dirname(cwd)
    if is_project_root(parent_dir):
        logger.info(f"Found project root in parent directory: {parent_dir}")
        return parent_dir
    
    # Strategy 4: Try common locations
    common_locations = [
        os.path.expanduser("~/esp-tcp-server"),
        os.path.expanduser("~/projects/esp-tcp-server"),
        os.path.expanduser("~/git/esp-tcp-server"),
        "/opt/esp-tcp-server",
        "/usr/local/esp-tcp-server"
    ]
    
    for location in common_locations:
        if is_project_root(location):
            logger.info(f"Found project root at common location: {location}")
            return location
    
    # Strategy 5: Search in home directory
    home_dir = os.path.expanduser("~")
    for root, dirs, _ in os.walk(home_dir, topdown=True, followlinks=False):
        # Skip certain directories to speed up search and avoid permission issues
        dirs[:] = [d for d in dirs if not d.startswith('.') and d not in [
            'Library', 'Applications', 'Movies', 'Music', 'Pictures', 
            'Documents', 'Downloads', 'Desktop', 'Public'
        ]]
        
        # Check each directory
        for d in dirs:
            potential_root = os.path.join(root, d)
            if os.path.basename(potential_root) == "esp-tcp-server" and is_project_root(potential_root):
                logger.info(f"Found project root by searching: {potential_root}")
                return potential_root
        
        # Limit recursion depth
        if root.count(os.sep) - home_dir.count(os.sep) > 3:
            break
    
    # Strategy 6: Ask the user
    logger.warning("Could not automatically find project root directory")
    print("\nCould not automatically find the ESP-TCP-Server project root directory.")
    user_path = input("Please enter the full path to the esp-tcp-server directory: ")
    if is_project_root(user_path):
        logger.info(f"Using user-provided project root: {user_path}")
        return user_path
    
    # Fallback to current directory with warning
    logger.error(f"Using current directory as fallback project root: {cwd}")
    print(f"\nWARNING: Could not verify project root directory. Using current directory: {cwd}")
    print("Some functionality may not work correctly.")
    return cwd

def is_project_root(path: str) -> bool:
    """
    Check if the given path is a valid project root directory.
    
    Args:
        path: Path to check
        
    Returns:
        True if the path contains the expected project structure
    """
    if not os.path.exists(path):
        return False
    
    # Check for key directories and files
    has_server_src = os.path.exists(os.path.join(path, "code", "service"))
    has_client_src = os.path.exists(os.path.join(path, "code", "esp"))
    has_ui_dir = os.path.exists(os.path.join(path, "esp_tcp_ui"))
    
    # Either server+client or UI component should be present
    return (has_server_src and has_client_src) or has_ui_dir

def get_config_dir() -> str:
    """
    Get the configuration directory with appropriate permissions handling.
    
    Returns:
        Path to the configuration directory
    """
    # Standard location
    std_config_dir = "/etc/esp-tcp-server"
    
    # On Linux, use standard location if root, otherwise use user home
    if platform.system() == "Linux":
        if os.geteuid() == 0:
            os.makedirs(std_config_dir, exist_ok=True)
            return std_config_dir
        else:
            # Check if standard location exists and is accessible
            if os.path.exists(std_config_dir) and os.access(std_config_dir, os.R_OK):
                return std_config_dir
    
    # On Windows, use AppData
    if platform.system() == "Windows":
        config_dir = os.path.join(os.environ.get('APPDATA', os.path.expanduser('~')), 
                                "esp-tcp-server")
    # On macOS, use Library/Application Support
    elif platform.system() == "Darwin":
        config_dir = os.path.join(os.path.expanduser('~'), 
                               "Library", "Application Support", "esp-tcp-server")
    # On other systems, use .config in home directory
    else:
        config_dir = os.path.join(os.path.expanduser('~'), ".config", "esp-tcp-server")
    
    # Create directory if it doesn't exist
    os.makedirs(config_dir, exist_ok=True)
    return config_dir

def get_temp_dir() -> str:
    """
    Get a temporary directory for the application.
    
    Returns:
        Path to the temporary directory
    """
    if platform.system() == "Windows":
        temp_dir = os.path.join(os.environ.get('TEMP', os.path.expanduser('~')), "esp-tcp-server")
    else:
        temp_dir = os.path.join("/tmp", "esp-tcp-server")
    
    os.makedirs(temp_dir, exist_ok=True)
    return temp_dir

def find_esp_idf() -> Optional[str]:
    """
    Find the ESP-IDF installation directory.
    
    Returns:
        Path to ESP-IDF or None if not found
    """
    # Check environment variable
    idf_path = os.environ.get("IDF_PATH")
    if idf_path and os.path.exists(idf_path):
        return idf_path
    
    # Common locations
    common_locations = [
        os.path.expanduser("~/esp/esp-idf"),
        os.path.expanduser("~/espressif/esp-idf"),
        "/opt/esp-idf",
        "/usr/local/esp-idf",
        "C:\\esp\\esp-idf",
        "C:\\Users\\%USERNAME%\\esp\\esp-idf"
    ]
    
    for location in common_locations:
        # Expand environment variables in Windows paths
        if platform.system() == "Windows" and "%USERNAME%" in location:
            location = location.replace("%USERNAME%", os.environ.get("USERNAME", ""))
        
        if os.path.exists(location) and os.path.exists(os.path.join(location, "tools", "idf.py")):
            return location
    
    return None

def find_openssl() -> Optional[str]:
    """
    Find the OpenSSL executable.
    
    Returns:
        Path to OpenSSL or None if not found
    """
    # Try to find in PATH
    if platform.system() == "Windows":
        openssl_cmd = "openssl.exe"
    else:
        openssl_cmd = "openssl"
    
    # Check if available in PATH
    from shutil import which
    openssl_path = which(openssl_cmd)
    if openssl_path:
        return openssl_path
    
    # Common locations on Windows
    if platform.system() == "Windows":
        for program_files in ["C:\\Program Files", "C:\\Program Files (x86)"]:
            for subdir in ["OpenSSL", "OpenSSL-Win64", "OpenSSL-Win32"]:
                path = os.path.join(program_files, subdir, "bin", openssl_cmd)
                if os.path.exists(path):
                    return path
    
    return None

def get_available_serial_ports() -> List[str]:
    """
    Get available serial ports for ESP32 devices.
    
    Returns:
        List of serial port paths
    """
    ports = []
    
    # Try using pyserial if available
    try:
        import serial.tools.list_ports
        for port in serial.tools.list_ports.comports():
            # Filter for likely ESP32 devices
            if (any(x in port.description.lower() for x in ["esp", "usb", "serial", "uart", "cp210"]) or
                any(x in port.manufacturer.lower() for x in ["silicon", "espressif"]) if hasattr(port, "manufacturer") else False):
                ports.append(port.device)
            else:
                # Include all ports as fallback
                ports.append(port.device)
        return ports
    except ImportError:
        pass
    
    # Fallback to common patterns
    if platform.system() == "Windows":
        # On Windows, try COM ports 1-20
        return [f"COM{i}" for i in range(1, 21)]
    elif platform.system() == "Darwin":  # macOS
        # On macOS, check common USB-to-serial device patterns
        patterns = [
            "/dev/cu.usbserial*",
            "/dev/cu.SLAB_USBtoUART*",
            "/dev/cu.wchusbserial*",
            "/dev/cu.ESP*"
        ]
        for pattern in patterns:
            ports.extend(glob.glob(pattern))
        return ports
    else:  # Linux
        # On Linux, check common USB-to-serial device patterns
        patterns = [
            "/dev/ttyUSB*",
            "/dev/ttyACM*",
            "/dev/ttyS*"
        ]
        for pattern in patterns:
            ports.extend(glob.glob(pattern))
        return ports

# Initialize global paths
try:
    PROJECT_ROOT = find_project_root()
    SERVER_SRC = os.path.join(PROJECT_ROOT, "code", "service")
    CLIENT_SRC = os.path.join(PROJECT_ROOT, "code", "esp")
    CONFIG_DIR = get_config_dir()
    TEMP_DIR = get_temp_dir()
    ESP_IDF_PATH = find_esp_idf()
    OPENSSL_PATH = find_openssl()
    
    # Derived configuration paths
    SERVER_CONFIG = os.path.join(CONFIG_DIR, "server.conf")
    CLIENT_CONFIG = os.path.join(CONFIG_DIR, "client.conf")
    CERTS_DIR = os.path.join(CONFIG_DIR, "certs")
    UI_CONFIG = os.path.join(CONFIG_DIR, "ui-config.json")
    
    # Ensure these directories exist
    os.makedirs(CERTS_DIR, exist_ok=True)
    
    # Log path information
    logger.info(f"Project root: {PROJECT_ROOT}")
    logger.info(f"Server source: {SERVER_SRC}")
    logger.info(f"Client source: {CLIENT_SRC}")
    logger.info(f"Config directory: {CONFIG_DIR}")
    logger.info(f"ESP-IDF path: {ESP_IDF_PATH or 'Not found'}")
    
except Exception as e:
    logger.error(f"Error initializing paths: {e}")
    print(f"Error initializing paths: {e}")
    
    # Set fallback values
    PROJECT_ROOT = os.getcwd()
    SERVER_SRC = os.path.join(PROJECT_ROOT, "code", "service")
    CLIENT_SRC = os.path.join(PROJECT_ROOT, "code", "esp")
    CONFIG_DIR = os.path.join(PROJECT_ROOT, "config")
    TEMP_DIR = os.path.join(PROJECT_ROOT, "tmp")
    SERVER_CONFIG = os.path.join(CONFIG_DIR, "server.conf")
    CLIENT_CONFIG = os.path.join(CONFIG_DIR, "client.conf")
    CERTS_DIR = os.path.join(CONFIG_DIR, "certs")
    UI_CONFIG = os.path.join(CONFIG_DIR, "ui-config.json")
    ESP_IDF_PATH = None
    OPENSSL_PATH = None
    
    # Ensure fallback directories exist
    for dir_path in [CONFIG_DIR, TEMP_DIR, CERTS_DIR]:
        os.makedirs(dir_path, exist_ok=True)

# Additional path-related utility functions
def get_server_systemd_service_path() -> str:
    """Get the path to the systemd service file for the server."""
    return "/etc/systemd/system/esp-tcp-server.service" if platform.system() == "Linux" else None

def verify_paths() -> bool:
    """
    Verify that all required paths exist and are accessible.
    
    Returns:
        True if all critical paths are valid
    """
    critical_paths = [
        {"path": PROJECT_ROOT, "name": "Project Root"},
        {"path": SERVER_SRC, "name": "Server Source"}
    ]
    
    all_valid = True
    
    for path_info in critical_paths:
        path = path_info["path"]
        name = path_info["name"]
        
        if not os.path.exists(path):
            logger.error(f"{name} not found: {path}")
            print(f"ERROR: {name} not found: {path}")
            all_valid = False
        elif not os.access(path, os.R_OK):
            logger.error(f"{name} not readable: {path}")
            print(f"ERROR: {name} not readable: {path}")
            all_valid = False
    
    return all_valid