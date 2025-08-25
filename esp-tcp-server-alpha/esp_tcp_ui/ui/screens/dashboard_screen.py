"""
Dashboard home screen for ESP-TCP-Server UI
Provides a clean, card-based navigation interface for main functionality
"""

import curses
import logging
from typing import Dict, Any, Optional, List, Tuple

# Import base screen
from .base_screen import BaseScreen

# Import widgets
from ..widgets.menu import show_selection
from ..widgets.dialogs import show_confirm

# Import commands for status
from ...commands.server_commands import check_server_status

logger = logging.getLogger("esp_tcp_ui.screens.dashboard")

class DashboardScreen(BaseScreen):
    """
    Dashboard home screen with card-based navigation.
    """
    
    def __init__(self, app):
        """
        Initialize the dashboard screen.
        
        Args:
            app: Application instance
        """
        super().__init__(app, "ESP-TCP-Server Dashboard", ["Home"])
        self.selected_card = 0
        self.cards = [
            {
                "title": "Server Management",
                "description": "Install, configure, and control the server",
                "screen": "server_management",
                "icon": "🖥️"
            },
            {
                "title": "Client Management",
                "description": "Configure and flash ESP32 devices",
                "screen": "client_management",
                "icon": "📱"
            },
            {
                "title": "System Status",
                "description": "View server and client status",
                "screen": "system_status",
                "icon": "📊"
            },
            {
                "title": "Exit",
                "description": "Exit the application",
                "screen": "_exit",
                "icon": "🚪"
            }
        ]
        
        # Last server status check time
        self.last_status_check = 0
        self.server_installed = False
        self.server_running = False
        self.server_enabled = False
    
    def _draw_content(self) -> None:
        """Draw dashboard content with card-based navigation."""
        try:
            content_y, content_height = self.content_area
            
            # Calculate card dimensions and layout
            card_width = min(40, self.width - 8)
            card_height = 6
            cards_per_row = max(1, (self.width - 4) // (card_width + 2))
            
            # Adjust for small terminals
            if self.width < 50:
                card_width = self.width - 6
                cards_per_row = 1
            
            # Calculate starting position to center cards
            total_width = cards_per_row * (card_width + 2) - 2
            start_x = max(2, (self.width - total_width) // 2)
            
            # Draw welcome message
            welcome_y = content_y + 1
            welcome_msg = "Welcome to ESP-TCP-Server Manager"
            
            try:
                self.stdscr.attron(curses.color_pair(self.COLORS["HEADER"]))
            except:
                self.stdscr.attron(curses.A_BOLD)
                
            self.stdscr.addstr(welcome_y, (self.width - len(welcome_msg)) // 2, welcome_msg)
            
            try:
                self.stdscr.attroff(curses.color_pair(self.COLORS["HEADER"]))
            except:
                self.stdscr.attroff(curses.A_BOLD)
            
            # Draw cards
            for i, card in enumerate(self.cards):
                row = i // cards_per_row
                col = i % cards_per_row
                
                card_x = start_x + col * (card_width + 2)
                card_y = content_y + 3 + row * (card_height + 1)
                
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
                title = f"{card['icon']} {card['title']}"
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
            help_y = content_y + content_height - 2
            help_msg = "← → : Navigate   Enter : Select"
            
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
            logger.exception(f"Error drawing dashboard: {e}")
    
    def handle_input(self, key: int) -> Optional[str]:
        """
        Handle key input for dashboard navigation.
        
        Args:
            key: Key code
            
        Returns:
            Next screen name or None to stay on current screen
        """
        # Call parent method first
        next_screen = super().handle_input(key)
        if next_screen:
            return next_screen
        
        # Dashboard-specific navigation
        if key == curses.KEY_LEFT:
            if self.selected_card > 0:
                self.selected_card -= 1
                self.draw()
        elif key == curses.KEY_RIGHT:
            if self.selected_card < len(self.cards) - 1:
                self.selected_card += 1
                self.draw()
        elif key == curses.KEY_UP:
            # Navigate up (assuming cards_per_row is calculated in draw_content)
            cards_per_row = max(1, (self.width - 4) // (min(40, self.width - 8) + 2))
            if self.selected_card >= cards_per_row:
                self.selected_card -= cards_per_row
                self.draw()
        elif key == curses.KEY_DOWN:
            # Navigate down
            cards_per_row = max(1, (self.width - 4) // (min(40, self.width - 8) + 2))
            if self.selected_card + cards_per_row < len(self.cards):
                self.selected_card += cards_per_row
                self.draw()
        elif key in [10, 13]:  # Enter key
            # Select card
            card = self.cards[self.selected_card]
            if card["screen"] == "_exit":
                # Confirm exit
                if show_confirm(
                    self.stdscr,
                    "Are you sure you want to exit?",
                    "Exit Confirmation"
                ):
                    return "_exit"
            else:
                return card["screen"]
        
        return None
    
    def show(self, params: Optional[Dict[str, Any]] = None) -> None:
        """
        Show the dashboard screen with updated status.
        
        Args:
            params: Optional parameters
        """
        # Check server status
        import time
        current_time = time.time()
        if current_time - self.last_status_check > 5:  # Only check every 5 seconds
            self.server_installed, self.server_running, self.server_enabled = check_server_status()
            self.last_status_check = current_time
        
        # Set status line based on server status
        if self.server_installed:
            if self.server_running:
                self.status_line = "Server: Running | Autostart: " + ("Enabled" if self.server_enabled else "Disabled")
            else:
                self.status_line = "Server: Stopped | Autostart: " + ("Enabled" if self.server_enabled else "Disabled")
        else:
            self.status_line = "Server: Not Installed"
        
        # Set help text
        self.help_text = "F1: Help | Esc: Exit"
        
        # Call parent method to show the screen
        super().show(params)
    
    def _process_params(self, params: Dict[str, Any]) -> None:
        """Process dashboard parameters."""
        # No specific parameters needed for dashboard
        pass