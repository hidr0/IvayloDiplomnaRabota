"""
WiFi configuration screen for ESP-TCP-Server UI
Provides a visual interface for configuring ESP32 WiFi connection settings
"""

import curses
import logging
import time
from typing import Dict, Any, Optional, List, Tuple, NamedTuple

# Import base screen
from .base_screen import BaseScreen

# Import widgets
from ..widgets.dialogs import show_message, show_confirm, show_input
from ..widgets.menu import show_selection
from ..widgets.progress import ProgressDialog, show_progress_dialog

# Import commands
from ...commands.client_commands import (
    get_wifi_networks, configure_wifi, get_client_config_value
)

logger = logging.getLogger("esp_tcp_ui.screens.wifi_config")

class WiFiNetwork(NamedTuple):
    """WiFi network information."""
    ssid: str
    signal: str
    security: str

class WiFiConfigScreen(BaseScreen):
    """
    WiFi configuration screen with network scanning and setup.
    """
    
    def __init__(self, app):
        """
        Initialize the WiFi configuration screen.
        
        Args:
            app: Application instance
        """
        super().__init__(app, "WiFi Configuration", 
                         ["Home", "Client Management", "WiFi Configuration"])
        
        # WiFi status
        self.current_ssid = ""
        self.password_configured = False
        
        # WiFi networks
        self.networks = []
        self.scanning = False
        self.progress = None
        
        # View state
        self.selected_option = 0
        self.options = []
    
    def _load_wifi_status(self) -> None:
        """Load current WiFi configuration status."""
        self.current_ssid = get_client_config_value("WIFI_SSID", "")
        password = get_client_config_value("WIFI_PASS", "")
        self.password_configured = bool(password)
    
    def _build_options(self) -> None:
        """Build menu options based on current WiFi status."""
        self.options = [
            {
                "title": "Current WiFi Status",
                "description": f"SSID: {self.current_ssid or 'Not configured'}, Password: {'Configured' if self.password_configured else 'Not configured'}",
                "action": "status"
            },
            {
                "title": "Scan for WiFi Networks",
                "description": "Search for available WiFi networks",
                "action": "scan"
            },
            {
                "title": "Set SSID Manually",
                "description": "Manually enter WiFi network name",
                "action": "set_ssid"
            },
            {
                "title": "Set WiFi Password",
                "description": "Configure WiFi network password",
                "action": "set_password"
            },
            {
                "title": "Back to Client Management",
                "description": "Return to the client management menu",
                "action": "back"
            }
        ]
        
        # Reset selection if needed
        if self.selected_option >= len(self.options):
            self.selected_option = 0
    
    def _draw_content(self) -> None:
        """Draw WiFi configuration content."""
        try:
            content_y, content_height = self.content_area
            
            # Draw WiFi status info
            status_y = content_y + 1
            if self.current_ssid:
                status_text = f"WiFi Status: {self.current_ssid} ({'Password Set' if self.password_configured else 'No Password'})"
                status_color = self.COLORS["SUCCESS"]
            else:
                status_text = "WiFi Status: Not Configured"
                status_color = self.COLORS["ERROR"]
            
            try:
                self.stdscr.attron(curses.color_pair(status_color))
            except:
                self.stdscr.attron(curses.A_BOLD)
            
            self.stdscr.addstr(status_y, (self.width - len(status_text)) // 2, status_text)
            
            try:
                self.stdscr.attroff(curses.color_pair(status_color))
            except:
                self.stdscr.attroff(curses.A_BOLD)
            
            # Draw menu title
            title_y = status_y + 2
            menu_title = "WiFi Configuration Options"
            
            try:
                self.stdscr.attron(curses.color_pair(self.COLORS["HEADER"]))
            except:
                self.stdscr.attron(curses.A_BOLD)
                
            self.stdscr.addstr(title_y, (self.width - len(menu_title)) // 2, menu_title)
            
            try:
                self.stdscr.attroff(curses.color_pair(self.COLORS["HEADER"]))
            except:
                self.stdscr.attroff(curses.A_BOLD)
            
            # Calculate menu dimensions
            menu_width = min(60, self.width - 6)
            menu_height = min(len(self.options) * 3 + 2, content_height - 6)
            menu_x = (self.width - menu_width) // 2
            menu_y = title_y + 2
            
            # Draw menu border
            self._draw_box(menu_y, menu_x, menu_height, menu_width)
            
            # Calculate available space for options
            visible_options = (menu_height - 2) // 3
            start_idx = max(0, min(self.selected_option, len(self.options) - visible_options))
            
            # Draw menu options
            for i in range(start_idx, min(start_idx + visible_options, len(self.options))):
                option = self.options[i]
                option_y = menu_y + 1 + (i - start_idx) * 3
                
                # Highlight selected option
                if i == self.selected_option:
                    try:
                        self.stdscr.attron(curses.color_pair(self.COLORS["SELECTED"]))
                    except:
                        self.stdscr.attron(curses.A_REVERSE)
                
                # Draw option title
                title_x = menu_x + 2
                self.stdscr.addstr(option_y, title_x, option["title"])
                
                # Draw option description if space allows
                if menu_width > 40:
                    desc = option.get("description", "")
                    if desc:
                        max_desc_len = menu_width - 4
                        if len(desc) > max_desc_len:
                            desc = desc[:max_desc_len-3] + "..."
                        self.stdscr.addstr(option_y + 1, title_x + 2, desc)
                
                # Reset highlighting
                if i == self.selected_option:
                    try:
                        self.stdscr.attroff(curses.color_pair(self.COLORS["SELECTED"]))
                    except:
                        self.stdscr.attroff(curses.A_REVERSE)
            
            # Draw scrollbar if needed
            if len(self.options) > visible_options:
                self._draw_scrollbar(
                    menu_y + 1, 
                    menu_x + menu_width - 1, 
                    menu_height - 2,
                    start_idx,
                    self.selected_option,
                    len(self.options)
                )
            
        except Exception as e:
            logger.exception(f"Error drawing WiFi config screen: {e}")
    
    def _draw_box(self, y: int, x: int, height: int, width: int) -> None:
        """Draw a box with rounded corners."""
        try:
            # Draw corners
            self.stdscr.addch(y, x, '┌')
            self.stdscr.addch(y, x + width - 1, '┐')
            self.stdscr.addch(y + height - 1, x, '└')
            self.stdscr.addch(y + height - 1, x + width - 1, '┘')
            
            # Draw horizontal edges
            for i in range(1, width - 1):
                self.stdscr.addch(y, x + i, '─')
                self.stdscr.addch(y + height - 1, x + i, '─')
            
            # Draw vertical edges
            for i in range(1, height - 1):
                self.stdscr.addch(y + i, x, '│')
                self.stdscr.addch(y + i, x + width - 1, '│')
        except:
            # Handle screen edge cases
            pass
    
    def _draw_scrollbar(self, y: int, x: int, height: int, start_idx: int, selected_idx: int, 
                        total_items: int) -> None:
        """Draw a scrollbar for a scrollable list."""
        try:
            # Calculate scrollbar parameters
            visible_ratio = min(1.0, height / total_items)
            scrollbar_height = max(1, int(height * visible_ratio))
            
            top_ratio = selected_idx / max(1, total_items - 1)
            scrollbar_top = y + min(height - scrollbar_height, int(top_ratio * (height - scrollbar_height)))
            
            # Draw scrollbar track
            for i in range(height):
                self.stdscr.addch(y + i, x, '│')
            
            # Draw scrollbar thumb
            for i in range(scrollbar_height):
                if 0 <= i < height and 0 <= scrollbar_top + i - y < height:
                    self.stdscr.addch(scrollbar_top + i, x, '█')
        except:
            # Handle screen edge cases
            pass
    
    def handle_input(self, key: int) -> Optional[str]:
        """
        Handle key input for WiFi configuration.
        
        Args:
            key: Key code
            
        Returns:
            Next screen name or None to stay on current screen
        """
        # Call parent method first
        next_screen = super().handle_input(key)
        if next_screen:
            return next_screen
        
        # Handle menu navigation
        if key == curses.KEY_UP:
            if self.selected_option > 0:
                self.selected_option -= 1
                self.draw()
        elif key == curses.KEY_DOWN:
            if self.selected_option < len(self.options) - 1:
                self.selected_option += 1
                self.draw()
        elif key in [10, 13]:  # Enter key
            # Select option
            option = self.options[self.selected_option]
            action = option.get("action")
            
            if action == "back":
                return "client_management"
            elif action == "status":
                self._show_wifi_status()
            elif action == "scan":
                self._scan_networks()
            elif action == "set_ssid":
                self._set_ssid_manually()
            elif action == "set_password":
                self._set_password()
        
        return None
    
    def _show_wifi_status(self) -> None:
        """Show detailed WiFi status information."""
        status_message = "WiFi Configuration Status\n\n"
        
        if self.current_ssid:
            status_message += f"Connected to: {self.current_ssid}\n"
            status_message += f"Password: {'Configured' if self.password_configured else 'Not configured'}\n"
            
            # Additional status info would go here
            server_ip = get_client_config_value("SERVER_IP", "Not configured")
            server_port = get_client_config_value("SERVER_PORT", "Not configured")
            
            status_message += f"\nServer Connection:\n"
            status_message += f"Server IP: {server_ip}\n"
            status_message += f"Server Port: {server_port}\n"
        else:
            status_message += "WiFi is not configured\n\n"
            status_message += "Use 'Scan for WiFi Networks' or 'Set SSID Manually'\n"
            status_message += "to configure WiFi connection"
        
        show_message(
            self.stdscr,
            status_message,
            "WiFi Status",
            "info"
        )
    
    def _scan_networks(self) -> None:
        """Scan for available WiFi networks."""
        if self.scanning:
            show_message(
                self.stdscr,
                "WiFi scan already in progress",
                "Scanning",
                "info"
            )
            return
        
        # Create progress dialog for scanning
        if not self.progress:
            self.progress = ProgressDialog(self.stdscr, "Scanning WiFi")
        
        self.progress.show()
        self.progress.update("Initializing WiFi scan...")
        self.scanning = True
        
        # Define scan operation
        def scan_operation(update_callback):
            update_callback("Scanning for WiFi networks...")
            
            # Get WiFi networks
            networks = get_wifi_networks()
            
            # Process results
            if networks:
                update_callback(f"Found {len(networks)} networks")
                self.networks = networks
            else:
                update_callback("No networks found")
                self.networks = []
            
            time.sleep(0.5)  # Brief pause for user to see result
            return networks
        
        # Define completion handler
        def scan_complete(networks):
            self.scanning = False
            self.progress.hide()
            
            if not networks:
                show_message(
                    self.stdscr,
                    "No WiFi networks found or scanning not supported.\n"
                    "You can set the SSID manually instead.",
                    "WiFi Scan",
                    "error"
                )
                return
            
            # Show network selection menu
            network_options = [f"{ssid} ({signal}%)" for ssid, signal, _ in networks]
            network_options.append("Cancel")
            
            selected = show_selection(self.stdscr, "Select WiFi Network", network_options)
            
            if selected < 0 or selected == len(network_options) - 1:
                # User cancelled
                return
            
            # Get selected network
            ssid = networks[selected][0]
            
            # Ask for password
            self._set_password_for_ssid(ssid)
        
        # Show progress dialog for scanning
        show_progress_dialog(
            self.stdscr,
            "Scanning WiFi",
            scan_operation,
            scan_complete
        )
    
    def _set_ssid_manually(self) -> None:
        """Set WiFi SSID manually."""
        # Get current SSID
        current_ssid = self.current_ssid or ""
        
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
        
        # Ask for password
        self._set_password_for_ssid(ssid)
    
    def _set_password(self) -> None:
        """Set WiFi password for current SSID."""
        if not self.current_ssid:
            show_message(
                self.stdscr,
                "No SSID configured.\n"
                "Please set SSID first.",
                "Error",
                "error"
            )
            return
        
        self._set_password_for_ssid(self.current_ssid)
    
    def _set_password_for_ssid(self, ssid: str) -> None:
        """
        Set password for a specific SSID.
        
        Args:
            ssid: WiFi SSID to set password for
        """
        # Get password
        password = show_input(
            self.stdscr, 
            f"Enter password for {ssid}:\n\n"
            "Leave empty for open networks.",
            "",
            "WiFi Password"
        )
        
        if password is None:
            # User cancelled
            return
        
        # Configure WiFi
        try:
            result = configure_wifi(ssid, password)
            
            if result:
                show_message(
                    self.stdscr,
                    f"WiFi configured successfully:\n\n"
                    f"SSID: {ssid}\n"
                    f"Password: {'[Set]' if password else '[None]'}",
                    "Success",
                    "success"
                )
                
                # Update current status
                self.current_ssid = ssid
                self.password_configured = bool(password)
                
                # Update options
                self._build_options()
                
                # Redraw
                self.draw()
            else:
                show_message(
                    self.stdscr,
                    "Failed to configure WiFi settings.\n"
                    "Check logs for more details.",
                    "Error",
                    "error"
                )
        except Exception as e:
            show_message(
                self.stdscr,
                f"Error configuring WiFi:\n{str(e)}",
                "Error",
                "error"
            )
    
    def show(self, params: Optional[Dict[str, Any]] = None) -> None:
        """
        Show the WiFi configuration screen.
        
        Args:
            params: Optional parameters
        """
        # Load WiFi status
        self._load_wifi_status()
        
        # Build menu options
        self._build_options()
        
        # Set status line
        if self.current_ssid:
            self.status_line = f"WiFi: {self.current_ssid} | Password: {'Set' if self.password_configured else 'Not Set'}"
        else:
            self.status_line = "WiFi: Not Configured"
        
        # Set help text
        self.help_text = "↑↓:Navigate | Enter:Select | Esc:Back"
        
        # Call parent method to show the screen
        super().show(params)