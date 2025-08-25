"""
Enhanced client management integration for ESP-TCP-Server UI
Provides a cohesive client management experience with card-based navigation
"""

import curses
import logging
import time
from typing import Dict, Any, Optional, List, Tuple

# Import base screen
from .base_screen import BaseScreen

# Import client screens
from .client_screens import (
    ClientStatusScreen,
    ClientCertificatesScreen,
    ServerIpConfigScreen,
    WifiConfigScreen,
    BuildFlashClientScreen,
    MonitorClientScreen
)

# Import widgets
from ..widgets.dialogs import show_message, show_confirm
from ..widgets.menu import show_selection

# Import commands
from ...commands.client_commands import get_client_status, get_esp32_ports

logger = logging.getLogger("esp_tcp_ui.screens.client_management")

class ClientManagementScreen(BaseScreen):
    """
    Client management screen with card-based navigation matching server management style.
    """
    
    def __init__(self, app):
        """
        Initialize the client management screen.
        
        Args:
            app: Application instance
        """
        super().__init__(app, "Client Management", ["Home", "Client Management"])
        
        # Last client status check time
        self.last_status_check = 0
        self.client_status = {}
        self.connected_devices = []
        
        # Card options
        self.cards = []
        self.selected_card = 0
    
    def _build_cards(self) -> None:
        """Build card options based on current client status."""
        self.cards = []
        
        # Configuration cards
        self.cards.append({
            "title": "WiFi Configuration",
            "description": "Configure WiFi connection for ESP32 devices",
            "screen": "wifi_config",
            "icon": "📶"
        })
        
        self.cards.append({
            "title": "Server Connection",
            "description": "Configure server IP and port for client",
            "screen": "server_ip_config",
            "icon": "🔌"
        })
        
        # Certificate card
        self.cards.append({
            "title": "Client Certificates",
            "description": "Generate and manage client SSL certificates",
            "screen": "client_certificates",
            "icon": "🔒"
        })
        
        # Build & flash card
        self.cards.append({
            "title": "Build & Flash",
            "description": "Compile and upload firmware to ESP32 device",
            "screen": "build_flash_client",
            "icon": "⚡"
        })
        
        # Monitor card (only if devices connected)
        if self.connected_devices:
            self.cards.append({
                "title": "Monitor Device",
                "description": f"Monitor connected ESP32 device output ({len(self.connected_devices)} device{'s' if len(self.connected_devices) > 1 else ''})",
                "screen": "monitor_client",
                "icon": "📊"
            })
        
        # Status card
        self.cards.append({
            "title": "Client Status",
            "description": "View detailed client and device status",
            "screen": "client_status",
            "icon": "ℹ️"
        })
        
        # Back to home card
        self.cards.append({
            "title": "Back to Home",
            "description": "Return to the main dashboard",
            "screen": "home",
            "icon": "🏠"
        })
        
        # Reset selection if needed
        if self.selected_card >= len(self.cards):
            self.selected_card = 0
    
    def _draw_content(self) -> None:
        """Draw client management content with card-based layout."""
        try:
            content_y, content_height = self.content_area
            
            # Draw client status summary
            status_y = content_y + 1
            status_text = f"Connected Devices: {len(self.connected_devices)}"
            
            if self.client_status.get("wifi_ssid"):
                status_text += f" | WiFi: {self.client_status.get('wifi_ssid')}"
            
            try:
                self.stdscr.attron(curses.color_pair(self.COLORS["HEADER"]))
            except:
                self.stdscr.attron(curses.A_BOLD)
            
            self.stdscr.addstr(status_y, (self.width - len(status_text)) // 2, status_text)
            
            try:
                self.stdscr.attroff(curses.color_pair(self.COLORS["HEADER"]))
            except:
                self.stdscr.attroff(curses.A_BOLD)
            
            # Draw menu title
            title_y = status_y + 2
            menu_title = "Client Management Options"
            
            try:
                self.stdscr.attron(curses.color_pair(self.COLORS["HEADER"]))
            except:
                self.stdscr.attron(curses.A_BOLD)
                
            self.stdscr.addstr(title_y, (self.width - len(menu_title)) // 2, menu_title)
            
            try:
                self.stdscr.attroff(curses.color_pair(self.COLORS["HEADER"]))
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
            for i, card in enumerate(self.cards):
                row = i // cards_per_row
                col = i % cards_per_row
                
                card_x = start_x + col * (card_width + 2)
                card_y = title_y + 3 + row * (card_height + 1)
                
                # Skip if card would go beyond screen
                if card_y + card_height >= self.height - self.footer_area[1]:
                    continue
                
                # Highlight selected card
                if i == self.selected_card:
                    try:
                        self.stdscr.attron(curses.color_pair(self.COLORS["SELECTED"]))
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
                        elif i == self.selected_card:
                            try:
                                self.stdscr.addch(y, x, ' ')
                            except:
                                pass
                
                # Draw card title
                title = f"{card.get('icon', ' ')} {card['title']}"
                title_x = card_x + (card_width - len(title)) // 2
                self.stdscr.addstr(card_y + 1, title_x, title)
                
                # Draw card description
                desc = card["description"]
                if len(desc) > card_width - 4:
                    desc = desc[:card_width - 7] + "..."
                desc_x = card_x + 2
                self.stdscr.addstr(card_y + 3, desc_x, desc)
                
                # Reset highlighting
                if i == self.selected_card:
                    try:
                        self.stdscr.attroff(curses.color_pair(self.COLORS["SELECTED"]))
                    except:
                        self.stdscr.attroff(curses.A_REVERSE)
            
            # Draw navigation help
            if cards_per_row > 1:
                help_y = min(self.height - self.footer_area[1] - 2, 
                            title_y + 3 + ((len(self.cards) - 1) // cards_per_row + 1) * (card_height + 1) + 1)
                help_msg = "← → ↑ ↓ : Navigate   Enter : Select"
                
                try:
                    self.stdscr.attron(curses.color_pair(self.COLORS["STATUS"]))
                except:
                    self.stdscr.attron(curses.A_BOLD)
                    
                self.stdscr.addstr(help_y, (self.width - len(help_msg)) // 2, help_msg)
                
                try:
                    self.stdscr.attroff(curses.color_pair(self.COLORS["STATUS"]))
                except:
                    self.stdscr.attroff(curses.A_BOLD)
                
        except Exception as e:
            logger.exception(f"Error drawing client management screen: {e}")
            try:
                error_msg = f"Error: {str(e)}"
                self.stdscr.addstr(content_y + 5, 2, error_msg[:self.width-4])
            except:
                pass
    
    def handle_input(self, key: int) -> Optional[str]:
        """
        Handle key input for client management navigation.
        
        Args:
            key: Key code
            
        Returns:
            Next screen name or None to stay on current screen
        """
        # Call parent method first
        next_screen = super().handle_input(key)
        if next_screen:
            return next_screen
        
        # Calculate layout parameters
        cards_per_row = max(1, (self.width - 4) // (min(50, self.width - 8) + 2))
        
        # Navigation handling
        if key == curses.KEY_LEFT:
            if self.selected_card % cards_per_row > 0:
                self.selected_card -= 1
                self.draw()
        elif key == curses.KEY_RIGHT:
            if self.selected_card % cards_per_row < cards_per_row - 1 and self.selected_card < len(self.cards) - 1:
                self.selected_card += 1
                self.draw()
        elif key == curses.KEY_UP:
            if self.selected_card >= cards_per_row:
                self.selected_card -= cards_per_row
                self.draw()
        elif key == curses.KEY_DOWN:
            if self.selected_card + cards_per_row < len(self.cards):
                self.selected_card += cards_per_row
                self.draw()
        elif key in [10, 13]:  # Enter key
            # Select card
            card = self.cards[self.selected_card]
            screen_name = card.get("screen")
            
            if screen_name == "home":
                return "home"
            elif screen_name:
                # Show the selected screen
                if screen_name == "wifi_config":
                    self.app.screens["wifi_config"] = WifiConfigScreen(self.app)
                elif screen_name == "server_ip_config":
                    self.app.screens["server_ip_config"] = ServerIpConfigScreen(self.app)
                elif screen_name == "client_certificates":
                    self.app.screens["client_certificates"] = ClientCertificatesScreen(self.app)
                elif screen_name == "build_flash_client":
                    self.app.screens["build_flash_client"] = BuildFlashClientScreen(self.app)
                elif screen_name == "monitor_client":
                    self.app.screens["monitor_client"] = MonitorClientScreen(self.app)
                elif screen_name == "client_status":
                    self.app.screens["client_status"] = ClientStatusScreen(self.app)
                
                self.app.show_screen(screen_name)
                # Refresh status after returning
                return "_refresh"
        
        return None
    
    def show(self, params: Optional[Dict[str, Any]] = None) -> None:
        """
        Show the client management screen with updated status.
        
        Args:
            params: Optional parameters
        """
        # Check client status
        try:
            import time
            current_time = time.time()
            if current_time - self.last_status_check > 5 or params and params.get("refresh"):
                self.client_status = get_client_status()
                self.connected_devices = get_esp32_ports()
                self.last_status_check = current_time
        except Exception as e:
            logger.error(f"Error checking client status: {e}")
            # Set defaults if error
            self.client_status = {}
            self.connected_devices = []
        
        # Build cards based on current status
        self._build_cards()
        
        # Set status line based on client status
        wifi_status = "Not configured"
        if self.client_status.get("wifi_ssid"):
            wifi_status = self.client_status.get("wifi_ssid")
        
        self.status_line = f"WiFi: {wifi_status} | Devices: {len(self.connected_devices)}"
        
        # Set help text
        self.help_text = "←→↑↓:Navigate | Enter:Select | Esc:Back"
        
        # Call parent method to show the screen
        super().show(params)
    
    def _process_params(self, params: Dict[str, Any]) -> None:
        """Process parameters for client management screen."""
        # Handle refresh requests
        if params and params.get("refresh"):
            self.client_status = get_client_status()
            self.connected_devices = get_esp32_ports()
            self.last_status_check = time.time()
            self._build_cards()