"""
Enhanced server screens for ESP-TCP-Server UI
Implements server management with better error handling and user feedback
"""

import curses
import os
import logging
from typing import Dict, Any, Optional, List

# Import UI widgets
from ..widgets.dialogs import show_message, show_confirm, show_input
from ..widgets.menu import show_selection
from ..widgets.progress import ProgressDialog, show_progress_dialog

# Import commands
from ...commands.server_commands import (
    server_install, server_uninstall, server_generate_certs, server_update_config,
    server_control, check_server_status, get_server_config_value, set_server_config_value
)

# Import executor utilities
from ...core.executor import CommandResult, is_root

logger = logging.getLogger("esp_tcp_ui.screens.server")

class ServerStatusScreen:
    """Detailed server status display screen."""
    
    def __init__(self, app):
        """
        Initialize the screen.
        
        Args:
            app: Application instance
        """
        self.app = app
        self.stdscr = app.stdscr
    
    def show(self, params: Optional[Dict[str, Any]] = None) -> None:
        """
        Show the screen.
        
        Args:
            params: Optional parameters
        """
        # Get server status
        installed, running, enabled = check_server_status()
        
        # Create detailed status message
        status = "ESP-TCP-Server Status\n\n"
        
        # Format installation status with color indicators
        if installed:
            status += "✅ Server is installed\n"
        else:
            status += "❌ Server is not installed\n"
        
        # Format running status
        if installed:
            if running:
                status += "✅ Server is running\n"
            else:
                status += "❌ Server is not running\n"
            
            # Format autostart status
            if enabled:
                status += "✅ Server autostart is enabled\n"
            else:
                status += "❌ Server autostart is disabled\n"
            
            status += "\nConfiguration:\n"
            
            # Get configuration values
            port = get_server_config_value("PORT", "2000")
            log_level = get_server_config_value("LOG_LEVEL", "INFO")
            
            status += f"• Port: {port}\n"
            status += f"• Log Level: {log_level}\n"
            
            # Add certificate information
            cert_path = "/etc/esp-tcp-server/certs/server.crt"
            if os.path.exists(cert_path):
                status += f"• Certificates: Present\n"
            else:
                status += f"• Certificates: Missing\n"
            
            # Add service status details
            if running:
                status += "\nRuntime Information:\n"
                status += "• Process: Running\n"
                
                # Try to get more detailed information
                try:
                    # Check if any clients are connected
                    client_count = 0  # This would need to be implemented in server_commands.py
                    status += f"• Connected clients: {client_count}\n"
                except:
                    status += "• Client information: Not available\n"
        else:
            status += "\nInstall the server using the 'Install Server' option\nfrom the main menu."
        
        # Show the status with appropriate message type
        result = show_message(
            self.stdscr,
            status,
            "Server Status",
            "success" if installed and running else "info"
        )
        
        # Return to server management when OK is pressed
        if result >= 0:  # OK button was pressed (or any button that's not cancel)
            self.app.show_screen("server_management")
        # If cancelled (-1), we'll just return which will effectively go back


"""
Modified ServerInstallScreen class that skips redundant confirmations
This replaces the original class in server_screens.py
"""

