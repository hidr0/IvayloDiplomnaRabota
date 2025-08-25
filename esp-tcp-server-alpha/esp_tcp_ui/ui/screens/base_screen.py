import curses
import logging
import time
from typing import Dict, Any, Optional, List, Tuple

# Import improved terminal handling
from ...core.terminal import flush_input_buffer

# UI Colors and theme configuration
COLORS = {
    "TITLE": 1,       # Title bar (cyan)
    "SELECTED": 2,    # Selected items (black on cyan)
    "STATUS": 3,      # Status bar (white on blue)
    "SUCCESS": 4,     # Success messages (green)
    "ERROR": 5,       # Error messages (red)
    "HEADER": 6,      # Section headers (yellow)
    "PROGRESS": 7,    # Progress indicator (white)
}

logger = logging.getLogger("esp_tcp_ui.screen")

class BaseScreen:
    """
    Base screen class with improved navigation and consistent layout.
    All screen classes should inherit from this.
    """
    
    def __init__(self, app, title: str = "ESP-TCP-Server", breadcrumbs: List[str] = None):
        """
        Initialize the base screen.
        
        Args:
            app: Application instance
            title: Screen title
            breadcrumbs: List of navigation breadcrumbs
        """
        self.app = app
        self.stdscr = app.stdscr
        self.title = title
        self.breadcrumbs = breadcrumbs or []
        self.status_line = ""
        self.help_text = ""
        
        # Screen dimensions
        self.height, self.width = self._get_dimensions()
        
        # Screen areas (y, height)
        self.header_area = (0, 3)  # Top 3 lines for header
        self.footer_area = (0, 2)  # Bottom 2 lines for footer
        self.content_area = (0, 0)  # Will be calculated in _calculate_layout
        
        # Calculate layout based on screen dimensions
        self._calculate_layout()
        
        # Performance optimization variables
        self.last_key_time = time.time()
        self.input_throttle = 0.03  # 30ms input throttling (adjust as needed)
        self.last_draw_time = 0
        self.draw_throttle = 0.05   # 50ms draw throttling
        self.needs_full_redraw = True
    
    def _get_dimensions(self) -> Tuple[int, int]:
        """Get current screen dimensions safely."""
        try:
            return self.stdscr.getmaxyx()
        except:
            return 24, 80  # Default fallback dimensions
    
    def _calculate_layout(self) -> None:
        """Calculate screen layout based on current dimensions."""
        self.height, self.width = self._get_dimensions()
        
        # Update footer position based on screen height
        self.footer_area = (self.height - self.footer_area[1], self.footer_area[1])
        
        # Content area is between header and footer
        content_y = self.header_area[0] + self.header_area[1]
        content_height = self.height - content_y - self.footer_area[1]
        self.content_area = (content_y, content_height)
    
    def handle_resize(self) -> None:
        """Handle terminal resize event."""
        old_height, old_width = self.height, self.width
        self._calculate_layout()
        
        # Only force redraw if dimensions actually changed
        if old_height != self.height or old_width != self.width:
            self.needs_full_redraw = True
            self.draw()
    
    def draw(self) -> None:
        """Draw the screen with consistent layout and performance optimizations."""
        # Check if we're throttling draws to prevent flashing
        current_time = time.time()
        if not self.needs_full_redraw and current_time - self.last_draw_time < self.draw_throttle:
            return
            
        self.last_draw_time = current_time
        
        try:
            if self.needs_full_redraw:
                # Only clear the screen when necessary
                self.stdscr.clear()
                
                # Draw components
                self._draw_header()
                self._draw_content()
                self._draw_footer()
                
                # Reset the flag
                self.needs_full_redraw = False
            else:
                # Selective redraw - only update content area to minimize flashing
                content_y, content_height = self.content_area
                
                # Clear just the content area
                for y in range(content_y, content_y + content_height):
                    try:
                        self.stdscr.move(y, 0)
                        self.stdscr.clrtoeol()
                    except:
                        pass
                
                # Only redraw content
                self._draw_content()
            
            # Refresh screen
            self.stdscr.refresh()
        except Exception as e:
            logger.exception(f"Error drawing screen: {e}")
    
    def _draw_header(self) -> None:
        """Draw screen header with title and breadcrumbs."""
        try:
            # Get header area
            header_y, header_height = self.header_area
            
            # Draw title
            try:
                self.stdscr.attron(curses.color_pair(COLORS["TITLE"]))
            except:
                self.stdscr.attron(curses.A_BOLD)
            
            title_x = max(0, (self.width - len(self.title)) // 2)
            self.stdscr.addstr(header_y + 1, title_x, self.title)
            
            try:
                self.stdscr.attroff(curses.color_pair(COLORS["TITLE"]))
            except:
                self.stdscr.attroff(curses.A_BOLD)
            
            # Draw breadcrumbs if present
            if self.breadcrumbs:
                breadcrumb_text = " > ".join(self.breadcrumbs)
                max_length = self.width - 4
                if len(breadcrumb_text) > max_length:
                    # Truncate breadcrumbs if too long
                    breadcrumb_text = "... > " + " > ".join(self.breadcrumbs[-2:])
                    breadcrumb_text = breadcrumb_text[:max_length]
                
                try:
                    self.stdscr.attron(curses.color_pair(COLORS["HEADER"]))
                except:
                    pass
                
                self.stdscr.addstr(header_y, 2, breadcrumb_text[:self.width-4])
                
                try:
                    self.stdscr.attroff(curses.color_pair(COLORS["HEADER"]))
                except:
                    pass
            
            # Draw separator line
            try:
                for x in range(self.width):
                    self.stdscr.addch(header_y + header_height - 1, x, '─')
            except:
                pass
                
        except Exception as e:
            logger.exception(f"Error drawing header: {e}")
    
    def _draw_content(self) -> None:
        """
        Draw screen content. This should be overridden by subclasses.
        Default implementation shows a "Not Implemented" message.
        """
        try:
            content_y, content_height = self.content_area
            message = "Screen content not implemented"
            self.stdscr.addstr(content_y + content_height // 2, 
                              (self.width - len(message)) // 2, 
                              message)
        except Exception as e:
            logger.exception(f"Error drawing content: {e}")
    
    def _draw_footer(self) -> None:
        """Draw screen footer with status and help text."""
        try:
            # Get footer area
            footer_y, footer_height = self.footer_area
            
            # Draw separator line
            try:
                for x in range(self.width):
                    self.stdscr.addch(footer_y - 1, x, '─')
            except:
                pass
            
            # Draw status bar
            try:
                self.stdscr.attron(curses.color_pair(COLORS["STATUS"]))
            except:
                self.stdscr.attron(curses.A_BOLD)
            
            # Fill status bar
            try:
                self.stdscr.addstr(footer_y, 0, " " * self.width)
            except:
                # Handle screen edge case
                for x in range(self.width):
                    try:
                        self.stdscr.addch(footer_y, x, ' ')
                    except:
                        pass
            
            # Draw status text if provided
            if self.status_line:
                self.stdscr.addstr(footer_y, 2, self.status_line[:self.width-4])
            
            # Draw help text aligned to right
            if self.help_text:
                help_x = max(0, self.width - len(self.help_text) - 2)
                self.stdscr.addstr(footer_y, help_x, self.help_text[:self.width-help_x])
            
            try:
                self.stdscr.attroff(curses.color_pair(COLORS["STATUS"]))
            except:
                self.stdscr.attroff(curses.A_BOLD)
                
        except Exception as e:
            logger.exception(f"Error drawing footer: {e}")
    
    def set_status(self, status: str) -> None:
        """Set the status line text."""
        self.status_line = status
        self._draw_footer()
        self.stdscr.refresh()
    
    def set_help(self, help_text: str) -> None:
        """Set the help text."""
        self.help_text = help_text
        self._draw_footer()
        self.stdscr.refresh()
    
    def handle_input(self, key: int) -> Optional[str]:
        """
        Handle key input and return next screen if navigation occurs.
        
        Args:
            key: Key code
            
        Returns:
            Next screen name or None to stay on current screen
        """
        # Throttle rapid input to prevent UI flashing
        current_time = time.time()
        if current_time - self.last_key_time < self.input_throttle:
            # Skip processing this key if we've had input too recently
            return None
            
        self.last_key_time = current_time
            
        # Check for terminal resize
        if key == curses.KEY_RESIZE:
            # Terminal was resized
            self.handle_resize()
            return None
            
        # Handle ESC key (can sometimes be misinterpreted as ALT key)
        elif key == 27:  # Escape key
            # Need to check if it's really ESC or just ALT prefix
            # Try to get another character with small timeout
            self.stdscr.nodelay(True)  # Set non-blocking mode temporarily
            try:
                next_ch = self.stdscr.getch()
                if next_ch == -1:  # No character followed - it's a real ESC
                    # Return to previous screen or home
                    if len(self.breadcrumbs) > 1:
                        # Go back one level
                        return "_back"
                    elif len(self.breadcrumbs) <= 1:
                        # If on home screen, confirm exit
                        from ..widgets.dialogs import show_confirm
                        if show_confirm(
                            self.stdscr,
                            "Are you sure you want to exit?",
                            "Exit Confirmation"
                        ):
                            return "_exit"
                        return None
            except:
                pass  # If any error, assume it's ESC
            finally:
                self.stdscr.nodelay(False)  # Reset to blocking mode
                
        # Handle common function keys
        elif key == curses.KEY_F1:  # F1 - help
            # Show help for current screen
            self._show_help()
            return None
        
        # Default is to stay on current screen
        return None
    
    def _show_help(self) -> None:
        """Show help for the current screen."""
        # This should be implemented by subclasses if needed
        pass
    
    def show(self, params: Optional[Dict[str, Any]] = None) -> None:
        """
        Show the screen and handle interactions.
        
        Args:
            params: Optional parameters
        """
        # Process parameters if provided
        if params:
            self._process_params(params)
        
        # Flush input buffer before showing screen
        flush_input_buffer()
        
        # Default help text
        self.help_text = "F1: Help | Esc: Back"
        
        # Force a full redraw when showing a screen for the first time
        self.needs_full_redraw = True
        
        # Initial draw
        self.draw()
        
        # Input handling loop
        while True:
            try:
                # Get key input - use timeout to allow for smoother drawing
                self.stdscr.timeout(50)  # 50ms timeout for more responsive UI
                key = self.stdscr.getch()
                
                if key == -1:  # No key press, timeout
                    continue
                
                # Handle common inputs
                next_screen = self.handle_input(key)
                
                if next_screen == "_back":
                    # Special case for going back
                    if len(self.breadcrumbs) > 1:
                        # Go to previous screen in breadcrumbs
                        prev_screen = self._get_screen_from_breadcrumb(self.breadcrumbs[-2])
                        if prev_screen:
                            return self.app.show_screen(prev_screen)
                        else:
                            return self.app.show_screen("home")
                    else:
                        return self.app.show_screen("home")
                elif next_screen:
                    # Navigate to next screen
                    return self.app.show_screen(next_screen)
                
            except KeyboardInterrupt:
                # Handle Ctrl+C gracefully
                if len(self.breadcrumbs) > 0:
                    return self.app.show_screen("home")
                else:
                    return self.app.exit()
            except Exception as e:
                logger.exception(f"Error handling input: {e}")
    
    def _process_params(self, params: Dict[str, Any]) -> None:
        """
        Process screen parameters.
        To be overridden by subclasses that need parameter processing.
        
        Args:
            params: Parameters dictionary
        """
        # If refresh is requested, force full redraw
        if params.get("refresh", False):
            self.needs_full_redraw = True
    
    def _get_screen_from_breadcrumb(self, breadcrumb: str) -> Optional[str]:
        """
        Convert a breadcrumb text to a screen name.
        This is a simple implementation that might need customization.
        
        Args:
            breadcrumb: Breadcrumb text
            
        Returns:
            Screen name or None if not mappable
        """
        # Simple map of common breadcrumb texts to screen names
        breadcrumb_map = {
            "Home": "home",
            "Server Management": "server_management",
            "Client Management": "client_management",
            "System Status": "system_status",
        }
        
        return breadcrumb_map.get(breadcrumb)
    
    def create_centered_window(self, height: int, width: int) -> Optional[curses.window]:
        """
        Create a centered window with the given dimensions.
        
        Args:
            height: Window height
            width: Window width
            
        Returns:
            Curses window object or None if creation fails
        """
        try:
            # Calculate centered position
            start_y = max(0, (self.height - height) // 2)
            start_x = max(0, (self.width - width) // 2)
            
            # Create window
            return curses.newwin(height, width, start_y, start_x)
        except Exception as e:
            logger.exception(f"Error creating window: {e}")
            return None