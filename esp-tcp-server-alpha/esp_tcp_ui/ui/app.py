"""
Enhanced application controller for ESP-TCP-Server UI
Provides reliable terminal handling and UI coordination with improved screen management
"""

import os
import sys
import curses
import logging
import time
import signal
from typing import Dict, Any, Callable, Optional, List

# Import improved terminal handling
from ..core.terminal import (
    enter_curses_mode, exit_curses_mode, flush_input_buffer, 
    setup_signal_handlers, reset_terminal_completely
)

# Import dialog handling
from .widgets.dialogs import close_all_dialogs, show_message

# Define colors
COLORS = {
    "TITLE": 1,       # Title bar (cyan)
    "SELECTED": 2,    # Selected items (black on cyan)
    "STATUS": 3,      # Status bar (white on blue)
    "SUCCESS": 4,     # Success messages (green)
    "ERROR": 5,       # Error messages (red)
    "HEADER": 6,      # Section headers (yellow)
    "PROGRESS": 7,    # Progress indicator (white)
}

logger = logging.getLogger("esp_tcp_ui.app")

class Application:
    """
    Main application controller with reliable terminal handling.
    Coordinates screens and ensures consistent UI behavior.
    """
    
    def __init__(self, stdscr):
        """
        Initialize the application.
        
        Args:
            stdscr: curses main window
        """
        self.stdscr = stdscr
        self.height, self.width = 24, 80  # Default dimensions
        self.screens = {}  # Screen registry
        self.current_screen = None  # Currently shown screen
        self.exit_requested = False  # Exit flag
        
        # Enhanced screen history tracking
        self.screen_history = []  # List of (screen_name, params) tuples
        
        # Set up terminal
        self._initialize_terminal()
        
        # Register screens
        self._register_screens()
        
        # Set up signal handlers for clean exit
        setup_signal_handlers(stdscr)
    
    def _initialize_terminal(self):
        """Initialize terminal environment with error recovery."""
        try:
            # Clear screen with a gentle approach
            self.stdscr.clear()
            
            # Properly enter curses mode
            enter_curses_mode(self.stdscr)
            
            # Get terminal size
            self.height, self.width = self.stdscr.getmaxyx()
            
            # Flush any pending input
            flush_input_buffer()
            
        except Exception as e:
            # Log error and attempt recovery
            logger.exception(f"Error initializing terminal: {e}")
            try:
                # Try to reset terminal completely
                reset_terminal_completely()
                # Re-enter curses mode
                enter_curses_mode(self.stdscr)
                # Get dimensions again
                self.height, self.width = self.stdscr.getmaxyx()
            except Exception as recovery_error:
                # If recovery fails, exit gracefully
                try:
                    exit_curses_mode()
                except:
                    pass
                
                logger.critical(f"Failed to recover from terminal initialization error: {recovery_error}")
                print("Failed to initialize terminal. Please try running in a different terminal.")
                sys.exit(1)

    def recover_from_terminal_error(self):
        """Recover from terminal errors by resetting state."""
        logger.info("Attempting to recover from terminal error")
        try:
            # Close any active dialogs
            close_all_dialogs()
            
            # Full terminal reset
            reset_terminal_completely()
            
            # Re-enter curses mode
            enter_curses_mode(self.stdscr)
            
            # Clear the screen
            self.stdscr.clear()
            self.stdscr.refresh()
            
            # Force screen rebuild
            if self.current_screen:
                screen = self.screens.get(self.current_screen)
                if screen:
                    screen.show({"refresh": True})
                else:
                    # If current screen is unavailable, go to home
                    self.show_screen("home")
            else:
                # If no current screen, go to home
                self.show_screen("home")
                
            logger.info("Terminal error recovery successful")
            return True
        except Exception as e:
            logger.error(f"Terminal error recovery failed: {e}")
            return False
            
        """
    Updated application registration for client UI screens
    """

    def _register_screens(self):
        """Register all application screens with proper error handling."""
        try:
            # Import screens with error handling
            
            # First load base screen since many others inherit from it
            try:
                from .screens.base_screen import BaseScreen
                logger.info("Loaded base screen")
            except ImportError as e:
                logger.error(f"Failed to load base screen: {e}")
                # This is critical - show startup error
                self._show_startup_error(f"Failed to load base screen: {e}")
                return False
                    
            # Try to load core screens
            try:
                from .screens.dashboard_screen import DashboardScreen
                self.screens["home"] = DashboardScreen(self)
                logger.info("Loaded dashboard screen")
            except ImportError as e:
                logger.error(f"Failed to load dashboard screen: {e}")
                # Create minimal dashboard to allow UI to function
                self.screens["home"] = BaseScreen(self, "Dashboard")
                
            # Register server management screens
            try:
                from .screens.server_management_screen import ServerManagementScreen
                self.screens["server_management"] = ServerManagementScreen(self)
                logger.info("Loaded server management screen")
            except ImportError as e:
                logger.warning(f"Failed to load server management screen: {e}")
            
            # Try to import server screens
            try:
                from .screens.server_screens import (
                    ServerInstallScreen, ServerUninstallScreen,
                    ServerCertificatesScreen, ServerControlScreen, 
                    ServerStatusScreen, ServerConfigScreen
                )
                
                # Register server screens
                self.screens["server_install"] = ServerInstallScreen(self)
                self.screens["server_uninstall"] = ServerUninstallScreen(self)
                self.screens["server_certificates"] = ServerCertificatesScreen(self)
                self.screens["server_control"] = ServerControlScreen(self)
                self.screens["server_status"] = ServerStatusScreen(self)
                self.screens["server_config"] = ServerConfigScreen(self)
                
                logger.info("Server screens loaded successfully")
            except ImportError as e:
                logger.warning(f"Failed to load server screens: {e}")
                
                # Try to import individual screens
                self._try_import_screen("server_config", ".screens.server_config_screen", "ServerConfigScreen")
                self._try_import_screen("server_install", ".screens.server_screens", "ServerInstallScreen")
                self._try_import_screen("server_uninstall", ".screens.server_screens", "ServerUninstallScreen")
                self._try_import_screen("server_certificates", ".screens.server_screens", "ServerCertificatesScreen")
                self._try_import_screen("server_control", ".screens.server_screens", "ServerControlScreen")
                self._try_import_screen("server_status", ".screens.server_screens", "ServerStatusScreen")
                
            # Register client management screens
            try:
                from .screens.client_management_screen import ClientManagementScreen
                self.screens["client_management"] = ClientManagementScreen(self)
                logger.info("Loaded client management screen")
                
                # Import client screens
                from .screens.client_screens import (
                    ClientStatusScreen, ClientCertificatesScreen,
                    ServerIpConfigScreen, WifiConfigScreen,
                    BuildFlashClientScreen, MonitorClientScreen
                )
                
                # Register client screens
                self.screens["client_status"] = ClientStatusScreen(self)
                self.screens["client_certificates"] = ClientCertificatesScreen(self)
                self.screens["server_ip_config"] = ServerIpConfigScreen(self)
                self.screens["wifi_config"] = WifiConfigScreen(self)
                self.screens["build_flash_client"] = BuildFlashClientScreen(self)
                self.screens["monitor_client"] = MonitorClientScreen(self)
                
                logger.info("Client screens loaded successfully")
            except ImportError as e:
                logger.warning(f"Failed to load client screens: {e}")
                
                # Try to import individual screens
                self._try_import_screen("client_management", ".screens.client_management_screen", "ClientManagementScreen")
                self._try_import_screen("wifi_config", ".screens.wifi_config_screen", "WiFiConfigScreen")
                self._try_import_screen("build_flash_client", ".screens.build_flash_screen", "BuildFlashScreen") 
            
            # Verify we have at least a home screen
            if "home" not in self.screens:
                logger.error("Critical error: No home screen available")
                self._show_startup_error("Critical error: No home screen available")
                return False
                    
            # Log registered screens
            logger.info(f"Registered screens: {list(self.screens.keys())}")
                    
            return True
                    
        except Exception as e:
            logger.exception(f"Error registering screens: {e}")
            self._show_startup_error(f"Failed to initialize application screens: {e}")
            return False
            
    def _try_import_screen(self, screen_name, module_path, class_name):
        """Try to import and register a single screen."""
        try:
            # Dynamic import
            module = __import__(f"esp_tcp_ui.ui{module_path}", fromlist=["*"])
            screen_class = getattr(module, class_name)
            self.screens[screen_name] = screen_class(self)
            logger.info(f"Loaded individual screen: {screen_name}")
            return True
        except (ImportError, AttributeError) as e:
            logger.warning(f"Failed to load screen {screen_name}: {e}")
            return False
        
    def _show_startup_error(self, message: str):
        """
        Show a startup error message and exit.
        
        Args:
            message: Error message to display
        """
        try:
            # Reset terminal
            exit_curses_mode()
            
            # Show error message
            print("\n\n")
            print("=" * 60)
            print("ESP-TCP-Server UI Error")
            print("=" * 60)
            print(f"\n{message}\n")
            print("\nPress Enter to exit...")
            input()
            
            # Exit application
            sys.exit(1)
        except:
            # If even that fails, just exit
            sys.exit(1)
    
    def _handle_resize(self):
        """Handle terminal resize events with better recovery."""
        try:
            # Get new dimensions
            new_height, new_width = self.stdscr.getmaxyx()
            
            # Only process if dimensions actually changed
            if new_height != self.height or new_width != self.width:
                logger.info(f"Terminal resized: {self.height}x{self.width} -> {new_height}x{new_width}")
                self.height, self.width = new_height, new_width
                
                # Clear any dialogs
                close_all_dialogs()
                
                # Force complete terminal reset and refresh
                try:
                    curses.endwin()
                    self.stdscr.refresh()
                except Exception as e:
                    logger.warning(f"Error during resize refresh: {e}")
                
                # Clear screen
                try:
                    self.stdscr.clear()
                    self.stdscr.refresh()
                except Exception as e:
                    logger.warning(f"Error clearing screen after resize: {e}")
                
                # Redraw current screen with refresh parameter
                if self.current_screen:
                    try:
                        screen = self.screens.get(self.current_screen)
                        if screen:
                            screen.show({"refresh": True})
                        else:
                            # Fallback to home if current screen not found
                            if "home" in self.screens:
                                self.show_screen("home")
                    except Exception as e:
                        logger.error(f"Error redrawing screen after resize: {e}")
                        # Try using a simpler refresh approach
                        try:
                            self.stdscr.clear()
                            self.stdscr.refresh()
                            if "home" in self.screens:
                                self.show_screen("home")
                        except:
                            pass
        except Exception as e:
            logger.error(f"Error handling resize: {e}")
            # Try a more complete terminal reset as a last resort
            try:
                reset_terminal_completely()
                enter_curses_mode(self.stdscr)
                self.stdscr.clear()
                self.stdscr.refresh()
            except:
                pass
    
    def show_screen(self, screen_name: str, params: Optional[Dict[str, Any]] = None):
        """
        Show a screen by name with improved error handling.
        
        Args:
            screen_name: Name of the screen to show
            params: Optional parameters to pass to the screen
        """
        # Ensure we clean up any lingering dialogs before screen transitions
        close_all_dialogs()
        
        # Handle special screen names
        if screen_name == "_exit":
            # Special case for exit
            self.exit_requested = True
            return
        elif screen_name == "_back":
            # Special case for back navigation with improved history handling
            if len(self.screen_history) > 1:
                # Remove current screen from history
                self.screen_history.pop()
                # Get previous screen
                prev_screen, prev_params = self.screen_history[-1]
                # Keep history intact by popping again in the next call
                return self.show_screen(prev_screen, prev_params)
            else:
                # If no history, go to home
                return self.show_screen("home")
        elif screen_name == "_refresh":
            # Special case for refresh - just redraw current screen
            if self.current_screen:
                screen = self.screens.get(self.current_screen)
                if screen:
                    # Use more targeted refresh approach
                    try:
                        # Clear the screen
                        self.stdscr.clear()
                        self.stdscr.refresh()
                        
                        # Show the screen with refresh flag
                        refresh_params = params or {}
                        refresh_params["refresh"] = True
                        screen.show(refresh_params)
                    except Exception as e:
                        logger.error(f"Error refreshing screen {self.current_screen}: {e}")
                        # Try to recover
                        self.recover_from_terminal_error()
                return
            else:
                # If no current screen, go to home
                return self.show_screen("home")
        
        # Store current screen name
        previous_screen = self.current_screen
        
        # Update current screen and history only for normal screens
        if not screen_name.startswith("_"):
            self.current_screen = screen_name
            
            # Update navigation history, avoiding duplicates for the same screen
            if (not self.screen_history or 
                self.screen_history[-1][0] != screen_name or 
                self.screen_history[-1][1] != params):
                self.screen_history.append((screen_name, params))
                
                # Limit history size to prevent memory issues
                if len(self.screen_history) > 20:
                    self.screen_history = self.screen_history[-10:]
        
        # Get the screen
        screen = self.screens.get(screen_name)
        if not screen:
            # Log error with available screens
            logger.error(f"Screen not found: {screen_name}. Available screens: {list(self.screens.keys())}")
            
            # Handle missing screen gracefully
            if "home" in self.screens:
                show_message(
                    self.stdscr, 
                    f"Screen '{screen_name}' not found", 
                    "Error",
                    "error"
                )
                return self.show_screen("home")
            else:
                self._show_startup_error(f"Screen '{screen_name}' not found and home screen not available")
                return
        
        # Clear any previous content
        try:
            self.stdscr.clear()
            self.stdscr.refresh()
        except Exception as e:
            logger.warning(f"Error clearing screen: {e}")
        
        # We'll allow up to 3 retries for screen display
        max_retries = 3
        for attempt in range(max_retries):
            try:
                # Ensure terminal is in the right state
                enter_curses_mode(self.stdscr)
                
                # Show screen
                screen.show(params)
                
                # Refresh display
                self.stdscr.refresh()
                
                # Success - break retry loop
                break
                
            except KeyboardInterrupt:
                # Handle Ctrl+C gracefully
                logger.info("Screen interrupted by user")
                if screen_name != "home" and "home" in self.screens:
                    return self.show_screen("home")
                else:
                    self.exit_requested = True
                    break
                    
            except Exception as e:
                # Log error and attempt recovery
                logger.exception(f"Error showing screen '{screen_name}' (attempt {attempt+1}/{max_retries}): {e}")
                
                # If it's the last retry, show error and fallback
                if attempt == max_retries - 1:
                    try:
                        # Check if we can show a dialog
                        show_message(
                            self.stdscr,
                            f"Error showing screen '{screen_name}':\n{str(e)}",
                            "Error",
                            "error"
                        )
                        
                        # Return to previous screen or main menu if possible
                        if screen_name != "home" and "home" in self.screens:
                            if previous_screen and previous_screen in self.screens:
                                self.current_screen = previous_screen
                                return self.show_screen(previous_screen)
                            else:
                                return self.show_screen("home")
                    except Exception as recovery_error:
                        # Try a more aggressive recovery
                        logger.critical(f"Deeper error during recovery: {recovery_error}")
                        if self.recover_from_terminal_error():
                            if "home" in self.screens:
                                return self.show_screen("home")
                        else:
                            # If even that fails, reset terminal and exit
                            logger.critical(f"Unrecoverable error: {recovery_error}")
                            reset_terminal_completely()
                            self._show_startup_error(f"Unrecoverable error in screen '{screen_name}': {e}")
                            break
                else:
                    # Wait briefly before retrying
                    time.sleep(0.2)
                    
                    # Try to reset curses for next attempt
                    try:
                        self.stdscr.clear()
                        self.stdscr.refresh()
                    except:
                        pass
    
    def refresh_screen(self):
        """Refresh the current screen with reliable error handling."""
        try:
            # Ensure terminal is in proper state
            enter_curses_mode(self.stdscr)
            
            # Clear screen
            self.stdscr.clear()
            self.stdscr.refresh()
            
            # Show current screen with refresh parameter
            if self.current_screen:
                screen = self.screens.get(self.current_screen)
                if screen:
                    try:
                        screen.show({"refresh": True})
                    except Exception as e:
                        logger.error(f"Error refreshing screen: {e}")
                        # Try to recover
                        self.recover_from_terminal_error()
        except Exception as e:
            logger.error(f"Error in refresh_screen: {e}")
            # Try to recover
            self.recover_from_terminal_error()
    
    def exit(self):
        """Request application exit."""
        self.exit_requested = True
        logger.info("Application exit requested")
    
    def run(self):
        """Run the application main loop with enhanced error recovery."""
        try:
            # Track terminal health
            terminal_healthy = True
            consecutive_errors = 0
            max_consecutive_errors = 3
            last_error_time = 0
            
            # Show initial screen
            if "home" in self.screens:
                self.show_screen("home")
            else:
                raise RuntimeError("Home screen not available")
            
            # Main event loop
            while not self.exit_requested:
                try:
                    # Reset error counter if we've been running error-free for a while
                    current_time = time.time()
                    if current_time - last_error_time > 10 and consecutive_errors > 0:
                        consecutive_errors = 0
                        terminal_healthy = True
                    
                    # Check for keypress
                    key = self.stdscr.getch()
                    
                    # Handle special keys
                    if key == curses.KEY_RESIZE:
                        self._handle_resize()
                    
                    # Small sleep to reduce CPU usage
                    time.sleep(0.01)
                    
                except KeyboardInterrupt:
                    # Handle Ctrl+C gracefully
                    logger.info("Application interrupted by user")
                    self.exit_requested = True
                    
                except curses.error as e:
                    # Specific handling for curses errors
                    error_str = str(e).lower()
                    if "no delay" in error_str or "get_wch" in error_str:
                        # Minor timing errors can be ignored
                        pass
                    else:
                        # More serious curses errors need recovery
                        consecutive_errors += 1
                        last_error_time = time.time()
                        logger.error(f"Curses error in main loop: {e}")
                        
                        # Try to recover terminal state
                        if consecutive_errors <= max_consecutive_errors:
                            terminal_healthy = self.recover_from_terminal_error()
                        else:
                            # Too many consecutive errors, exit
                            logger.critical("Too many consecutive terminal errors, exiting")
                            self.exit_requested = True
                    
                except Exception as e:
                    # Handle other errors
                    consecutive_errors += 1
                    last_error_time = time.time()
                    logger.error(f"Error in main loop: {e}")
                    
                    # Try to recover if not too many errors
                    if consecutive_errors <= max_consecutive_errors:
                        # Try to refresh the screen
                        try:
                            if terminal_healthy:
                                self.stdscr.refresh()
                            else:
                                terminal_healthy = self.recover_from_terminal_error()
                        except:
                            terminal_healthy = False
                            time.sleep(0.1)  # Prevent tight error loop
                    else:
                        # Too many consecutive errors, exit
                        logger.critical("Too many consecutive errors, exiting")
                        self.exit_requested = True
            
            # Clean exit
            close_all_dialogs()
            exit_curses_mode()
            logger.info("Application exited cleanly")
            
        except Exception as e:
            # Handle unrecoverable errors
            logger.exception(f"Unrecoverable error: {e}")
            
            # Reset terminal
            exit_curses_mode()
            
            # Show error
            print("\n\n")
            print("=" * 60)
            print("ESP-TCP-Server UI Error")
            print("=" * 60)
            print(f"\nUnrecoverable error: {e}\n")
            print("The application will now exit.")
            print("\nPress Enter to continue...")
            input()


def run_app():
    """
    Run the application with curses wrapper for reliable terminal handling.
    
    Returns:
        Exit code (0 for success, non-zero for error)
    """
    try:
        # Check if running in a terminal
        if not os.isatty(sys.stdout.fileno()):
            print("This application must be run in a terminal")
            return 1
        
        # Configure logging
        log_file = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "esp-tcp-ui.log")
        try:
            logging.basicConfig(
                filename=log_file,
                level=logging.INFO,
                format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
            )
        except:
            # Fall back to stderr logging if file logging fails
            logging.basicConfig(
                level=logging.INFO,
                format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
            )
        
        logger.info("Starting ESP-TCP-Server UI")
        
        # Run application with curses wrapper
        result = curses.wrapper(lambda stdscr: Application(stdscr).run())
        
        logger.info("ESP-TCP-Server UI exited with result code: %s", result)
        return 0 if result is None else result
        
    except Exception as e:
        # Handle startup errors
        print(f"\nError starting application: {e}")
        
        # Log error if logging is configured
        try:
            logger.exception("Error starting application")
        except:
            pass
        
        return 1


if __name__ == "__main__":
    sys.exit(run_app())