class ServerInstallScreen:
    """Server installation screen with enhanced progress feedback without redundant confirmations."""
    
    def __init__(self, app):
        """
        Initialize the screen.
        
        Args:
            app: Application instance
        """
        self.app = app
        self.stdscr = app.stdscr
    
    def show(self, params: Optional[Dict[str, Any]] = None) -> None:
        """
        Show the screen with improved terminal handling.
        
        Args:
            params: Optional parameters
        """
        # Check for root privileges
        if not is_root():
            show_message(
                self.stdscr,
                "Server installation requires root privileges.\n"
                "Please run the application with sudo.",
                "Error",
                "error"
            )
            return
        
        # Confirm installation
        if not show_confirm(
            self.stdscr,
            "This will install the ESP TCP Server and its dependencies.\n"
            "The following actions will be performed:\n\n"
            "• Compile the server binary\n"
            "• Generate SSL certificates\n"
            "• Install configuration files\n"
            "• Set up systemd service\n\n"
            "Do you want to proceed?",
            "Install Server"
        ):
            return
        
        # Define operation function for progress dialog with better error handling
        def install_operation(update_callback):
            update_callback("Starting server installation...")
            
            # Execute installation command
            operation_complete = False
            operation_result = None
            
            def on_complete(result):
                nonlocal operation_complete, operation_result
                operation_result = result
                operation_complete = True
            
            # Start installation with stdscr for better terminal state recovery
            thread = server_install(update_callback, on_complete, self.stdscr)
            
            # Wait for installation to complete with timeout
            wait_start = time.time()
            max_wait = 300  # 5 minutes max
            
            while not operation_complete:
                # Check for timeout
                if time.time() - wait_start > max_wait:
                    update_callback("Installation is taking longer than expected...")
                    # Don't break - just let user know it's still working
                    
                # Small sleep to reduce CPU usage
                time.sleep(0.1)
                
                # If we've been waiting a while, give progress updates
                elapsed = time.time() - wait_start
                if elapsed > 60 and int(elapsed) % 30 == 0:  # Every 30 seconds after first minute
                    update_callback(f"Still working... (elapsed: {int(elapsed)}s)")
            
            # If we don't have a result yet, create a timeout result
            if not operation_result:
                operation_result = CommandResult(
                    command="make install",
                    exit_code=1,
                    stdout="",
                    stderr="Installation timed out. The operation may still be running."
                )
            
            return operation_result
        
        # Define completion callback with robust terminal state handling - MODIFIED to skip redundant confirmation
        def handle_completion(result):
            # Ensure terminal is in a good state
            try:
                # Force reset terminal state
                reset_terminal_completely()
                enter_curses_mode(self.stdscr)
                self.stdscr.clear()
                self.stdscr.refresh()
            except Exception as e:
                logger.error(f"Error resetting terminal after install: {e}")
            
            # Only show a message dialog on error, not on success
            if not result or not result.success:
                error_msg = "Failed to install server."
                if result and result.stderr:
                    # Extract relevant error message
                    error_lines = result.stderr.strip().split('\n')
                    if len(error_lines) > 5:
                        error_msg += "\n\nErrors:\n" + '\n'.join(error_lines[-5:])
                    else:
                        error_msg += "\n\nError:\n" + result.stderr.strip()
                
                show_message(
                    self.stdscr,
                    error_msg,
                    "Error",
                    "error"
                )
            
            # Always return to server management with refresh
            self.app.show_screen("server_management", {"refresh": True})
        
        # Show progress dialog with better error handling
        try:
            show_progress_dialog(
                self.stdscr,
                "Installing Server",
                install_operation,
                handle_completion
            )
        except Exception as e:
            logger.error(f"Error in install progress dialog: {e}")
            
            # Try to recover terminal state and show error
            try:
                reset_terminal_completely()
                enter_curses_mode(self.stdscr)
                self.stdscr.clear()
                self.stdscr.refresh()
                
                show_message(
                    self.stdscr,
                    f"An error occurred during installation: {e}\n\n"
                    "The terminal state has been restored.",
                    "Error",
                    "error"
                )
            except:
                # Last resort - just go back to server management
                self.app.show_screen("server_management", {"refresh": True})


"""
Enhanced server uninstall screen for ESP-TCP-Server UI
Fixes terminal handling issues during server uninstallation
"""

import curses
import logging
import time
from typing import Dict, Any, Optional, List, Tuple

# Import widgets
from ..widgets.dialogs import show_message, show_confirm
from ..widgets.progress import show_progress_dialog

# Import commands
from ...commands.server_commands import server_uninstall
from ...core.executor import is_root
from ...core.terminal import reset_terminal_completely, enter_curses_mode

logger = logging.getLogger("esp_tcp_ui.screens.server_uninstall")

"""
Modified ServerUninstallScreen class that skips redundant confirmations
This replaces the original class in server_screens.py
"""

