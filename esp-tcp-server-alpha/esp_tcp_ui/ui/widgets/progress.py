"""
Fixed progress dialog for ESP-TCP-Server UI
Automatically closes after operation completion without requiring key press
"""

import curses
import threading
import time
import logging
from typing import List, Optional, Dict, Any, Callable

# Import our improved terminal handling
from ...core.terminal import flush_input_buffer

# UI Colors
COLOR_TITLE = 1
COLOR_PROGRESS = 7
COLOR_SUCCESS = 4
COLOR_ERROR = 5

logger = logging.getLogger("esp_tcp_ui.progress")

# Global registry of active dialogs to prevent stacking
active_dialogs = []

class ProgressDialog:
    """Reliable dialog for showing progress of long-running operations."""
    
    def __init__(self, stdscr, title: str = "Working...", message: str = "Please wait..."):
        """
        Initialize the progress dialog with robust error handling.
        
        Args:
            stdscr: curses main window
            title: Dialog title
            message: Initial progress message
        """
        self.stdscr = stdscr
        self.title = title
        self.message = message
        self.window = None
        self.is_visible = False
        self.spinner_thread = None
        self.stop_spinner = threading.Event()
        self.spinner_chars = ['⠋', '⠙', '⠹', '⠸', '⠼', '⠴', '⠦', '⠧', '⠇', '⠏']
        self.spinner_idx = 0
        self.log_lines: List[str] = []
        self.max_log_lines = 10
        self.window_height = 12
        self.window_width = 60
        self.last_update_time = 0
        self.status = "running"  # running, success, error
        
        # Get initial screen dimensions
        try:
            self.screen_height, self.screen_width = stdscr.getmaxyx()
        except:
            # Fallback dimensions
            self.screen_height, self.screen_width = 24, 80
        
        # Register this dialog
        global active_dialogs
        if self not in active_dialogs:
            active_dialogs.append(self)
    
    def show(self) -> None:
        """Show the progress dialog with error recovery."""
        if self.is_visible:
            return
        
        # Close any other active dialogs to prevent stacking
        global active_dialogs
        for dialog in active_dialogs:
            if dialog != self and dialog.is_visible:
                dialog.hide()
        
        # Get updated screen dimensions
        try:
            self.screen_height, self.screen_width = self.stdscr.getmaxyx()
        except:
            # Keep current dimensions or use fallback
            pass
        
        # Calculate dimensions and position with safety bounds
        self.window_height = min(12, max(6, self.screen_height - 4))
        self.window_width = min(60, max(40, self.screen_width - 4))
        
        start_y = max(0, (self.screen_height - self.window_height) // 2)
        start_x = max(0, (self.screen_width - self.window_width) // 2)
        
        # Create window with error handling
        try:
            self.window = curses.newwin(self.window_height, self.window_width, start_y, start_x)
            self.window.keypad(True)
            self.window.nodelay(True)  # Non-blocking getch
        except Exception as e:
            logger.error(f"Error creating progress window: {e}")
            return
        
        # Draw initial content
        try:
            self._update_content()
        except Exception as e:
            logger.error(f"Error drawing progress content: {e}")
            return
        
        # Start spinner
        self.stop_spinner.clear()
        self.spinner_thread = threading.Thread(target=self._animate_spinner)
        self.spinner_thread.daemon = True
        self.spinner_thread.start()
        
        self.is_visible = True
    
    def hide(self) -> None:
        """Hide the progress dialog with proper cleanup."""
        if not self.is_visible:
            return
        
        # Signal thread to stop and wait for it
        self.stop_spinner.set()
        if self.spinner_thread and self.spinner_thread.is_alive():
            try:
                self.spinner_thread.join(timeout=0.5)
            except:
                pass
        
        # Delete window
        if self.window:
            try:
                # In curses, deleting a window requires clearing it first
                self.window.clear()
                self.window.refresh()
                del self.window
            except:
                pass
            self.window = None
        
        # Refresh parent window
        try:
            self.stdscr.touchwin()
            self.stdscr.refresh()
        except:
            pass
        
        self.is_visible = False
        self.log_lines = []  # Clear log lines for next use
        
        # Flush input buffer to prevent any keypress bleed-through
        flush_input_buffer()
    
    def update(self, message: str, status: str = "running") -> None:
        """
        Update the dialog message with rate limiting.
        
        Args:
            message: New progress message
            status: Status indicator ("running", "success", or "error")
        """
        self.message = message
        self.status = status
        
        # Rate limit updates to avoid screen flicker (max 10 updates per second)
        current_time = time.time()
        if current_time - self.last_update_time < 0.1:
            return
            
        self.last_update_time = current_time
        
        # Extract log lines if multiple lines
        lines = message.split('\n')
        if len(lines) > 1:
            self.message = lines[0]
            log_line = lines[-1].strip()  # Use last line as log update
            
            # Add to log if not a duplicate of last line and not empty
            if log_line and (not self.log_lines or log_line != self.log_lines[-1]):
                self.log_lines.append(log_line)
                # Keep only the last max_log_lines
                if len(self.log_lines) > self.max_log_lines:
                    self.log_lines = self.log_lines[-self.max_log_lines:]
        
        if self.is_visible and self.window:
            try:
                self._update_content()
            except Exception as e:
                logger.error(f"Error updating progress content: {e}")
    
    def _update_content(self) -> None:
        """Update the dialog content with robust bounds checking."""
        if not self.window:
            return
        
        try:
            # Get window dimensions
            height, width = self.window.getmaxyx()
            
            # Clear window
            self.window.erase()
            
            # Draw border
            self.window.box()
            
            # Draw title
            title_text = self.title[:width-4]  # Truncate if too long
            try:
                self.window.attron(curses.color_pair(COLOR_TITLE))
            except:
                self.window.attron(curses.A_BOLD)
                
            title_x = max(1, min(width - len(title_text) - 1, (width - len(title_text)) // 2))
            if 0 < title_x < width - 1 and len(title_text) > 0:
                self.window.addstr(0, title_x, title_text)
                
            try:
                self.window.attroff(curses.color_pair(COLOR_TITLE))
            except:
                self.window.attroff(curses.A_BOLD)
            
            # Draw spinner and message with appropriate color
            spinner = self.spinner_chars[self.spinner_idx] if self.status == "running" else "✓" if self.status == "success" else "✗"
            max_msg_len = width - 6  # Allow for spinner and padding
            message_text = f"{spinner} {self.message[:max_msg_len]}"
            
            # Select color based on status
            try:
                if self.status == "running":
                    self.window.attron(curses.color_pair(COLOR_PROGRESS))
                elif self.status == "success":
                    self.window.attron(curses.color_pair(COLOR_SUCCESS))
                elif self.status == "error":
                    self.window.attron(curses.color_pair(COLOR_ERROR))
            except:
                self.window.attron(curses.A_BOLD)
            
            message_x = max(1, min(width - len(message_text) - 1, 2))
            if 0 < message_x < width - 1 and len(message_text) > 0 and 0 < 2 < height - 1:
                try:
                    self.window.addstr(2, message_x, message_text)
                except:
                    # Fallback to a shorter message if needed
                    short_msg = f"{spinner} ..."
                    self.window.addstr(2, 2, short_msg)
            
            try:
                if self.status == "running":
                    self.window.attroff(curses.color_pair(COLOR_PROGRESS))
                elif self.status == "success":
                    self.window.attroff(curses.color_pair(COLOR_SUCCESS))
                elif self.status == "error":
                    self.window.attroff(curses.color_pair(COLOR_ERROR))
            except:
                self.window.attroff(curses.A_BOLD)
            
            # Draw animated progress bar
            self._draw_progress_bar(4, 2, width - 4)
            
            # Draw log lines if we have logs
            log_start_y = 6
            if self.log_lines and log_start_y < height - 1:
                try:
                    self.window.addstr(log_start_y - 1, 2, "Progress Log:")
                except:
                    pass
                
                # Draw log lines
                for i, line in enumerate(self.log_lines[-self.max_log_lines:]):  # Show most recent logs
                    if i < height - log_start_y - 1:  # Leave space for border
                        y_pos = log_start_y + i
                        # Check bounds and truncate if needed
                        if 0 < y_pos < height - 1:
                            try:
                                truncated = line[:width - 4]
                                self.window.addstr(y_pos, 2, truncated)
                            except:
                                # Skip this line if we hit an error
                                pass
            
            # Draw bottom message - only show "Please wait..." during operation
            # Removed "Press any key to continue..." message for completed operations
            if self.status == "running":
                try:
                    self.window.addstr(height - 2, 2, "Please wait...")
                except:
                    pass
                
            # Always refresh at the end
            self.window.refresh()
            
        except Exception as e:
            # Silently log failures but don't crash
            logger.error(f"Error in _update_content: {e}")
    
    def _draw_progress_bar(self, y: int, x: int, width: int, percent: int = None):
        """
        Draw an animated progress bar.
        
        Args:
            y: Y position
            x: X position
            width: Width of the progress bar
            percent: Percentage complete (0-100) or None for animated
        """
        if not self.window:
            return
            
        try:
            if y >= self.window_height - 1:
                return
                
            # Draw bar outline
            self.window.addch(y, x, '[')
            self.window.addch(y, x + width - 1, ']')
            
            bar_width = width - 2
            
            if percent is not None:
                # Draw determinate progress bar
                progress_width = int(bar_width * percent / 100)
                for i in range(bar_width):
                    if i < progress_width:
                        self.window.addch(y, x + 1 + i, '=')
                    else:
                        self.window.addch(y, x + 1 + i, ' ')
            else:
                # Draw animated progress bar
                pos = (self.spinner_idx * 2) % bar_width
                bar_size = min(10, bar_width // 3)
                
                for i in range(bar_width):
                    dist = min((i - pos) % bar_width, (pos - i) % bar_width)
                    if dist < bar_size:
                        intensity = 1.0 - (dist / bar_size)
                        if intensity > 0.7:
                            self.window.addch(y, x + 1 + i, '=')
                        elif intensity > 0.3:
                            self.window.addch(y, x + 1 + i, '-')
                        else:
                            self.window.addch(y, x + 1 + i, '·')
                    else:
                        self.window.addch(y, x + 1 + i, ' ')
        except:
            # Silently fail on drawing errors
            pass
    
    def _animate_spinner(self) -> None:
        """Animate the spinner with error recovery."""
        last_resize_check = time.time()
        
        while not self.stop_spinner.is_set():
            try:
                # Update spinner index
                self.spinner_idx = (self.spinner_idx + 1) % len(self.spinner_chars)
                
                # Check for terminal resize every second
                current_time = time.time()
                if current_time - last_resize_check > 1.0:
                    last_resize_check = current_time
                    try:
                        new_height, new_width = self.stdscr.getmaxyx()
                        if new_height != self.screen_height or new_width != self.screen_width:
                            # Terminal was resized
                            self.screen_height, self.screen_width = new_height, new_width
                            
                            # Recreate window
                            self.hide()
                            self.show()
                    except:
                        pass
                
                # Update window content if visible
                if self.is_visible and self.window:
                    try:
                        self._update_content()
                    except:
                        # Ignore errors during updates
                        pass
                
                # Sleep with interrupt checking
                for _ in range(10):  # 10 x 0.01s = 0.1s
                    if self.stop_spinner.is_set():
                        break
                    time.sleep(0.01)
                    
            except Exception as e:
                # Log error and continue
                logger.error(f"Error in spinner animation: {e}")
                time.sleep(0.1)
                
                # If window is gone but we're still visible, try to recreate
                if self.is_visible and not self.window:
                    try:
                        self.show()
                    except:
                        # If recreation fails, stop the thread
                        logger.error("Failed to recreate progress window")
                        self.stop_spinner.set()

def show_progress_dialog(
    stdscr,
    title: str,
    operation_func: Callable[[Callable], Any],
    completion_callback: Optional[Callable[[Any], None]] = None
) -> Any:
    """
    Show a progress dialog while executing an operation function.
    The dialog automatically closes when the operation completes.
    
    Args:
        stdscr: curses main window
        title: Dialog title
        operation_func: Function that takes update_callback as argument
        completion_callback: Optional callback with operation result
    
    Returns:
        Result from operation_func
    """
    # Close any active dialogs first
    for dialog in list(active_dialogs):
        try:
            if hasattr(dialog, 'hide'):
                dialog.hide()
        except:
            pass
    
    # Create progress dialog
    progress = ProgressDialog(stdscr, title)
    result = None
    operation_complete = threading.Event()
    operation_cancelled = threading.Event()
    
    # Define update callback for the operation
    def update_progress(message, status="running"):
        progress.update(message, status)
    
    # Define operation thread function
    def run_operation():
        nonlocal result
        try:
            # Check if already cancelled
            if operation_cancelled.is_set():
                progress.update("Operation cancelled by user", "error")
                time.sleep(0.5)
                operation_complete.set()
                return
                
            # Run the operation
            result = operation_func(update_progress)
            
            # Check if cancelled during execution
            if operation_cancelled.is_set():
                progress.update("Operation cancelled by user", "error")
                time.sleep(0.5)
                operation_complete.set()
                return
            
            # Signal completion with success status
            progress.update("Operation completed successfully", "success")
            
            # Wait briefly to show completion state (just enough time to see success)
            time.sleep(0.75)
            
        except Exception as e:
            logger.exception("Error in operation")
            progress.update(f"Error: {str(e)}", "error")
            time.sleep(0.75)  # Show error message briefly
            
        finally:
            # Ensure operation_complete is always set
            operation_complete.set()
    
    # Start operation thread
    operation_thread = threading.Thread(target=run_operation)
    operation_thread.daemon = True
    
    # Show progress dialog and start operation
    progress.show()
    operation_thread.start()
    
    # Wait for operation to complete with UI responsiveness
    while not operation_complete.is_set():
        try:
            # Check for key press (allow cancellation)
            key = stdscr.getch()
            if key == 27 or key == ord('q'):  # Escape key or 'q'
                progress.update("Cancelling operation...", "error")
                operation_cancelled.set()
                
                # Wait briefly for cancellation handling
                time.sleep(0.1)
            
            # Process resize events
            elif key == curses.KEY_RESIZE:
                # Force recreation of progress dialog
                progress.hide()
                progress.show()
                
            # Sleep briefly to reduce CPU usage, but keep responsive
            time.sleep(0.01)
            
        except KeyboardInterrupt:
            progress.update("Operation cancelled by user", "error")
            operation_cancelled.set()
            time.sleep(0.5)
            operation_complete.set()
        except:
            # Ignore other errors in the UI thread
            pass
    
    # Wait for thread to finish
    try:
        operation_thread.join(timeout=0.5)
    except:
        pass
    
    # Always hide the progress dialog when complete - no waiting for keypresses
    progress.hide()
    
    # Call completion callback if provided
    if completion_callback:
        try:
            completion_callback(result)
        except Exception as e:
            logger.exception("Error in callback")
    
    # Flush input buffer before returning
    flush_input_buffer()
    
    # Return operation result
    return result
    
# Function to forcibly clean up any lingering dialogs
def force_cleanup_dialogs():
    """Force cleanup of any lingering progress dialogs."""
    global active_dialogs
    
    for dialog in list(active_dialogs):  # Create a copy of the list to safely iterate
        try:
            if hasattr(dialog, 'stop_spinner'):
                dialog.stop_spinner.set()
            
            if hasattr(dialog, 'hide'):
                dialog.hide()
            elif hasattr(dialog, 'window') and dialog.window:
                try:
                    dialog.window.clear()
                    dialog.window.refresh()
                    del dialog.window
                except:
                    pass
                
                if hasattr(dialog, 'is_visible'):
                    dialog.is_visible = False
        except:
            pass
    
    # Clear the active_dialogs list
    active_dialogs.clear()
    
    # Flush input buffer to prevent key bleed-through
    flush_input_buffer()