"""
Fixed terminal handling for ESP-TCP-Server UI
Provides reliable terminal state management with clean transitions
"""

import os
import sys
import time
import curses
import logging
import signal
from typing import Optional, Callable, Any

logger = logging.getLogger("esp_tcp_ui.terminal")

# Global flag to track terminal state
_in_curses_mode = False
_terminal_initialized = False

def exit_curses_mode():
    """
    Safely exit curses mode and restore normal terminal operation.
    Uses multiple methods to ensure terminal is restored properly.
    """
    global _in_curses_mode
    
    if not _in_curses_mode:
        return
    
    # Try multiple ways to exit curses mode and restore terminal
    try:
        # End curses window
        curses.endwin()
    except Exception as e:
        logger.debug(f"Minor error in endwin: {e}")
    
    # Reset terminal to sane state 
    try:
        # Use stty command for unix systems
        if sys.platform != 'win32':
            os.system('stty sane 2>/dev/null || true')
        
        # Use tput for terminal reset if available
        if os.system('which tput >/dev/null 2>&1') == 0:
            os.system('tput sgr0 2>/dev/null || true')  # Reset attributes
            os.system('tput cnorm 2>/dev/null || true') # Make cursor visible
            os.system('tput rmcup 2>/dev/null || true') # Exit alternate screen if used
    except:
        pass
    
    # Flush any pending input
    flush_input_buffer()
    
    # Give terminal time to stabilize
    time.sleep(0.1)
    
    _in_curses_mode = False
    logger.debug("Exited curses mode")

def enter_curses_mode(stdscr):
    """
    Safely enter curses mode from normal terminal operation.
    Ensures proper initialization of all curses settings.
    
    Args:
        stdscr: The curses main window
    """
    global _in_curses_mode, _terminal_initialized
    
    if _in_curses_mode:
        # Already in curses mode, just refresh the screen
        try:
            if stdscr:
                stdscr.clear()
                stdscr.refresh()
        except Exception as e:
            logger.debug(f"Minor error refreshing screen: {e}")
        return
    
    # Only do full initialization once
    if not _terminal_initialized:
        try:
            # Check if terminal is capable of curses
            term = os.environ.get('TERM')
            if not term or term in ('dumb', 'unknown'):
                os.environ['TERM'] = 'xterm'
                logger.warning("$TERM was not set properly. Set to 'xterm' for compatibility.")
        except:
            pass
        
        _terminal_initialized = True
    
    # Initialize curses mode
    try:
        # Ensure any previous curses state is properly ended
        if curses.isendwin():  # If curses was previously ended
            curses.initscr()
        
        # Initialize curses settings
        curses.noecho()       # Don't echo input
        curses.cbreak()       # React to keys without waiting for Enter
        
        # Enable special keys
        if stdscr:
            stdscr.keypad(True)
        
        # Hide cursor for UI mode
        try:
            curses.curs_set(0)
        except:
            # Some terminals don't support cursor visibility
            pass
        
        # Initialize colors if supported
        if curses.has_colors():
            try:
                curses.start_color()
                
                # Initialize color pairs
                curses.init_pair(1, curses.COLOR_CYAN, curses.COLOR_BLACK)
                curses.init_pair(2, curses.COLOR_BLACK, curses.COLOR_CYAN)
                curses.init_pair(3, curses.COLOR_WHITE, curses.COLOR_BLUE)
                curses.init_pair(4, curses.COLOR_GREEN, curses.COLOR_BLACK)
                curses.init_pair(5, curses.COLOR_RED, curses.COLOR_BLACK)
                curses.init_pair(6, curses.COLOR_YELLOW, curses.COLOR_BLACK)
                curses.init_pair(7, curses.COLOR_WHITE, curses.COLOR_BLACK)
            except Exception as e:
                logger.debug(f"Error initializing colors: {e}")
        
        # Clear and refresh screen
        if stdscr:
            stdscr.clear()
            stdscr.refresh()
        
        # Success! Mark curses mode as active
        _in_curses_mode = True
        logger.debug("Entered curses mode")
        
    except Exception as e:
        logger.error(f"Error entering curses mode: {e}")
        try:
            # If we failed to enter curses mode properly, try to reset the terminal
            os.system('stty sane 2>/dev/null || true')
            os.system('reset 2>/dev/null || true')
        except:
            pass
        
        # Try again with a delay
        time.sleep(0.5)
        try:
            if curses.isendwin():
                curses.initscr()
                
            if stdscr:
                stdscr.clear()
                stdscr.refresh()
                
            _in_curses_mode = True
        except:
            logger.critical("Failed to enter curses mode after retry")

def flush_input_buffer():
    """
    Thoroughly flush the input buffer to prevent lingering keypresses.
    Uses multiple methods for cross-platform compatibility.
    """
    # First try using termios (Unix-like systems)
    if sys.platform != 'win32':
        try:
            import termios
            termios.tcflush(sys.stdin, termios.TCIFLUSH)
            return
        except (ImportError, IOError):
            pass
    
    # Fallback for non-Unix systems or when termios fails
    try:
        # Try to read and discard any pending input with timeout
        import select
        if sys.platform != 'win32' and hasattr(sys.stdin, 'fileno'):
            while select.select([sys.stdin], [], [], 0)[0]:
                os.read(sys.stdin.fileno(), 1024)
    except:
        pass
    
    # Additional fallback: If in curses mode, use curses flushinp
    if _in_curses_mode:
        try:
            curses.flushinp()
        except:
            pass

def reset_terminal_completely():
    """
    Completely reset the terminal state for extreme cases.
    This is a last resort for when normal methods fail.
    """
    # First ensure we're out of curses mode
    exit_curses_mode()
    
    # Try multiple shell commands to reset terminal
    try:
        if sys.platform != 'win32':
            os.system('reset 2>/dev/null || clear')
        else:
            os.system('cls')
    except:
        pass
    
    # Give terminal time to reset
    time.sleep(0.2)

def setup_signal_handlers(stdscr):
    """
    Set up signal handlers for proper terminal restoration.
    
    Args:
        stdscr: The curses main window
    """
    # Only set up custom signal handlers on Unix-like systems
    if os.name == 'nt':  # Windows
        return
    
    def handle_exit_signal(signum, frame):
        """Handle exit signals by restoring terminal."""
        exit_curses_mode()
        # For clean exit without traceback
        logger.info("Received termination signal. Exiting...")
        sys.exit(0)
    
    def handle_resize_signal(signum, frame):
        """Handle terminal resize signal."""
        if _in_curses_mode and stdscr:
            # Force curses to recognize the resize
            try:
                curses.endwin()
                stdscr.refresh()
            except:
                pass
            
            # Let the app know a resize happened
            try:
                curses.ungetch(curses.KEY_RESIZE)
            except:
                pass
    
    # Set up handlers for common signals
    signal.signal(signal.SIGINT, handle_exit_signal)    # Ctrl+C
    signal.signal(signal.SIGTERM, handle_exit_signal)   # Termination
    
    # Handle window resize if supported
    try:
        signal.signal(signal.SIGWINCH, handle_resize_signal)
    except:
        pass