class ServerUninstallScreen:
    """Server uninstallation screen with enhanced progress feedback and error recovery without redundant confirmations."""
    
    def __init__(self, app):
        """
        Initialize the screen.
        
        Args:
            app: Application instance
        """
        self.app = app
        self.stdscr = app.stdscr
    
    def show(self, params: Optional[Dict[str, Any]] = None) -> None:
        """
        Show the screen.
        
        Args:
            params: Optional parameters
        """
        # Check for root privileges
        if not is_root():
            show_message(
                self.stdscr,
                "Server uninstallation requires root privileges.\n"
                "Please run the application with sudo.",
                "Error",
                "error"
            )
            return
        
        # Confirm uninstallation with more serious warning
        if not show_confirm(
            self.stdscr,
            "WARNING: This will completely remove the ESP-TCP-Server.\n\n"
            "The following items will be removed:\n"
            "• Server binary\n"
            "• Configuration files\n"
            "• Certificates\n"
            "• Systemd service\n\n"
            "This action cannot be undone.\nAre you absolutely sure?",
            "Uninstall Server"
        ):
            return
        
        # Extra confirmation for safety
        if not show_confirm(
            self.stdscr,
            "Final confirmation required.\n\n"
            "All server data will be permanently deleted.\nConfirm uninstallation?",
            "Confirm Uninstall"
        ):
            return
        
        # Define operation function for progress dialog with better error handling
        def uninstall_operation(update_callback):
            update_callback("Starting server uninstallation...")
            
            # Execute uninstallation command
            operation_complete = False
            operation_result = None
            
            def on_complete(result):
                nonlocal operation_complete, operation_result
                operation_result = result
                operation_complete = True
            
            # Start uninstallation with stdscr for better terminal state recovery
            thread = server_uninstall(update_callback, on_complete, self.stdscr)
            
            # Wait for uninstallation to complete with timeout
            wait_start = time.time()
            max_wait = 180  # 3 minutes max
            
            while not operation_complete:
                # Check for timeout
                if time.time() - wait_start > max_wait:
                    update_callback("Uninstallation is taking longer than expected...")
                    break
                    
                # Small sleep to reduce CPU usage
                time.sleep(0.1)
            
            # If we don't have a result yet, create a timeout result
            if not operation_result:
                operation_result = CommandResult(
                    command="make uninstall",
                    exit_code=1,
                    stdout="",
                    stderr="Uninstallation timed out. The operation may still be running."
                )
            
            return operation_result
        
        # Define completion callback with robust terminal state handling - MODIFIED to skip redundant confirmation
        def handle_completion(result):
            # Ensure terminal is in a good state
            try:
                # Force reset terminal state
                reset_terminal_completely()
                enter_curses_mode(self.stdscr)
                self.stdscr.clear()
                self.stdscr.refresh()
            except Exception as e:
                logger.error(f"Error resetting terminal after uninstall: {e}")
            
            # Only show a message dialog on error, not on success
            if not result or not result.success:
                error_msg = "Failed to uninstall server."
                if result and result.stderr:
                    # Extract relevant error message
                    error_lines = result.stderr.strip().split('\n')
                    if len(error_lines) > 5:
                        error_msg += "\n\nErrors:\n" + '\n'.join(error_lines[-5:])
                    else:
                        error_msg += "\n\nError:\n" + result.stderr.strip()
                
                show_message(
                    self.stdscr,
                    error_msg,
                    "Error",
                    "error"
                )
                
            # Always return to server management with refresh
            self.app.show_screen("server_management", {"refresh": True})
        
        # Show progress dialog with better error handling
        try:
            show_progress_dialog(
                self.stdscr,
                "Uninstalling Server",
                uninstall_operation,
                handle_completion
            )
        except Exception as e:
            logger.error(f"Error in uninstall progress dialog: {e}")
            
            # Try to recover terminal state and show error
            try:
                reset_terminal_completely()
                enter_curses_mode(self.stdscr)
                self.stdscr.clear()
                self.stdscr.refresh()
                
                show_message(
                    self.stdscr,
                    f"An error occurred during uninstallation: {e}\n\n"
                    "The terminal state has been restored.",
                    "Error",
                    "error"
                )
            except:
                # Last resort - just go back to server management
                self.app.show_screen("server_management", {"refresh": True})

