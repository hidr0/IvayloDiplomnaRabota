"""
Configuration settings for ESP-TCP-Server UI
Centralizes configuration values and settings
"""

import os
import json
import logging
import argparse
from typing import Dict, Any, Optional, Callable, List

# Import path definitions
from .paths import (
    PROJECT_ROOT, SERVER_SRC, CLIENT_SRC,
    CONFIG_DIR, SERVER_CONFIG, CLIENT_CONFIG, CERTS_DIR
)

# Application version
APP_VERSION = "1.3.7"

DEFAULT_PORT = 2000
DEFAULT_LOG_LEVEL = "INFO"
DEFAULT_MAX_CLIENTS = 5

COLORS = {
    "TITLE": 1,       # Title bars (cyan)
    "SELECTED": 2,    # Selected items (black on cyan)
    "STATUS": 3,      # Status bar (white on blue)
    "SUCCESS": 4,     # Success messages (green)
    "ERROR": 5,       # Error messages (red)
    "HEADER": 6,      # Section headers (yellow)
    "PROGRESS": 7,    # Progress indicator (white)
}

COMMAND_SETTINGS = {
    "CAPTURE_STDOUT": True,
    "CAPTURE_STDERR": True,
    "LOG_COMMANDS": True,
    "COMMAND_LOG": os.path.join(PROJECT_ROOT, "commands.log"),
    "COMMAND_TIMEOUT": 300,  # 5 minutes
}

LOGGING_CONFIG = {
    "level": logging.INFO,
    "format": '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    "filename": os.path.join(PROJECT_ROOT, "esp-tcp-ui.log"),
}

USER_CONFIG_FILE = os.path.join(CONFIG_DIR, "ui-config.json")

_config = None
_config_changed_callbacks = []

def setup_logging(debug_mode: bool = False) -> None:
    """
    Set up application logging.
    
    Args:
        debug_mode: Whether to enable debug logging
    """
    config = LOGGING_CONFIG.copy()
    if debug_mode:
        config["level"] = logging.DEBUG
    
    logging.basicConfig(**config)
    
    # Log startup information
    logger = logging.getLogger("config")
    logger.info(f"Starting ESP-TCP-Server UI v{APP_VERSION}")
    logger.info(f"Project root: {PROJECT_ROOT}")
    logger.info(f"Configuration directory: {CONFIG_DIR}")
    logger.debug(f"Server source: {SERVER_SRC}")
    logger.debug(f"Client source: {CLIENT_SRC}")

# Default configuration values
def get_default_config() -> Dict[str, Any]:
    """
    Get default configuration values.
    
    Returns:
        Dictionary of default configuration values
    """
    return {
        "server": {
            "port": DEFAULT_PORT,
            "log_level": DEFAULT_LOG_LEVEL,
            "max_clients": DEFAULT_MAX_CLIENTS,
        },
        "client": {
            "wifi_ssid": "",
            "wifi_pass": "",
            "server_ip": "192.168.1.1",
        },
        "ui": {
            "show_confirmation_dialogs": True,
            "show_progress_details": True,
            "show_command_output": True,
        }
    }

# Feature flags for enabling/disabling features
FEATURES = {
    "wifi_scanning": True,
    "device_monitoring": True,
    "auto_detect_devices": True,
    "log_viewing": True,
}

# Register config change callback
def register_config_change_callback(callback: Callable[[Dict[str, Any]], None]) -> None:
    """
    Register a callback to be called when configuration changes.
    
    Args:
        callback: Function to call with the updated configuration
    """
    if callback not in _config_changed_callbacks:
        _config_changed_callbacks.append(callback)

# Unregister config change callback
def unregister_config_change_callback(callback: Callable[[Dict[str, Any]], None]) -> None:
    """
    Unregister a configuration change callback.
    
    Args:
        callback: Function to unregister
    """
    if callback in _config_changed_callbacks:
        _config_changed_callbacks.remove(callback)

# Notify config change
def _notify_config_changed(config: Dict[str, Any]) -> None:
    """
    Notify listeners that configuration has changed.
    
    Args:
        config: Updated configuration
    """
    for callback in _config_changed_callbacks:
        try:
            callback(config)
        except Exception as e:
            logger = logging.getLogger("config")
            logger.error(f"Error in config change callback: {e}")

