"""
Enhanced client screens for ESP-TCP-Server UI
Implements client management with robust error handling and consistent design
"""

import curses
import os
import logging
import time
import threading
from typing import Dict, Any, Optional, List, Tuple

# Import UI widgets
from ..widgets.dialogs import show_message, show_confirm, show_input
from ..widgets.menu import show_selection
from ..widgets.progress import ProgressDialog, show_progress_dialog, force_cleanup_dialogs

# Import commands
from ...commands.client_commands import (
    client_generate_certs, client_build_flash, client_monitor,
    get_wifi_networks, get_esp32_ports, configure_wifi, configure_server_ip,
    get_client_status, get_client_config_value, set_client_config_value
)

# Import executor utilities
from ...core.executor import CommandResult, is_root
from ...core.terminal import enter_curses_mode, exit_curses_mode, reset_terminal_completely

logger = logging.getLogger("esp_tcp_ui.screens.client")

class ClientStatusScreen:
    """Client status display screen with enhanced visualization."""
    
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
        Show the screen with detailed client status information.
        
        Args:
            params: Optional parameters
        """
        # Get client status with safe error handling
        try:
            status = get_client_status()
            connected_devices = get_esp32_ports()
        except Exception as e:
            logger.error(f"Error getting client status: {e}")
            status = {}
            connected_devices = []
        
        # Create detailed status message
        message = "ESP32 Client Status\n\n"
        
        # WiFi configuration
        message += "WiFi Configuration:\n"
        if status.get("wifi_ssid"):
            message += f"✅ SSID: {status['wifi_ssid']}\n"
            message += f"✅ Password: {status['wifi_password']}\n"
        else:
            message += "❌ WiFi not configured\n"
        
        # Server configuration
        message += "\nServer Connection:\n"
        if status.get("server_ip", "Not configured") != "Not configured":
            message += f"✅ Server IP: {status['server_ip']}\n"
        else:
            message += "❌ Server IP not configured\n"
        
        # Certificate status
        message += "\nCertificates:\n"
        if status.get("certificates") == "Generated":
            message += "✅ Client certificates generated\n"
        else:
            message += "❌ Client certificates not generated\n"
        
        # Connected devices
        message += "\nConnected Devices:\n"
        if connected_devices:
            for i, (port, desc) in enumerate(connected_devices):
                message += f"✅ Device {i+1}: {port} ({desc})\n"
        else:
            message += "❌ No devices connected\n"
        
        # Development environment
        message += "\nDevelopment Environment:\n"
        if status.get("esp_idf") and "Not configured" not in status.get("esp_idf"):
            message += f"✅ ESP-IDF: {status['esp_idf']}\n"
        else:
            message += f"❌ ESP-IDF: {status.get('esp_idf', 'Not configured')}\n"
        
        # Show the status with appropriate message type
        show_message(
            self.stdscr,
            message,
            "Client Status",
            "info"
        )
        
        # Return to client management
        self.app.show_screen("client_management", {"refresh": True})


class ClientCertificatesScreen:
    """Client certificate generation screen with enhanced progress feedback."""
    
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
        Show the screen with progress monitoring for certificate generation.
        
        Args:
            params: Optional parameters
        """
        # Check for root privileges
        if not is_root():
            show_message(
                self.stdscr,
                "Client certificate generation requires root privileges.\n"
                "Please run the application with sudo.",
                "Error",
                "error"
            )
            self.app.show_screen("client_management")
            return
        
        # Check if server certificates exist
        ca_cert_path = "/etc/esp-tcp-server/certs/ca.crt"
        if not os.path.exists(ca_cert_path):
            show_message(
                self.stdscr,
                "Server certificates not found.\n\n"
                "You need to install the server and generate server\n"
                "certificates before generating client certificates.",
                "Error",
                "error"
            )
            self.app.show_screen("client_management")
            return
        
        # Warning about existing certificates
        client_cert_path = "./code/esp/certs/client.crt"
        if os.path.exists(client_cert_path):
            if not show_confirm(
                self.stdscr,
                "Client certificates already exist and will be overwritten.\n"
                "Do you want to continue?",
                "Overwrite Certificates"
            ):
                self.app.show_screen("client_management")
                return
        
        # Confirm generation
        if not show_confirm(
            self.stdscr,
            "This will generate client certificates for ESP32 devices.\n"
            "Server certificates must already exist.\n\n"
            "Do you want to proceed?",
            "Generate Client Certificates"
        ):
            self.app.show_screen("client_management")
            return
        
        # Define operation function for progress dialog
        def generate_certs_operation(update_callback):
            update_callback("Starting client certificate generation...")
            
            # Execute certificate generation command
            operation_complete = False
            operation_result = None
            
            def on_complete(result):
                nonlocal operation_complete, operation_result
                operation_result = result
                operation_complete = True
            
            # Start certificate generation
            client_generate_certs(update_callback, on_complete)
            
            # Wait for operation to complete with timeout
            wait_start = time.time()
            max_wait = 120  # 2 minutes max
            
            while not operation_complete:
                # Check for timeout
                if time.time() - wait_start > max_wait:
                    update_callback("Certificate generation is taking longer than expected...")
                    # Don't break - just let user know it's still working
                
                # Small sleep to prevent high CPU usage
                time.sleep(0.1)
            
            return operation_result
        
        # Define completion callback
        def handle_completion(result):
            # Following the server UI pattern, only show messages for errors
            if not result or not result.success:
                error_msg = "Failed to generate client certificates."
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
            
            # Return to client management automatically
            self.app.show_screen("client_management", {"refresh": True})
        
        # Show progress dialog with certificate generation operation
        show_progress_dialog(
            self.stdscr,
            "Generating Client Certificates",
            generate_certs_operation,
            handle_completion
        )