# Ensure CommandResult is imported for error handling
from ...core.executor import CommandResult

"""
Modified ServerCertificatesScreen class that skips redundant confirmations
This replaces the original class in server_screens.py
"""

class ServerCertificatesScreen:
    """Server certificate generation screen with enhanced progress feedback without redundant confirmations."""
    
    def __init__(self, app):
        """
        Initialize the screen.
        
        Args:
            app: Application instance
        """
        self.app = app
        self.stdscr = app.stdscr
    
    def show(self, params: Optional[Dict[str, Any]] = None) -> None:
        """
        Show the screen.
        
        Args:
            params: Optional parameters
        """
        # Check for root privileges
        if not is_root():
            show_message(
                self.stdscr,
                "Certificate generation requires root privileges.\n"
                "Please run the application with sudo.",
                "Error",
                "error"
            )
            return
        
        # Show warning about certificate regeneration
        if not show_confirm(
            self.stdscr,
            "This will generate new SSL certificates for the server.\n\n"
            "WARNING: If you already have client certificates,\n"
            "they will stop working and need to be regenerated.\n\n"
            "Do you want to proceed?",
            "Generate Certificates"
        ):
            return
        
        # Define operation function for progress dialog
        def generate_certs_operation(update_callback):
            update_callback("Starting certificate generation...")
            
            # Execute certificate generation command
            operation_complete = False
            operation_result = None
            
            def on_complete(result):
                nonlocal operation_complete, operation_result
                operation_result = result
                operation_complete = True
            
            # Start certificate generation
            server_generate_certs(update_callback, on_complete)
            
            # Wait for operation to complete
            while not operation_complete:
                import time
                time.sleep(0.1)
            
            return operation_result
        
        # Define completion callback - MODIFIED to skip redundant confirmation
        def handle_completion(result):
            # Only show error messages, not success messages
            if not result or not result.success:
                error_msg = "Failed to generate certificates."
                if result and result.stderr:
                    # Extract relevant error message
                    error_lines = result.stderr.strip().split('\n')
                    if len(error_lines) > 5:
                        error_msg += "\n\nErrors:\n" + '\n'.join(error_lines[-5:])
                    else:
                        error_msg += "\n\nError:\n" + result.stderr.strip()
                
                show_message(
                    self.stdscr,
                    error_msg,
                    "Error",
                    "error"
                )
            
            # Return to server management screen
            self.app.show_screen("server_management", {"refresh": True})
        
        # Show progress dialog with certificate generation operation
        show_progress_dialog(
            self.stdscr,
            "Generating Certificates",
            generate_certs_operation,
            handle_completion
        )

