"""
Enhanced server management screen for ESP-TCP-Server UI
Aligns with the client management implementation pattern and fixes color references
"""

import curses
import logging
import time
from typing import Dict, Any, Optional, List, Tuple

# Import base screen
from .base_screen import BaseScreen

# Import widgets
from ..widgets.dialogs import show_message, show_confirm
from ..widgets.menu import show_selection
from ..widgets.progress import show_progress_dialog, force_cleanup_dialogs

# Import commands
from ...commands.server_commands import check_server_status

# Import colors
from .base_screen import COLORS

logger = logging.getLogger("esp_tcp_ui.screens.server_management")

class ServerManagementScreen(BaseScreen):
    """
    Server management screen with focused server management options.
    """
    
    def __init__(self, app):
        """
        Initialize the server management screen.
        
        Args:
            app: Application instance
        """
        super().__init__(app, "Server Management", ["Home", "Server Management"])
        
        # Last server status check time
        self.last_status_check = 0
        self.server_installed = False
        self.server_running = False
        self.server_enabled = False
        
        # Menu options will be built dynamically based on server status
        self.options = []
        self.selected_option = 0
    
    def _build_options(self) -> None:
        """Build menu options based on current server status."""
        self.options = []
        
        if self.server_installed:
            # Server is installed
            if self.server_running:
                self.options.append({
                    "title": "Stop Server",
                    "description": "Stop the currently running server",
                    "screen": "server_control",
                    "params": {"action": "stop"},
                    "icon": "🛑"
                })
                self.options.append({
                    "title": "Restart Server",
                    "description": "Restart the server to apply changes",
                    "screen": "server_control",
                    "params": {"action": "restart"},
                    "icon": "🔄"
                })
            else:
                self.options.append({
                    "title": "Start Server",
                    "description": "Start the server",
                    "screen": "server_control",
                    "params": {"action": "start"},
                    "icon": "▶️"
                })
            
            # Add common options for installed server
            self.options.append({
                "title": "Server Configuration",
                "description": "Configure server port, logging, and other settings",
                "screen": "server_config",
                "icon": "⚙️"
            })
            
            self.options.append({
                "title": "Certificate Management",
                "description": "Manage SSL certificates for the server",
                "screen": "server_certificates",
                "icon": "🔒"
            })
            
            if self.server_enabled:
                self.options.append({
                    "title": "Disable Autostart",
                    "description": "Disable server autostart at boot",
                    "screen": "server_control",
                    "params": {"action": "disable"},
                    "icon": "📴"
                })
            else:
                self.options.append({
                    "title": "Enable Autostart",
                    "description": "Enable server autostart at boot",
                    "screen": "server_control",
                    "params": {"action": "enable"},
                    "icon": "📱"
                })
            
            self.options.append({
                "title": "View Server Status",
                "description": "See detailed server status information",
                "screen": "server_status",
                "icon": "ℹ️"
            })
            
            self.options.append({
                "title": "Uninstall Server",
                "description": "Remove the server from the system",
                "screen": "server_uninstall",
                "icon": "🗑️"
            })
        else:
            # Server not installed
            self.options.append({
                "title": "Install Server",
                "description": "Install the ESP-TCP-Server on the system",
                "screen": "server_install",
                "icon": "📦"
            })
        
        # Always add back option
        self.options.append({
            "title": "Back to Home",
            "description": "Return to the main dashboard",
            "screen": "home",
            "icon": "🏠"
        })
        
        # Reset selection if needed
        if self.selected_option >= len(self.options):
            self.selected_option = 0
    
    def _draw_content(self) -> None:
        """Draw server management options menu."""
        try:
            content_y, content_height = self.content_area
            
            # Draw server status info
            status_y = content_y + 1
            if self.server_installed:
                status_text = f"Server Status: {'Running' if self.server_running else 'Stopped'}"
                status_color = COLORS["SUCCESS"] if self.server_running else COLORS["ERROR"]
            else:
                status_text = "Server Status: Not Installed"
                status_color = COLORS["ERROR"]
            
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
            menu_title = "Server Management Options"
            
            try:
                self.stdscr.attron(curses.color_pair(COLORS["HEADER"]))
            except:
                self.stdscr.attron(curses.A_BOLD)
                
            self.stdscr.addstr(title_y, (self.width - len(menu_title)) // 2, menu_title)
            
            try:
                self.stdscr.attroff(curses.color_pair(COLORS["HEADER"]))
            except:
                self.stdscr.attroff(curses.A_BOLD)
            
            # Calculate card dimensions and layout
            card_width = min(50, self.width - 8)
            card_height = 6
            cards_per_row = max(1, (self.width - 4) // (card_width + 2))
            
            # Adjust for small terminals
            if self.width < 60:
                card_width = self.width - 6
                cards_per_row = 1
            
            # Calculate starting position to center cards
            total_width = cards_per_row * (card_width + 2) - 2
            start_x = max(2, (self.width - total_width) // 2)
            
            # Draw cards
            for i, option in enumerate(self.options):
                row = i // cards_per_row
                col = i % cards_per_row
                
                card_x = start_x + col * (card_width + 2)
                card_y = title_y + 3 + row * (card_height + 1)
                
                # Skip if card would go beyond screen
                if card_y + card_height >= self.height - self.footer_area[1]:
                    continue
                
                # Highlight selected card
                if i == self.selected_option:
                    try:
                        self.stdscr.attron(curses.color_pair(COLORS["SELECTED"]))
                    except:
                        self.stdscr.attron(curses.A_REVERSE)
                
                # Draw card border
                for y in range(card_y, card_y + card_height):
                    for x in range(card_x, card_x + card_width):
                        if (y == card_y or y == card_y + card_height - 1 or 
                            x == card_x or x == card_x + card_width - 1):
                            try:
                                if y == card_y and x == card_x:
                                    self.stdscr.addch(y, x, '┌')
                                elif y == card_y and x == card_x + card_width - 1:
                                    self.stdscr.addch(y, x, '┐')
                                elif y == card_y + card_height - 1 and x == card_x:
                                    self.stdscr.addch(y, x, '└')
                                elif y == card_y + card_height - 1 and x == card_x + card_width - 1:
                                    self.stdscr.addch(y, x, '┘')
                                elif y == card_y or y == card_y + card_height - 1:
                                    self.stdscr.addch(y, x, '─')
                                else:
                                    self.stdscr.addch(y, x, '│')
                            except:
                                pass
                        elif i == self.selected_option:
                            try:
                                self.stdscr.addch(y, x, ' ')
                            except:
                                pass
                
                # Draw card title
                title = f"{option.get('icon', ' ')} {option['title']}"
                title_x = card_x + (card_width - len(title)) // 2
                self.stdscr.addstr(card_y + 1, title_x, title)
                
                # Draw card description
                desc = option["description"]
                if len(desc) > card_width - 4:
                    desc = desc[:card_width - 7] + "..."
                desc_x = card_x + 2
                self.stdscr.addstr(card_y + 3, desc_x, desc)
                
                # Reset highlighting
                if i == self.selected_option:
                    try:
                        self.stdscr.attroff(curses.color_pair(COLORS["SELECTED"]))
                    except:
                        self.stdscr.attroff(curses.A_REVERSE)
            
            # Draw navigation help
            if cards_per_row > 1:
                help_y = min(self.height - self.footer_area[1] - 2, 
                            title_y + 3 + ((len(self.options) - 1) // cards_per_row + 1) * (card_height + 1) + 1)
                help_msg = "← → ↑ ↓ : Navigate   Enter : Select"
                
                try:
                    self.stdscr.attron(curses.color_pair(COLORS["STATUS"]))
                except:
                    self.stdscr.attron(curses.A_BOLD)
                    
                self.stdscr.addstr(help_y, (self.width - len(help_msg)) // 2, help_msg)
                
                try:
                    self.stdscr.attroff(curses.color_pair(COLORS["STATUS"]))
                except:
                    self.stdscr.attroff(curses.A_BOLD)
                
        except Exception as e:
            logger.exception(f"Error drawing server management screen: {e}")
            try:
                error_msg = f"Error: {str(e)}"
                self.stdscr.addstr(content_y + 5, 2, error_msg[:self.width-4])
            except:
                pass
    
    def handle_input(self, key: int) -> Optional[str]:
        """
        Handle key input for server management screen.
        
        Args:
            key: Key code
            
        Returns:
            Next screen name or None to stay on current screen
        """
        # Call parent method first
        next_screen = super().handle_input(key)
        if next_screen:
            return next_screen
        
        # Calculate layout parameters for navigation
        cards_per_row = max(1, (self.width - 4) // (min(50, self.width - 8) + 2))
        
        # Navigation handling
        if key == curses.KEY_LEFT:
            if self.selected_option % cards_per_row > 0:
                self.selected_option -= 1
                self.draw()
        elif key == curses.KEY_RIGHT:
            if self.selected_option % cards_per_row < cards_per_row - 1 and self.selected_option < len(self.options) - 1:
                self.selected_option += 1
                self.draw()
        elif key == curses.KEY_UP:
            if self.selected_option >= cards_per_row:
                self.selected_option -= cards_per_row
                self.draw()
        elif key == curses.KEY_DOWN:
            if self.selected_option + cards_per_row < len(self.options):
                self.selected_option += cards_per_row
                self.draw()
        elif key in [10, 13]:  # Enter key
            # Select option
            option = self.options[self.selected_option]
            next_screen = option.get("screen")
            
            # Handle special options
            if next_screen == "home":
                # Force cleanup any lingering dialogs before navigating away
                force_cleanup_dialogs()
                return "home"
            elif next_screen:
                # Force cleanup any lingering dialogs before opening a new screen
                force_cleanup_dialogs()
                
                # Pass any parameters if specified
                params = option.get("params")
                if params:
                    self.app.show_screen(next_screen, params)
                else:
                    self.app.show_screen(next_screen)
                
                # Refresh status after returning
                return "_refresh"
        
        return None
        
    def _force_refresh_status(self) -> None:
        """Force refresh of server status."""
        try:
            self.server_installed, self.server_running, self.server_enabled = check_server_status()
            self.last_status_check = time.time()
            self._build_options()
        except Exception as e:
            logger.error(f"Error refreshing server status: {e}")
    
    def show(self, params: Optional[Dict[str, Any]] = None) -> None:
        """
        Show the server management screen with updated status.
        
        Args:
            params: Optional parameters
        """
        # Force cleanup any lingering dialogs
        force_cleanup_dialogs()
        
        # Check server status
        import time
        current_time = time.time()
        try:
            if current_time - self.last_status_check > 5 or params and params.get("refresh"):
                self.server_installed, self.server_running, self.server_enabled = check_server_status()
                self.last_status_check = current_time
        except Exception as e:
            logger.error(f"Error checking server status: {e}")
            # Set default values to avoid None
            self.server_installed = False
            self.server_running = False
            self.server_enabled = False
        
        # Build menu options based on server status
        self._build_options()
        
        # Set status line based on server status
        if self.server_installed:
            if self.server_running:
                self.status_line = "Server: Running | Autostart: " + ("Enabled" if self.server_enabled else "Disabled")
            else:
                self.status_line = "Server: Stopped | Autostart: " + ("Enabled" if self.server_enabled else "Disabled")
        else:
            self.status_line = "Server: Not Installed"
        
        # Set help text
        if len(self.options) > 0 and self.options[0].get('title') == "Stop Server":
            self.help_text = "←→↑↓:Navigate | Enter:Select | Esc:Back"
        else:
            self.help_text = "↑↓:Navigate | Enter:Select | Esc:Back"
        
        # Call parent method to show the screen
        super().show(params)
    
    def _process_params(self, params: Dict[str, Any]) -> None:
        """Process parameters for server management screen."""
        # Handle refresh requests
        if params and params.get("refresh"):
            self.server_installed, self.server_running, self.server_enabled = check_server_status()
            self.last_status_check = time.time()
            self._build_options()