class ServerIpConfigScreen:
    """Server IP configuration screen with enhanced validation."""
    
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
        Show the screen for configuring server IP and port.
        
        Args:
            params: Optional parameters
        """
        while True:
            # Get current server connection settings
            server_ip = get_client_config_value("SERVER_IP", "192.168.1.1")
            server_port = get_client_config_value("SERVER_PORT", "2000")
            
            # Create a menu for settings
            options = [
                f"Server IP: {server_ip}",
                f"Server Port: {server_port}",
                "---- Actions ----",
                "Save Configuration",
                "Back to Client Management"
            ]
            
            # Show menu with current settings
            selected = show_selection(
                self.stdscr,
                "Server Connection Configuration",
                options
            )
            
            if selected < 0 or selected == len(options) - 1:
                # Back to client management
                self.app.show_screen("client_management")
                return
            
            if selected == 0:
                # Configure server IP
                self._configure_server_ip(server_ip)
            elif selected == 1:
                # Configure server port
                self._configure_server_port(server_port)
            elif selected == 3:
                # Save configuration
                if self._save_configuration():
                    # Show success message
                    show_message(
                        self.stdscr,
                        "Server connection configuration saved successfully.",
                        "Success",
                        "success"
                    )
                    # Return to client management
                    self.app.show_screen("client_management", {"refresh": True})
                    return
    
    def _configure_server_ip(self, current_ip: str) -> None:
        """
        Configure server IP address.
        
        Args:
            current_ip: Current IP address
        """
        # Get new IP
        ip = show_input(
            self.stdscr,
            "Enter server IP address:\n\n"
            "This is the IP address of the server that the ESP32\n"
            "client will connect to.",
            current_ip,
            "Server IP"
        )
        
        if ip is None:
            # User cancelled
            return
        
        # Validate IP (basic check)
        parts = ip.split('.')
        if len(parts) != 4:
            show_message(
                self.stdscr,
                "Invalid IP address format.\n"
                "IP address must be in format: xxx.xxx.xxx.xxx",
                "Error",
                "error"
            )
            return
        
        for part in parts:
            try:
                num = int(part)
                if num < 0 or num > 255:
                    show_message(
                        self.stdscr,
                        "Invalid IP address.\n"
                        "Each part must be between 0 and 255.",
                        "Error",
                        "error"
                    )
                    return
            except ValueError:
                show_message(
                    self.stdscr,
                    "Invalid IP address.\n"
                    "Each part must be a number.",
                    "Error",
                    "error"
                )
                return
        
        # Store IP address
        set_client_config_value("SERVER_IP", ip)
    
    def _configure_server_port(self, current_port: str) -> None:
        """
        Configure server port.
        
        Args:
            current_port: Current port number
        """
        # Get new port
        port = show_input(
            self.stdscr,
            "Enter server port number:\n\n"
            "This is the port number of the server that the ESP32\n"
            "client will connect to. The default is 2000.",
            current_port,
            "Server Port"
        )
        
        if port is None:
            # User cancelled
            return
        
        # Validate port
        try:
            port_num = int(port)
            if port_num <= 0 or port_num > 65535:
                show_message(
                    self.stdscr,
                    "Invalid port number.\n"
                    "Port must be between 1 and 65535.",
                    "Error",
                    "error"
                )
                return
        except ValueError:
            show_message(
                self.stdscr,
                "Invalid port number.\n"
                "Port must be a number.",
                "Error",
                "error"
            )
            return
        
        # Store port
        set_client_config_value("SERVER_PORT", port)
    
    def _save_configuration(self) -> bool:
        """
        Save configuration changes.
        
        Returns:
            True if successful, False otherwise
        """
        # Get current configuration
        server_ip = get_client_config_value("SERVER_IP", "")
        server_port = get_client_config_value("SERVER_PORT", "")
        
        # Validate configuration
        if not server_ip:
            show_message(
                self.stdscr,
                "Server IP is not configured.\n"
                "Please configure server IP first.",
                "Error",
                "error"
            )
            return False
        
        if not server_port:
            show_message(
                self.stdscr,
                "Server port is not configured.\n"
                "Please configure server port first.",
                "Error",
                "error"
            )
            return False
        
        # Save configuration
        try:
            configure_server_ip(server_ip)
            return True
        except Exception as e:
            show_message(
                self.stdscr,
                f"Failed to save configuration: {str(e)}",
                "Error",
                "error"
            )
            return False


class WifiConfigScreen:
    """WiFi configuration screen with network scanning and improved UI."""
    
    def __init__(self, app):
        """
        Initialize the screen.
        
        Args:
            app: Application instance
        """
        self.app = app
        self.stdscr = app.stdscr
        self.progress = None
        self.scanning = False
        self.networks = []
    
    def show(self, params: Optional[Dict[str, Any]] = None) -> None:
        """
        Show the screen with WiFi network configuration options.
        
        Args:
            params: Optional parameters
        """
        while True:
            # Get current WiFi settings
            ssid = get_client_config_value("WIFI_SSID", "")
            password_set = get_client_config_value("WIFI_PASS", "") != ""
            
            # Show options menu
            options = [
                f"Current SSID: {ssid or 'Not configured'}",
                f"Password: {'Configured' if password_set else 'Not configured'}",
                "---- Options ----",
                "Scan for WiFi Networks",
                "Set SSID Manually",
                "Set Password",
                "Save Configuration",
                "Back to Client Management"
            ]
            
            # Show menu
            selected = show_selection(
                self.stdscr,
                "WiFi Configuration",
                options
            )
            
            if selected < 0 or selected == len(options) - 1:
                # Back to client management
                self.app.show_screen("client_management")
                return
            
            if selected == 0 or selected == 1:
                # These are informational items, do nothing
                continue
            elif selected == 3:
                # Scan for WiFi Networks
                self._scan_wifi_networks()
            elif selected == 4:
                # Set SSID Manually
                self._set_ssid_manually()
            elif selected == 5:
                # Set Password
                self._set_password()
            elif selected == 6:
                # Save Configuration
                if self._save_configuration():
                    # Show success message
                    show_message(
                        self.stdscr,
                        "WiFi configuration saved successfully.",
                        "Success",
                        "success"
                    )
                    # Return to client management
                    self.app.show_screen("client_management", {"refresh": True})
                    return
    
    def _scan_wifi_networks(self) -> None:
        """Scan for available WiFi networks with progress dialog."""
        # Define scan operation
        def scan_operation(update_callback):
            update_callback("Initializing WiFi scan...")
            
            # Scan for WiFi networks
            try:
                update_callback("Scanning for WiFi networks...")
                networks = get_wifi_networks()
                
                if networks:
                    update_callback(f"Found {len(networks)} networks")
                    self.networks = networks
                else:
                    update_callback("No networks found")
                    self.networks = []
                
                # Give user a moment to see the result
                time.sleep(0.5)
                
                return networks
            except Exception as e:
                logger.error(f"Error scanning WiFi: {e}")
                update_callback(f"Error scanning WiFi: {str(e)}", "error")
                time.sleep(1)
                return []
        
        # Define completion handler
        def scan_complete(networks):
            if not networks:
                show_message(
                    self.stdscr,
                    "No WiFi networks found or scanning not supported.\n"
                    "You can set the SSID manually instead.",
                    "WiFi Scan",
                    "error"
                )
                return
            
            # Create a nice display of networks with signal strength
            options = []
            for ssid, signal, security in networks:
                # Format with signal strength indicators
                signal_num = int(signal) if signal.isdigit() else 0
                signal_bars = self._get_signal_bars(signal_num)
                
                security_text = security if security else "Open"
                if len(security_text) > 10:
                    security_text = security_text[:7] + "..."
                
                options.append(f"{ssid} {signal_bars} [{security_text}]")
            
            # Add cancel option
            options.append("Cancel")
            
            # Show network selection
            selected = show_selection(
                self.stdscr,
                "Select WiFi Network",
                options
            )
            
            if selected < 0 or selected == len(options) - 1:
                # User cancelled
                return
            
            # Get the selected network
            ssid = networks[selected][0]
            
            # Configure the selected network
            self._set_wifi_for_ssid(ssid)
        
        # Show progress dialog for scanning
        show_progress_dialog(
            self.stdscr,
            "Scanning WiFi",
            scan_operation,
            scan_complete
        )
    
    def _get_signal_bars(self, signal_strength: int) -> str:
        """
        Convert signal strength to a visual indicator.
        
        Args:
            signal_strength: Signal strength percentage
            
        Returns:
            String representation of signal bars
        """
        if signal_strength >= 80:
            return "📶" # Full bars
        elif signal_strength >= 60:
            return "▂▄▆" # 3 bars
        elif signal_strength >= 40:
            return "▂▄" # 2 bars
        elif signal_strength >= 20:
            return "▂" # 1 bar
        else:
            return "▫" # Low signal
    
    def _set_ssid_manually(self) -> None:
        """Set WiFi SSID manually."""
        # Get current SSID
        current_ssid = get_client_config_value("WIFI_SSID", "")
        
        # Get new SSID
        ssid = show_input(
            self.stdscr,
            "Enter WiFi SSID (network name):",
            current_ssid,
            "WiFi SSID"
        )
        
        if ssid is None or not ssid.strip():
            # User cancelled or entered empty string
            return
        
        # Store SSID
        set_client_config_value("WIFI_SSID", ssid)
        
        # Ask for password
        self._set_wifi_for_ssid(ssid)
    
    def _set_password(self) -> None:
        """Set WiFi password for current SSID."""
        # Get current SSID
        ssid = get_client_config_value("WIFI_SSID", "")
        
        if not ssid:
            show_message(
                self.stdscr,
                "No SSID configured.\n"
                "Please set SSID first.",
                "Error",
                "error"
            )
            return
        
        # Set password for the current SSID
        self._set_wifi_for_ssid(ssid)
    
    """
    Optimized WiFi configuration handling for ESP-TCP-Server UI
    Reduces screen flicker when entering WiFi credentials
    """

    # This function should replace the _set_wifi_for_ssid method in the WiFiConfigScreen class
    # in esp_tcp_ui/ui/screens/wifi_config_screen.py or client_screens.py

    def _set_wifi_for_ssid(self, ssid: str) -> None:
        """
        Set WiFi password for a specific SSID with optimized input handling.
        
        Args:
            ssid: WiFi SSID to set password for
        """
        # Get current password
        current_password = get_client_config_value("WIFI_PASS", "")
        
        # Show a more specific and helpful message about the input field
        message = (
            f"Enter password for WiFi network: {ssid}\n\n"
            f"• Leave empty for open networks\n"
            f"• Password will be saved securely\n"
            f"• Press Tab to navigate to buttons\n"
            f"• Press Esc to cancel"
        )
        
        # Use the improved input dialog for password entry
        password = show_input(
            self.stdscr, 
            message,
            current_password,
            "WiFi Password"
        )
        
        if password is None:
            # User cancelled
            return
        
        # Store SSID and password immediately to prevent losing them
        # This avoids having to type again if there's a later error
        try:
            set_client_config_value("WIFI_SSID", ssid)
            set_client_config_value("WIFI_PASS", password)
            
            # Show brief confirmation without requiring additional user input
            status_message = f"Saved WiFi credentials for {ssid}"
            self.set_status(status_message) if hasattr(self, 'set_status') else None
            
        except Exception as e:
            # Show error but don't lose the entered data
            logger.error(f"Error saving WiFi credentials: {e}")
            show_message(
                self.stdscr,
                f"Error saving credentials: {str(e)}",
                "Error",
                "error"
            )

    # This function adds a small enhancement to the set_status method
    # to ensure status updates don't cause flickering 

    def set_status(self, status: str) -> None:
        """Set the status line text with flickering prevention."""
        # Only update if status actually changed
        if status != self.status_line:
            self.status_line = status
            
            # Draw only the status area, not the entire screen
            try:
                footer_y, footer_height = self.footer_area
                
                # Use direct attribute access to minimize screen updates
                # Clear status line
                self.stdscr.move(footer_y, 0)
                self.stdscr.clrtoeol()
                
                # Draw new status
                try:
                    self.stdscr.attron(curses.color_pair(self.COLORS["STATUS"]))
                except:
                    self.stdscr.attron(curses.A_BOLD)
                
                self.stdscr.addstr(footer_y, 0, " " * self.width)
                self.stdscr.addstr(footer_y, 2, self.status_line[:self.width-4])
                
                # Draw help text aligned to right
                if self.help_text:
                    help_x = max(0, self.width - len(self.help_text) - 2)
                    self.stdscr.addstr(footer_y, help_x, self.help_text[:self.width-help_x])
                    
                try:
                    self.stdscr.attroff(curses.color_pair(self.COLORS["STATUS"]))
                except:
                    self.stdscr.attroff(curses.A_BOLD)
                
                # Refresh only this region
                self.stdscr.noutrefresh()
                curses.doupdate()
            except Exception as e:
                # If something goes wrong, don't crash
                logger.debug(f"Error updating status: {e}")
                
                # Fall back to full refresh if necessary
                try:
                    self._draw_footer()
                    self.stdscr.refresh()
                except:
                    pass
    
    def _save_configuration(self) -> bool:
        """
        Save WiFi configuration.
        
        Returns:
            True if successful, False otherwise
        """
        # Get current configuration
        ssid = get_client_config_value("WIFI_SSID", "")
        password = get_client_config_value("WIFI_PASS", "")
        
        # Validate configuration
        if not ssid:
            show_message(
                self.stdscr,
                "WiFi SSID is not configured.\n"
                "Please configure SSID first.",
                "Error",
                "error"
            )
            return False
        
        # Save configuration
        try:
            configure_wifi(ssid, password)
            return True
        except Exception as e:
            show_message(
                self.stdscr,
                f"Failed to save WiFi configuration: {str(e)}",
                "Error",
                "error"
            )
            return False


class BuildFlashClientScreen:
    """Build and flash client screen with device selection and enhanced progress feedback."""
    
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
        Show the screen for building and flashing client firmware.
        
        Args:
            params: Optional parameters
        """
        # Get ESP32 devices
        try:
            ports = get_esp32_ports()
        except Exception as e:
            logger.error(f"Error getting ESP32 ports: {e}")
            ports = []
        
        if not ports:
            show_message(
                self.stdscr,
                "No ESP32 devices detected.\n\n"
                "Please connect your device and make sure\n"
                "the USB driver is properly installed.",
                "Error",
                "error"
            )
            self.app.show_screen("client_management")
            return
        
        # Show device selection menu
        port_options = [f"{port} ({desc})" for port, desc in ports]
        port_options.append("Cancel")
        
        selected = show_selection(
            self.stdscr,
            "Select ESP32 Device",
            port_options,
            f"Found {len(ports)} devices"
        )
        
        if selected < 0 or selected == len(port_options) - 1:
            # User cancelled
            self.app.show_screen("client_management")
            return
        
        # Get selected port
        port = ports[selected][0]
        
        # Confirm build and flash operation
        if not show_confirm(
            self.stdscr,
            f"This will build and flash firmware to device on {port}.\n\n"
            "• The build process takes several minutes\n"
            "• All existing code on the device will be replaced\n"
            "• Do not disconnect the device during flashing\n\n"
            "Do you want to proceed?",
            "Build & Flash Confirmation"
        ):
            self.app.show_screen("client_management")
            return
        
        # Define operation function for progress dialog
        def build_flash_operation(update_callback):
            update_callback("Starting build process...")
            
            # Execute build and flash command
            operation_complete = False
            operation_result = None
            
            def on_complete(result):
                nonlocal operation_complete, operation_result
                operation_result = result
                operation_complete = True
            
            # Start build and flash operation
            client_build_flash(port, update_callback, on_complete)
            
            # Wait for operation to complete with timeout feedback
            wait_start = time.time()
            last_update = 0
            
            while not operation_complete:
                # Provide occasional reminder that long operations are still running
                current_time = time.time()
                elapsed = current_time - wait_start
                
                if elapsed > 60 and current_time - last_update > 30:  # Every 30s after 1 minute
                    update_callback(f"Still working... Operation has been running for {int(elapsed)} seconds")
                    last_update = current_time
                
                # Sleep to prevent high CPU usage
                time.sleep(0.1)
            
            return operation_result
        
        # Define completion callback
        def handle_completion(result):
            if result and result.success:
                # For successful builds, directly ask if user wants to monitor
                # without an intermediate message dialog (matching server UI style)
                if show_confirm(
                    self.stdscr,
                    "Client built and flashed successfully!\n\n"
                    "Would you like to monitor the device output?",
                    "Success"
                ):
                    # Show monitor screen
                    self.app.show_screen("monitor_client", {"port": port})
                else:
                    # Return to client management with refresh
                    self.app.show_screen("client_management", {"refresh": True})
            else:
                # Only show error messages, not success messages (matching server UI)
                error_msg = "Failed to build and flash client."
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
                
                # Return to client management automatically
                self.app.show_screen("client_management", {"refresh": True})
        
        # Show progress dialog with build and flash operation
        show_progress_dialog(
            self.stdscr,
            "Building & Flashing Client",
            build_flash_operation,
            handle_completion
        )


