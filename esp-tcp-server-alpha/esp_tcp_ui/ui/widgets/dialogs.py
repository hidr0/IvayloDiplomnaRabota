"""
Enhanced dialog widgets for ESP-TCP-Server UI with improved cleanup
Provides reliable message boxes, input dialogs, and confirmation dialogs
"""

import curses
import logging
import time
from typing import List, Optional

# Import improved terminal handling
from ...core.terminal import flush_input_buffer

# UI Colors
COLOR_TITLE = 1
COLOR_SELECTED = 2
COLOR_STATUS = 3
COLOR_SUCCESS = 4
COLOR_ERROR = 5
COLOR_HEADER = 6

logger = logging.getLogger("esp_tcp_ui.dialogs")

# Global registry of active dialogs to prevent stacking
active_dialogs = []

def close_all_dialogs():
    """Close all active dialogs for a clean UI state."""
    global active_dialogs
    for dialog in list(active_dialogs):  # Create a copy of the list to safely iterate
        try:
            # Call dialog cleanup if it exists
            if hasattr(dialog, '_cleanup') and callable(dialog._cleanup):
                dialog._cleanup()
        except Exception as e:
            logger.error(f"Error closing dialog: {e}")
    
    # Clear the active dialogs list
    active_dialogs.clear()
    
    # Flush input buffer to prevent key bleed-through
    flush_input_buffer()

