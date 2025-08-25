"""
Improved server commands for ESP-TCP-Server UI with focus on uninstall reliability
"""

import os
import subprocess
import threading
import logging
import time
from typing import Callable, Optional, Dict, Any

from ..core.executor import (
    CommandResult, execute_command, MakefileRunner, is_root
)
from ..core.paths import SERVER_SRC, SERVER_CONFIG, CONFIG_DIR
from ..core.terminal import enter_curses_mode, exit_curses_mode, reset_terminal_completely

logger = logging.getLogger(__name__)

# Initialize the MakefileRunner for server commands
server_make = MakefileRunner(SERVER_SRC)

def server_install(
    update_callback: Callable[[str], None],
    completion_callback: Callable[[CommandResult], None],
    stdscr=None
) -> threading.Thread:
    """
    Install the server with improved terminal handling.
    
    Args:
        update_callback: Function to call with progress updates
        completion_callback: Function to call when installation completes
        stdscr: The curses screen to restore after installation
        
    Returns:
        Thread running the installation
    """
    if not is_root():
        result = CommandResult(
            "make install", 
            1, 
            "", 
            "Server installation requires root privileges."
        )
        completion_callback(result)
        return threading.Thread(target=lambda: None)

    update_callback("Starting server installation...")
    
    
    def safe_completion_callback(result):
        # Ensure we're back in curses mode with proper terminal state
        try:
            if stdscr:
                from ..core.terminal import enter_curses_mode, reset_terminal_completely
                reset_terminal_completely()
                enter_curses_mode(stdscr)
                stdscr.clear()
                stdscr.refresh()
        except Exception as e:
            logger.error(f"Error restoring terminal state: {e}")
            try:
                # forcibly reset terminal
                from ..core.terminal import reset_terminal_completely
                reset_terminal_completely()
                if stdscr:
                    from ..core.terminal import enter_curses_mode
                    enter_curses_mode(stdscr)
            except Exception as e2:
                logger.error(f"Fatal error restoring terminal: {e2}")
                pass
        
        # Clean up stdin/stdout pipes
        try:
            import os
            import sys
            import termios
            if hasattr(sys.stdin, 'fileno'):
                termios.tcflush(sys.stdin.fileno(), termios.TCIFLUSH)
        except:
            pass
            
        # Call the original completion callback
        if completion_callback:
            try:
                completion_callback(result)
            except Exception as e:
                logger.error(f"Error in install completion callback: {e}")
                
    return execute_command(
        command=f"make -C {SERVER_SRC} install",
        update_callback=update_callback,
        completion_callback=safe_completion_callback,
        elevated=True,
        show_terminal=False
    )

def server_uninstall(
    update_callback: Callable[[str], None],
    completion_callback: Callable[[CommandResult], None],
    stdscr=None
) -> threading.Thread:
    """
    Uninstall the server with progress updates.
    
    Args:
        update_callback: Function to call with progress updates
        completion_callback: Function to call when uninstallation completes
        stdscr: The curses screen to restore after uninstallation
        
    Returns:
        Thread running the uninstallation
    """
    if not is_root():
        result = CommandResult(
            "make uninstall", 
            1, 
            "", 
            "Server uninstallation requires root privileges."
        )
        completion_callback(result)
        return threading.Thread(target=lambda: None)

    update_callback("Starting server uninstallation...")
    
    def safe_completion_callback(result):
        # Ensure we're back in curses mode with proper terminal state
        try:
            if stdscr:
                enter_curses_mode(stdscr)
                stdscr.clear()
                stdscr.refresh()
        except Exception as e:
            logger.error(f"Error restoring terminal state: {e}")
            try:
                reset_terminal_completely()
                if stdscr:
                    enter_curses_mode(stdscr)
            except:
                pass
        
        if completion_callback:
            try:
                completion_callback(result)
            except Exception as e:
                logger.error(f"Error in uninstall completion callback: {e}")
    
    
    return execute_command(
        command=f"make -C {SERVER_SRC} uninstall",
        update_callback=update_callback,
        completion_callback=safe_completion_callback,
        elevated=True,
        show_terminal=False
    )