# Load configuration from file
def load_config() -> Dict[str, Any]:
    """
    Load configuration from file or use defaults if file doesn't exist.
    
    Returns:
        Dictionary with configuration values
    """
    global _config
    
    if _config is not None:
        return _config
    
    config = get_default_config()
    
    try:
        if os.path.exists(USER_CONFIG_FILE):
            with open(USER_CONFIG_FILE, 'r') as f:
                user_config = json.load(f)
            
            # Merge user config with defaults
            for section, values in user_config.items():
                if section in config:
                    config[section].update(values)
                else:
                    config[section] = values
            
            logger = logging.getLogger("config")
            logger.info(f"Loaded configuration from {USER_CONFIG_FILE}")
    except Exception as e:
        logger = logging.getLogger("config")
        logger.error(f"Error loading configuration: {e}")
    
    # Apply environment variable overrides
    apply_env_overrides(config)
    
    _config = config
    return config

# Save configuration to file
def save_config(config: Dict[str, Any]) -> bool:
    """
    Save configuration to file.
    
    Args:
        config: Configuration dictionary to save
        
    Returns:
        True if successful, False otherwise
    """
    global _config
    
    try:
        os.makedirs(os.path.dirname(USER_CONFIG_FILE), exist_ok=True)
        
        with open(USER_CONFIG_FILE, 'w') as f:
            json.dump(config, f, indent=2)
        
        _config = config
        
        _notify_config_changed(config)
        
        logger = logging.getLogger("config")
        logger.info(f"Configuration saved to {USER_CONFIG_FILE}")
        
        return True
    except Exception as e:
        logger = logging.getLogger("config")
        logger.error(f"Error saving configuration: {e}")
        return False

def get_config(section: str, key: str, default: Any = None) -> Any:
    """
    Get a configuration value.
    
    Args:
        section: Configuration section
        key: Configuration key
        default: Default value if not found
        
    Returns:
        Configuration value or default
    """
    config = load_config()
    return config.get(section, {}).get(key, default)

def set_config(section: str, key: str, value: Any) -> bool:
    """
    Set a configuration value and save to file.
    
    Args:
        section: Configuration section
        key: Configuration key
        value: Value to set
        
    Returns:
        True if successful, False otherwise
    """
    config = load_config()
    
    if not validate_config_value(section, key, value):
        logger = logging.getLogger("config")
        logger.error(f"Invalid configuration value: [{section}][{key}] = {value}")
        return False
    
    if section not in config:
        config[section] = {}
    
    config[section][key] = value
    
    return save_config(config)

def apply_env_overrides(config: Dict[str, Any]) -> None:
    """
    Apply environment variable overrides to configuration.
    
    Args:
        config: Configuration dictionary to update
    """
    if 'ESP_SERVER_PORT' in os.environ:
        try:
            port = int(os.environ['ESP_SERVER_PORT'])
            if validate_config_value('server', 'port', port):
                config['server']['port'] = port
        except ValueError:
            pass
    
    if 'ESP_LOG_LEVEL' in os.environ:
        log_level = os.environ['ESP_LOG_LEVEL']
        if validate_config_value('server', 'log_level', log_level):
            config['server']['log_level'] = log_level
    
    if 'ESP_MAX_CLIENTS' in os.environ:
        try:
            max_clients = int(os.environ['ESP_MAX_CLIENTS'])
            if validate_config_value('server', 'max_clients', max_clients):
                config['server']['max_clients'] = max_clients
        except ValueError:
            pass
    
    if 'ESP_WIFI_SSID' in os.environ:
        config['client']['wifi_ssid'] = os.environ['ESP_WIFI_SSID']
    
    if 'ESP_WIFI_PASS' in os.environ:
        config['client']['wifi_pass'] = os.environ['ESP_WIFI_PASS']
    
    if 'ESP_SERVER_IP' in os.environ:
        server_ip = os.environ['ESP_SERVER_IP']
        if validate_config_value('client', 'server_ip', server_ip):
            config['client']['server_ip'] = server_ip

def validate_config_value(section: str, key: str, value: Any) -> bool:
    """
    Validate a configuration value.
    
    Args:
        section: Configuration section
        key: Configuration key
        value: Value to validate
        
    Returns:
        True if valid, False otherwise
    """
    if section == 'server':
        if key == 'port':
            try:
                port = int(value)
                return 1024 < port < 65536
            except ValueError:
                return False
        elif key == 'log_level':
            return value in ['DEBUG', 'INFO', 'WARN', 'ERROR']
        elif key == 'max_clients':
            try:
                max_clients = int(value)
                return 1 <= max_clients <= 100
            except ValueError:
                return False
    elif section == 'client':
        if key == 'server_ip':
            parts = str(value).split('.')
            if len(parts) != 4:
                return False
            try:
                for part in parts:
                    num = int(part)
                    if num < 0 or num > 255:
                        return False
                return True
            except ValueError:
                return False
    
    return True