class MonitorClientScreen:
    """Monitor client screen with improved terminal handling and user feedback."""
    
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
        Show the screen for monitoring client output.
        
        Args:
            params: Optional parameters
        """
        # Get port from params if provided
        port = params.get("port") if params else None
        
        if not port:
            # Get ESP32 devices
            try:
                ports = get_esp32_ports()
            except Exception as e:
                logger.error(f"Error getting ESP32 ports: {e}")
                ports = []
            
            if not ports:
                show_message(
                    self.stdscr,
                    "No ESP32 devices detected.\n\n"
                    "Please connect your device and make sure\n"
                    "the USB driver is properly installed.",
                    "Error",
                    "error"
                )
                self.app.show_screen("client_management")
                return
            
            # Show device selection menu
            port_options = [f"{port} ({desc})" for port, desc in ports]
            port_options.append("Cancel")
            
            selected = show_selection(
                self.stdscr,
                "Select ESP32 Device to Monitor",
                port_options
            )
            
            if selected < 0 or selected == len(port_options) - 1:
                # User cancelled
                self.app.show_screen("client_management")
                return
            
            # Get selected port
            port = ports[selected][0]
        
        # Skip showing the message dialog for direct monitoring start
        # This more closely follows the server UI pattern where operations
        # start immediately without additional confirmation dialogs
        
        # Define monitoring operation with proper terminal handling
        def monitor_operation(update_callback):
            update_callback(f"Starting to monitor device on {port}...")
            
            # Prepare for terminal manipulation
            exit_curses_mode()
            
            # Show header
            print("\n\n")
            print("="*60)
            print(f"Monitoring ESP32 device on {port}")
            print("Press Ctrl+] or Ctrl+C to exit")
            print("="*60)
            print("\n")
            
            # Build monitor command
            command = f"cd ./code/esp && make monitor PORT={port}"
            
            # Execute monitor command
            try:
                subprocess.call(command, shell=True)
                result = CommandResult(command, 0, "Monitoring completed")
            except Exception as e:
                result = CommandResult(command, 1, "", f"Error monitoring device: {str(e)}")
                logger.error(f"Error monitoring device: {e}")
            
            # Return to normal program flow
            print("\n")
            print("="*60)
            print("Monitor session ended")
            print("Press Enter to return to the UI...")
            input()
            
            return result
        
        # Define completion handler
        def handle_completion(result):
            # Ensure terminal is restored properly
            try:
                reset_terminal_completely()
                enter_curses_mode(self.stdscr)
                self.stdscr.clear()
                self.stdscr.refresh()
            except Exception as e:
                logger.error(f"Error restoring terminal: {e}")
            
            # Only show error message if needed
            if not result or not result.success:
                show_message(
                    self.stdscr,
                    f"Error monitoring device: {result.stderr if result else 'unknown error'}",
                    "Error",
                    "error"
                )
            
            # Return to client management automatically without requiring user input
            self.app.show_screen("client_management", {"refresh": True})
        
        # Import missing library
        import subprocess
        from ...core.executor import CommandResult
        
        # Show progress dialog with monitoring operation
        show_progress_dialog(
            self.stdscr,
            f"Monitoring device on {port}",
            monitor_operation,
            handle_completion
        )