def server_generate_certs(
    update_callback: Callable[[str], None],
    completion_callback: Callable[[CommandResult], None]
) -> threading.Thread:
    """
    Generate server certificates with progress updates.
    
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
            "Certificate generation requires root privileges."
        )
        completion_callback(result)
        return threading.Thread(target=lambda: None)

    update_callback("Starting certificate generation...")
    
    return server_make.run(
        target="regenerate-certs",
        update_callback=update_callback,
        completion_callback=completion_callback,
        elevated=True
    )

def server_update_config(
    port: str, 
    log_level: str,
    max_clients: str = "5",
    update_callback: Optional[Callable[[str], None]] = None,
    completion_callback: Optional[Callable[[CommandResult], None]] = None
) -> threading.Thread:
    """
    Update server configuration with TUI-provided values.
    
    Args:
        port: Server port
        log_level: Log level (DEBUG, INFO, WARN, ERROR)
        max_clients: Maximum number of clients
        update_callback: Function to call with progress updates
        completion_callback: Function to call when configuration completes
        
    Returns:
        Thread running the configuration update
    """
    def update_config_thread():
        try:
            # Ensure config directory exists
            if update_callback:
                update_callback("Ensuring configuration directory exists...")
                
            os.makedirs(os.path.dirname(SERVER_CONFIG), exist_ok=True)
            
            # Create config file with specified values
            if update_callback:
                update_callback("Writing configuration file...")
                
            with open(SERVER_CONFIG, 'w') as f:
                f.write(f"PORT={port}\n")
                f.write(f"LOG_LEVEL={log_level}\n")
                f.write(f"MAX_CLIENTS={max_clients}\n")
            
            message = f"Updated server configuration:\nPORT={port}\nLOG_LEVEL={log_level}\nMAX_CLIENTS={max_clients}"
            
            if update_callback:
                update_callback(message)
            
            # Check if server is running
            server_running = False
            try:
                result = subprocess.run(
                    "systemctl is-active --quiet esp-tcp-server.service",
                    shell=True,
                    capture_output=True,
                    text=True
                )
                server_running = result.returncode == 0
            except:
                pass
            
            # if server is running, offer to restart
            restart_result = None
            if server_running:
                if update_callback:
                    update_callback("Server is running. Configuration will take effect after restart.")
                    update_callback("Restarting server...")
                
                restart_cmd = execute_command(
                    "systemctl restart esp-tcp-server.service",
                    update_callback=update_callback,
                    elevated=True
                )
                
                #wait for completion
                restart_cmd.join(timeout=10)
                
                if update_callback:
                    update_callback("Server restarted with new configuration.")
            
            # Create success result
            result = CommandResult(
                f"Update config: PORT={port}, LOG_LEVEL={log_level}, MAX_CLIENTS={max_clients}",
                0,
                message,
                ""
            )
            
            # Call completion callback
            if completion_callback:
                completion_callback(result)
                
        except Exception as e:
        
            error_message = f"Error updating configuration: {str(e)}"
            logger.exception(error_message)
            
            if update_callback:
                update_callback(error_message)
            
            # Create error result
            result = CommandResult(
                f"Update config: PORT={port}, LOG_LEVEL={log_level}, MAX_CLIENTS={max_clients}",
                1,
                "",
                error_message
            )
            
            if completion_callback:
                completion_callback(result)
    
    # Start the thread
    thread = threading.Thread(target=update_config_thread)
    thread.daemon = True
    thread.start()
    
    return thread

def server_control(
    action: str,
    update_callback: Callable[[str], None],
    completion_callback: Callable[[CommandResult], None]
) -> Optional[threading.Thread]:
    """
    Control server service (start/stop/restart/enable/disable) with progress updates.
    
    Args:
        action: Action to perform (start/stop/restart/enable/disable)
        update_callback: Function to call with progress updates
        completion_callback: Function to call when action completes
        
    Returns:
        Thread running the action, or None if invalid action
    """
    valid_actions = ["start", "stop", "restart", "enable", "disable"]
    if action not in valid_actions:
        result = CommandResult(f"systemctl {action}", 1, "", f"Invalid action: {action}")
        completion_callback(result)
        return None
    
    if not is_root():
        result = CommandResult(
            f"systemctl {action} esp-tcp-server.service", 
            1, 
            "", 
            f"Server {action} requires root privileges."
        )
        completion_callback(result)
        return threading.Thread(target=lambda: None)

    update_callback(f"Running service {action} command...")
    
    # Build the command
    command = f"systemctl {action} esp-tcp-server.service"
    
    # Execute the command
    thread = execute_command(
        command=command,
        update_callback=update_callback,
        completion_callback=completion_callback,
        elevated=True
    )
    
    return thread

def check_server_status():
    """
    Get server status (installed, running, enabled).
    
    Returns:
        Tuple of (installed, running, enabled)
    """
    installed = os.path.exists("/usr/local/bin/esp-tcp-server")
    
    # Check if running
    running = False
    try:
        result = subprocess.run(
            "systemctl is-active --quiet esp-tcp-server.service",
            shell=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE
        )
        running = result.returncode == 0
    except:
        running = False
    
    # Check if enabled
    enabled = False
    try:
        result = subprocess.run(
            "systemctl is-enabled --quiet esp-tcp-server.service",
            shell=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE
        )
        enabled = result.returncode == 0
    except:
        enabled = False
    
    return (installed, running, enabled)

def get_server_config_value(key: str, default: str = "") -> str:
    """
    Get a server configuration value.
    
    Args:
        key: Configuration key
        default: Default value if key not found
        
    Returns:
        Configuration value or default
    """
    if not os.path.exists(SERVER_CONFIG):
        return default
    
    try:
        with open(SERVER_CONFIG, 'r') as f:
            for line in f:
                if line.strip() and not line.strip().startswith('#') and '=' in line:
                    k, v = line.split('=', 1)
                    if k.strip() == key:
                        return v.strip()
    except Exception as e:
        logger.error(f"Error reading config: {e}")
    
    return default

def set_server_config_value(key: str, value: str) -> bool:
    """
    Set a server configuration value.
    
    Args:
        key: Configuration key
        value: Value to set
        
    Returns:
        True if successful, False otherwise
    """
    try:
        # Ensure directory exists
        os.makedirs(os.path.dirname(SERVER_CONFIG), exist_ok=True)
        
        # Read existing config
        lines = []
        if os.path.exists(SERVER_CONFIG):
            with open(SERVER_CONFIG, 'r') as f:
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
        with open(SERVER_CONFIG, 'w') as f:
            f.writelines(lines)
        
        return True
    except Exception as e:
        logger.error(f"Error setting {key}={value}: {e}")
        return False