def parse_args() -> argparse.Namespace:
    """
    Parse command line arguments.
    
    Returns:
        Parsed arguments
    """
    parser = argparse.ArgumentParser(description="ESP-TCP-Server Management UI")
    parser.add_argument("--debug", action="store_true", help="Enable debug mode")
    parser.add_argument("--config", metavar="FILE", help="Specify an alternate config file")
    parser.add_argument("--server-port", metavar="PORT", type=int, help="Server port")
    parser.add_argument("--log-level", choices=["DEBUG", "INFO", "WARN", "ERROR"], help="Log level")
    parser.add_argument("--server-ip", metavar="IP", help="Server IP address for clients")
    
    return parser.parse_args()

def apply_args_to_config(args: argparse.Namespace) -> Dict[str, Any]:
    """
    Apply command line arguments to configuration.
    
    Args:
        args: Parsed arguments
        
    Returns:
        Updated configuration dictionary
    """
    global USER_CONFIG_FILE
    
    if args.config:
        USER_CONFIG_FILE = args.config
    
    config = load_config()
    
    if args.server_port:
        if validate_config_value('server', 'port', args.server_port):
            config['server']['port'] = args.server_port
    
    if args.log_level:
        config['server']['log_level'] = args.log_level
    
    if args.server_ip:
        if validate_config_value('client', 'server_ip', args.server_ip):
            config['client']['server_ip'] = args.server_ip
    
    if args.debug:
        LOGGING_CONFIG['level'] = logging.DEBUG
        setup_logging(True)
    
    return config

def get_server_command(command: str, **kwargs) -> str:
    """
    Get a server command string.
    
    Args:
        command: Command name
        **kwargs: Command parameters
        
    Returns:
        Command string
    """
    commands = {
        "install": f"cd {SERVER_SRC} && make install",
        "uninstall": f"cd {SERVER_SRC} && make uninstall",
        "generate_certs": f"cd {SERVER_SRC} && make regenerate-certs",
        "configure": f"cd {SERVER_SRC} && make configure",
        "start": "systemctl start esp-tcp-server.service",
        "stop": "systemctl stop esp-tcp-server.service",
        "restart": "systemctl restart esp-tcp-server.service",
        "enable": "systemctl enable esp-tcp-server.service",
        "disable": "systemctl disable esp-tcp-server.service",
        "status": "systemctl status esp-tcp-server.service",
    }
    
    if command not in commands:
        raise ValueError(f"Unknown server command: {command}")
    
    return commands[command]

def get_client_command(command: str, **kwargs) -> str:
    """
    Get a client command string.
    
    Args:
        command: Command name
        **kwargs: Command parameters
        
    Returns:
        Command string
    """
    if command == "generate_certs":
        return f"cd {CLIENT_SRC} && make regenerate-certs"
    elif command == "build":
        return f"cd {CLIENT_SRC} && make all"
    elif command == "flash":
        port = kwargs.get("port", "/dev/ttyUSB0")
        return f"cd {CLIENT_SRC} && make flash PORT={port}"
    elif command == "monitor":
        port = kwargs.get("port", "/dev/ttyUSB0")
        return f"cd {CLIENT_SRC} && make monitor PORT={port}"
    elif command == "clean":
        return f"cd {CLIENT_SRC} && make clean"
    else:
        raise ValueError(f"Unknown client command: {command}")

def get_available_ports() -> List[Dict[str, str]]:
    """
    Get a list of available serial ports.
    
    Returns:
        List of dictionaries with port information
    """
    try:
        import serial.tools.list_ports
        ports = []
        for port in serial.tools.list_ports.comports():
            ports.append({
                "device": port.device,
                "description": port.description,
                "manufacturer": port.manufacturer if hasattr(port, "manufacturer") else "Unknown"
            })
        return ports
    except ImportError:
        # Fall back to basic detection
        import glob
        if os.name == 'posix':
            # Linux/Mac
            devices = glob.glob('/dev/tty*USB*') + glob.glob('/dev/tty*ACM*')
            return [{"device": dev, "description": "Serial Device", "manufacturer": "Unknown"} for dev in devices]
        elif os.name == 'nt':
            # Windows
            return [{"device": f"COM{i}", "description": "Serial Port", "manufacturer": "Unknown"} for i in range(1, 15)]
        else:
            return []


def init_config(args: Optional[argparse.Namespace] = None) -> Dict[str, Any]:
    """
    Initialize configuration system.
    
    Args:
        args: Parsed command line arguments
        
    Returns:
        Configuration dictionary
    """
    os.makedirs(CONFIG_DIR, exist_ok=True)
    
    # Set up logging
    setup_logging()
    config = load_config()
    
    if args:
        config = apply_args_to_config(args)
    
    return config