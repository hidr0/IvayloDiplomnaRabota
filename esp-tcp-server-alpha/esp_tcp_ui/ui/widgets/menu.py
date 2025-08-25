"""
Enhanced menu widget for ESP-TCP-Server UI
Provides reliable menu navigation with better keyboard handling and visual feedback
"""

import curses
import logging
import time
from typing import List, Optional, Dict, Any, Tuple

# Import our improved terminal handling
from ...core.terminal import flush_input_buffer

# UI Colors
COLOR_TITLE = 1
COLOR_SELECTED = 2
COLOR_STATUS = 3
COLOR_SUCCESS = 4
COLOR_ERROR = 5
COLOR_HEADER = 6

logger = logging.getLogger("esp_tcp_ui.menu")

class MenuWidget:
    """Enhanced menu widget with better navigation and visual feedback."""
    
    def __init__(self, 
                 stdscr, 
                 title: str = "Select an option", 
                 options: List[str] = None,
                 status_line: str = "",
                 help_text: str = ""):
        """
        Initialize the menu widget.
        
        Args:
            stdscr: curses main window
            title: Menu title
            options: List of options to display
            status_line: Optional status line to display
            help_text: Optional help text to display above menu
        """
        self.stdscr = stdscr
        self.title = title
        self.options = options or []
        self.status_line = status_line
        self.help_text = help_text
        
        self.selected_index = 0
        self.start_index = 0  # First visible option
        self.last_input_time = 0  # For debouncing
        
        # Get screen dimensions
        try:
            self.height, self.width = stdscr.getmaxyx()
        except:
            # Default dimensions
            self.height, self.width = 24, 80
        
        # Track category headers
        self.category_indices = self._find_categories()
    
    def _find_categories(self) -> List[int]:
        """Find indices of category headers in the options list."""
        categories = []
        for i, option in enumerate(self.options):
            if option.startswith("----") or option.startswith("=====") or option.startswith("____"):
                categories.append(i)
        return categories
    
    def _is_category(self, index: int) -> bool:
        """Check if an index points to a category header."""
        return index in self.category_indices
    
    def _get_next_selectable(self, current_index: int, direction: int) -> int:
        """
        Find the next selectable item in the given direction.
        
        Args:
            current_index: Current selected index
            direction: Direction to move (1 for down, -1 for up)
            
        Returns:
            Next selectable index
        """
        if not self.options:
            return 0
            
        index = current_index
        for _ in range(len(self.options)):  # Avoid infinite loop
            index = (index + direction) % len(self.options)
            if not self._is_category(index):
                return index
        
        # If all items are categories (unlikely), return the original index
        return current_index
    
    def _handle_key(self, key: int) -> Optional[int]:
        """
        Handle key input and return selection if made.
        
        Args:
            key: Key code
            
        Returns:
            Selected index if selection made, None otherwise
        """
        # Check key input rate for debouncing
        current_time = time.time()
        if current_time - self.last_input_time < 0.05:  # 50ms debounce
            return None
        self.last_input_time = current_time
        
        if key == curses.KEY_UP:
            self.selected_index = self._get_next_selectable(self.selected_index, -1)
        elif key == curses.KEY_DOWN:
            self.selected_index = self._get_next_selectable(self.selected_index, 1)
        elif key == curses.KEY_PPAGE:  # Page Up
            # Move up by visible page size or to first item
            page_size = self.visible_items
            for _ in range(page_size):
                self.selected_index = self._get_next_selectable(self.selected_index, -1)
        elif key == curses.KEY_NPAGE:  # Page Down
            # Move down by visible page size or to last item
            page_size = self.visible_items
            for _ in range(page_size):
                self.selected_index = self._get_next_selectable(self.selected_index, 1)
        elif key == curses.KEY_HOME:
            # Go to first selectable item
            self.selected_index = 0
            if self._is_category(self.selected_index):
                self.selected_index = self._get_next_selectable(self.selected_index, 1)
        elif key == curses.KEY_END:
            # Go to last selectable item
            self.selected_index = len(self.options) - 1
            if self._is_category(self.selected_index):
                self.selected_index = self._get_next_selectable(self.selected_index, -1)
        elif key in [10, 13]:  # Enter
            # Return selection if not on a category
            if not self._is_category(self.selected_index):
                return self.selected_index
        elif key == 27:  # Escape
            # Cancel selection
            return -1
        elif key == curses.KEY_RESIZE:
            # Update dimensions on resize
            try:
                self.height, self.width = self.stdscr.getmaxyx()
                # Recalculate visible items
                header_lines = 3 + (2 if self.help_text else 0)
                footer_lines = 3
                self.visible_items = min(self.height - header_lines - footer_lines, len(self.options))
                # Ensure selected item is still visible
                self._ensure_visible()
            except:
                pass
        elif key == ord('/'):  # Search (future enhancement)
            # TODO: Implement search functionality
            pass
        
        return None
        self.last_input_time = current_time
        
        if key == curses.KEY_UP:
            self.selected_index = self._get_next_selectable(self.selected_index, -1)
        elif key == curses.KEY_DOWN:
            self.selected_index = self._get_next_selectable(self.selected_index, 1)
        elif key == curses.KEY_PPAGE:  # Page Up
            # Move up by visible page size or to first item
            page_size = self.visible_items
            for _ in range(page_size):
                self.selected_index = self._get_next_selectable(self.selected_index, -1)
        elif key == curses.KEY_NPAGE:  # Page Down
            # Move down by visible page size or to last item
            page_size = self.visible_items
            for _ in range(page_size):
                self.selected_index = self._get_next_selectable(self.selected_index, 1)
        elif key == curses.KEY_HOME:
            # Go to first selectable item
            self.selected_index = 0
            if self._is_category(self.selected_index):
                self.selected_index = self._get_next_selectable(self.selected_index, 1)
        elif key == curses.KEY_END:
            # Go to last selectable item
            self.selected_index = len(self.options) - 1
            if self._is_category(self.selected_index):
                self.selected_index = self._get_next_selectable(self.selected_index, -1)
        elif key in [10, 13]:  # Enter
            # Return selection if not on a category
            if not self._is_category(self.selected_index):
                return self.selected_index
        elif key == 27:  # Escape
            # Cancel selection
            return -1
        elif key == curses.KEY_RESIZE:
            # Update dimensions on resize
            try:
                self.height, self.width = self.stdscr.getmaxyx()
            except:
                pass
        elif key == ord('/'):  # Search (future enhancement)
            # TODO: Implement search functionality
            pass
        
        return None
    
    def _ensure_visible(self):
        """Ensure the selected item is visible in the viewport."""
        # If selected index is above the viewport, scroll up
        if self.selected_index < self.start_index:
            self.start_index = self.selected_index
        
        # If selected index is below the viewport, scroll down
        elif self.selected_index >= self.start_index + self.visible_items:
            self.start_index = self.selected_index - self.visible_items + 1
        
        # Make sure start_index doesn't go beyond possible bounds
        max_start = max(0, len(self.options) - self.visible_items)
        self.start_index = min(self.start_index, max_start)
    
    def show(self) -> int:
        """
        Show the menu and get selected option index.
        
        Returns:
            Selected option index, or -1 if cancelled
        """
        if not self.options:
            logger.warning("No options provided for menu")
            return -1
        
        # Flush input buffer to prevent accidental selections
        flush_input_buffer()
        
        # Calculate visible items
        header_lines = 3 + (2 if self.help_text else 0)
        footer_lines = 3
        self.visible_items = min(self.height - header_lines - footer_lines, len(self.options))
        
        # If first selected item is a category, move to next selectable
        if self._is_category(self.selected_index):
            self.selected_index = self._get_next_selectable(self.selected_index, 1)
        
        # Ensure selected item is visible
        self._ensure_visible()
        
        # Enable keypad mode for special keys
        self.stdscr.keypad(True)
        
        # Main loop
        max_retries = 3
        retry_count = 0
        while retry_count < max_retries:
            try:
                # Check for terminal resize
                try:
                    new_height, new_width = self.stdscr.getmaxyx()
                    if new_height != self.height or new_width != self.width:
                        self.height, self.width = new_height, new_width
                        # Recalculate visible items
                        self.visible_items = min(self.height - header_lines - footer_lines, len(self.options))
                        # Ensure selected item is still visible
                        self._ensure_visible()
                except:
                    pass
                
                # Clear the screen area we'll be using
                try:
                    for y in range(self.height):
                        self.stdscr.move(y, 0)
                        self.stdscr.clrtoeol()
                except:
                    # If clearing fails, try a more targeted approach
                    pass
                
                # Draw title
                try:
                    self.stdscr.attron(curses.color_pair(COLOR_TITLE))
                except:
                    self.stdscr.attron(curses.A_BOLD)
                
                title_x = max(0, (self.width - len(self.title)) // 2)
                self.stdscr.addstr(1, title_x, self.title[:self.width-2] if len(self.title) > self.width-2 else self.title)
                
                try:
                    self.stdscr.attroff(curses.color_pair(COLOR_TITLE))
                except:
                    self.stdscr.attroff(curses.A_BOLD)
                
                # Draw separator line
                for x in range(min(self.width, 200)):  # Limit to reasonable width
                    try:
                        self.stdscr.addch(2, x, '─')
                    except:
                        pass
                
                # Draw help text if provided
                start_y = 3
                if self.help_text:
                    help_lines = self.help_text.split('')
                    for i, line in enumerate(help_lines[:2]):  # Show max 2 lines of help
                        try:
                            self.stdscr.addstr(start_y + i, 2, line[:self.width-4])
                        except:
                            pass
                    start_y += len(help_lines[:2]) + 1
                
                # Draw menu options
                for i in range(self.visible_items):
                    option_idx = i + self.start_index
                    if option_idx < len(self.options):
                        option = self.options[option_idx]
                        
                        # Handle category headers
                        if self._is_category(option_idx):
                            # Draw category with special formatting
                            try:
                                self.stdscr.attron(curses.color_pair(COLOR_HEADER))
                            except:
                                self.stdscr.attron(curses.A_BOLD)
                            
                            # Clean up the category text
                            category_text = option.strip('-=_')
                            
                            # Draw category separator
                            for x in range(2, min(self.width-2, 200)):  # Limit to reasonable width
                                try:
                                    self.stdscr.addch(start_y + i, x, '─')
                                except:
                                    pass
                            
                            # Draw category text if present
                            if category_text:
                                text_x = max(3, (self.width - len(category_text)) // 2 - 1)
                                try:
                                    # Ensure text doesn't go beyond screen width
                                    max_len = self.width - text_x - 3
                                    if len(category_text) > max_len:
                                        category_text = category_text[:max_len-3] + "..."
                                    self.stdscr.addstr(start_y + i, text_x, f" {category_text} ")
                                except:
                                    pass
                            
                            try:
                                self.stdscr.attroff(curses.color_pair(COLOR_HEADER))
                            except:
                                self.stdscr.attroff(curses.A_BOLD)
                        else:
                            # Draw regular option
                            option_x = 2
                            
                            # Highlight if selected
                            if option_idx == self.selected_index:
                                try:
                                    self.stdscr.attron(curses.color_pair(COLOR_SELECTED))
                                except:
                                    self.stdscr.attron(curses.A_REVERSE)
                                
                                # Fill line with highlight
                                for x in range(option_x, min(self.width-2, 200)):  # Limit to reasonable width
                                    try:
                                        self.stdscr.addch(start_y + i, x, ' ')
                                    except:
                                        pass
                                
                                # Draw the option text
                                try:
                                    # Ensure text doesn't go beyond screen width
                                    max_len = self.width - option_x - 3
                                    text = option[:max_len] if len(option) > max_len else option
                                    self.stdscr.addstr(start_y + i, option_x + 1, text)
                                except:
                                    pass
                                
                                try:
                                    self.stdscr.attroff(curses.color_pair(COLOR_SELECTED))
                                except:
                                    self.stdscr.attroff(curses.A_REVERSE)
                            else:
                                # Draw normal option
                                try:
                                    # Ensure text doesn't go beyond screen width
                                    max_len = self.width - option_x - 3
                                    text = option[:max_len] if len(option) > max_len else option
                                    self.stdscr.addstr(start_y + i, option_x + 1, text)
                                except:
                                    pass
                
                # Draw scrollbar if needed
                if len(self.options) > self.visible_items:
                    scrollbar_x = self.width - 2
                    scrollbar_top = start_y
                    scrollbar_height = self.visible_items
                    
                    # Calculate scrollbar position and size
                    viewport_ratio = float(self.visible_items) / len(self.options)
                    scrollbar_size = max(1, int(scrollbar_height * viewport_ratio))
                    
                    top_ratio = self.start_index / max(1, len(self.options) - self.visible_items)
                    scrollbar_position = int(top_ratio * (scrollbar_height - scrollbar_size))
                    
                    # Draw scrollbar track
                    for y in range(scrollbar_height):
                        try:
                            self.stdscr.addch(scrollbar_top + y, scrollbar_x, '│')
                        except:
                            pass
                    
                    # Draw scrollbar thumb
                    for y in range(scrollbar_size):
                        try:
                            pos = scrollbar_top + scrollbar_position + y
                            if 0 <= pos < self.height:  # Ensure we're within screen bounds
                                self.stdscr.addch(pos, scrollbar_x, '█')
                        except:
                            pass
                
                # Draw bottom separator
                for x in range(min(self.width, 200)):  # Limit to reasonable width
                    try:
                        self.stdscr.addch(self.height - 3, x, '─')
                    except:
                        pass
                
                # Draw status line
                status_y = self.height - 2
                
                try:
                    self.stdscr.attron(curses.color_pair(COLOR_STATUS))
                except:
                    self.stdscr.attron(curses.A_BOLD)
                
                # Draw status background
                for x in range(min(self.width, 200)):  # Limit to reasonable width
                    try:
                        self.stdscr.addch(status_y, x, ' ')
                    except:
                        pass
                
                # Draw status text or help
                if self.status_line:
                    try:
                        # Ensure text doesn't go beyond screen width
                        max_len = self.width - 4
                        text = self.status_line[:max_len] if len(self.status_line) > max_len else self.status_line
                        self.stdscr.addstr(status_y, 2, text)
                    except:
                        pass
                else:
                    # Draw standard help text
                    help_text = "↑↓:Move  Enter:Select  Esc:Cancel"
                    if len(self.options) > self.visible_items:
                        help_text += "  PgUp/PgDn:Scroll"
                    
                    help_x = max(2, (self.width - len(help_text)) // 2)
                    try:
                        self.stdscr.addstr(status_y, help_x, help_text)
                    except:
                        pass
                    
                    # Draw position indicator
                    if len(self.options) > 1:
                        position_text = f"{self.selected_index + 1}/{len(self.options)}"
                        position_x = max(2, self.width - len(position_text) - 2)
                        try:
                            self.stdscr.addstr(status_y, position_x, position_text)
                        except:
                            pass
                
                try:
                    self.stdscr.attroff(curses.color_pair(COLOR_STATUS))
                except:
                    self.stdscr.attroff(curses.A_BOLD)
                
                # Refresh display
                self.stdscr.refresh()
                
                # Reset retry counter if we got this far
                retry_count = 0
                
                # Get user input with timeout
                try:
                    self.stdscr.timeout(100)  # 100ms timeout
                    key = self.stdscr.getch()
                except:
                    key = -1  # No key
                
                if key == -1:  # No key or timeout
                    # Just refresh the screen and continue
                    continue
                
                # Handle key press
                result = self._handle_key(key)
                if result is not None:
                    # Selection was made or cancelled
                    flush_input_buffer()  # Clean up input buffer
                    return result
                
                # Ensure selected item is visible after navigation
                self._ensure_visible()
                
            except KeyboardInterrupt:
                # Handle Ctrl+C gracefully
                flush_input_buffer()
                return -1
            
            except Exception as e:
                # Log error and retry
                logger.error(f"Error in menu loop: {e}")
                retry_count += 1
                time.sleep(0.1)  # Prevent tight error loop
                
                # Try to reset the screen
                try:
                    self.stdscr.refresh()
                except:
                    pass
        
        # If we've retried too many times, return error
        logger.error("Too many errors in menu loop, exiting")
        return -1
        
        # Flush input buffer to prevent accidental selections
        flush_input_buffer()
        
        # Calculate visible items
        header_lines = 3 + (2 if self.help_text else 0)
        footer_lines = 3
        self.visible_items = min(self.height - header_lines - footer_lines, len(self.options))
        
        # If first selected item is a category, move to next selectable
        if self._is_category(self.selected_index):
            self.selected_index = self._get_next_selectable(self.selected_index, 1)
        
        # Ensure selected item is visible
        self._ensure_visible()
        
        # Enable keypad mode for special keys
        self.stdscr.keypad(True)
        
        # Main loop
        while True:
            try:
                # Check for terminal resize
                try:
                    new_height, new_width = self.stdscr.getmaxyx()
                    if new_height != self.height or new_width != self.width:
                        self.height, self.width = new_height, new_width
                        # Recalculate visible items
                        self.visible_items = min(self.height - header_lines - footer_lines, len(self.options))
                        # Ensure selected item is still visible
                        self._ensure_visible()
                except:
                    pass
                
                # Clear the screen
                self.stdscr.clear()
                
                # Draw title
                try:
                    self.stdscr.attron(curses.color_pair(COLOR_TITLE))
                except:
                    self.stdscr.attron(curses.A_BOLD)
                
                title_x = max(0, (self.width - len(self.title)) // 2)
                self.stdscr.addstr(1, title_x, self.title)
                
                try:
                    self.stdscr.attroff(curses.color_pair(COLOR_TITLE))
                except:
                    self.stdscr.attroff(curses.A_BOLD)
                
                # Draw separator line
                try:
                    self.stdscr.addstr(2, 0, "─" * self.width)
                except:
                    # Handle potential width overflow
                    for x in range(self.width):
                        try:
                            self.stdscr.addch(2, x, '─')
                        except:
                            pass
                
                # Draw help text if provided
                start_y = 3
                if self.help_text:
                    help_lines = self.help_text.split('\n')
                    for i, line in enumerate(help_lines[:2]):  # Show max 2 lines of help
                        try:
                            self.stdscr.addstr(start_y + i, 2, line[:self.width-4])
                        except:
                            pass
                    start_y += len(help_lines[:2]) + 1
                
                # Draw menu options
                for i in range(self.visible_items):
                    option_idx = i + self.start_index
                    if option_idx < len(self.options):
                        option = self.options[option_idx]
                        
                        # Handle category headers
                        if self._is_category(option_idx):
                            # Draw category with special formatting
                            try:
                                self.stdscr.attron(curses.color_pair(COLOR_HEADER))
                            except:
                                self.stdscr.attron(curses.A_BOLD)
                            
                            # Clean up the category text
                            category_text = option.strip('-=_')
                            
                            # Draw category separator
                            for x in range(2, self.width-2):
                                try:
                                    self.stdscr.addch(start_y + i, x, '─')
                                except:
                                    pass
                            
                            # Draw category text if present
                            if category_text:
                                text_x = max(3, (self.width - len(category_text)) // 2 - 1)
                                try:
                                    self.stdscr.addstr(start_y + i, text_x, f" {category_text} ")
                                except:
                                    pass
                            
                            try:
                                self.stdscr.attroff(curses.color_pair(COLOR_HEADER))
                            except:
                                self.stdscr.attroff(curses.A_BOLD)
                        else:
                            # Draw regular option
                            option_x = 2
                            
                            # Highlight if selected
                            if option_idx == self.selected_index:
                                try:
                                    self.stdscr.attron(curses.color_pair(COLOR_SELECTED))
                                except:
                                    self.stdscr.attron(curses.A_REVERSE)
                                
                                # Fill entire line with highlight
                                try:
                                    self.stdscr.addstr(start_y + i, option_x, " " * (self.width - option_x - 2))
                                except:
                                    # Handle potential width overflow
                                    for x in range(option_x, self.width - 2):
                                        try:
                                            self.stdscr.addch(start_y + i, x, ' ')
                                        except:
                                            pass
                                
                                # Draw the option text
                                try:
                                    self.stdscr.addstr(start_y + i, option_x + 1, option[:self.width-option_x-3])
                                except:
                                    pass
                                
                                try:
                                    self.stdscr.attroff(curses.color_pair(COLOR_SELECTED))
                                except:
                                    self.stdscr.attroff(curses.A_REVERSE)
                            else:
                                # Draw normal option
                                try:
                                    self.stdscr.addstr(start_y + i, option_x + 1, option[:self.width-option_x-3])
                                except:
                                    pass
                
                # Draw scrollbar if needed
                if len(self.options) > self.visible_items:
                    scrollbar_x = self.width - 2
                    scrollbar_top = start_y
                    scrollbar_height = self.visible_items
                    
                    # Calculate scrollbar position and size
                    viewport_ratio = float(self.visible_items) / len(self.options)
                    scrollbar_size = max(1, int(scrollbar_height * viewport_ratio))
                    scrollbar_position = int((float(self.start_index) / (len(self.options) - self.visible_items)) * 
                                          (scrollbar_height - scrollbar_size))
                    
                    # Draw scrollbar background
                    for y in range(scrollbar_top, scrollbar_top + scrollbar_height):
                        try:
                            self.stdscr.addch(y, scrollbar_x, '│')
                        except:
                            pass
                    
                    # Draw scrollbar thumb
                    for y in range(scrollbar_top + scrollbar_position, 
                                scrollbar_top + scrollbar_position + scrollbar_size):
                        try:
                            self.stdscr.addch(y, scrollbar_x, '█')
                        except:
                            pass
                
                # Draw bottom separator
                try:
                    self.stdscr.addstr(self.height - 3, 0, "─" * self.width)
                except:
                    # Handle potential width overflow
                    for x in range(self.width):
                        try:
                            self.stdscr.addch(self.height - 3, x, '─')
                        except:
                            pass
                
                # Draw status line
                status_y = self.height - 2
                
                try:
                    self.stdscr.attron(curses.color_pair(COLOR_STATUS))
                except:
                    self.stdscr.attron(curses.A_BOLD)
                
                # Draw status background
                try:
                    self.stdscr.addstr(status_y, 0, " " * self.width)
                except:
                    # Handle potential width overflow
                    for x in range(self.width):
                        try:
                            self.stdscr.addch(status_y, x, ' ')
                        except:
                            pass
                
                # Draw status text or help
                if self.status_line:
                    try:
                        self.stdscr.addstr(status_y, 2, self.status_line[:self.width-4])
                    except:
                        pass
                else:
                    # Draw standard help text
                    help_text = "↑↓:Move  Enter:Select  Esc:Cancel"
                    if len(self.options) > self.visible_items:
                        help_text += "  PgUp/PgDn:Scroll"
                    
                    help_x = max(2, (self.width - len(help_text)) // 2)
                    try:
                        self.stdscr.addstr(status_y, help_x, help_text)
                    except:
                        pass
                    
                    # Draw position indicator
                    if len(self.options) > 1:
                        position_text = f"{self.selected_index + 1}/{len(self.options)}"
                        position_x = max(2, self.width - len(position_text) - 2)
                        try:
                            self.stdscr.addstr(status_y, position_x, position_text)
                        except:
                            pass
                
                try:
                    self.stdscr.attroff(curses.color_pair(COLOR_STATUS))
                except:
                    self.stdscr.attroff(curses.A_BOLD)
                
                # Refresh display
                self.stdscr.refresh()
                
                # Get user input
                key = self.stdscr.getch()
                
                # Handle key press
                result = self._handle_key(key)
                if result is not None:
                    # Selection was made or cancelled
                    flush_input_buffer()  # Clean up input buffer
                    return result
                
                # Ensure selected item is visible after navigation
                self._ensure_visible()
                
            except KeyboardInterrupt:
                # Handle Ctrl+C gracefully
                flush_input_buffer()
                return -1
            
            except Exception as e:
                # Log error and continue
                logger.error(f"Error in menu loop: {e}")
                time.sleep(0.1)  # Prevent tight error loop


# Convenience functions for commonly used menu patterns

def show_selection(stdscr, title: str, options: List[str]) -> int:
    """
    Show a selection menu and get the selected index.
    
    Args:
        stdscr: curses main window
        title: Menu title
        options: List of options to display
        
    Returns:
        Selected option index, or -1 if cancelled
    """
    menu = MenuWidget(stdscr, title, options)
    return menu.show()

def show_menu_with_status(stdscr, title: str, options: List[str], status: str) -> int:
    """
    Show a menu with a status line.
    
    Args:
        stdscr: curses main window
        title: Menu title
        options: List of options to display
        status: Status line text
        
    Returns:
        Selected option index, or -1 if cancelled
    """
    menu = MenuWidget(stdscr, title, options, status)
    return menu.show()

def show_menu_with_help(stdscr, title: str, options: List[str], help_text: str) -> int:
    """
    Show a menu with help text.
    
    Args:
        stdscr: curses main window
        title: Menu title
        options: List of options to display
        help_text: Help text to display above menu
        
    Returns:
        Selected option index, or -1 if cancelled
    """
    menu = MenuWidget(stdscr, title, options, help_text=help_text)
    return menu.show()