class MessageBox:
    """Enhanced dialog for showing messages to the user."""
    
    def __init__(self, stdscr, title: str = "Message", message: str = "", 
                 message_type: str = "info", buttons: Optional[List[str]] = None):
        """
        Initialize the message box.
        
        Args:
            stdscr: curses main window
            title: Dialog title
            message: Message to display
            message_type: Message type (info, success, error)
            buttons: List of button labels (defaults to ["OK"])
        """
        self.stdscr = stdscr
        self.title = title
        self.message = message
        self.message_type = message_type
        self.buttons = buttons or ["OK"]
        self.selected_button = 0
        self.window = None
        
        # Get screen dimensions
        try:
            self.height, self.width = stdscr.getmaxyx()
        except:
            # Default dimensions
            self.height, self.width = 24, 80
        
        # Register this dialog
        global active_dialogs
        if self not in active_dialogs:
            active_dialogs.append(self)

    def show(self) -> int:
        """
        Show the message box and get selected button.
        
        Returns:
            Index of selected button, or -1 if cancelled
        """
        # Close any other active dialogs to prevent stacking
        global active_dialogs
        for dialog in active_dialogs:
            if dialog != self and hasattr(dialog, '_cleanup'):
                try:
                    dialog._cleanup()
                except:
                    pass
        
        # Flush any lingering input before showing dialog
        flush_input_buffer()
        
        # Calculate message height (add room for wrapped text)
        message_lines = self.message.split('\n')
        wrapped_lines = []
        max_line_width = min(70, self.width - 10)
        
        for line in message_lines:
            # Wrap long lines
            if len(line) > max_line_width:
                for i in range(0, len(line), max_line_width):
                    wrapped_lines.append(line[i:i+max_line_width])
            else:
                wrapped_lines.append(line)
        
        # Calculate dimensions and position
        box_height = min(len(wrapped_lines) + 7, self.height - 4)
        box_width = min(max(max([len(l) for l in wrapped_lines] + [30]) + 6, 40), self.width - 4)
        
        start_y = max(0, (self.height - box_height) // 2)
        start_x = max(0, (self.width - box_width) // 2)
        
        # Create window
        try:
            self.window = curses.newwin(box_height, box_width, start_y, start_x)
            self.window.keypad(True)
        except Exception as e:
            logger.error(f"Error creating message box: {e}")
            self._cleanup()
            return -1
        
        # Track when Enter was last pressed to prevent double activation
        last_enter_press = 0
        
        while True:
            try:
                # Draw box
                self.window.clear()
                self.window.box()
                
                # Draw title with color based on message type
                try:
                    if self.message_type == "error":
                        self.window.attron(curses.color_pair(COLOR_ERROR))
                    elif self.message_type == "success":
                        self.window.attron(curses.color_pair(COLOR_SUCCESS))
                    else:
                        self.window.attron(curses.color_pair(COLOR_TITLE))
                except:
                    self.window.attron(curses.A_BOLD)
                    
                title_x = max(1, (box_width - len(self.title)) // 2)
                self.window.addstr(0, title_x, self.title)
                
                try:
                    if self.message_type == "error":
                        self.window.attroff(curses.color_pair(COLOR_ERROR))
                    elif self.message_type == "success":
                        self.window.attroff(curses.color_pair(COLOR_SUCCESS))
                    else:
                        self.window.attroff(curses.color_pair(COLOR_TITLE))
                except:
                    self.window.attroff(curses.A_BOLD)
                
                # Draw message
                for i, line in enumerate(wrapped_lines):
                    if i < box_height - 5:  # Leave space for buttons
                        message_x = 2
                        try:
                            self.window.addstr(i + 2, message_x, line[:box_width - 4])
                        except:
                            # Handle edge cases gracefully
                            pass
                
                # Draw buttons
                button_y = box_height - 2
                button_width = 10
                gap = 4
                total_width = len(self.buttons) * button_width + (len(self.buttons) - 1) * gap
                start_button_x = max(2, (box_width - total_width) // 2)
                
                for i, button in enumerate(self.buttons):
                    button_x = start_button_x + i * (button_width + gap)
                    button_text = f"[ {button} ]"
                    
                    if i == self.selected_button:
                        try:
                            self.window.attron(curses.color_pair(COLOR_SELECTED))
                        except:
                            self.window.attron(curses.A_REVERSE)
                            
                        try:
                            self.window.addstr(button_y, button_x, button_text)
                        except:
                            # Handle edge cases gracefully
                            pass
                        
                        try:
                            self.window.attroff(curses.color_pair(COLOR_SELECTED))
                        except:
                            self.window.attroff(curses.A_REVERSE)
                    else:
                        try:
                            self.window.addstr(button_y, button_x, button_text)
                        except:
                            # Handle edge cases gracefully
                            pass
                
                # Draw keyboard navigation help
                if len(self.buttons) > 1:
                    help_text = "←→:Navigate  Enter:Select  Esc:Cancel"
                else:
                    help_text = "Enter:Continue  Esc:Cancel"
                
                help_x = max(2, (box_width - len(help_text)) // 2)
                try:
                    self.window.addstr(box_height - 4, help_x, help_text)
                except:
                    # Handle edge cases gracefully
                    pass
                
                self.window.refresh()
            except Exception as e:
                logger.error(f"Error drawing message box: {e}")
            
            # Get input with timeout to prevent blocking
            try:
                self.window.timeout(100)  # 100ms timeout
                key = self.window.getch()
            except Exception as e:
                logger.error(f"Error getting input: {e}")
                time.sleep(0.1)
                continue
                
            # Handle no input or timeout
            if key == -1:
                continue
            
            # Handle navigation
            if key == curses.KEY_LEFT and self.selected_button > 0:
                self.selected_button -= 1
            elif key == curses.KEY_RIGHT and self.selected_button < len(self.buttons) - 1:
                self.selected_button += 1
            elif key in [10, 13]:  # Enter key
                # Prevent double activation by checking time since last press
                current_time = time.time()
                if current_time - last_enter_press > 0.3:  # 300ms debounce
                    last_enter_press = current_time
                    selected = self.selected_button
                    self._cleanup()
                    return selected
            elif key == 27:  # Escape key
                # Handle potential ALT key confusion
                self.window.nodelay(True)
                try:
                    next_ch = self.window.getch()
                    if next_ch == -1:  # No character followed - it's a real ESC
                        self._cleanup()
                        return -1
                except:
                    pass  # If any error, assume it's ESC
                finally:
                    self.window.nodelay(False)
            elif key in [ord(str(i)) for i in range(1, min(10, len(self.buttons) + 1))]:
                # Number keys 1-9
                button_idx = int(chr(key)) - 1
                if button_idx < len(self.buttons):
                    selected = button_idx
                    self._cleanup()
                    return selected
            elif key == curses.KEY_RESIZE:
                # Handle terminal resize
                try:
                    new_height, new_width = self.stdscr.getmaxyx()
                    if new_height != self.height or new_width != self.width:
                        # Update dimensions and recreate
                        self._cleanup()
                        self.height, self.width = new_height, new_width
                        return self.show()
                except:
                    pass
    
    def _cleanup(self):
        """Clean up window resources and flush input buffer."""
        try:
            if hasattr(self, 'window') and self.window:  # Check if window exists
                self.window.clear()
                self.window.refresh()
                del self.window
                self.window = None
        except Exception as e:
            logger.debug(f"Error cleaning up MessageBox: {e}")
        
        # Remove from active dialogs
        global active_dialogs
        if self in active_dialogs:
            active_dialogs.remove(self)
        
        # Flush input buffer
        flush_input_buffer()

class InputDialog:
    """Enhanced dialog for getting text input from the user with optimized rendering to prevent flickering."""
    
    def __init__(self, stdscr, title: str = "Input", prompt: str = "Enter value:", default: str = ""):
        """
        Initialize the input dialog.
        
        Args:
            stdscr: curses main window
            title: Dialog title
            prompt: Prompt text
            default: Default input value
        """
        self.stdscr = stdscr
        self.title = title
        self.prompt = prompt
        self.default = default
        self.window = None
        self.edit_win = None
        self.button_win = None  # Window just for buttons
        
        # Get screen dimensions
        try:
            self.height, self.width = stdscr.getmaxyx()
        except:
            self.height, self.width = 24, 80
        
        # Register this dialog
        global active_dialogs
        if self not in active_dialogs:
            active_dialogs.append(self)
    
    def show(self) -> Optional[str]:
        """
        Show the input dialog and get user input with optimized rendering to prevent flickering.
        
        Returns:
            User input string, or None if cancelled
        """
        # Close any other active dialogs to prevent stacking
        global active_dialogs
        for dialog in active_dialogs:
            if dialog != self and hasattr(dialog, '_cleanup'):
                try:
                    dialog._cleanup()
                except:
                    pass
        
        # Flush input buffer
        flush_input_buffer()
        
        # Calculate prompt height with proper wrapping
        prompt_lines = self.prompt.split('\n')
        wrapped_prompt_lines = []
        
        # Get current screen dimensions
        try:
            self.height, self.width = self.stdscr.getmaxyx()
        except:
            # Use fallbacks
            self.height, self.width = 24, 80
        
        # Limit dialog width for better usability
        max_line_width = min(60, self.width - 10)
        
        # Wrap prompt lines
        for line in prompt_lines:
            if len(line) > max_line_width:
                # Word wrapping for prompt
                words = line.split()
                current_line = ""
                for word in words:
                    if len(current_line + " " + word) <= max_line_width:
                        current_line += (" " + word if current_line else word)
                    else:
                        wrapped_prompt_lines.append(current_line)
                        current_line = word
                if current_line:
                    wrapped_prompt_lines.append(current_line)
            else:
                wrapped_prompt_lines.append(line)
        
        prompt_height = len(wrapped_prompt_lines)
        
        # Calculate dimensions and position
        box_height = min(10 + max(0, prompt_height - 1), self.height - 4)
        box_width = min(70, self.width - 4)
        
        start_y = max(0, (self.height - box_height) // 2)
        start_x = max(0, (self.width - box_width) // 2)
        
        # Create windows with error handling
        try:
            self.window = curses.newwin(box_height, box_width, start_y, start_x)
            self.window.keypad(True)
        except Exception as e:
            logger.error(f"Error creating input dialog window: {e}")
            self._cleanup()
            return None
        
        # Calculate input box dimensions and position
        input_box_width = min(box_width - 8, 56)  # Slightly narrower than main dialog
        input_box_height = 3  # Height for a proper box with borders
        input_box_x = 4  # Indent from main dialog
        input_box_y = prompt_height + 2  # Position after prompt
        
        # Calculate edit field position and size
        edit_width = input_box_width - 2  # Space inside input box for text
        edit_y = start_y + input_box_y + 1  # Middle row of input box
        edit_x = start_x + input_box_x + 1  # Just after left border
        
        try:
            self.edit_win = curses.newwin(1, edit_width, edit_y, edit_x)
            self.edit_win.keypad(True)
        except Exception as e:
            logger.error(f"Error creating edit field: {e}")
            self._cleanup()
            return None
        
        # Calculate button area position and size
        button_y = start_y + input_box_y + 4  # Position after input box
        ok_x = box_width // 3 - 4
        cancel_x = 2 * box_width // 3 - 6
        
        # Create a separate window just for buttons
        button_width = box_width
        button_height = 1
        try:
            self.button_win = curses.newwin(button_height, button_width, button_y, start_x)
        except Exception as e:
            logger.error(f"Error creating button window: {e}")
            self._cleanup()
            return None
        
        # Current text and cursor position
        current_text = self.default
        cursor_pos = len(current_text)
        
        # Button selection state
        button_selected = 0  # 0 = OK, 1 = Cancel
        
        # Show cursor
        try:
            curses.curs_set(1)
        except:
            # Some terminals don't support cursor visibility
            pass
        
        # Draw the main dialog once at the beginning
        self._draw_main_dialog(box_width, input_box_x, input_box_y, input_box_width, wrapped_prompt_lines, box_height)
        
        # Draw buttons initially
        self._draw_buttons(button_selected, ok_x, cancel_x)
        
        # For tracking backspace/delete key repeat
        last_key = None
        last_key_time = 0
        key_repeat_threshold = 0.03  # 30ms threshold for key repeats
        repeat_count = 0
        
        # Last drawn text for optimizing redraws
        last_text = ""
        last_cursor_pos = cursor_pos
        
        # Schedule next redraw time for throttling
        next_allowed_redraw = 0
        
        try:
            while True:
                current_time = time.time()
                
                # Check if we need to redraw the input field - only redraw when necessary
                needs_redraw = (
                    current_text != last_text or
                    cursor_pos != last_cursor_pos or
                    current_time >= next_allowed_redraw
                )
                
                # Draw input field only if text or cursor position changed
                if needs_redraw:
                    self._draw_input_field(current_text, cursor_pos, edit_width)
                    last_text = current_text
                    last_cursor_pos = cursor_pos
                
                # Get input with timeout for responsiveness
                try:
                    self.edit_win.timeout(20)  # Slightly more responsive timeout
                    key = self.edit_win.getch()
                except:
                    key = -1  # No key
                
                if key == -1:  # No key or timeout
                    # Just refresh and continue
                    continue
                
                # Check for key repeats (especially for backspace)
                is_repeat = (key == last_key and current_time - last_key_time < key_repeat_threshold)
                
                # Adaptive throttling for repeated keys
                if is_repeat:
                    repeat_count += 1
                    if repeat_count > 10:  # After many repeats, increase the throttling
                        key_repeat_threshold = 0.06  # More aggressive throttling
                    if repeat_count > 20:
                        key_repeat_threshold = 0.08  # Even more aggressive for sustained repeats
                else:
                    repeat_count = 0
                    key_repeat_threshold = 0.03  # Normal throttling for non-repeats
                
                last_key = key
                last_key_time = current_time
                
                if key in [10, 13]:  # Enter
                    if button_selected == 0:
                        # OK button - return input
                        input_text = current_text
                        self._cleanup()
                        return input_text
                    else:
                        # Cancel button - return None
                        self._cleanup()
                        return None
                elif key == 27:  # Escape
                    self._cleanup()
                    return None
                elif key == 9:  # Tab - switch between edit field and buttons
                    if button_selected < 0:  # In edit field
                        button_selected = 0  # Select OK button
                        self._draw_buttons(button_selected, ok_x, cancel_x)
                    else:
                        button_selected = -1  # Go back to edit field
                elif key in [curses.KEY_BACKSPACE, 127, 8]:  # Backspace
                    if cursor_pos > 0:
                        current_text = current_text[:cursor_pos-1] + current_text[cursor_pos:]
                        cursor_pos -= 1
                        
                        # For repeating backspace, throttle redraws to reduce flickering
                        if is_repeat and repeat_count > 5:
                            next_allowed_redraw = current_time + 0.06  # Delay next redraw
                            if repeat_count % 2 != 0:  # Only draw every other keypress during fast repeats
                                continue  # Skip redraw for this keypress
                elif key == curses.KEY_DC:  # Delete
                    if cursor_pos < len(current_text):
                        current_text = current_text[:cursor_pos] + current_text[cursor_pos+1:]
                        
                        # Apply similar throttling logic for delete key
                        if is_repeat and repeat_count > 5:
                            next_allowed_redraw = current_time + 0.06
                            if repeat_count % 2 != 0:
                                continue
                elif key == curses.KEY_LEFT:
                    if button_selected >= 0:  # In button area
                        if button_selected > 0:
                            button_selected = 0  # Select OK button
                            self._draw_buttons(button_selected, ok_x, cancel_x)
                        else:
                            button_selected = -1  # Go back to edit field
                    else:  # In edit field
                        if cursor_pos > 0:
                            cursor_pos -= 1
                elif key == curses.KEY_RIGHT:
                    if button_selected >= 0:  # In button area
                        if button_selected < 1:
                            button_selected = 1  # Select Cancel button
                            self._draw_buttons(button_selected, ok_x, cancel_x)
                    else:  # In edit field
                        if cursor_pos < len(current_text):
                            cursor_pos += 1
                        else:
                            button_selected = 0  # Move to button area
                            self._draw_buttons(button_selected, ok_x, cancel_x)
                elif key == curses.KEY_HOME:
                    cursor_pos = 0
                elif key == curses.KEY_END:
                    cursor_pos = len(current_text)
                elif key == curses.KEY_RESIZE:
                    # Handle terminal resize
                    try:
                        new_height, new_width = self.stdscr.getmaxyx()
                        if new_height != self.height or new_width != self.width:
                            text = current_text
                            self._cleanup()
                            # Recreate with new dimensions
                            self.height, self.width = new_height, new_width
                            self.default = text
                            return self.show()
                    except:
                        pass
                elif 32 <= key <= 126:  # Printable ASCII
                    current_text = current_text[:cursor_pos] + chr(key) + current_text[cursor_pos:]
                    cursor_pos += 1
                    
                    # For fast typing, throttle redraws
                    if is_repeat and repeat_count > 10:
                        next_allowed_redraw = current_time + 0.04  # Slight delay for rapid typing
        
        except Exception as e:
            # Handle other errors
            logger.exception(f"Error in input dialog: {e}")
            self._cleanup()
            return None
    
    def _draw_main_dialog(self, box_width, input_box_x, input_box_y, input_box_width, wrapped_prompt_lines, box_height):
        """Draw the main dialog box and static elements."""
        # Draw main dialog border 
        self.window.clear()
        self.window.box()
        
        # Draw title
        try:
            self.window.attron(curses.color_pair(COLOR_TITLE))
        except:
            self.window.attron(curses.A_BOLD)
            
        title_x = max(1, (box_width - len(self.title)) // 2)
        title_text = self.title
        if len(title_text) > box_width - 2:
            title_text = title_text[:box_width-5] + "..."
        self.window.addstr(0, title_x, title_text)
        
        try:
            self.window.attroff(curses.color_pair(COLOR_TITLE))
        except:
            self.window.attroff(curses.A_BOLD)
        
        # Draw prompt with careful bounds checking
        for i, line in enumerate(wrapped_prompt_lines):
            if i < box_height - 6:  # Ensure we have space
                try:
                    # Limit text length to fit in the box
                    max_len = box_width - 4
                    if len(line) > max_len:
                        line = line[:max_len-3] + "..."
                    self.window.addstr(i + 1, 2, line)
                except:
                    # Handle edge cases gracefully
                    pass
        
        # Draw input box with borders and title
        # Top border
        self.window.addch(input_box_y, input_box_x, '┌')
        for i in range(1, input_box_width - 1):
            self.window.addch(input_box_y, input_box_x + i, '─')
        self.window.addch(input_box_y, input_box_x + input_box_width - 1, '┐')
        
        # Side borders
        self.window.addch(input_box_y + 1, input_box_x, '│')
        self.window.addch(input_box_y + 1, input_box_x + input_box_width - 1, '│')
        
        # Bottom border
        self.window.addch(input_box_y + 2, input_box_x, '└')
        for i in range(1, input_box_width - 1):
            self.window.addch(input_box_y + 2, input_box_x + i, '─')
        self.window.addch(input_box_y + 2, input_box_x + input_box_width - 1, '┘')
        
        # Draw input box title if space allows
        input_box_title = "Value"
        if input_box_width > len(input_box_title) + 4:
            try:
                self.window.attron(curses.color_pair(COLOR_HEADER))
            except:
                self.window.attron(curses.A_BOLD)
            
            self.window.addstr(input_box_y, input_box_x + 2, f" {input_box_title} ")
            
            try:
                self.window.attroff(curses.color_pair(COLOR_HEADER))
            except:
                self.window.attroff(curses.A_BOLD)
        
        # Draw instructions if we have space
        button_y = input_box_y + 4  # Position after input box
        if button_y + 1 < box_height - 1:
            try:
                self.window.attron(curses.color_pair(COLOR_STATUS))
            except:
                self.window.attron(curses.A_BOLD)
            
            instruction = "←→:Navigate Buttons | Enter:Select | Escape:Cancel"
            if len(instruction) > box_width - 4:
                instruction = instruction[:box_width-7] + "..."
            
            try:
                self.window.addstr(button_y + 1, 2, instruction)
            except:
                # Handle edge cases gracefully
                pass
            
            try:
                self.window.attroff(curses.color_pair(COLOR_STATUS))
            except:
                self.window.attroff(curses.A_BOLD)
        
        # Use a more efficient refresh approach to reduce flickering
        self.window.noutrefresh()
        curses.doupdate()
    
    def _draw_buttons(self, button_selected, ok_x, cancel_x):
        """Draw only the buttons with optimized rendering."""
        if not self.button_win:
            return
            
        self.button_win.clear()
        
        # Draw OK button
        if button_selected == 0:
            try:
                self.button_win.attron(curses.color_pair(COLOR_SELECTED))
            except:
                self.button_win.attron(curses.A_REVERSE)
        
        try:
            self.button_win.addstr(0, ok_x, "[ OK ]")
        except:
            pass
        
        if button_selected == 0:
            try:
                self.button_win.attroff(curses.color_pair(COLOR_SELECTED))
            except:
                self.button_win.attroff(curses.A_REVERSE)
        
        # Draw Cancel button
        if button_selected == 1:
            try:
                self.button_win.attron(curses.color_pair(COLOR_SELECTED))
            except:
                self.button_win.attron(curses.A_REVERSE)
        
        try:
            self.button_win.addstr(0, cancel_x, "[ Cancel ]")
        except:
            pass
        
        if button_selected == 1:
            try:
                self.button_win.attroff(curses.color_pair(COLOR_SELECTED))
            except:
                self.button_win.attroff(curses.A_REVERSE)
        
        # Use noutrefresh to batch with other updates
        self.button_win.noutrefresh()
        curses.doupdate()
    
    def _draw_input_field(self, current_text, cursor_pos, edit_width):
        """Draw only the input field with optimized rendering to prevent flickering."""
        if not self.edit_win:
            return
            
        # Calculate what should be visible
        visible_text = current_text
        cursor_x = cursor_pos
        
        # Determine if scrolling is needed and handle it
        if len(current_text) > edit_width - 1:
            # Calculate scroll position to keep cursor visible with context
            if cursor_pos > edit_width - 8:
                # Scroll to show cursor with more context to reduce flickering during typing
                scroll_offset = cursor_pos - (edit_width - 8)
                visible_text = current_text[scroll_offset:]
                cursor_x = cursor_pos - scroll_offset
                # Add indicator that text is scrolled
                if scroll_offset > 0:
                    visible_text = "←" + visible_text[1:]
                    cursor_x = min(cursor_x + 1, edit_width - 1)
        
        # For double-buffering, build the entire line first then write at once
        display_text = visible_text[:edit_width - 1]
        # Pad with spaces to clear previous content without flickering
        display_text = display_text + " " * (edit_width - 1 - len(display_text))
        
        try:
            # Clear the line efficiently with a single operation
            self.edit_win.move(0, 0)
            self.edit_win.clrtoeol()
            
            # Add the text in a single operation
            self.edit_win.addstr(0, 0, display_text)
            
            # Position cursor precisely 
            cursor_x = min(cursor_x, edit_width - 1)
            self.edit_win.move(0, cursor_x)
            
            # Use noutrefresh to delay actual screen update
            self.edit_win.noutrefresh()
            
            # Only perform physical screen update with doupdate
            # This allows batching multiple window changes together
            curses.doupdate()
        except:
            # Handle edge cases gracefully
            pass
    
    def _cleanup(self):
        """Clean up window resources and reset cursor state."""
        try:
            # Hide cursor
            curses.curs_set(0)
        except:
            pass
            
        try:
            if hasattr(self, 'window') and self.window:
                self.window.clear()
                self.window.noutrefresh()
                del self.window
                self.window = None
                
            if hasattr(self, 'edit_win') and self.edit_win:
                self.edit_win.clear()
                self.edit_win.noutrefresh()
                del self.edit_win
                self.edit_win = None
                
            if hasattr(self, 'button_win') and self.button_win:
                self.button_win.clear()
                self.button_win.noutrefresh()
                del self.button_win
                self.button_win = None
            
            # Final screen update
            curses.doupdate()
        except:
            pass
        
        # Remove from active dialogs
        global active_dialogs
        if self in active_dialogs:
            active_dialogs.remove(self)
        
        # Flush input buffer
        flush_input_buffer()        
# Convenience functions for common dialog operations

def show_message(stdscr, message: str, title: str = "Message", message_type: str = "info") -> int:
    """
    Show a message dialog.
    
    Args:
        stdscr: curses main window
        message: Message to display
        title: Dialog title
        message_type: Message type (info, success, error)
        
    Returns:
        0 if OK pressed, -1 if cancelled
    """
    close_all_dialogs()  # Ensure no lingering dialogs
    dialog = MessageBox(stdscr, title, message, message_type)
    result = dialog.show()
    flush_input_buffer()  # Ensure input buffer is clean
    return result

def show_confirm(stdscr, message: str, title: str = "Confirmation") -> bool:
    """
    Show a confirmation dialog.
    
    Args:
        stdscr: curses main window
        message: Message to display
        title: Dialog title
        
    Returns:
        True if confirmed, False if cancelled
    """
    close_all_dialogs()  # Ensure no lingering dialogs
    dialog = MessageBox(stdscr, title, message, "info", ["Yes", "No"])
    result = dialog.show() == 0  # Yes is button 0
    flush_input_buffer()  # Ensure input buffer is clean
    return result

def show_input(stdscr, prompt: str, default: str = "", title: str = "Input") -> Optional[str]:
    """
    Show an input dialog with properly aligned input field.
    
    Args:
        stdscr: curses main window
        prompt: Prompt text
        default: Default input value
        title: Dialog title
        
    Returns:
        Input text or None if cancelled
    """
    close_all_dialogs()  # Ensure no lingering dialogs
    dialog = InputDialog(stdscr, title, prompt, default)
    result = dialog.show()
    flush_input_buffer()  # Ensure input buffer is clean
    return result