class ServerConfigScreen:
    """Server configuration screen with enhanced form behavior."""
    
    def __init__(self, app):
        """
        Initialize the screen.
        
        Args:
            app: Application instance
        """
        self.app = app
        self.stdscr = app.stdscr
        self.changes = {}  # Store configuration changes
    
    def show(self, params: Optional[Dict[str, Any]] = None) -> None:
        """
        Show the screen.
        
        Args:
            params: Optional parameters
        """
        # Get current configuration values
        current_port = get_server_config_value("PORT", "2000")
        current_log_level = get_server_config_value("LOG_LEVEL", "INFO")
        
        # Check server status
        installed, running, _ = check_server_status()
        
        if not installed:
            show_message(
                self.stdscr,
                "Server is not installed.\n"
                "Please install the server first.",
                "Error",
                "error"
            )
            self.app.show_screen("server_management")  # Return to server management
            return
        
        while True:
            # Define menu options
            status_text = "Pending changes: " if self.changes else ""
            if "PORT" in self.changes:
                status_text += f"Port={self.changes['PORT']} "
            if "LOG_LEVEL" in self.changes:
                status_text += f"LogLevel={self.changes['LOG_LEVEL']} "
            
            options = [
                f"Server Port [{self.changes.get('PORT', current_port)}]",
                f"Log Level [{self.changes.get('LOG_LEVEL', current_log_level)}]",
                "---- Actions ----",
                "Apply Changes" if self.changes else "No Changes",
                "Back to Main Menu"
            ]
            
            # Show configuration menu with current status
            selected = show_selection(self.stdscr, "Server Configuration", options)
            
            if selected < 0 or selected == len(options) - 1:
                # User chose to go back to main menu
                
                # Warn about pending changes
                if self.changes and not show_confirm(
                    self.stdscr,
                    "You have pending changes that haven't been applied.\n"
                    "Discard changes and go back?",
                    "Discard Changes"
                ):
                    continue
                
                # Actually return to the server management screen
                self.app.show_screen("server_management")
                return
            
            if selected == 0:
                # Configure Port
                self._configure_port(self.changes.get('PORT', current_port))
            elif selected == 1:
                # Configure Log Level
                self._configure_log_level(self.changes.get('LOG_LEVEL', current_log_level))
            elif selected == 3 and self.changes:
                # Apply Changes
                self._apply_changes(running)
                return  # Return to main menu after applying

    
    def _configure_port(self, current_port: str) -> None:
        """
        Configure server port.
        
        Args:
            current_port: Current port value
        """
        new_port = show_input(
            self.stdscr,
            "Enter server port:\n\n"
            "Port must be > 1024 and <= 65535",
            current_port,
            "Server Port"
        )
        
        if new_port is None:
            return  # User cancelled
        
        # Validate port number
        try:
            port_num = int(new_port)
            if port_num <= 1024 or port_num > 65535:
                show_message(
                    self.stdscr,
                    "Invalid port number.\n"
                    "Port must be > 1024 and <= 65535.",
                    "Error",
                    "error"
                )
                return
            
            # Store in changes
            self.changes["PORT"] = new_port
            
        except ValueError:
            show_message(
                self.stdscr,
                "Invalid port number. Please enter a valid integer.",
                "Error",
                "error"
            )
    
    def _configure_log_level(self, current_log_level: str) -> None:
        """
        Configure log level.
        
        Args:
            current_log_level: Current log level
        """
        # Show log level options
        log_levels = ["DEBUG", "INFO", "WARN", "ERROR"]
        level_desc = [
            "DEBUG - Most verbose, includes all messages",
            "INFO - Informational messages and above (default)",
            "WARN - Warning messages and errors only",
            "ERROR - Error messages only"
        ]
        
        # Find current level index
        current_index = 1  # Default to INFO
        for i, level in enumerate(log_levels):
            if level == current_log_level:
                current_index = i
                break
        
        # Show selection menu
        selected = show_selection(
            self.stdscr,
            f"Select Log Level (current: {current_log_level})",
            level_desc
        )
        
        if selected < 0:
            return  # User cancelled
        
        # Store selected log level in changes
        new_log_level = log_levels[selected]
        self.changes["LOG_LEVEL"] = new_log_level
         
    
    def _apply_changes(self, server_running: bool) -> None:
        """
        Apply configuration changes.
        
        Args:
            server_running: Whether the server is currently running
        """
        # Check for root privileges
        if not is_root():
            show_message(
                self.stdscr,
                "Applying configuration changes requires root privileges.\n"
                "Please run the application with sudo.",
                "Error",
                "error"
            )
            return
        
        # Check if we have any changes to apply
        if not self.changes:
            show_message(
                self.stdscr,
                "No changes to apply.",
                "Information",
                "info"
            )
            return
        
        # Warn about server restart
        if server_running:
            if not show_confirm(
                self.stdscr,
                "The server is currently running.\n"
                "It will be restarted to apply the new configuration.\n\n"
                "Do you want to continue?",
                "Server Restart Required"
            ):
                return
        
        # Get values for configuration
        port = self.changes.get("PORT", get_server_config_value("PORT", "2000"))
        log_level = self.changes.get("LOG_LEVEL", get_server_config_value("LOG_LEVEL", "INFO"))
        
        # Define operation function for progress dialog
        def update_config_operation(update_callback):
            update_callback("Updating server configuration...")
            
            # Execute configuration update command
            operation_complete = False
            operation_result = None
            
            def on_complete(result):
                nonlocal operation_complete, operation_result
                operation_result = result
                operation_complete = True
            
            # Start configuration update
            server_update_config(
                port=port,
                log_level=log_level,
                update_callback=update_callback,
                completion_callback=on_complete
            )
            
            # Wait for operation to complete
            while not operation_complete:
                import time
                time.sleep(0.1)
            
            return operation_result
        
        # Define completion callback
        def handle_completion(result):
            if result and result.success:
                show_message(
                    self.stdscr,
                    "Server configuration updated successfully!\n\n"
                    + ("Server was restarted with the new configuration." if server_running else ""),
                    "Success",
                    "success"
                )
                # Clear changes
                self.changes.clear()
            else:
                error_msg = "Failed to update server configuration."
                if result and result.stderr:
                    # Extract relevant error message
                    error_lines = result.stderr.strip().split('\n')
                    if len(error_lines) > 5:
                        error_msg += "\n\nErrors:\n" + '\n'.join(error_lines[-5:])
                    else:
                        error_msg += "\n\nError:\n" + result.stderr.strip()
                
                show_message(
                    self.stdscr,
                    error_msg,
                    "Error",
                    "error"
                )
        
        # Show progress dialog with configuration update operation
        show_progress_dialog(
            self.stdscr,
            "Updating Configuration",
            update_config_operation,
            handle_completion
        )


"""
Modified ServerControlScreen class that skips redundant confirmations
This replaces the original class in server_screens.py
"""

class ServerControlScreen:
    """Server control screen for start/stop/restart operations without redundant confirmations."""
    
    def __init__(self, app):
        """
        Initialize the screen.
        
        Args:
            app: Application instance
        """
        self.app = app
        self.stdscr = app.stdscr
    
    def show(self, params: Optional[Dict[str, Any]] = None) -> None:
        """
        Show the screen.
        
        Args:
            params: Optional parameters
        """
        # Check for action parameter
        if not params or "action" not in params:
            show_message(
                self.stdscr,
                "No action specified.",
                "Error",
                "error"
            )
            return
        
        action = params["action"]
        action_name = {
            "start": "Starting",
            "stop": "Stopping",
            "restart": "Restarting",
            "enable": "Enabling",
            "disable": "Disabling"
        }.get(action, action)
        
        # Check for root privileges
        if not is_root():
            show_message(
                self.stdscr,
                f"Server control requires root privileges.\n"
                f"Please run the application with sudo.",
                "Error",
                "error"
            )
            return
        
        # Check server installation
        installed, running, enabled = check_server_status()
        if not installed:
            show_message(
                self.stdscr,
                "Server is not installed.\n"
                "Please install the server first.",
                "Error",
                "error"
            )
            return
        
        # Confirm if stopping or restarting
        if action in ["stop", "restart"]:
            if not show_confirm(
                self.stdscr,
                f"Are you sure you want to {action} the server?",
                f"{action.capitalize()} Server"
            ):
                return
        
        # Define operation function for progress dialog
        def control_operation(update_callback):
            update_callback(f"{action_name} server...")
            
            # Execute server control command
            operation_complete = False
            operation_result = None
            
            def on_complete(result):
                nonlocal operation_complete, operation_result
                operation_result = result
                operation_complete = True
            
            # Start server control operation
            server_control(action, update_callback, on_complete)
            
            # Wait for operation to complete
            while not operation_complete:
                import time
                time.sleep(0.1)
            
            return operation_result
        
        # Define completion callback - MODIFIED to skip extra confirmation
        def handle_completion(result):
            """Improved completion handler without redundant confirmation dialogs."""
            # Log result but don't show a message
            if result and result.success:
                logger.info(f"Server {action} operation completed successfully")
            else:
                error_msg = f"Failed to {action} server."
                if result and result.stderr:
                    logger.error(f"Server control error: {result.stderr.strip()}")
                    
                    # Only show error messages, not success messages
                    show_message(
                        self.stdscr,
                        error_msg,
                        "Error",
                        "error"
                    )
                    return
    
            # Always return to server management screen with refresh
            self.app.show_screen("server_management", {"refresh": True})
                
        # Show progress dialog with server control operation
        show_progress_dialog(
            self.stdscr,
            f"{action_name} Server",
            control_operation,
            handle_completion
        )